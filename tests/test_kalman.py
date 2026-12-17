"""kalman adapter: contract, trend extrapolation, missing first row, empty columns, no update from fills."""

import numpy as np
import pytest

from examples import kalman
from trustfill.adapters import checked_prediction
from trustfill.api import Input


def ramp(n=40, noise=0.01, seed=0):
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[:n, :n]
    return 0.05 * yy + 0.3 * np.sin(xx / 5) + noise * rng.standard_normal((n, n))


def inp(image, mask, kind="cutoff", config=None):
    return Input(np.where(mask, np.nan, image), mask, "afm_height", kind, config or {}, 3)


def test_contract_and_trend_extrapolation():
    img = ramp()
    mask = np.zeros_like(img, bool)
    mask[30:] = True
    x = inp(img, mask)
    p = checked_prediction(x, kalman.predict(x))
    assert np.isfinite(p.mean[mask]).all() and (p.std_raw[mask] > 0).all()
    np.testing.assert_array_equal(p.mean[~mask], x.image[~mask].astype(np.float32))
    # a linear trend continues: far better than repeating the last row
    err_kf = np.abs(p.mean[mask] - img[mask]).mean()
    err_last = np.abs(np.broadcast_to(img[29], (10, 40)) - img[30:]).mean()
    assert err_kf < 0.3 * err_last
    # uncertainty grows with depth behind the last measured row
    assert (np.diff(p.std_raw[30:, 10]) > 0).all()


def test_missing_first_rows_and_scan_lines():
    img = ramp()
    mask = np.zeros_like(img, bool)
    mask[:3] = True
    mask[10:14] = True
    x = inp(img, mask, "scan_lines")
    p = checked_prediction(x, kalman.predict(x))
    assert np.isfinite(p.mean[mask]).all()
    assert np.abs(p.mean[10:14] - img[10:14]).mean() < 0.1


def test_empty_columns_fall_back_to_neighbours():
    img = ramp()
    mask = np.zeros_like(img, bool)
    mask[:, 7] = True
    x = inp(img, mask, "random_lines")
    p = kalman.predict(x)
    assert p.metadata["fallback_columns"] == 1
    assert np.abs(p.mean[:, 7] - img[:, 7]).mean() < 0.1


def test_forward_only_and_no_update_from_fills():
    img = ramp()
    mask = np.zeros_like(img, bool)
    mask[20:25] = True
    a = kalman.predict(inp(img, mask))
    img2 = img.copy()
    img2[30:] += 5.0  # later rows must not change predictions above them (forward filter)
    b = kalman.predict(Input(np.where(mask, np.nan, img2), mask, "afm_height", "scan_lines", {"grid": "coarse"}, 3))
    assert a.metadata["q_level"] >= 0
    # same hyperparameters are not guaranteed after changing data, so compare the filter itself
    z, vis, _, _ = kalman.normalise(inp(img, mask))
    f1 = kalman.forward(z, vis, [1e-3], [1e-4], [1e-3], keep=True, d2=0.01)
    z2 = z.copy()
    z2[30:] += 5.0
    f2 = kalman.forward(z2, vis, [1e-3], [1e-4], [1e-3], keep=True, d2=0.01)
    np.testing.assert_array_equal(f1["mp"][:30], f2["mp"][:30])
    assert b.mean.shape == a.mean.shape


def test_likelihood_prefers_small_noise_on_clean_data():
    img = ramp(noise=0.001)
    mask = np.zeros_like(img, bool)
    mask[25:] = True
    z, vis, _, _ = kalman.normalise(inp(img, mask))
    ql, qs, r, ll = kalman.fit(z, vis)
    assert r <= 0.1 * kalman.vertical_d2(z, vis)


def test_options():
    img = ramp()
    mask = np.zeros_like(img, bool)
    mask[30:] = True
    with pytest.raises(ValueError):
        kalman.predict(inp(img, mask, config={"phi": 1.5}))
    with pytest.raises(ValueError):
        kalman.predict(inp(img, mask, config={"grid": "huge"}))
    damped = kalman.predict(inp(img, mask, config={"phi": 0.9}))
    assert np.isfinite(damped.mean[mask]).all()


def test_report_depth_and_gap():
    from examples.kalman_report import bin_name, depth_and_gap

    vis = np.ones((10, 2), bool)
    vis[3:5, 0] = False   # interior gap of 2 rows
    vis[7:, 1] = False    # open gap (cutoff) of 3 rows
    vis[0, 1] = False     # no visible pixel above
    depth, gap, interior = depth_and_gap(vis)
    assert depth[3, 0] == 1 and depth[4, 0] == 2 and depth[9, 1] == 3 and depth[0, 1] == -1
    assert gap[3, 0] == 2 and interior[3, 0] and gap[8, 1] == 3 and not interior[8, 1]
    assert bin_name(1) == "1" and bin_name(4) == "3-4" and bin_name(100) == ">64" and bin_name(-1) == "none"
