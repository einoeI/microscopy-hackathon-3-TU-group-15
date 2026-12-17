import json

import numpy as np
import pytest

from research.fd42_metrics import structure


@pytest.mark.parametrize("sign", [1, -1])
def test_structure_tracks_signed_differences_and_dct_phase(sign):
    columns = np.arange(64) % 32 + 0.5
    rows = np.arange(24)[:, None]
    truth = 2 * np.cos(np.pi / 8 * columns) + np.sin(rows / 3)
    holdout = np.ones_like(truth, dtype=bool)
    measured = structure(truth, holdout, sign * truth + 12)

    for lag, key in ((1, "grad"), (4, "grad4"), (16, "grad16")):
        assert measured[f"{key}_pairs"] == 24 * (64 - lag) + (24 - lag) * 64
        assert measured[f"{key}_ratio"] == pytest.approx(1)
        assert measured[f"{key}_corr"] == pytest.approx(sign)
        assert measured[f"{key}_error"] == pytest.approx(abs(1 - sign))
    assert measured["mid_blocks"] == 48
    assert measured["mid_ratio"] == pytest.approx(1)
    assert measured["mid_cos"] == pytest.approx(sign)
    assert measured["mid_error"] == pytest.approx(abs(1 - sign))
    assert measured["peak_target"] > 0
    assert measured["peak_recall"] == (1 if sign == 1 else 0)
    assert measured["peak_precision"] == (1 if sign == 1 else 0)
    json.dumps(measured, allow_nan=False)


def test_constant_prediction_and_reference_have_undefined_similarity():
    columns = np.arange(32) + 0.5
    truth = np.cos(np.pi / 8 * columns)[None, :]
    flat = np.full_like(truth, 12)
    holdout = np.ones_like(truth, dtype=bool)
    measured = structure(truth, holdout, flat)
    for key in ("grad", "grad4", "mid"):
        assert measured[f"{key}_ratio"] == 0
        assert measured[f"{key}_error"] == 1
    for key in ("grad_corr", "grad4_corr", "mid_cos"):
        assert measured[key] is None
    assert measured["peak_target"] == 1
    assert measured["peak_prediction"] == 0
    assert measured["peak_recall"] == 0
    assert measured["peak_precision"] is None

    measured = structure(flat, holdout, truth)
    assert measured["mid_ratio"] is None
    assert measured["peak_target"] == 0
    assert measured["peak_empty_blocks"] == 1
    assert measured["peak_false_on_empty"] == measured["peak_prediction"] == 1
    assert measured["peak_recall"] is None
    assert measured["peak_precision"] == 0


def test_false_peaks_between_valid_blocks_reduce_precision():
    columns = np.arange(32) + 0.5
    pattern = np.cos(np.pi / 8 * columns)
    truth = np.stack([pattern, np.cos(np.pi / 16 * columns)])
    prediction = np.stack([pattern, pattern])
    measured = structure(truth, np.ones_like(truth, dtype=bool), prediction)
    assert measured["peak_empty_blocks"] == 1
    assert measured["peak_false_on_empty"] == 1
    assert measured["peak_recall"] == 1
    assert measured["peak_precision"] == 0.5


def test_structure_uses_only_jointly_finite_holdout_support():
    truth = np.arange(96, dtype=float).reshape(2, 48)
    holdout = np.zeros_like(truth, dtype=bool)
    holdout[:, :32] = True
    holdout[0, 0] = False
    truth[~holdout] = np.nan
    prediction = np.where(holdout, truth, 8e99)
    prediction[1, 0] = np.nan
    measured = structure(truth, holdout, prediction)
    assert measured["grad_pairs"] == 91
    assert measured["grad4_pairs"] == 54
    assert measured["grad16_pairs"] == 30
    assert measured["grad_error"] == 0
    assert measured["mid_blocks"] == 0
    assert measured["mid_ratio"] is None


def test_dct_blocks_do_not_cross_row_boundaries():
    truth = np.arange(64, dtype=float).reshape(2, 32)[:, :16]
    holdout = np.ones_like(truth, dtype=bool)
    measured = structure(truth, holdout, truth)
    assert measured["grad_pairs"] == 46
    assert measured["grad_error"] == 0
    assert measured["mid_blocks"] == 0
    assert measured["mid_error"] is None
    assert measured["mid_cos"] is None
    assert measured["mid_ratio"] is None


def test_empty_holdout_has_zero_counts_and_unavailable_metrics():
    truth = np.zeros((2, 64))
    measured = structure(truth, np.zeros_like(truth, dtype=bool), truth)
    for key, value in measured.items():
        if key.endswith(("_pairs", "_blocks")) or key in (
            "peak_target",
            "peak_prediction",
            "peak_matched",
            "peak_false_on_empty",
        ):
            assert value == 0
        else:
            assert value is None
