"""Split, decision and inference invariants of the grouped lookup."""

import hashlib
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from examples import lookup
from research import lookup_fit as fit
from research import lookup_oof as oof
from trustfill import runner
from trustfill.adapters import checked_prediction, make_input
from trustfill.api import DATASETS, MASKS, Case
from trustfill.storage import checksum, encode, save_json


def sample(fold, dataset="stem", mask="lakes", rep=0, group=None):
    truth = np.arange(64, dtype=np.float32).reshape(8, 8)
    truth[0, 0] = np.nan
    h = np.zeros_like(truth, dtype=bool)
    h[2:4, 4] = True
    image = f"{dataset}-{fold}"
    key = f"{dataset}/{image}/{mask}/{rep}"
    return Case(key, dataset, image, group or image, fold, mask, rep, 456, truth, h)


def losses(case, **scores):
    return case, {
        n: {"nrmse": scores.get(n, 1.0)} for n in lookup.candidates(case.dataset)
    }


def test_rank_averages_replicates_before_images_and_counts_real_groups():
    rows = [losses(sample(0, rep=r), axes=0, nlm=0.5) for r in range(5)]
    rows += [losses(sample(i), axes=1, nlm=0.5) for i in range(1, 4)]
    result = fit.fit(rows, 4)
    cell = result["cells"]["stem"]["lakes"]
    assert cell["scores"]["axes"] == 0.75
    assert (cell["groups"], cell["cases"], cell["route"]) == (4, 8, "cell")
    assert cell["selected"] == "nlm"
    # Two distinct images with a common origin cannot make a fourth group.
    rows[-1] = losses(sample(3, group="stem-2"), axes=1, nlm=0.5)
    rows += [losses(sample(i, mask="cutoff"), axes=0) for i in range(3)]
    result = fit.fit(rows, 4)
    cell = result["cells"]["stem"]["lakes"]
    assert cell["rank"][0] == "nlm"
    assert (cell["groups"], cell["route"], cell["selected"]) == (3, "channel", "axes")
    assert result["cells"]["kpfm"]["blobs"]["route"] == "no_support"
    assert result["channels"]["kpfm"] == "axes"


def test_fixed_control_weights_all_30_cells_and_excludes_specialist():
    rows = []
    for channel in DATASETS:
        for mask in MASKS:
            for i in range(20 if channel == "topography" else 4):
                rows.append(
                    losses(
                        sample(i, channel, mask),
                        axes=0 if channel == "topography" else 0.6,
                        patch=0.4,
                        fourier=0,
                    )
                )
    table = fit.fit(rows, 4)
    assert table["fixed"] == "patch"
    assert table["fixed_scores"]["axes"] == pytest.approx(0.48)
    assert "fourier" not in table["fixed_scores"]
    assert table["channels"]["stem"] == "fourier"
    assert table["channels"]["topography"] == "axes"
    assert fit.rank({"axes": 0.5, "patch": 0.5}) == ["axes", "patch"]
    assert fit.fit([losses(sample(0))], 1)["cells"]["stem"]["lakes"]["rank"] == list(
        lookup.PREDICT
    )


def test_paired_scoring_rejects_missing_invalid_or_duplicate_members():
    row = losses(sample(0))
    with pytest.raises(ValueError, match="paired"):
        fit.fit([row, row], 4)
    for invalid in [np.nan, np.inf, -0.01]:
        with pytest.raises(ValueError, match="paired"):
            fit.fit([losses(sample(0), patch=invalid)], 4)
    del row[1]["axes"]
    with pytest.raises(ValueError, match="paired"):
        fit.fit([row], 4)


