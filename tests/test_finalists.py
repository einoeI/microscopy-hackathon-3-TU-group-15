"""Contracts for the #32 handoff. No challenge data or network access required."""

from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest

from research import finalists as catalog
from research import finalists_calibration as calibration
from research import finalists_export as rehearsal
from research import finalists_report as audit
from trustfill import runner
from trustfill.adapters import make_input
from trustfill.api import Case, Prediction
from trustfill.calibration import Calibrator
from trustfill.metrics import evaluate
from trustfill.storage import checksum, save_json


def sample(key="one", group="a", error=1):
    image = np.array([[0, 3], [1, 2]], dtype=np.float32)
    holdout = np.array([[False, False], [True, True]])
    case = Case(key, "stem", key, group, 1, "blobs", 0, 9, image, holdout)
    p = Prediction(np.where(holdout, image + error, image))
    return case, make_input(case, {}, 1), p


def test_catalog_is_a_fixed_comparison_not_a_shortlist(tmp_path):
    spec = catalog.settings()
    cfg = catalog.experiment(tmp_path, "standard")
    assert len(cfg["methods"]) == 11
    assert set(cfg["methods"]).isdisjoint(spec["pending"])
    assert spec["controls"] == ["axes", "patch_smooth"]
    for name in ("harmonic", "wavelet", "fixedweight"):
        plain = cfg["methods"][name]
        assert catalog.CATALOG in plain["sources"]
        for kind in ("mask", "distance"):
            assert cfg["methods"][f"{name}_{kind}"] == dict(plain, calibration=kind)
    assert "/full/" in cfg["methods"]["fixedweight"]["checkpoint"]
    quick = catalog.experiment(tmp_path, "quick")
    assert "/quick/" in quick["methods"]["fixedweight"]["checkpoint"]


def test_wrong_training_groups_and_modified_checkpoint_are_detected(tmp_path):
    path = tmp_path / "model.pt"
    path.write_bytes(b"frozen")
    entry = {"checkpoint": str(path), "full": [checksum(path)]}
    roles = {"train": [sample()[0]]}
    record = {"sha256": checksum(path), "train_images": ["one"]}
    save_json(tmp_path / "training.json", record)
    assert catalog.check_model(entry, entry, "standard", 0, roles)[
        "model_sha256"
    ] == checksum(path)
    save_json(tmp_path / "training.json", dict(record, train_images=["validation"]))
    with pytest.raises(ValueError, match="Train"):
        catalog.check_model(entry, entry, "standard", 0, roles)
    save_json(tmp_path / "training.json", record)
    path.write_bytes(b"changed")
    with pytest.raises(ValueError, match="checkpoint"):
        catalog.check_model(entry, entry, "standard", 0, roles)


def test_inner_choice_tolerance_and_missing_support():
    spec = catalog.settings()
    assert calibration.choose({}, spec) == "constant"
    assert (
        calibration.choose({"distance": 1.0, "mask": 1.0001, "constant": 1.1}, spec)
        == "mask"
    )
    assert (
        calibration.choose({"distance": 1.0, "mask": 1.1, "constant": 1.0009}, spec)
        == "constant"
    )
    assert (
        calibration.choose({"distance": 1.0, "mask": 1.01, "constant": 1.1}, spec)
        == "distance"
    )
    with pytest.raises(ValueError, match="Incomplete"):
        calibration.choose({"constant": 0.1, "mask": np.nan, "distance": 1.0}, spec)


def test_inner_group_never_calibrates_itself_or_its_partner():
    rows = [sample("one", "a", 1), sample("two", "a", 3), sample("three", "b", 9)]
    kinds = catalog.settings()["calibrations"]
    scores, skipped, count = calibration.inner_scores({"stem": rows}, kinds)
    assert (skipped, count) == ([], 3)
    # For both partners only b remains. For b only the RMS of the pair remains.
    expected = []
    for (c, x, p), sd in zip(rows, (9, 9, np.sqrt(5)), strict=True):
        expected.append(
            evaluate(c.truth, c.holdout, p.mean, np.where(x.mask, sd, 0))["crps"]
        )
    assert scores == pytest.approx(dict.fromkeys(kinds, np.mean(expected)))
    assert calibration.inner_scores({"stem": rows[:2]}, kinds) == ({}, ["stem"], 0)


