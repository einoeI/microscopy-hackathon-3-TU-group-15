"""Image features, inner cross-fitting and portability of #35 checkpoints."""

import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from examples import lookup, selector
from research import lookup_fit, lookup_oof
from research import selector_bank as bank
from research import selector_fit as fit
from trustfill import runner
from trustfill.adapters import checked_prediction, make_input
from trustfill.api import MASKS, Case, Input, Prediction
from trustfill.storage import checksum, encode, fingerprint, save_json


def sample(fold, i=0, mask="blobs", rep=0, dataset="topography"):
    image = f"image-{dataset}-{fold}-{i}"
    values = np.arange(64, dtype=np.float32).reshape(8, 8)
    hidden = values > 39 + i
    return Case(
        f"{image}/{mask}/{rep}",
        dataset,
        image,
        f"group-{fold}-{i}",
        fold,
        mask,
        rep,
        78,
        values,
        hidden,
    )


def row(case, **scores):
    return case, {
        n: {"nrmse": scores.get(n, 0.3)} for n in lookup.candidates(case.dataset)
    }


def test_features_use_only_visible_values_and_geometry():
    y, x = np.indices((96, 96))
    grid = np.sin(2 * np.pi * y / 12) + np.cos(2 * np.pi * x / 11)
    mask = y >= 80
    inp = Input(np.where(mask, np.nan, grid), mask, "stem", "cutoff", {}, 5)
    features = selector.features(inp)
    altered = replace(
        inp, seed=100, config={"id": 345}, image=np.where(mask, 1e6, grid)
    )
    np.testing.assert_array_equal(features, selector.features(altered))
    f = dict(zip(selector.FEATURES, features, strict=True))
    assert f["peaks"] >= 2 and f["amplitude"] > 0
    assert f["cutoff"] == 1 and sum(f[m] for m in MASKS) == 1
    assert f["visible"] == 80 / 96 and f["log_max_depth"] == np.log1p(16)
    assert not selector.features(replace(inp, dataset="topography"))[-2:].any()
    assert not selector.features(replace(inp, image=np.ones_like(grid)))[-2:].any()
    with pytest.raises(ValueError, match="visible"):
        selector.features(replace(inp, mask=np.ones_like(mask)))


def test_features_invariant_to_identity_and_invisible_targets():
    case = sample(2)
    modified = replace(
        case,
        fold=0,
        image_id="change",
        group_id="hidden",
        case_id="new",
        truth=np.where(case.holdout, 1e5, case.truth),
    )
    np.testing.assert_array_equal(
        selector.features(make_input(case, {}, 10)),
        selector.features(make_input(modified, {}, 5)),
    )


def test_stable_choice_clipping_and_unsupported_channels():
    constant = {
        "kind": "ridge",
        "mean": [0],
        "scale": [1],
        "coef": [[0]] * 4,
        "intercept": [-0.1, -0.5, 0.2, 0.3],
    }
    model = {"channels": {"topography": {"fallback": {}, "regressor": constant}}}
    result = selector.choose(model, "topography", "lakes", np.zeros(1))
    assert result["selected"] == "axes" and result["clipped"]
    assert result["estimates"]["patch_smooth"] == 0
    assert "fourier" not in result["estimates"]
    with pytest.raises(ValueError, match="Unknown"):
        selector.choose(model, "outside", "lakes", np.zeros(1))


def test_thin_support_uses_only_fit_channel_and_no_support_is_axes():
    rows = [row(sample(1, rep=i), nlm=0.11) for i in range(10)]
    rows.append(row(sample(2, mask="scan_lines"), patch_smooth=0, nlm=0.29))
    table = lookup_fit.fit(rows, 4)
    model = fit.fit_channels(rows, {}, table, {}, 42)
    assert selector.choose(model, "topography", "blobs", None) == {
        "selected": "patch_smooth",
        "route": "channel",
    }
    assert selector.choose(model, "stem", "cutoff", None) == {
        "selected": "axes",
        "route": "no_support",
    }


def test_inner_loss_weights_repeats_images_and_cells_equally():
    rows = [row(sample(2, rep=r), axes=0) for r in range(5)]
    rows.extend([row(sample(3), axes=0.4), row(sample(4, mask="lakes"), axes=1.0)])
    decisions = {c.case_id: {"selected": "axes"} for c, _ in rows}
    assert fit.paired_loss(rows, decisions) == pytest.approx((0.2 + 1.0) / 2)


