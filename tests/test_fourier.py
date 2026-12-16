"""Known lattices and adversarial sampling patterns for the STEM specialist."""

import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from examples.fourier import predict
from trustfill.adapters import checked_prediction, resolve
from trustfill.api import MASKS, Input
from trustfill.reference import axes


def _lattice(drift=0.0):
    y, x = np.indices((96, 112))
    phase = drift * np.sin(2 * np.pi * y / 39)
    a = 4 * np.cos(2 * np.pi * (0.0813 * y + 0.124 * x) + 0.7 + phase)
    b = 2.5 * np.cos(2 * np.pi * (-0.144 * y + 0.026 * x) - 1.4 - phase)
    return 31 + a + b


def _input(truth, mask, kind="scan_lines", **config):
    image = np.where(mask, np.nan, truth).astype(np.float32)
    image.flags.writeable = mask.flags.writeable = False
    return Input(image, mask, "stem", kind, config, 42)


def test_config_pairs_all_stem_masks_with_axes():
    path = Path(__file__).resolve().parents[1] / "configs/fourier.json"
    config = json.loads(path.read_text())
    assert config["datasets"] == ["stem"]
    assert set(config["masks"]) == set(MASKS)
    methods = config["methods"]
    assert resolve(methods["axes"]["predict"]) is axes
    assert resolve(methods["fourier"]["predict"]) is predict
    assert methods["fourier"]["calibration"] == methods["axes"]["calibration"]


@pytest.mark.parametrize("kind", ["cutoff", "scan_lines"])
def test_off_grid_frequencies_and_phase_survive_missing_rows(kind):
    truth = _lattice()
    rows = np.indices(truth.shape)[0]
    # The second mask produces strong side lobes around both true frequencies.
    mask = rows >= 63 if kind == "cutoff" else np.isin(rows % 7, [0, 1, 5])
    x = _input(truth, mask, kind)
    p = predict(x)
    assert p.metadata["fallback"] is None
    np.testing.assert_allclose(
        p.metadata["frequency_yx"], [[0.0813, 0.124], [-0.144, 0.026]], atol=2e-4
    )
    np.testing.assert_allclose(p.metadata["phase_rad"], [0.7, -1.4], atol=0.04)
    assert np.mean((truth[mask] - p.mean[mask]) ** 2) ** 0.5 < 0.04
    np.testing.assert_array_equal(p.mean[~mask], x.image[~mask])


def test_local_phase_tracks_scan_drift():
    truth = _lattice(drift=0.45)
    mask = np.isin(np.indices(truth.shape)[0] % 7, [0, 1, 5])
    x = _input(truth, mask, max_peaks=2)
    local = predict(x)
    broad = predict(replace(x, config={"max_peaks": 2, "phase_sigma": 48}))
    assert local.metadata["fallback"] is None
    local_error = np.mean((truth[mask] - local.mean[mask]) ** 2)
    broad_error = np.mean((truth[mask] - broad.mean[mask]) ** 2)
    assert local_error < 0.25 * broad_error


@pytest.mark.parametrize("periodic", [True, False])
def test_visible_only_and_repeatable_on_both_paths(periodic):
    rng = np.random.default_rng(413)
    truth = _lattice() if periodic else rng.normal(size=(96, 112))
    x = _input(truth, rng.random(truth.shape) < 0.35, "dropped_pixels")
    sentinel = np.where(x.mask, 1e15, x.image)
    p = predict(x)
    other = predict(replace(x, image=sentinel, seed=73))
    assert (p.metadata["fallback"] is None) == periodic
    assert other.metadata == p.metadata
    json.dumps(p.metadata, allow_nan=False)
    np.testing.assert_array_equal(p.mean, other.mean)
    np.testing.assert_array_equal(p.mean[~x.mask], x.image[~x.mask])
    checked_prediction(x, p)


def test_regular_undersampling_is_ambiguous():
    truth = _lattice()
    mask = np.indices(truth.shape)[0] % 2 == 0
    p = predict(_input(truth, mask))
    assert p.metadata["fallback"] == "sampling_alias"
    assert np.isfinite(p.mean).all()


def test_a_single_orientation_or_a_local_patch_does_not_establish_a_lattice():
    y, x = np.indices((96, 112))
    mask = np.random.default_rng(4).random(y.shape) < 0.2
    arg = 2 * np.pi * (0.0813 * y + 0.124 * x)
    grating = np.cos(arg + 0.7) + 0.9 * np.cos(2 * arg - 1.4)
    patch = np.where((y < 47) & (x < 55), _lattice(), 31)
    for image, reason in [(grating, "collinear"), (patch, "weak_peaks")]:
        p = predict(_input(image, mask, "dropped_pixels"))
        assert p.metadata["fallback"] == reason
        assert np.isfinite(p.mean).all()


def test_degenerate_support():
    mask = np.array([[True, False], [False, True]])
    x = _input(np.array([[0, 3], [7, 0]]), mask)
    sparse = predict(x)
    assert sparse.metadata["fallback"] == "sparse"
    assert np.all((sparse.mean >= 3) & (sparse.mean <= 7))
    constant = predict(_input(np.full(mask.shape, 7), mask))
    assert constant.metadata["fallback"] == "constant"
    np.testing.assert_array_equal(constant.mean, 7)
    with pytest.raises(ValueError, match="visible"):
        predict(_input(x.image, np.ones_like(mask)))


@pytest.mark.parametrize(
    "params",
    [
        {"max_peaks": 1},
        {"phase_sigma": 0},
        {"phase_sigma": "4.0"},
        {"phase_sigma": True},
    ],
)
def test_invalid_fit_parameters(params):
    with pytest.raises(ValueError, match=next(iter(params))):
        predict(_input(_lattice(), np.zeros((96, 112), bool), **params))
