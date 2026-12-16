"""Small synthetic checks for the masked non-local means adapter."""

import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from examples.nlm import predict
from trustfill.adapters import checked_prediction, resolve
from trustfill.api import DATASETS, MASKS, Input
from trustfill.reference import axes


def _input(image, **params):
    return Input(image, np.isnan(image), "stem", "blobs", params, 41)


def _fallback(prediction):
    packed = bytes.fromhex(prediction.metadata["fallback_packbits_hex"])
    bits = np.unpackbits(np.frombuffer(packed, np.uint8), count=prediction.mean.size)
    return bits.reshape(prediction.mean.shape).astype(bool)


def test_distant_repeat_accepts_exact_minimum_then_falls_back():
    patch = np.array([[8, 1, 7], [4, np.nan, 2], [6, 3, 5]], dtype=float)
    image = np.column_stack((patch, np.full(3, np.nan), patch))
    image[1, 5] = 19
    params = {"patch_size": 3, "min_overlap": 8, "local_radius": 1, "extra_shifts": 1}
    x = _input(image, **params)
    p = predict(x)
    assert p.mean[1, 1] == pytest.approx(19)
    assert not _fallback(p)[1, 1]
    # The first ring alone cannot supply the centre. Removing a single
    # source corner leaves seven shared samples even with the long shift.
    nearby = replace(x, config={**params, "extra_shifts": 0})
    assert _fallback(predict(nearby))[1, 1]
    image[0, 4] = np.nan
    x = _input(image, **params)
    p = predict(x)
    assert _fallback(p)[1, 1]
    assert p.mean[1, 1] == axes(x).mean[1, 1]


def test_two_equally_matching_sources_are_averaged():
    tile = np.arange(9, dtype=float).reshape(3, 3)
    gap = np.full(3, np.nan)
    image = np.column_stack((tile, gap, tile, gap, tile))
    image[1, [1, 5, 9]] = [20, np.nan, 40]
    x = _input(image, patch_size=3, min_overlap=8)
    assert predict(x).mean[1, 5] == pytest.approx(30)


def _direct(x, row, col):
    """Slow definition at one hole. Enumerate real coordinates, no padding."""
    observed = x.image[~x.mask]
    points = list(zip(*np.nonzero(~x.mask)))
    scale = observed.std() or 1.0
    values, weights = [], []
    for sy, sx in points:
        dy, dx = sy - row, sx - col
        if max(abs(dy), abs(dx)) > x.config["local_radius"]:
            continue
        all_pairs, patch = [], []
        for y, z in points:
            other = y + dy, z + dx
            if other not in points:
                continue
            delta = (x.image[y, z] - x.image[other]) / scale
            all_pairs.append(delta)
            if max(abs(y - row), abs(z - col)) <= x.config["patch_size"] // 2:
                patch.append(delta)
        if len(patch) < x.config["min_overlap"]:
            continue
        local = (np.mean(np.square(patch)) + np.var(patch)) / 2
        global_mse = np.mean(np.square(all_pairs))
        weights.append(1 / ((local + 1e-7) * (global_mse + 1e-7) ** 3))
        values.append(x.image[sy, sx] + 0.5 * np.mean(patch) * scale)
    return np.average(values, weights=weights) if weights else None


def test_cropped_non_square_patches_match_direct_definition_at_edges_and_inside():
    image = np.random.default_rng(42).normal(size=(7, 9))
    image[::2, ::3] = np.nan
    image[3:5, 5:8] = np.nan
    x = _input(image, patch_size=5, min_overlap=4, local_radius=3, extra_shifts=0)
    p = predict(x)
    fallback = _fallback(p)
    for row, col in zip(*np.nonzero(x.mask)):
        expected = _direct(x, row, col)
        assert fallback[row, col] == (expected is None)
        if expected is not None:
            assert p.mean[row, col] == pytest.approx(expected, abs=1e-12)


@pytest.mark.parametrize("kind", ["lakes", "cutoff"])
def test_masked_payload_is_irrelevant_and_deep_holes_never_propagate(kind):
    image = np.random.default_rng(14).normal(size=(31, 37)).astype(np.float32)
    image[6:25, 8:29] = np.nan
    image.flags.writeable = False
    x = replace(_input(image), mask_kind=kind)
    p = predict(x)
    poisoned = replace(x, image=np.where(x.mask, 1e30, x.image))
    other = predict(poisoned)
    np.testing.assert_array_equal(other.mean, p.mean)
    assert other.metadata == p.metadata
    np.testing.assert_array_equal(p.mean[~x.mask], x.image[~x.mask])
    assert np.isfinite(p.mean).all()
    fallback = _fallback(p)
    assert fallback[15, 18] and not fallback[6, 8]
    assert not fallback[~x.mask].any()
    assert p.metadata["fallback_pixels"] == fallback.sum()
    assert p.metadata["nlm_pixels"] == x.mask.sum() - fallback.sum()
    np.testing.assert_array_equal(p.mean[fallback], axes(x).mean[fallback])


def test_experiment_uses_all_groups_and_handles_constant_scans():
    config = json.loads(Path("configs/nlm.json").read_text())
    assert set(config["datasets"]) == set(DATASETS)
    assert set(config["masks"]) == set(MASKS)
    assert resolve(config["methods"]["axes"]["predict"]) is axes
    method = config["methods"]["nlm"]
    image = np.full((17, 15), 3.5e-11, dtype=np.float32)
    image[::3, 2::3] = np.nan
    x = _input(image, **method["params"])
    p = checked_prediction(x, resolve(method["predict"])(x))
    np.testing.assert_array_equal(p.mean, np.full_like(image, image[0, 0]))
    assert p.metadata["nlm_pixels"] == x.mask.sum()
    json.dumps(p.metadata, allow_nan=False)


def test_no_source_and_no_observations():
    image = np.full((5, 6), np.nan)
    with pytest.raises(ValueError, match="visible"):
        predict(_input(image))
    image[0, 0] = 7
    p = predict(_input(image))
    np.testing.assert_array_equal(p.mean, 7)
    np.testing.assert_array_equal(_fallback(p), np.isnan(image))


@pytest.mark.parametrize(
    "params",
    [
        {"patch_size": 4},
        {"min_overlap": 0},
        {"patch_size": 3, "min_overlap": 9},
        {"local_radius": 0},
        {"search_radius": 2},
        {"extra_shifts": -1},
        {"min_overlap": 2.5},
    ],
)
def test_invalid_parameters(params):
    with pytest.raises(ValueError):
        predict(_input(np.ones((4, 5)), **params))
