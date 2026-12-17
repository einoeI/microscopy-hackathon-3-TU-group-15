import numpy as np
import pytest

from examples import tv
from trustfill.api import Input
from trustfill.reference import axes


def make_input(truth, mask, kind="lakes", config=None):
    image = np.where(mask, np.nan, truth)
    return Input(image, mask.copy(), "afm_height", kind, config or {}, 7)


def hole(shape=(48, 48), rows=slice(14, 34), cols=slice(14, 34)):
    mask = np.zeros(shape, bool)
    mask[rows, cols] = True
    return mask


def ramp_image(shape=(48, 48)):
    yy, xx = np.mgrid[: shape[0], : shape[1]]
    return np.sin(yy / 5.0) + 0.1 * xx


def test_measured_pixels_unchanged():
    truth = ramp_image()
    mask = hole()
    mask[::7, ::5] = True
    x = make_input(truth, mask)
    p = tv.predict(x)
    np.testing.assert_array_equal(p.mean[~mask], truth[~mask])
    assert p.mean.shape == truth.shape


def test_constant_image_stays_constant():
    truth = np.full((40, 40), 3.25)
    x = make_input(truth, hole((40, 40), slice(5, 30), slice(10, 35)))
    p = tv.predict(x)
    np.testing.assert_allclose(p.mean, 3.25, atol=1e-9)
    assert p.metadata["converged"]


def test_step_edge_across_hole_stays_sharp():
    truth = np.zeros((48, 48))
    truth[:, 24:] = 1.0
    mask = hole((48, 48), slice(14, 34), slice(12, 36))
    x = make_input(truth, mask)
    p = tv.predict(x)
    filled = p.mean[mask]
    # Away from the edge column the step is reproduced, not blurred.
    np.testing.assert_allclose(p.mean[14:34, 12:22], 0.0, atol=0.05)
    np.testing.assert_allclose(p.mean[14:34, 26:36], 1.0, atol=0.05)
    blurred_tv = np.mean((filled > 0.1) & (filled < 0.9))
    reference = axes(x).mean[mask]
    blurred_axes = np.mean((reference > 0.1) & (reference < 0.9))
    assert blurred_tv < 0.1 < blurred_axes


@pytest.mark.parametrize("kind", ["cutoff", "scan_lines", "dropped_pixels"])
def test_finite_output(kind):
    rng = np.random.default_rng(0)
    truth = ramp_image() + rng.normal(scale=0.2, size=(48, 48))
    if kind == "cutoff":
        mask = np.zeros(truth.shape, bool)
        mask[30:] = True
    elif kind == "scan_lines":
        mask = np.zeros(truth.shape, bool)
        mask[1::2] = True
    else:
        mask = rng.random(truth.shape) < 0.3
    p = tv.predict(make_input(truth, mask, kind))
    assert np.isfinite(p.mean).all()
    assert np.isfinite(p.metadata["residual"])


def test_deterministic():
    rng = np.random.default_rng(1)
    truth = ramp_image() + rng.normal(scale=0.3, size=(48, 48))
    mask = rng.random(truth.shape) < 0.4
    a = tv.predict(make_input(truth, mask))
    b = tv.predict(make_input(truth, mask))
    np.testing.assert_array_equal(a.mean, b.mean)
    assert a.metadata == b.metadata


def test_non_convergence_is_flagged():
    truth = ramp_image()
    mask = hole()
    p = tv.predict(make_input(truth, mask, config={"max_iter": 3, "tol": 0.0}))
    assert p.metadata["converged"] is False
    assert p.metadata["iterations"] == 3
    assert p.metadata["residual"] > 0
    assert np.isfinite(p.mean).all()
    np.testing.assert_array_equal(p.mean[~mask], truth[~mask])


def test_invalid_step_sizes_rejected():
    with pytest.raises(ValueError):
        tv.predict(make_input(ramp_image(), hole(), config={"tau": 0.5, "sigma": 0.5}))
