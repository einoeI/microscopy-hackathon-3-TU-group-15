import numpy as np
import pytest

from examples import cs
from trustfill.api import Input


def make_input(truth, mask, kind="lakes", config=None):
    image = np.where(mask, np.nan, truth)
    return Input(image, mask.copy(), "stem", kind, config or {}, 7)


def hole(shape=(64, 64), rows=slice(20, 40), cols=slice(20, 40)):
    mask = np.zeros(shape, bool)
    mask[rows, cols] = True
    return mask


def lattice(shape=(64, 64)):
    """Sparse in the DCT: a few cosine modes aligned with the grid."""
    yy, xx = np.mgrid[: shape[0], : shape[1]]
    n, m = shape
    return (
        np.cos(np.pi * 8 * (yy + 0.5) / n)
        + 0.7 * np.cos(np.pi * 12 * (xx + 0.5) / m)
        + 0.4 * np.cos(np.pi * 3 * (yy + 0.5) / n) * np.cos(np.pi * 5 * (xx + 0.5) / m)
    )


def nrmse(pred, truth, mask):
    return float(np.sqrt(np.mean((pred[mask] - truth[mask]) ** 2)) / np.ptp(truth))


def test_measured_pixels_unchanged():
    truth = lattice()
    mask = hole()
    mask[::7, ::5] = True
    p = cs.predict(make_input(truth, mask))
    np.testing.assert_array_equal(p.mean[~mask], truth[~mask])
    assert p.mean.shape == truth.shape


def test_constant_image_stays_constant():
    truth = np.full((40, 40), -2.5)
    p = cs.predict(make_input(truth, hole((40, 40), slice(5, 30), slice(10, 35))))
    np.testing.assert_allclose(p.mean, -2.5, atol=1e-9)
    assert p.metadata["converged"]


def test_masked_placeholders_are_ignored():
    """Values hidden behind the mask must not influence the result."""
    truth = lattice()
    mask = hole()
    a = make_input(truth, mask)
    poisoned = truth.copy()
    poisoned[mask] = 1e6
    image = np.where(mask, 1e6, truth)  # bypass NaN placeholders on purpose
    b = Input(image, mask.copy(), "stem", "lakes", {}, 7)
    np.testing.assert_allclose(cs.predict(a).mean, cs.predict(b).mean, atol=1e-10)


def test_sparse_signal_recovered_from_random_pixels():
    rng = np.random.default_rng(0)
    truth = lattice()
    mask = rng.random(truth.shape) < 0.5
    p = cs.predict(make_input(truth, mask, "dropped_pixels", {"lam_min": 1e-3}))
    assert nrmse(p.mean, truth, mask) < 0.01


def test_periodic_structure_beats_axes_in_hole():
    from trustfill.reference import axes

    truth = lattice()
    mask = hole()
    x = make_input(truth, mask)
    assert nrmse(cs.predict(x).mean, truth, mask) < 0.5 * nrmse(axes(x).mean, truth, mask)


@pytest.mark.parametrize("kind", ["cutoff", "scan_lines", "random_lines", "dropped_pixels"])
def test_finite_output(kind):
    rng = np.random.default_rng(1)
    truth = lattice() + rng.normal(scale=0.2, size=(64, 64))
    mask = np.zeros(truth.shape, bool)
    if kind == "cutoff":
        mask[40:] = True
    elif kind == "scan_lines":
        mask[1::2] = True
    elif kind == "random_lines":
        mask[rng.choice(64, 10, replace=False)] = True
    else:
        mask = rng.random(truth.shape) < 0.3
    p = cs.predict(make_input(truth, mask, kind))
    assert np.isfinite(p.mean).all()
    assert 0.0 <= p.metadata["nonzero_fraction"] <= 1.0
    assert p.metadata["overshoot_max"] >= 0.0


def test_deterministic():
    rng = np.random.default_rng(2)
    truth = lattice() + rng.normal(scale=0.3, size=(64, 64))
    mask = rng.random(truth.shape) < 0.4
    a = cs.predict(make_input(truth, mask))
    b = cs.predict(make_input(truth, mask))
    np.testing.assert_array_equal(a.mean, b.mean)
    assert a.metadata == b.metadata


def test_nonconvergence_is_reported():
    rng = np.random.default_rng(3)
    truth = lattice() + rng.normal(scale=0.5, size=(64, 64))
    mask = rng.random(truth.shape) < 0.5
    p = cs.predict(make_input(truth, mask, config={"max_inner": 1, "tol": 1e-12}))
    assert p.metadata["converged"] is False
    assert p.metadata["iterations"] == cs.DEFAULTS["n_stages"]
    assert np.isfinite(p.mean).all()


def test_thresholds_are_geometric_and_end_at_lam_min():
    alpha = np.zeros((8, 8))
    alpha[0, 0] = 100.0  # DC is ignored for the start value
    alpha[1, 2] = 4.0
    lams = cs.thresholds(alpha, 0.01, 0.5, 5)
    assert lams[0] == pytest.approx(2.0)
    assert lams[-1] == pytest.approx(0.01)
    assert np.allclose(lams[1:] / lams[:-1], lams[1] / lams[0])


@pytest.mark.parametrize(
    "params", [{"lam_min": 0}, {"start_fraction": -1}, {"n_stages": 0}, {"max_inner": 0}, {"tol": 0}]
)
def test_invalid_parameters(params):
    truth = lattice()
    with pytest.raises(ValueError):
        cs.predict(make_input(truth, hole(), config=params))


def test_soft_threshold_keeps_dc_and_shrinks_the_rest():
    alpha = np.array([[5.0, -0.3], [0.05, 2.0]])
    out = cs._soft(alpha, 0.1)
    assert out[0, 0] == 5.0  # DC is not penalised
    np.testing.assert_allclose(out, [[5.0, -0.2], [0.0, 1.9]])
