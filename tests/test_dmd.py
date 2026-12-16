"""dmd: recovers a damped travelling wave, stabilises growing modes, falls back, contract."""

import numpy as np
import pytest

from examples import dmd as DMD
from trustfill.adapters import checked_prediction
from trustfill.api import Input


def wave(n=64, decay=0.98, growth=1.0):
    t, x = np.mgrid[:n, :n]
    return (decay ** t) * np.cos(0.3 * x - 0.2 * t) * growth ** t


def test_recovers_linear_dynamics():
    img = wave()
    X = img[:40]
    f, unstable, fb = DMD.dmd_forecast(X, 2, 1.0, 24)
    assert not fb and unstable == 0
    assert np.abs(f - img[40:]).max() < 1e-6


def test_stabilises_growing_modes():
    img = wave(decay=1.0, growth=1.03)
    f, unstable, _ = DMD.dmd_forecast(img[:40], 2, 0.99, 24)
    assert unstable == 2 and np.abs(f[-1]).max() < np.abs(img[39]).max()


def test_fallback_and_contract():
    img = wave() + 0.01 * np.random.default_rng(0).standard_normal((64, 64))
    mask = np.zeros_like(img, bool)
    mask[44:] = True
    mask[10:12, :] = True        # original gap inside the measured part
    mask[:, 3] = True            # empty column
    x = Input(np.where(mask, np.nan, img), mask, "pfm_amplitude", "cutoff", {"rank": 2, "max_root": 1.0}, 0)
    p = checked_prediction(x, DMD.predict(x))
    assert np.isfinite(p.mean[mask]).all() and not p.metadata["fallback"]
    assert np.abs(p.mean[44:50, 20] - img[44:50, 20]).mean() < 0.1
    tiny = Input(np.where(mask, np.nan, img), mask, "pfm_amplitude", "cutoff", {"rank": 60}, 0)
    assert DMD.predict(tiny).metadata["fallback"]


def test_params():
    assert DMD.params_for({"by_dataset": {"stem": {"rank": 1}}}, "stem")["rank"] == 1
    with pytest.raises(ValueError):
        DMD.params_for({"max_root": 1.5}, "stem")
