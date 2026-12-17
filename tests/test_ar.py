"""ar: coefficient recovery, stabilisation, reversion, variance growth, contract."""

import numpy as np
import pytest

from examples import ar as AR
from trustfill.adapters import checked_prediction
from trustfill.api import Input


def ar_field(n=64, a=(1.5, -0.6), seed=0):
    rng = np.random.default_rng(seed)
    y = np.zeros((n + 50, n))
    for t in range(2, n + 50):
        y[t] = a[0] * y[t - 1] + a[1] * y[t - 2] + rng.standard_normal(n)
    return y[50:]


def test_recovers_coefficients():
    y = ar_field()
    coef, s2, n = AR.fit_ar(y, np.ones_like(y, bool), 2, 0.0)
    assert np.allclose(coef, [1.5, -0.6], atol=0.05) and abs(s2 - 1) < 0.1 and n > 3000


def test_stabilise_and_psi():
    coef, unstable = AR.stabilise(np.array([1.2]), 0.995)
    assert unstable and AR.max_root(coef) < 0.995
    same, flag = AR.stabilise(np.array([0.5]), 0.995)
    assert not flag and same[0] == 0.5
    assert np.allclose(AR.psi_weights(np.array([0.5]), 4), [1, 0.5, 0.25, 0.125])


def test_cutoff_forecast_reverts_and_variance_grows():
    y = ar_field()
    mask = np.zeros_like(y, bool)
    mask[48:] = True
    x = Input(np.where(mask, np.nan, y), mask, "topography", "cutoff", {"p": 2}, 0)
    pr = checked_prediction(x, AR.predict(x))
    med = np.median(y[~mask])
    assert abs(pr.mean[63] - med).mean() < abs(pr.mean[48] - med).mean()
    assert (np.diff(pr.std_raw[48:, 3]) >= -1e-12).all()
    assert pr.metadata["unstable"] is False and pr.metadata["max_root"] < 0.995
    np.testing.assert_array_equal(pr.mean[~mask], x.image[~mask].astype(np.float32))


def test_interior_gap_and_empty_column():
    y = ar_field()
    mask = np.zeros_like(y, bool)
    mask[10:12] = True
    mask[:, 5] = True
    mask[55:] = True
    pr = AR.predict(Input(np.where(mask, np.nan, y), mask, "kpfm", "cutoff", {}, 0))
    assert np.isfinite(pr.mean[mask]).all() and pr.metadata["empty_columns"] == 1


def test_params():
    assert AR.params_for({"p": 3, "by_dataset": {"stem": {"p": 1}}}, "stem")["p"] == 1
    with pytest.raises(ValueError):
        AR.params_for({"center": "zero"}, "stem")
    with pytest.raises(ValueError):
        AR.params_for({"p": 0}, "stem")
