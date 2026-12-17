import numpy as np
import pytest

from tests.helpers import assert_masked_prediction
from trustfill.api import Input
from trustfill.reference import axes, linear, median


def _input(image, mask, mask_kind="blobs"):
    return Input(
        np.array(image, dtype=np.float32),
        np.array(mask, dtype=bool),
        "pfm_amplitude",
        mask_kind,
        {},
        0,
    )


@pytest.mark.parametrize("method, expected", [(median, 19), (linear, 70), (axes, 43)])
def test_reference_does_not_read_masked_values_or_change_measurements(method, expected):
    x = _input(
        [[0, 100, 8], [20, np.nan, 12], [30, 40, 18]], [[0, 0, 0], [0, 1, 0], [0, 0, 0]]
    )
    p = assert_masked_prediction(method, x, hidden=2000)
    assert p.mean[1, 1] == expected


def test_references_use_single_supported_axis_then_median():
    x = _input(
        [[0, np.nan, 8], [np.nan, np.nan, np.nan], [20, np.nan, 16]],
        [[0, 1, 0], [1, 1, 1], [0, 1, 0]],
    )
    np.testing.assert_array_equal(
        linear(x).mean, [[0, 12, 8], [10, 12, 12], [20, 12, 16]]
    )
    np.testing.assert_array_equal(axes(x).mean, [[0, 4, 8], [10, 12, 12], [20, 18, 16]])


def test_cutoff_baseline_uses_median_instead_of_extending_last_row():
    x = _input(
        [[4, 20], [8, 24], [np.nan, np.nan]],
        [[0, 0], [0, 0], [1, 1]],
        mask_kind="cutoff",
    )
    np.testing.assert_array_equal(linear(x).mean[-1], [8, 24])
    np.testing.assert_array_equal(axes(x).mean[-1], [14, 14])
