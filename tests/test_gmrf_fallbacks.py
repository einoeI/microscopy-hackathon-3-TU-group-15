"""Region fallbacks and visible-range clipping in gmrf_aniso (#59)."""

from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest

from examples import gmrf
from tests.helpers import assert_masked_prediction
from trustfill.api import Input
from trustfill.reference import axes


@pytest.fixture
def steps(monkeypatch):
    # The shared helper compares metadata across calls, including GMRF timings.
    monkeypatch.setattr(gmrf, "time", SimpleNamespace(perf_counter=lambda: 0.0))
    image = np.full((14, 14), -2.0)
    image[:, 4:7] = image[:, 10:] = 5.0
    image[1, 1] = -0.0  # A sign change would pass a numeric equality check.
    image[3:8, 5:9] = np.nan  # Opposing steps overshoot at both ends of this gap.
    block = np.isnan(image)
    image[11, 4] = np.nan  # Separate region with an in-range solution.
    x = Input(image, np.isnan(image), "afm_height", "blobs", {}, 59)
    raw = gmrf.predict_aniso(x)
    assert raw.metadata["fallback_pixels"] == raw.metadata["clipped_pixels"] == 0
    # Switching even the isolated pixel to axes must be observable.
    assert not np.isclose(raw.mean[x.mask], axes(x).mean[x.mask]).any()
    return x, block, raw


def _checked(x, raw):
    measured = x.image[~x.mask].tobytes()
    p = assert_masked_prediction(gmrf.predict_aniso, x)
    assert p.mean[~x.mask].tobytes() == measured
    assert np.isfinite(p.std_raw).all() and (p.std_raw[x.mask] > 0).all()
    np.testing.assert_array_equal(p.std_raw, raw.std_raw)
    assert p.metadata["depth_fallback_pixels"] == 0
    return p


@pytest.mark.parametrize(
    "reason, config, fault",
    [
        pytest.param("size", {"max_region_pixels": 1}, None, id="size"),
        pytest.param("error", {}, np.linalg.LinAlgError("singular"), id="error"),
        pytest.param("nonfinite", {}, np.nan, id="nonfinite-nan"),
        pytest.param("nonfinite", {}, np.inf, id="nonfinite-inf"),
        pytest.param("excursion", {"max_excursion": 0.0}, None, id="excursion"),
    ],
)
def test_aniso_region_fallback(steps, monkeypatch, reason, config, fault):
    x, block, raw = steps
    if fault is not None:
        solve = gmrf.Posterior.mean

        def faulty_mean(posterior, work):
            if isinstance(fault, Exception):
                raise fault
            values = solve(posterior, work)
            values[0] = fault  # One bad pixel invalidates the entire block.
            return values

        monkeypatch.setattr(gmrf.Posterior, "mean", faulty_mean)

    p = _checked(replace(x, config=config), raw)
    # A failed joint solve loses both regions. All other failures are local.
    affected = x.mask if reason == "error" else block
    count = 2 if reason == "error" else 1
    assert p.metadata["fallback_reasons"] == {reason: count}
    assert p.metadata["fallback_regions"] == count
    assert p.metadata["fallback_pixels"] == affected.sum()
    assert p.metadata["overshoot_pixels"] == p.metadata["clipped_pixels"] == 0
    expected = np.where(affected, axes(x).mean, raw.mean)
    np.testing.assert_allclose(p.mean, expected, rtol=0, atol=1e-12)


def test_aniso_visible_clip_keeps_the_in_range_solution(steps):
    x, block, raw = steps
    visible = x.image[~x.mask]
    low, high = visible.min(), visible.max()
    assert raw.mean[block].min() < low and raw.mean[block].max() > high
    outside = np.count_nonzero((raw.mean < low) | (raw.mean > high))
    assert 0 < outside < block.sum()

    p = _checked(replace(x, config={"clip": "visible"}), raw)
    assert p.metadata["fallback_reasons"] == {}
    assert p.metadata["fallback_regions"] == p.metadata["fallback_pixels"] == 0
    assert p.metadata["overshoot_pixels"] == p.metadata["clipped_pixels"] == outside
    np.testing.assert_allclose(p.mean, np.clip(raw.mean, low, high), rtol=0, atol=1e-12)
