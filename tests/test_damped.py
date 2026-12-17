"""damped: trend and reversion maths, baselines, interior gaps, empty columns, contract."""

import numpy as np
import pytest

from examples import damped as D
from trustfill.adapters import checked_prediction
from trustfill.api import Input


def ramp(n=40, slope=0.05, noise=0.0, seed=0):
    rng = np.random.default_rng(seed)
    yy, xx = np.mgrid[:n, :n]
    return slope * yy + 0.2 * np.sin(xx / 4) + noise * rng.standard_normal((n, n))


def inp(img, mask, config=None, dataset="afm_height"):
    return Input(np.where(mask, np.nan, img), mask, dataset, "cutoff", config or {}, 1)


def cut(n=40, start=28):
    m = np.zeros((n, n), bool)
    m[start:] = True
    return m


def test_trend_factor():
    assert np.allclose(D.trend_factor([1, 2, 3], 1.0), [1, 2, 3])
    assert np.allclose(D.trend_factor([1, 2, 3], 0.0), 0)
    assert np.allclose(D.trend_factor([1, 2], 0.5), [0.5, 0.75])


def test_linear_trend_continues_without_damping():
    img, mask = ramp(), cut()
    p = D.predict(inp(img, mask, {"k": 8, "phi": 1.0, "rho": 1.0}))
    assert np.abs(p.mean[mask] - img[mask]).max() < 1e-8


def test_last_row_baseline():
    img, mask = ramp(noise=0.02), cut()
    p = D.predict(inp(img, mask, {"k": 1, "phi": 0.0, "rho": 1.0}))
    np.testing.assert_allclose(p.mean[28:], np.broadcast_to(img[27], (12, 40)), atol=1e-6)


def test_reversion_towards_median_and_std_growth():
    img, mask = ramp(noise=0.02), cut()
    p = checked_prediction(inp(img, mask), D.predict(inp(img, mask, {"phi": 0.0, "rho": 0.5})))
    med = np.median(img[~mask])
    assert abs(p.mean[39, 5] - med) < abs(p.mean[28, 5] - med)
    assert (np.diff(p.std_raw[28:, 5]) >= 0).all() and p.std_raw[39, 5] > p.std_raw[28, 5]
    np.testing.assert_array_equal(p.mean[~mask], inp(img, mask).image[~mask].astype(np.float32))


def test_interior_gap_and_empty_column():
    img, mask = ramp(), cut()
    mask[10:13] = True
    mask[:, 7] = True
    p = D.predict(inp(img, mask, {"phi": 1.0, "rho": 1.0}))
    assert np.abs(p.mean[10:13, 20] - img[10:13, 20]).max() < 1e-8
    assert p.metadata["empty_columns"] == 1 and np.isfinite(p.mean[:, 7]).all()
    assert np.abs(p.mean[:28, 7] - img[:28, 7]).mean() < 0.05


def test_per_dataset_parameters_and_validation():
    cfg = {"phi": 1.0, "by_dataset": {"kpfm": {"phi": 0.0, "k": 1}}}
    assert D.params_for(cfg, "kpfm")["phi"] == 0.0 and D.params_for(cfg, "stem")["phi"] == 1.0
    with pytest.raises(ValueError):
        D.params_for({"rho": 0.0}, "stem")
    with pytest.raises(ValueError):
        D.params_for({"fallback": "zero"}, "stem")
