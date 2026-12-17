"""Small synthetic tests of #104. No Challenge archives required."""

import json
from types import SimpleNamespace

import numpy as np
import pytest

from research import maskshift as ms
from trustfill.metrics import evaluate


def synthetic(seed=0, shape=(24, 24)):
    rng = np.random.default_rng(seed)
    truth = rng.normal(size=shape)
    truth[:3, :] = np.nan  # original gap M
    holdout = np.zeros(shape, dtype=bool)
    holdout[10:16, 4:20] = True
    mean = np.where(np.isnan(truth), 0.0, truth) + rng.normal(scale=0.3, size=shape)
    std = np.full(shape, 0.3, dtype=np.float32)
    return truth, holdout, mean.astype(np.float32), std


def test_case_stats_match_central_evaluator():
    truth, holdout, mean, std = synthetic()
    ours = ms.case_stats(truth, holdout, mean, std)
    theirs = evaluate(truth, holdout, mean, std)
    for key in ms.CHECKED:
        assert ours[key] == pytest.approx(theirs[key], abs=1e-12)
    assert ours["rms_ratio"] == pytest.approx(ours["z_rms"])  # constant σ


def test_factor_widens_intervals():
    truth, holdout, mean, std = synthetic(1)
    base = ms.case_stats(truth, holdout, mean, std)
    wide = ms.case_stats(truth, holdout, mean, std, factor=2.0)
    assert wide["rms_ratio"] == pytest.approx(base["rms_ratio"] / 2)
    assert wide["coverage_90"] >= base["coverage_90"]
    assert wide["nrmse"] == base["nrmse"]
    assert wide == ms.case_stats(truth, holdout, mean, 2 * std)


def test_range_ratio():
    truth = np.array([[0.0, 1.0, 2.0], [np.nan, 10.0, 3.0]])
    hide_max = np.array([[False, False, False], [False, True, False]])
    hide_mid = np.array([[False, True, False], [False, False, False]])
    assert ms.range_ratio(truth, hide_max) == pytest.approx(10 / 3)
    assert ms.range_ratio(truth, hide_mid) == 1.0
    flat = np.array([[1.0, 1.0], [1.0, np.nan]])
    assert ms.range_ratio(flat, np.array([[True, False], [False, False]])) == 1.0


def test_aggregate_weights_replicates_images_cells():
    rows = [
        # cell (a, blobs): image 1 has two replicates, image 2 one
        dict(dataset="a", mask_kind="blobs", image_id="1", v=1.0),
        dict(dataset="a", mask_kind="blobs", image_id="1", v=3.0),
        dict(dataset="a", mask_kind="blobs", image_id="2", v=6.0),
        # cell (b, blobs) and (b, cutoff)
        dict(dataset="b", mask_kind="blobs", image_id="3", v=0.0),
        dict(dataset="b", mask_kind="cutoff", image_id="3", v=10.0),
    ]
    value, n_cases, n_images, n_cells = ms.aggregate(rows, "v", "blobs")
    assert value == pytest.approx(((2 + 6) / 2 + 0) / 2)
    assert (n_cases, n_images, n_cells) == (4, 3, 2)
    value, *_ = ms.aggregate(rows, "v")
    assert value == pytest.approx((4 + 0 + 10) / 3)
    assert ms.aggregate(rows, "v", "lakes") == (None, 0, 0, 0)


def test_split_of():
    assert ms.split_of("lakes") == "light"
    assert ms.split_of("cutoff") == "heavy"
    with pytest.raises(ValueError):
        ms.split_of("unknown")


def _fake_run(tmp_path, with_results):
    run = tmp_path / "full-x"
    cases, originals, rows = {}, {}, []
    for i, (original, scale) in enumerate((("blobs", 0.3), ("cutoff", 0.9))):
        truth, holdout, mean, std = synthetic(i)
        image_id = f"img_{i}"
        case_id = f"topography/{image_id}/lakes/0"
        cases[case_id] = SimpleNamespace(
            case_id=case_id, dataset="topography", image_id=image_id,
            mask_kind="lakes", replicate=0, truth=truth, holdout=holdout)
        originals["topography", image_id] = original
        std = np.full_like(std, scale)
        row = dict(case_id=case_id, method="m", fold=0, status="ok",
                   **evaluate(truth, holdout, mean, std))
        path = run / "m" / "0" / f"{case_id}.npz"
        path.parent.mkdir(parents=True)
        np.savez(path, mean=mean, std=std, row=json.dumps(row))
        rows.append(row)
    if with_results:
        (run / "results.json").write_text(json.dumps(rows))
    return run, cases, originals


@pytest.mark.parametrize("with_results", [True, False])
def test_method_records_and_verdict(tmp_path, with_results):
    run, cases, originals = _fake_run(tmp_path, with_results)
    ratios = {cid: ms.range_ratio(c.truth, c.holdout) for cid, c in cases.items()}
    records, complete, worst = ms.method_records(run, "m", cases, originals, ratios)
    assert complete is with_results
    assert len(records) == 2 and worst < 1e-12
    assert {r["split"] for r in records} == {"light", "heavy"}
    table = ms.summarize(records, ms.FIELDS + tuple(f"scaled_{k}" for k in ms.SCALED))
    get = {(r["split"], r["mask_kind"]): r for r in table}
    assert get["light", "lakes"]["n_cases"] == 1
    assert get["heavy", "blobs"]["coverage_90"] is None
    # wider σ on the heavy image gives higher coverage there
    assert get["heavy", "all"]["coverage_90"] > get["light", "all"]["coverage_90"]
    v = ms.verdict(table)
    assert v["coverage_90"]["all"] == pytest.approx(
        (v["coverage_90"]["light"] + v["coverage_90"]["heavy"]) / 2)
    assert v["direction"] in ("too_wide", "too_narrow")