@pytest.mark.parametrize("outer", range(5))
def test_exact_inner_folds_and_cross_channel_groups(outer):
    pytest.importorskip("sklearn")
    allowed = set(range(5)) - {outer, (outer + 1) % 5}
    rows = [
        row(sample(i, dataset=d))
        for i in sorted(allowed)
        for d in ("afm_height", "pfm_amplitude")
    ]
    splits = list(fit.inner_splits(rows, outer))
    assert len(splits) == 3
    assert {held[0][0].fold for _, held in splits} == allowed
    for train, held in splits:
        assert len(train) == 4 and len(held) == 2
        assert not {c.group_id for c, _ in train} & {c.group_id for c, _ in held}
    with pytest.raises(ValueError, match="Train folds"):
        list(fit.inner_splits(rows + [row(sample(outer))], outer))
    with pytest.raises(ValueError, match="Duplicate"):
        list(fit.inner_splits(rows + rows[:1], outer))
    rows[0] = row(replace(rows[0][0], group_id=rows[-1][0].group_id))
    with pytest.raises(ValueError, match="Leaking"):
        list(fit.inner_splits(rows, outer))


@pytest.mark.parametrize("index", [1, 5])
def test_export_matches_sklearn_on_new_inputs(index):
    pytest.importorskip("sklearn")
    rng = np.random.default_rng(42)
    x, y = rng.normal(size=(90, 8)), rng.uniform(size=(90, 5))
    x[:, 1] = 0.0
    option = fit.variants(fit.settings())[index]
    fitted, model = fit.regress(x, y, option, 152026)
    saved = json.loads(encode(model))
    test = rng.normal(size=(50, 8))
    predictions = [selector.estimate(saved, v) for v in test]
    np.testing.assert_allclose(
        predictions, fitted.predict(test), rtol=1e-12, atol=1e-12
    )
    if index == 1:
        np.testing.assert_allclose(fitted[0].mean_, x.mean(axis=0))
        assert fitted[-1].alpha == pytest.approx(9)


def test_tree_comparison_uses_float32_input_and_double_cut_point():
    tree = {"feature": 0, "threshold": 0.999999999, "left": [1], "right": [0]}
    assert (
        selector.estimate({"kind": "trees", "trees": [tree]}, np.array([0.999999998]))
        == 0
    )


def test_inner_regression_never_sees_labels_from_its_test_groups():
    pytest.importorskip("sklearn")
    spec = {
        **fit.settings(),
        "ridge_alpha_per_case": [0.1],
        "extra_trees": {"min_samples_leaf": []},
    }
    rows = [row(sample(f, i), axes=0.1 + i * 0.01) for f in (2, 3, 4) for i in range(3)]
    values = {c.case_id: np.array([i, i % 3, 1.0]) for i, (c, _) in enumerate(rows)}
    model, cv = fit.select(rows, values, 0, spec, 42)
    assert model["channels"]["topography"]["regressor"]["mean"][0] == 4.0
    assert len(cv["decisions"]) == len(rows)
    changed = [row(c, patch=0, axes=10) if c.fold == 2 else (c, m) for c, m in rows]
    _, other = fit.select(changed, values, 0, spec, 42)
    for c, _ in rows:
        first, second = (report["decisions"][c.case_id] for report in (cv, other))
        assert (first == second) == (c.fold == 2)


