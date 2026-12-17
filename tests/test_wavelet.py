"""Contract, projection, equivariance and declared Train search for #15."""

import json
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from examples import harmonic, wavelet
from research import wavelet_train as train
from trustfill.adapters import checked_prediction
from trustfill.api import Input
from trustfill.reference import axes
from trustfill.storage import fingerprint


def _input(**params):
    rng = np.random.default_rng(42)
    image = rng.normal(size=(27, 35))
    mask = rng.random(image.shape) < 0.4
    image[mask] = np.nan
    image.flags.writeable = mask.flags.writeable = False
    return Input(image, mask, "stem", "blobs", {**train.GRID[0], **params}, 123)


def test_missing_dependency_is_actionable(monkeypatch):
    monkeypatch.setitem(sys.modules, "pywt", None)
    with pytest.raises(ModuleNotFoundError, match="configs/wavelet-requirements.txt"):
        wavelet.predict(_input())


@pytest.mark.parametrize("params", train.GRID)
def test_projection_and_schedule_on_odd_images(monkeypatch, params):
    pytest.importorskip("pywt")
    x = _input(**params)
    measured = x.image[~x.mask]
    fixed = (measured - measured.mean()) / measured.std()
    step, thresholds = wavelet._step, []

    def spy(z, wave, level, threshold):
        np.testing.assert_array_equal(z[~x.mask], fixed)
        thresholds.append(threshold)
        return step(z, wave, level, threshold)

    monkeypatch.setattr(wavelet, "_step", spy)
    result = wavelet.predict(x)
    assert 8 <= len(thresholds) == result.metadata["iterations"] <= 12
    np.testing.assert_allclose(
        thresholds[:8], np.geomspace(0.12, params["end_threshold"], 8)
    )
    assert all(t == params["end_threshold"] for t in thresholds[7:])
    np.testing.assert_array_equal(result.mean[~x.mask], measured)
    assert np.isfinite(checked_prediction(x, result).mean).all()
    assert result.metadata["path"] in ("tolerance", "limit")
    assert result.metadata["start"] == params["start"]
    json.dumps(result.metadata, allow_nan=False)


@pytest.mark.parametrize("start", train.STARTS)
def test_only_visible_data_enter_start_and_shrinkage(start):
    pytest.importorskip("pywt")
    x = _input(start=start, level=2)
    original = x.image.copy()
    p = wavelet.predict(x)
    baseline = axes(x) if start == "axes" else harmonic.predict(x)
    np.testing.assert_array_equal(wavelet.initial(x, start).mean, baseline.mean)
    assert not np.array_equal(p.mean[x.mask], baseline.mean[x.mask])
    poison = replace(x, image=np.where(x.mask, 1e30, x.image), seed=12)
    repeat = wavelet.predict(poison)
    np.testing.assert_array_equal(p.mean, repeat.mean)
    assert p.metadata == repeat.metadata
    np.testing.assert_array_equal(x.image, original)
    scaled = wavelet.predict(replace(x, image=3 * x.image + 7))
    np.testing.assert_allclose(scaled.mean, 3 * p.mean + 7, atol=1e-12)


@pytest.mark.parametrize("name,level", [("db2", 1), ("db2", 2), ("sym4", 2)])
def test_stationary_step_commutes_with_shift_away_from_boundary(name, level):
    pywt = pytest.importorskip("pywt")
    z = np.zeros((96, 100))
    z[35:57, 37:65] = np.random.default_rng(41).normal(size=(22, 28))
    wave = pywt.Wavelet(name)

    def shift(a):
        return np.roll(a, (1, -3), axis=(0, 1))

    shrunk = wavelet._step(z, wave, level, 0.03)
    assert np.max(np.abs(shrunk - z)) > 1e-3
    np.testing.assert_allclose(
        wavelet._step(shift(z), wave, level, 0.03), shift(shrunk), atol=1e-12, rtol=0
    )
    # A boundary signal must not cross the periodic seam of the SWT.
    z.fill(0)
    z[0, 40] = 1.0
    np.testing.assert_array_equal(wavelet._step(z, wave, level, 0.03)[-4:], 0)


def test_special_inputs_and_invalid_configuration():
    pytest.importorskip("pywt")
    x = _input()
    constant = wavelet.predict(replace(x, image=np.where(x.mask, np.nan, 0.125)))
    np.testing.assert_array_equal(constant.mean, 0.125)
    assert constant.metadata["path"] == "constant"
    complete = replace(x, image=np.nan_to_num(x.image), mask=np.zeros_like(x.mask))
    unchanged = wavelet.predict(complete)
    np.testing.assert_array_equal(unchanged.mean, complete.image)
    assert unchanged.metadata["path"] == "identity"
    with pytest.raises(ValueError, match="visible"):
        wavelet.predict(replace(x, mask=np.ones_like(x.mask)))
    for params in (
        {"level": True},
        {"level": 3},
        {"start": "other"},
        {"wavelet": "fake"},
        {"end_threshold": float("nan")},
        {"end_threshold": 0.12},
        {"end_threshold": -1},
    ):
        with pytest.raises(ValueError):
            wavelet.predict(_input(**params))


def test_stopping_and_reported_fallbacks(monkeypatch):
    pytest.importorskip("pywt")
    x = _input()
    monkeypatch.setattr(wavelet, "_step", lambda z, *_: z.copy())
    stable = wavelet.predict(x)
    assert stable.metadata["iterations"] == 8
    assert stable.metadata["path"] == "tolerance"
    monkeypatch.setattr(wavelet, "_step", lambda z, *_: z + 1)
    moving = wavelet.predict(x)
    assert moving.metadata["iterations"] == 12
    assert moving.metadata["path"] == "limit"
    monkeypatch.setattr(wavelet, "_step", lambda z, *_: np.full_like(z, np.nan))
    fallback = wavelet.predict(x)
    assert fallback.metadata["path"] == "nonfinite_start"
    np.testing.assert_array_equal(fallback.mean, axes(x).mean)
    monkeypatch.setattr(harmonic, "spsolve", lambda a, b: b * np.nan)
    failed = wavelet.predict(_input(start="harmonic"))
    assert failed.metadata == {
        "start": "harmonic",
        "path": "solver_axes",
        "reason": "nonfinite",
        "iterations": 0,
    }
    np.testing.assert_array_equal(failed.mean, axes(x).mean)


def test_train_split_and_grid_are_fixed():
    assert len({tuple(p.items()) for p in train.GRID}) == 12
    assert {p["start"] for p in train.GRID} == {"axes", "harmonic"}
    with pytest.raises(ValueError, match="manifest"):
        train.train_cases("old", [])
    with pytest.raises(ValueError, match="fold-zero"):
        train.train_cases(train.MANIFEST, [])


def test_frozen_experiment_uses_only_the_selected_pair():
    cfg = json.loads(Path("configs/wavelet.json").read_text())
    params = cfg["methods"]["wavelet"]["params"]
    assert params in train.GRID
    assert cfg == train.experiment(params)
    files = fingerprint(cfg["methods"]["wavelet"], [0])["files"]
    assert {
        "examples/wavelet.py",
        "examples/harmonic.py",
        "trustfill/reference.py",
        "configs/wavelet-requirements.txt",
    } <= set(files)