def make_index(root, cases):
    folder = root / "lookup" / "oof"
    spec = oof.settings()
    parts = {}
    for fold in range(5):
        part = folder / f"{fold}.json"
        rows = {
            c.case_id: dict(
                oof.identity(c, spec["seed"]),
                holdout_sha256=hashlib.sha256(c.holdout).hexdigest(),
                members=losses(c, nlm=0.2)[1],
            )
            for c in cases
            if c.fold == fold
        }
        save_json(part, rows)
        parts[str(fold)] = checksum(part)
    save_json(
        folder / "index.json",
        {
            "manifest": spec["manifest"],
            "seed": spec["seed"],
            "parts": parts,
            "catalog": oof.catalog(),
        },
    )
    return folder


def test_inner_training_cannot_read_validation_or_calibration(tmp_path):
    cases = [sample(f, rep=r) for f in range(5) for r in (0, 1)]
    folder = make_index(tmp_path, cases)
    for fold in range(5):
        # Remove both forbidden partitions altogether, including the wraparound.
        hidden = [folder / f"{k}.json" for k in (fold, (fold + 1) % 5)]
        for path in hidden:
            path.rename(path.with_suffix(".hidden"))
        selected = list(oof.inner_rows(tmp_path, cases, "full", fold))
        assert {c.fold for c, _ in selected} == set(range(5)) - {fold, (fold + 1) % 5}
        assert len(selected) == 6
        for path in hidden:
            path.with_suffix(".hidden").rename(path)
    quick = list(oof.inner_rows(tmp_path, cases, "quick", 0))
    assert len(quick) == 3 and all(c.replicate == 0 for c, _ in quick)
    bad = [replace(c, group_id="leak") if c.fold in (0, 2) else c for c in cases]
    with pytest.raises(ValueError, match="leaking"):
        list(oof.inner_rows(tmp_path, bad, "full", 0))
    bad = [replace(c, holdout=~c.holdout) if c.fold == 2 else c for c in cases]
    with pytest.raises(ValueError, match="Mismatched OOF row"):
        list(oof.inner_rows(tmp_path, bad, "full", 0))
    (folder / "2.json").write_text("{}")
    with pytest.raises(ValueError, match="modified"):
        list(oof.inner_rows(tmp_path, cases, "full", 0))


def test_checkpoint_and_adapter_use_only_selected_method(tmp_path, monkeypatch):
    cases = [sample(f) for f in range(5)]
    make_index(tmp_path, cases)
    folder = tmp_path / "lookup" / "standard" / "0"
    fit.train(tmp_path, cases, "standard", 0, folder)
    cfg = fit.experiment(tmp_path, "standard")
    runner.validate(cfg)
    method = cfg["methods"]["lookup"]
    params, _ = runner.model_config(method, cases[2:], 1, folder, 0)
    checkpoint = Path(params["checkpoint"])
    assert checkpoint.name == "model.pt"
    meta = oof.read(checkpoint.with_name("training.json"))
    assert meta["train_folds"] == [2, 3, 4]
    assert meta["sha256"] == checksum(checkpoint)
    with pytest.raises(ValueError, match="outside current Train"):
        runner.model_config(method, cases[1:4], 1, folder, 0)
    x = make_input(cases[0], params, cfg["seed"])
    predict = lookup.build(params)
    expected = lookup.PREDICT["nlm"](
        replace(x, config=oof.catalog()["nlm"]["method"]["params"])
    )
    for name in set(lookup.PREDICT) - {"nlm"}:
        monkeypatch.setitem(
            lookup.PREDICT, name, lambda _: pytest.fail("extra prediction")
        )
    actual = predict(x)
    assert actual.metadata == {
        "selected": "nlm",
        "route": "channel",
        "member": expected.metadata,
    }
    np.testing.assert_array_equal(actual.mean, expected.mean)
    assert actual.std_raw is None
    with pytest.raises(ValueError, match="Unknown lookup cell"):
        predict(replace(x, mask_kind="not-a-mask"))