def test_model_and_raw_predictions_are_independent_of_bank(tmp_path, monkeypatch):
    # A model with a single supported channel. Train on exactly three partitions.
    pytest.importorskip("sklearn")
    rows = [row(sample(f, i), patch=0.01) for f in (2, 3, 4) for i in range(2)]
    cases = [sample(0), sample(1), *(c for c, _ in rows)]
    spec = {**fit.settings(), "extra_trees": {"min_samples_leaf": []}}
    monkeypatch.setattr(fit, "settings", lambda: spec)
    monkeypatch.setattr(lookup_oof, "inner_rows", lambda *a: iter(rows))
    index = {**lookup_oof.settings(), "catalog": lookup_oof.catalog()}
    fit.train(tmp_path, None, cases, "full", 0, index, {})
    config = fit.experiment(tmp_path, "standard")
    runner.validate(config)
    assert config["methods"]["axes"]["calibration"] == "constant"
    method = config["methods"]["selector"]
    assert method["calibration"] == "constant"
    assert method == fit.experiment(tmp_path, "full")["methods"]["selector"]
    sources = fingerprint(method, [0])["files"]
    assert set(method["sources"]) <= set(sources)
    assert {"examples/selector.py", "examples/patch.py", "examples/fourier.py"} <= set(
        sources
    )
    params, _ = runner.model_config(method, cases[2:], 42, tmp_path, 0)
    checkpoint = Path(params["checkpoint"])
    assert checkpoint.name == "model.pt"
    meta = lookup_oof.read(checkpoint.with_name("training.json"))
    assert meta["sha256"] == checksum(checkpoint)
    assert meta["train_folds"] == [2, 3, 4] and meta["train_cases"] == 6
    assert all(c.case_id not in checkpoint.read_text() for c in cases)
    with pytest.raises(ValueError, match="outside current Train"):
        runner.model_config(method, cases[3:], 42, tmp_path, 0)
    x = make_input(cases[0], params, 42)
    received = []

    def member(inp):
        received.append(inp)
        return Prediction(np.zeros_like(inp.image), metadata={"fake": True})

    for name in lookup.PREDICT:
        monkeypatch.setitem(
            lookup.PREDICT,
            name,
            member if name == "patch" else lambda x: pytest.fail("wrong candidate"),
        )
    pred = checked_prediction(x, selector.build(params)(x))
    assert len(received) == 1 and received[0].seed == x.seed
    assert received[0].config == index["catalog"]["patch"]["method"]["params"]
    assert pred.metadata["selected"] == "patch"
    assert pred.metadata["member"] == {"fake": True}
    np.testing.assert_array_equal(pred.mean[~x.mask], x.image[~x.mask])
    checkpoint.write_text("{}")
    with pytest.raises(ValueError, match="hash mismatch"):
        runner.model_config(method, cases[2:], 42, tmp_path, 0)


def test_verified_index_rejects_different_original_or_changed_partition(
    tmp_path, monkeypatch
):
    root, source = tmp_path / "own", tmp_path / "bank"
    root.mkdir()
    folder = bank.index_dir(source)
    save_json(folder / "0.json", {"pair": 1})
    original = {
        "runs": ["common", "stem"],
        "parts": {"0": checksum(folder / "0.json")},
        "catalog": lookup_oof.catalog(),
        "manifest": lookup_oof.settings()["manifest"],
    }
    save_json(folder / "index.json", original)
    with pytest.raises(ValueError, match="separate"):
        bank.verify(source, source, [])

    def rebuild(out, cases, common, stem):
        save_json(bank.index_dir(out) / "index.json", original)

    monkeypatch.setattr(lookup_oof, "build_bank", rebuild)
    bank.verify(root, source, [])
    assert bank.checked_index(root, source) == original
    save_json(folder / "0.json", {"pair": 2})
    with pytest.raises(ValueError, match="changed"):
        bank.checked_index(root, source)
    with pytest.raises(ValueError, match="differ"):
        bank.verify(root, source, [])


