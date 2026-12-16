import json
from math import pi, sqrt

import numpy as np
import pytest
from skimage.metrics import structural_similarity

from trustfill.metrics import METRICS, evaluate


def test_scores_use_only_holdout_and_range_before_masking():
    truth = np.array([[0, 2, 4], [8, np.nan, 3]])
    hidden = np.array([[False, True, True], [False, False, False]])
    predicted = np.array([[np.inf, 3, 2], [np.nan, 1e20, 1e20]])
    std = np.array([[0, 2, 1], [np.nan, 1e20, 0]])
    scores = evaluate(truth, hidden, predicted, std)

    nrmse = sqrt(2.5) / 8
    assert scores["nrmse"] == pytest.approx(nrmse)
    assert scores["nmae"] == pytest.approx(1.5 / 8)
    assert scores["psnr"] == pytest.approx(-20 * np.log10(nrmse))
    assert scores["data_range"] == 8
    assert scores["n_holdout"] == 2
    assert scores["pearson"] == pytest.approx(-1)
    assert scores["unc_err_corr"] == pytest.approx(-1)
    assert scores["coverage_90"] == 0.5
    assert scores["coverage_90_gap"] == pytest.approx(0.4)
    assert scores["calib_error"] == pytest.approx((0 + 0.3 + 0.4 + 0.45) / 4)
    assert scores["ssim"] is None
    assert scores["ssim_na_reason"] == "no_full_reference_window"
    assert scores["ssim_windows"] == 0
    assert set(METRICS) <= scores.keys()
    json.dumps(scores, allow_nan=False)


def test_psnr_cap_sigma_floor_and_constant_correlations():
    truth = np.zeros((2, 2))
    hidden = np.ones_like(truth, dtype=bool)
    scores = evaluate(truth, hidden, truth, np.full_like(truth, 1e-8))
    assert scores["data_range"] == 1
    assert scores["psnr"] == 100
    assert scores["pearson"] == 1
    assert scores["unc_err_corr"] == 0
    assert scores["crps"] == pytest.approx(1e-6 * (sqrt(2) - 1) / sqrt(pi), rel=1e-12)
    assert scores["coverage_90"] == 1
    assert scores["calib_error"] == pytest.approx((0.5 + 0.2 + 0.1 + 0.05) / 4)
    scores = evaluate(truth, hidden, np.ones_like(truth), np.ones_like(truth))
    assert scores["pearson"] == 0
    assert scores["unc_err_corr"] == 1


def test_ssim_uses_only_complete_reference_windows_and_restores_observations():
    truth = np.arange(20 * 21, dtype=float).reshape(20, 21)
    truth[0, 0] = np.nan
    hidden = np.zeros_like(truth, dtype=bool)
    hidden[5, 5] = hidden[5, 6] = hidden[0, 9] = True
    predicted = np.full_like(truth, 1000)
    predicted[hidden] = truth[hidden] / 2
    scores = evaluate(truth, hidden, predicted, np.ones_like(truth))

    # The window centred at (5, 6) contains these other predictions on H,
    # but does not touch the unknown at (0, 0) or extend past the image.
    reference = np.nan_to_num(truth, nan=999)
    reconstructed = np.where(hidden, predicted, reference)
    _, ssim_map = structural_similarity(
        reference,
        reconstructed,
        data_range=418,
        win_size=11,
        gaussian_weights=True,
        sigma=1.5,
        use_sample_covariance=False,
        full=True,
    )
    assert scores["ssim_windows"] == 1
    assert scores["ssim"] == pytest.approx(ssim_map[5, 6])


def test_metric_na_reasons_for_empty_and_single_pixel_holdouts():
    truth = np.ones((11, 11))
    hidden = np.zeros_like(truth, dtype=bool)
    scores = evaluate(truth, hidden, truth, truth)
    assert all(scores[metric] is None for metric in METRICS)
    assert all(scores[f"{metric}_na_reason"] == "empty_holdout" for metric in METRICS)
    hidden[5, 5] = True
    scores = evaluate(truth, hidden, truth, truth)
    assert scores["ssim"] == pytest.approx(1)
    for metric in ("pearson", "unc_err_corr"):
        assert scores[metric] is None
        assert scores[f"{metric}_na_reason"] == "fewer_than_two_pixels"


@pytest.mark.parametrize("invalid", [0.0, -1.0, np.inf, np.nan, 1e-50, 1e100])
def test_std_must_be_positive_and_finite_after_float32_conversion(invalid):
    truth = np.array([[np.nan, 1.0]])
    hidden = np.array([[False, True]])
    with pytest.raises(ValueError, match="float32"):
        evaluate(truth, hidden, np.ones_like(truth), np.array([[invalid, 1.0]]))


def test_holdout_cannot_include_an_original_gap():
    truth = np.array([[np.nan]])
    with pytest.raises(ValueError, match="holdout"):
        evaluate(truth, np.array([[True]]), np.ones_like(truth), np.ones_like(truth))