def test_fallback_is_counted_by_support_even_if_both_sigmas_are_equal():
    c, _, _ = sample()
    truth = np.arange(6, dtype=np.float32).reshape(2, 3)
    c = replace(c, truth=truth, holdout=truth % 3 != 0)
    x = make_input(c, {}, 0)
    mask = {"groups": 2, "distance_bins": [{"groups": 2}, {"groups": 1}]}
    state = {
        "kind": "distance",
        "min_groups": 2,
        "datasets": {"stem": {"masks": {"blobs": mask}}},
    }
    parts = dict(audit.sigma_paths(c, x, state))
    assert np.array_equal(parts["distance"], truth % 3 == 1)
    assert np.array_equal(parts["mask"], truth % 3 == 2)
    mask["groups"] = 1
    assert np.array_equal(dict(audit.sigma_paths(c, x, state))["channel"], c.holdout)


def test_cutoff_counts_skipped_rows_and_uses_original_span():
    c, _, _ = sample()
    truth = np.arange(40, dtype=np.float32)[:, None]
    truth[2:33] = np.nan
    c = replace(c, truth=truth, mask_kind="cutoff", holdout=truth >= 1)
    mu = np.nan_to_num(truth) + 1
    sd = np.ones_like(mu)
    profile = runner.cutoff_profile(c, Prediction(mu), sd, 39)
    rows = dict(audit.depth_metrics(c, mu, sd, profile))
    assert sorted(rows) == [1, 33]
    assert rows[33]["nrmse"] == pytest.approx(1 / 39)
    assert rows[33]["coverage_90"] == 1


def test_pool_folds_before_images_and_cells():
    def row(dataset, fold, image, value):
        return {
            "dataset": dataset,
            "method": "test",
            "fold": fold,
            "image_id": image,
            "mask_kind": "cutoff",
            "crps": value,
        }

    rows = [row("kpfm", 0, "first", 0)] * 5 + [
        row("kpfm", 1, "second", 0.3),
        row("kpfm", 1, "third", 0.6),
        row("stem", 1, "fourth", 0.9),
    ]
    result = audit.summaries(rows)
    assert result["all/all"]["test"]["crps"] == pytest.approx(0.6)
    assert result["all/without_stem"]["test"]["crps"] == pytest.approx(0.3)
    assert result["fold/1/stem_cutoff"]["test"]["crps"] == pytest.approx(0.9)


def test_pairing_rejects_duplicate_and_wrong_seed(tmp_path):
    c = sample()[0]
    row = dict(
        audit.identity(c, 9),
        case_id=c.case_id,
        method="axes",
        status="ok",
        mode="full",
        calibration="constant",
    )
    for rows in ([row, row], [dict(row, seed=3)], []):
        save_json(tmp_path / "results.json", rows)
        with pytest.raises(ValueError):
            audit.indexed_rows(tmp_path, "axes", [c], 9)


@pytest.mark.parametrize(
    "corruption", ["none", "shape", "nan", "visible", "zero", "scaled", "order", "key"]
)
def test_verify_rejects_damaged_local_package(corruption, monkeypatch):
    from challenge import scoring_client

    monkeypatch.setattr(
        scoring_client, "_server", lambda: pytest.fail("unexpected server contact")
    )
    c, x, p = sample()
    img = SimpleNamespace(
        dataset=c.dataset,
        image_id=c.image_id,
        original_kind=c.mask_kind,
        truth=x.image,
        original_mask=x.mask,
    )
    cal = Calibrator("constant")
    cal.update(x, p, c.truth, c.holdout, c.image_id)
    mu, sd = p.mean.copy(), cal.predict(x, p).astype(np.float32)
    full = {"one__mean": mu, "one__std": sd}
    payload = {key: values[x.mask] for key, values in full.items()}
    meta = {"one": {"seed": x.seed, "mask_kind": c.mask_kind}}
    if corruption == "none":
        result = rehearsal.verify_channel([img], full, payload, meta, cal)
        assert result == {"images": 1, "missing": 2, "kinds": {"blobs": 1}}
        return
    if corruption == "shape":
        full["one__std"] = sd.ravel()
    elif corruption == "nan":
        mu[1, 0] = np.nan
    elif corruption == "visible":
        mu[0, 0] = 9
    elif corruption == "zero":
        sd[1, 0] = 0
    elif corruption == "scaled":
        sd[1] *= 3
        payload["one__std"] *= 3
    elif corruption == "order":
        payload["one__mean"] = payload["one__mean"][::-1]
    elif corruption == "key":
        del payload["one__mean"]
    with pytest.raises(ValueError):
        rehearsal.verify_channel([img], full, payload, meta, cal)


