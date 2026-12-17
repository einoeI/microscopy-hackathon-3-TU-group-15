"""Synthetic checks for #107. No challenge files, no run directories."""

import numpy as np
import pytest

from research import sigmafactor as sf
from trustfill.metrics import evaluate


def heavy_case(seed=0, size=24, margin=4):
    """Laplace errors: RMS-sized sigma over-covers 50 % and fits 90 % roughly."""
    rng = np.random.default_rng(seed)
    truth = rng.normal(size=(size, size)).cumsum(axis=1)
    truth[0, 0] = np.nan
    holdout = np.zeros_like(truth, dtype=bool)
    holdout[margin : size - margin, margin : size - margin] = True
    mean = np.where(holdout, truth + rng.laplace(scale=0.3, size=truth.shape), 0)
    mean = np.nan_to_num(mean).astype(np.float32)
    sigma = np.where(holdout | np.isnan(truth), 0.3 * np.sqrt(2), 0).astype(np.float32)
    return truth, holdout, mean, sigma


def test_identity_keeps_sigma_and_matches_evaluate():
    truth, holdout, mean, sigma = heavy_case()
    assert sf.scaled(sigma, 1.0) is sigma
    full = evaluate(truth, holdout, mean, sigma)
    point = sf.factor_metrics(truth, holdout, mean, sigma)[1.0]
    for key in sf.PROBABILISTIC:
        assert point[key] == pytest.approx(full[key], rel=1e-12, abs=1e-15)


def test_factor_scales_sigma_only():
    truth, holdout, mean, sigma = heavy_case(1)
    scaled = sf.scaled(sigma, 0.75)
    assert scaled.dtype == np.float32
    np.testing.assert_allclose(scaled, 0.75 * sigma.astype(float), rtol=1e-7)
    row = {"method": "x", "nrmse": 0.1, "ssim": 0.9, "crps": 1.0, "coverage_90": 0.5}
    metrics = sf.point_metrics(truth, holdout, mean, scaled)
    out = sf.variant(row, 0.75, metrics)
    assert out["method"] == "a=0.75" and out["nrmse"] == 0.1 and out["ssim"] == 0.9
    assert out["coverage_90_gap"] == pytest.approx(abs(metrics["coverage_90"] - 0.9))


def test_coverage_monotone_in_factor():
    truth, holdout, mean, sigma = heavy_case(2)
    scores = sf.factor_metrics(truth, holdout, mean, sigma, (0.5, 0.75, 1.0, 1.5))
    for key in ("coverage_50", "coverage_80", "coverage_90", "coverage_95"):
        values = [scores[a][key] for a in (0.5, 0.75, 1.0, 1.5)]
        assert values == sorted(values)
    # unc_err_corr is scale invariant, only CRPS and calibration move.
    corr = {round(scores[a]["unc_err_corr"], 12) for a in scores}
    assert len(corr) == 1


def test_heavy_tails_prefer_smaller_factor():
    truth, holdout, mean, sigma = heavy_case(3, size=64, margin=8)
    scores = sf.factor_metrics(truth, holdout, mean, sigma)
    assert scores[1.0]["coverage_50"] > 0.55
    assert scores[0.75]["crps"] < scores[1.0]["crps"]


def summary(**rows):
    keys = ("crps", "coverage_90", "cutoff_90", "score")
    return {a: dict(zip(keys, rows[name], strict=True)) for a, name in
            ((0.75, "low"), (0.85, "mid"), (1.0, "one"))}


def test_toy_selection_rules_differ():
    s = summary(
        low=(0.0300, 0.86, 0.81, 0.140),
        mid=(0.0302, 0.88, 0.84, 0.145),
        one=(0.0310, 0.89, 0.87, 0.130),
    )
    assert sf.choose_crps(s) == 0.75
    assert sf.choose_weighted(s) == 0.85
    assert sf.choose_coverage(s) == 1.0


def test_coverage_rule_admits_and_breaks_ties_towards_one():
    s = summary(
        low=(0.03000, 0.91, 0.88, 0.1),
        mid=(0.03002, 0.90, 0.875, 0.1),
        one=(0.0310, 0.92, 0.86, 0.1),
    )
    # Both admitted, within 0.1 % CRPS: the factor closer to one wins.
    assert sf.choose_coverage(s) == 0.85
    assert sf.choose_crps(s) == 0.75
    # Equal scores: ties go to the factor closest to one.
    assert sf.choose_weighted(s) == 1.0


def test_kpfm_cell_mean_weights_replicates_images_cells():
    rows = [
        {"mask": "lakes", "image": "a", "v": 1.0},
        {"mask": "lakes", "image": "a", "v": 3.0},
        {"mask": "lakes", "image": "b", "v": 6.0},
        {"mask": "cutoff", "image": "a", "v": 0.0},
    ]
    # lakes: images 2 and 6 -> 4, cutoff 0 -> mean 2.
    assert sf._cell_mean(rows, "v") == pytest.approx(2.0)
