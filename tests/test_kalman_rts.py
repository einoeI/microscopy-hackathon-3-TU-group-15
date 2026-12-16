"""kalman_rts: equals the forward filter behind a cutoff, improves interior gaps, contract."""

import numpy as np

from examples import kalman, kalman_rts
from trustfill.adapters import checked_prediction
from trustfill.api import Input


def curved(n=48, noise=0.01, seed=1):
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[:n, :n]
    return np.sin(yy / 6) + 0.3 * np.cos(xx / 5) + noise * rng.standard_normal((n, n))


def inp(image, mask, kind, config=None):
    return Input(np.where(mask, np.nan, image), mask, "topography", kind, config or {}, 4)


def test_cutoff_identical_to_forward():
    img = curved()
    mask = np.zeros_like(img, bool)
    mask[34:] = True
    f = kalman.predict(inp(img, mask, "cutoff"))
    s = kalman_rts.predict(inp(img, mask, "cutoff"))
    np.testing.assert_allclose(s.mean[mask], f.mean[mask], rtol=0, atol=1e-9)
    np.testing.assert_allclose(s.std_raw[mask], f.std_raw[mask], rtol=1e-7, atol=1e-12)


def test_interior_gap_improves_and_narrows():
    img = curved()
    mask = np.zeros_like(img, bool)
    mask[18:26] = True
    f = kalman.predict(inp(img, mask, "scan_lines"))
    s = checked_prediction(inp(img, mask, "scan_lines"), kalman_rts.predict(inp(img, mask, "scan_lines")))
    err_f = np.sqrt(np.mean((f.mean[mask] - img[mask]) ** 2))
    err_s = np.sqrt(np.mean((s.mean[mask] - img[mask]) ** 2))
    assert err_s < 0.5 * err_f
    assert (s.std_raw[mask] <= f.std_raw[mask] + 1e-12).all()
    # the smoothed std peaks in the middle of the gap, not at its end
    col = s.std_raw[18:26, 10]
    assert col.argmax() in (3, 4)


def test_smooth_false_is_the_forward_filter():
    img = curved()
    mask = np.zeros_like(img, bool)
    mask[10:13] = True
    mask[40:] = True
    f = kalman.predict(inp(img, mask, "scan_lines"))
    g = kalman_rts.predict(inp(img, mask, "scan_lines", {"smooth": False}))
    np.testing.assert_array_equal(f.mean, g.mean)
    np.testing.assert_array_equal(f.std_raw, g.std_raw)