def test_member_record_checks_mean_alignment_and_excludes_sigma(tmp_path):
    case = sample(3)
    x = make_input(case, {}, 1)
    pred = checked_prediction(x, lookup.PREDICT["axes"](x))
    run = tmp_path / "full-run"
    file = run / "axes" / "3" / f"{case.case_id}.npz"
    file.parent.mkdir(parents=True)
    row = {"method": "axes", "case_id": case.case_id, "nrmse": 0.0, "n_holdout": 2}
    np.savez(file, mean=pred.mean, row=encode(row), std=np.full_like(pred.mean, np.nan))
    record = oof.member_record(case, run, row)
    assert record.keys() == {"path", "sha256", "nrmse"}
    assert not Path(record["path"]).is_absolute()
    np.testing.assert_array_equal(oof.load_mean(tmp_path, record), pred.mean)
    with pytest.raises(ValueError, match="row mismatch"):
        oof.member_record(case, run, dict(row, case_id="wrong"))
    np.savez(file, mean=pred.mean + 1, row=encode(row))
    with pytest.raises(ValueError, match="Changed"):
        oof.load_mean(tmp_path, record)
    with pytest.raises(ValueError, match="invalid prediction"):
        oof.member_record(case, run, row)


def test_pinned_experiments_and_sources(tmp_path):
    spec = oof.settings()
    members = oof.catalog()
    assert spec["minimum_groups"] == 4
    for name in ("patch_smooth", "patch", "nlm"):
        file = "nlm" if name == "nlm" else "patch"
        original = oof.read(f"configs/{file}.json")["methods"][name]
        assert members[name]["method"] == dict(original, calibration="constant")
    for mode in ("quick", "standard", "full"):
        cfg = fit.experiment(tmp_path, mode)
        runner.validate(cfg)
        assert {m["calibration"] for m in cfg["methods"].values()} == {"constant"}
        assert set(cfg["methods"]["lookup"]["sources"]) >= {
            "configs/lookup_candidates.json",
            "configs/lookup.json",
            "configs/fourier.json",
        }


def test_replay_controls_requires_equal_standard_metrics_and_uses_no_quick_sigma():
    from research.lookup_report import METHODS, controls
    from trustfill.metrics import METRICS

    case = sample(0)
    model = {"fixed": "patch", "channels": {"stem": "fourier"}}
    base = {n: dict.fromkeys(METRICS, float(i)) for i, n in enumerate(lookup.PREDICT)}
    pair = {"lookup": {}, "axes": base["axes"]}
    derived = controls(pair, base, model, case, "full")
    assert set(derived) == set(METHODS)
    assert derived["channel"]["member"] == "fourier"
    assert derived["fixed"]["member"] == "patch"
    assert derived["patch_smooth"]["member"] == "patch_smooth"
    controls(derived, base, model, case, "standard")
    derived["fixed"]["crps"] += 0.1
    with pytest.raises(ValueError, match="Unmatched fixed"):
        controls(derived, base, model, case, "standard")
    assert controls(derived, base, model, case, "quick") == derived


def test_nested_routes_score_only_h_and_detect_bad_fallback():
    from base64 import b64encode

    from research.lookup_report import paths, pixel_routes

    case = sample(1, mask="cutoff")
    missing = case.holdout | np.isnan(case.truth)
    fallback = missing.copy()
    fallback[2, 4] = False
    metadata = {
        "patch": {
            "fallback": 2,
            "voted": 1,
            "fallback_bits": b64encode(np.packbits(fallback[missing])).decode(),
        },
        "nlm": {
            "fallback_pixels": 2,
            "nlm_pixels": 1,
            "fallback_packbits_hex": np.packbits(fallback).tobytes().hex(),
        },
    }
    for name, details in metadata.items():
        parts = dict(pixel_routes(case, name, details))
        np.testing.assert_array_equal(sum(parts.values()), case.holdout)
        assert parts[name + "/fallback/cutoff_median"].sum() == 1
        assert parts[name + "/supported"].sum() == 1

    pred = np.nan_to_num(case.truth)
    std = np.ones_like(pred)
    arrays = {"lookup": (pred.copy(), std), "axes": (pred, std)}
    meta = {"selected": "patch", "route": "cell", "member": metadata["patch"]}
    result = {k: (n, v) for k, n, v in paths(case, arrays, meta, [0.0] * 4)}
    assert result["cases/patch/mixed"][0] == 2
    assert result["pixels/patch/fallback"][0] == 1
    arrays["lookup"][0][3, 4] += 1
    with pytest.raises(ValueError, match="differs from axes"):
        list(paths(case, arrays, meta, [0.0] * 4))
    for reason in ("weak_peaks", "collinear", None):
        assert list(dict(pixel_routes(case, "fourier", {"fallback": reason}))) == [
            "fourier/" + (reason or "lattice")
        ]