def test_saved_choice_binds_catalog_and_file_content(tmp_path):
    spec = catalog.settings()
    doc = {
        "manifest": spec["manifest"],
        "catalog_sha256": catalog.digest(spec),
        "methods": {n: {} for n in spec["methods"] if n not in spec["controls"]},
    }
    path = tmp_path / f"calibration-{catalog.digest(doc)}.json"
    save_json(path, doc)
    assert catalog.read_choices(path) == doc["methods"]
    doc["methods"]["fixedweight"]["proposed_kind"] = "constant"
    save_json(path, doc)
    with pytest.raises(ValueError, match="changed"):
        catalog.read_choices(path)


def test_all_variants_get_the_same_mean_but_new_sigma():
    c, x, p = sample()
    calibrators = {k: Calibrator(k) for k in ("constant", "mask", "distance")}
    for i in range(2):
        for kind, error in (("blobs", 1), ("cutoff", 5)):
            fit = replace(c, image_id=str(i), group_id=str(i), mask_kind=kind)
            pred = Prediction(np.where(fit.holdout, fit.truth + error, fit.truth))
            calibration.update(calibrators, fit, make_input(fit, {}, 1), pred)
    std = calibrators["constant"].predict(x, p).astype(np.float32)
    row = evaluate(c.truth, c.holdout, p.mean, std)
    models = {("test", k): v for k, v in calibrators.items()}
    states = {k: v.state() for k, v in calibrators.items()}
    scores = list(
        audit.score_variants(c, x, "test", row, (p.mean, std, {}), models, states, None)
    )
    assert len({score[-1]["nrmse"] for score in scores}) == 1
    assert len({score[-1]["crps"] for score in scores}) == 2
    with pytest.raises(ValueError, match="different mean"):
        list(
            audit.score_variants(
                c, x, "test", row, (p.mean + 1, std, {}), models, states, None
            )
        )


def test_depth_comparison_holds_the_case_set_fixed():
    def row(key, value):
        return {
            "case_id": key,
            "image_id": key,
            "mask_kind": "cutoff",
            "dataset": "stem",
            "method": "test",
            "fold": 1,
            "crps": value,
        }

    depths = {lo: [row("long", lo * 0.01)] for lo in (1, 5, 9, 17, 33)}
    depths[1].append(row("short", 0.85))
    matched = audit.common_depth(depths)
    assert matched[1]["all/all"]["test"]["cases"] == 1
    assert matched[1]["all/all"]["test"]["crps"] == pytest.approx(0.01)
    assert matched[33]["all/all"]["test"]["crps"] == pytest.approx(0.33)
    del depths[17]
    with pytest.raises(ValueError, match="bands"):
        audit.common_depth(depths)


def test_experiment_entry_reuses_generated_members_and_checks_path(tmp_path):
    entry = catalog.settings()["methods"]["fixedweight"]
    # #39 and #69 have the same generator interface. Only #39 is in this branch.
    generated = dict(entry, experiment="research.fixedweight_fit:experiment")
    for mode in ("quick", "standard", "full"):
        assert catalog.method(
            "fixedweight", generated, tmp_path, mode
        ) == catalog.method("fixedweight", entry, tmp_path, mode)
    with pytest.raises(ValueError, match="checkpoint path"):
        catalog.method(
            "fixedweight", dict(generated, checkpoint="wrong"), tmp_path, "full"
        )
    del generated["checkpoint"]
    with pytest.raises(ValueError, match="pin the checkpoint"):
        catalog.method("fixedweight", generated, tmp_path, "full")


def test_finalmix_route_distinguishes_optional_members():
    metadata = {
        "route": "cell",
        "candidates": {
            "gmrf_aniso": {"fallback_reasons": {"size": 1}, "depth_fallback_pixels": 3},
            "cs": {"converged": False},
            "wavelet": {"path": "tolerance"},
        },
    }
    assert set(audit.model_paths("finalmix", metadata)) == {
        "cell",
        "gmrf_aniso/size+depth",
        "cs/limit",
        "wavelet/tolerance",
    }