def test_oracle_and_selector_fit_distinct_constant_sigmas_on_calibration_only(tmp_path):
    from research import selector_report as report
    from trustfill.calibration import Calibrator

    def indexed(c, errors):
        members = {}
        for name, error in errors.items():
            mean = c.truth + np.float32(error) * c.holdout
            path = f"{c.fold}-{name}.npz"
            np.savez(tmp_path / path, mean=mean, std=np.full_like(mean, np.nan))
            members[name] = {
                "path": path,
                "sha256": lookup_oof.mean_hash(mean),
                "nrmse": float(
                    np.sqrt(np.mean(np.full(c.holdout.sum(), error / 63.0) ** 2))
                ),
            }
        return members

    cal, val = sample(1), sample(0)
    members = indexed(cal, {"axes": 3, "patch": 1, "nlm": 2, "patch_smooth": 2})
    validation = indexed(val, {"axes": 2, "patch": 3, "nlm": 1, "patch_smooth": 1})
    save_json(bank.index_dir(tmp_path) / "1.json", {cal.case_id: {"members": members}})
    # The outer partition is deliberately absent. The candidate sigma is invalid.
    model = {
        "channels": {
            cal.dataset: {
                "fallback": {cal.mask_kind: {"route": "channel", "selected": "axes"}}
            }
        }
    }
    run = tmp_path / "run"
    state_path = run / "selector" / "0" / "calibration.json"
    reference = Calibrator("constant")
    x = make_input(cal, {}, 11)
    reference.update(
        x,
        Prediction(lookup_oof.load_mean(tmp_path, members["axes"])),
        cal.truth,
        cal.holdout,
        cal.image_id,
        cal.group_id,
    )
    save_json(state_path, dict(reference.state(), failed_channels={}))
    args = run, tmp_path, [cal, val], "full", 0, {"seed": 11}, model, {}
    fitted, oracle = report.calibrate(*args)
    assert fitted.state()["cases"] == oracle.state()["cases"] == 1
    assert fitted.state()["global_relative_std"] == pytest.approx(3 / 39)
    assert oracle.state()["global_relative_std"] == pytest.approx(1 / 39)
    chosen, scores = report.oracle_scores(
        val, make_input(val, {}, 11), tmp_path, validation, oracle
    )
    assert chosen == "patch_smooth"  # tie with NLM, use #37 order
    assert scores["nrmse"] == pytest.approx(1 / 63)
    assert np.isfinite(scores["crps"])
    save_json(state_path, dict(oracle.state(), failed_channels={}))
    with pytest.raises(ValueError, match="calibration mismatch"):
        report.calibrate(*args)


def test_paired_comparison_uses_equal_cells_and_correct_candidate():
    from research import selector_report as report

    cases = [sample(0, rep=i) for i in range(5)] + [sample(1), sample(1, mask="cutoff")]
    rows = [(c, 1, [0.1, 0.3, 0.2, 0.3]) for c in cases[:5]]
    rows += [(cases[5], 1, [0.3, 0.3, 0.2, 0.3]), (cases[6], 1, [0.4, 0.2, 0.3, 0.3])]
    metrics = report.summarize(rows, report.PAIR)
    assert metrics["cases"] == 7 and metrics["groups"] == 2
    assert metrics["selector"] == pytest.approx([0.3, 0.25])
    assert metrics["paired"]["axes"]["delta"] == pytest.approx([0.05, -0.05])
    c = cases[0]
    meta = {
        "route": "ridge",
        "selected": "axes",
        "member": {},
        "clipped": True,
        "estimates": {"axes": 0.0, "patch": 0.0},
    }
    scores = {
        "axes": {"n_holdout": 24, "nrmse": 0.2, "crps": 0.1},
        "selector": {"n_holdout": 24, "nrmse": 0.2, "crps": 0.12},
    }
    routes = {
        k: (n, v)
        for k, n, v in report.paired_paths(
            c, {"axes": None, "selector": None}, meta, scores
        )
    }
    assert routes["decision/clipped"] == routes["decision/tied"]
    assert routes["pixels/axes/one_axis"] == (24, [0.2, 0.12, 0.2, 0.1])


def test_lattice_classification_distinguishes_cases_from_tiles(tmp_path):
    from research import selector_report as report

    cases = [sample(0, i=i, rep=r, dataset="stem") for i in range(3) for r in range(2)]
    part = {}
    for i, c in enumerate(cases):
        file = f"fourier-{i}.npz"
        reason = "weak_peaks" if i < 3 else None
        np.savez(tmp_path / file, metadata=encode({"fallback": reason}))
        part[c.case_id] = {"members": {"fourier": {"path": file}}}
    states, tiles, reasons = report.lattice_groups(tmp_path, cases, part)
    assert reasons[cases[2].case_id] == "weak_peaks"
    assert reasons[cases[3].case_id] == "lattice"
    assert list(tiles.values()) == ["never", "mixed", "always"]
    labels = set(report.scopes(cases[2], "nlm", "fourier", states, tiles))
    assert {"detection/no_fit/left_fourier", "tile/mixed/other", "changed"} <= labels
    assert "tile/never" not in labels
    assert "without_stem_cutoff" not in set(
        report.scopes(
            replace(cases[0], mask_kind="cutoff"), "fourier", "fourier", states, tiles
        )
    )