def test_run_identity_and_per_case_pairing(tmp_path):
    """Use actual runner-produced state, NPZ rows, and calibrations on a tiny fold."""
    from trustfill.storage import fingerprint

    cfg = dict(
        oof.experiments()[0], mode="standard", datasets=["stem"], masks=["lakes"]
    )
    cfg["methods"] = {"axes": cfg["methods"]["axes"]}
    cases = [sample(f) for f in range(5)]
    roles = runner.split(cases, cfg, 0)
    run = tmp_path / "standard-test"
    rows = runner.rotation(
        "axes",
        cfg["methods"]["axes"],
        roles,
        run,
        tmp_path / "cache",
        cfg["seed"],
        0,
        "standard",
    )
    save_json(
        run / "run.json",
        {
            "config": cfg,
            "manifest": oof.settings()["manifest"],
            "folds": [0],
            "models": {"axes": fingerprint(cfg["methods"]["axes"], [0])},
        },
    )
    save_json(
        run / "splits.json",
        {
            "0": {
                role: {
                    "cases": [c.case_id for c in part],
                    "groups": sorted({c.group_id for c in part}),
                }
                for role, part in roles.items()
            }
        },
    )
    save_json(run / "results.json", rows)
    _, pairs = oof.checked_run(run, cfg, cases)
    assert (
        oof.member_record(cases[0], run, pairs[cases[0].case_id]["axes"])["nrmse"] == 0
    )
    for bad in [[], rows + rows, [dict(rows[0], seed=2)], [dict(rows[0], fold=1)]]:
        save_json(run / "results.json", bad)
        with pytest.raises(ValueError, match="pair"):
            oof.checked_run(run, cfg, cases)
    invalid = dict(cfg, seed=cfg["seed"] + 1)
    with pytest.raises(ValueError, match="incompatible"):
        oof.checked_run(run, invalid, cases)


def test_lookup_calibration_uses_only_next_fold_raw_mean(tmp_path):
    from research.lookup_report import check_calibration
    from trustfill.calibration import Calibrator

    cases = [sample(f) for f in range(5)]
    # For outer fold 4 only partition 0 exists. Its stored sigma is unusable.
    case = cases[0]
    x = make_input(case, {}, 123)
    p = checked_prediction(x, lookup.PREDICT["axes"](x))
    np.savez(tmp_path / "input.npz", mean=p.mean, std=np.zeros_like(p.mean))
    part = tmp_path / "lookup" / "oof" / "0.json"
    member = {"path": "input.npz", "sha256": oof.mean_hash(p.mean)}
    save_json(part, {case.case_id: {"members": {"axes": member}}})
    index = {"parts": {"0": checksum(part)}, "seed": 123}
    model = {"cells": {"stem": {"lakes": {"selected": "axes", "route": "cell"}}}}
    run = tmp_path / "full-run"
    cal = Calibrator("constant")
    cal.update(x, p, case.truth, case.holdout, case.image_id, case.group_id)
    path = run / "lookup" / "4" / "calibration.json"
    save_json(path, dict(cal.state(), failed_channels={}))
    check_calibration(run, cases, "full", 4, index, model)
    save_json(path, dict(cal.state(), failed_channels={}, cases=2))
    with pytest.raises(ValueError, match="calibration mismatch"):
        check_calibration(run, cases, "full", 4, index, model)
