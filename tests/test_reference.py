import numpy as np
import pytest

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


@pytest.mark.parametrize("method", [median, linear, axes])
def test_reference_does_not_read_masked_values_or_change_measurements(method):
    x = _input(
        [[0, 100, 8], [20, 2000, 12], [30, 40, 18]], [[0, 0, 0], [0, 1, 0], [0, 0, 0]]
    )
    masked_image = np.where(x.mask, np.nan, x.image)
    masked = Input(masked_image, x.mask, x.dataset, x.mask_kind, {}, 0)
    prediction = method(x)
    np.testing.assert_array_equal(prediction.mean, method(masked).mean)
    np.testing.assert_array_equal(prediction.mean[~x.mask], x.image[~x.mask])
    assert x.image[1, 1] == 2000


def test_references_average_both_supported_axes():
    x = _input(
        [[0, 100, 8], [20, np.nan, 12], [30, 40, 18]], [[0, 0, 0], [0, 1, 0], [0, 0, 0]]
    )
    assert linear(x).mean[1, 1] == 70
    assert median(x).mean[1, 1] == 19
    assert axes(x).mean[1, 1] == 43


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
