"""Small synthetic checks for the dlblend weights and depth regions (#32)."""

from types import SimpleNamespace

import numpy as np
import pytest

from research import dlblend_compare as compare
from research import dlblend_weights as weights
from trustfill.api import MASKS


def calibration_cases(count, rng):
    kinds = ("lakes", "blobs")
    return [
        SimpleNamespace(dataset=("kpfm", "stem")[i % 2], mask_kind=kinds[(i // 2) % 2], image_id=f"im{i % 5}")
        for i in range(count)
    ]


def member_errors(count, members, pixels, rng):
    """Per-case member errors with different scales, so the fit has a clear optimum."""
    scale = np.linspace(0.5, 2.0, members)[:, None]
    return [rng.normal(size=(members, pixels)) * scale for _ in range(count)]


def assert_simplex(values):
    values = np.asarray(values)
    assert np.all(values >= 0)
    assert values.sum(axis=-1) == pytest.approx(np.ones(values.shape[:-1]))


def test_compare_fit_is_nonnegative_sums_to_one_and_respects_active_members():
    rng = np.random.default_rng(32)
    cases = calibration_cases(24, rng)
    grams = np.stack([e @ e.T / e.shape[1] for e in member_errors(24, len(compare.MEMBERS), 200, rng)])
    for active in compare.FITTED.values():
        found = compare.fit_weights(cases, grams, active)
        assert found.shape == (len(compare.MEMBERS),)
        assert_simplex(found)
        inactive = [i for i in range(len(compare.MEMBERS)) if i not in active]
        assert np.all(found[inactive] == 0)


@pytest.mark.parametrize("regional", [False, True])
def test_mask_and_depth_fit_rows_are_nonnegative_and_sum_to_one(regional):
    rng = np.random.default_rng(109)
    members, count, pixels = len(compare.MEMBERS), 16, 150
    cases = calibration_cases(count, rng)
    grams = []
    for errors in member_errors(count, members, pixels, rng):
        membership = rng.dirichlet(np.ones(weights.REGIONS), size=pixels).T
        split = (membership[:, None, :] * errors[None, :, :]).reshape(-1, pixels)
        grams.append(split @ split.T / pixels)
    anchor = np.full((weights.REGIONS, members), 1 / members)
    found = weights.fit(cases, np.stack(grams), anchor, regional)
    assert found.shape == (weights.REGIONS, members)
    assert_simplex(found)
    if not regional:
        assert np.all(found == found[0])


def test_variants_return_simplex_weights_for_every_mask_kind():
    rng = np.random.default_rng(7)
    members, pixels = len(compare.MEMBERS), 80
    cases = [
        SimpleNamespace(dataset="kpfm", mask_kind=kind, image_id=f"im{i}") for kind in MASKS for i in range(3)
    ]
    grams = []
    for errors in member_errors(len(cases), members, pixels, rng):
        split = np.tile(errors / np.sqrt(weights.REGIONS), (weights.REGIONS, 1))
        grams.append(split @ split.T / pixels)
    found = weights.fit_variants(cases, np.stack(grams))
    assert set(found) == set(weights.VARIANTS)
    for by_mask in found.values():
        assert set(by_mask) == set(MASKS)
        for value in by_mask.values():
            assert_simplex(value)


@pytest.mark.parametrize("mask_kind", ["lakes", "cutoff"])
def test_depth_membership_sums_to_one_everywhere(mask_kind):
    mask = np.zeros((70, 90), bool)
    mask[10:60, 20:75] = True
    mask[0, :] = True
    membership = weights.depth_membership(mask, mask_kind)
    assert membership.shape == (weights.REGIONS, *mask.shape)
    assert np.all(membership >= 0)
    assert membership.sum(axis=0) == pytest.approx(np.ones(mask.shape))
    assert np.all(membership[0][~mask] == 1)
    assert membership[2][35, 47] > 0
