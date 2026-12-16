"""Contract and failure cases for the training-free PatchMatch adapter."""

import json
from base64 import b64decode
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from examples import patch
from trustfill.adapters import checked_prediction
from trustfill.api import DATASETS, MASKS, Input
from trustfill.reference import axes


def _input(image, mask, *, kind="lakes", seed=17, config=None):
    observed = np.where(mask, np.nan, image)
    observed.flags.writeable = mask.flags.writeable = False
    return Input(observed, mask, "stem", kind, config or {}, seed)


def _fallback(x, p):
    bitmap = np.frombuffer(b64decode(p.metadata["fallback_bits"]), dtype=np.uint8)
    fallback = np.zeros_like(x.mask)
    fallback[x.mask] = np.unpackbits(bitmap, count=x.mask.sum())
    assert fallback.sum() == p.metadata["fallback"]
    assert x.mask.sum() - fallback.sum() == p.metadata["voted"]
    return fallback


def test_seeded_search_ignores_hidden_payload_and_preserves_input():
    rng = np.random.default_rng(42)
    image = rng.normal(size=(49, 53))
    mask = rng.random(image.shape) < 0.3
    x = _input(image, mask)
    original = x.image.copy()
    p = patch.predict(x)
    different = patch.predict(replace(x, seed=18))
    poisoned = replace(x, image=np.where(mask, 1e30, image))
    repeat = patch.predict(poisoned)
    assert p.metadata == repeat.metadata
    assert p.metadata["matches"] > 0
    assert p.metadata["voted"] > 0
    assert not np.array_equal(p.mean, different.mean)
    np.testing.assert_array_equal(p.mean, repeat.mean)
    np.testing.assert_array_equal(x.image, original)
    np.testing.assert_array_equal(p.mean[~mask], image[~mask])
    assert np.isfinite(checked_prediction(x, p).mean).all()
    json.dumps(p.metadata, allow_nan=False)


def test_periodic_exemplars_restore_a_hole_beyond_axis_interpolation():
    tile = np.random.default_rng(51).normal(size=(6, 6))
    image = np.tile(tile, (16, 16))
    mask = np.zeros_like(image, dtype=bool)
    mask[35:48, 35:48] = True
    x = _input(image, mask, seed=45)
    p = patch.predict(x)
    assert not _fallback(x, p).any()
    assert np.mean((axes(x).mean[mask] - image[mask]) ** 2) > 0.1
    np.testing.assert_allclose(p.mean[mask], image[mask], atol=1e-3)


def test_matches_use_only_shared_support_and_offer_real_measurements():
    rng = np.random.default_rng(33)
    values = rng.random((30, 42), dtype=np.float32)
    mask = rng.random(values.shape) < 0.45
    field = patch._search(values, mask, 4, 3, 2, rng)
    assert len(field.target) > 20
    # Compute support directly, independently of the padded window views.
    offsets = np.mgrid[-4:5, -4:5].reshape(2, -1).T
    for target, source, bias in zip(
        field.target, field.source, field.bias, strict=True
    ):
        t, s = target + offsets, source + offsets
        inside = ((t >= 0) & (t < mask.shape) & (s >= 0) & (s < mask.shape)).all(axis=1)
        ti, si = tuple(t[inside].T), tuple(s[inside].T)
        both = ~mask[ti] & ~mask[si]
        assert both.sum() >= 12
        assert (mask[ti] & ~mask[si]).any()
        assert bias == pytest.approx((values[ti] - values[si])[both].mean(), abs=1e-6)


@pytest.mark.parametrize("kind", ["lakes", "cutoff"])
def test_deep_hole_uses_axes_only_where_no_donor_can_vote(kind):
    image = np.arange(70 * 60, dtype=float).reshape(70, 60)
    mask = np.zeros_like(image, dtype=bool)
    mask[27:] = True
    x = _input(image, mask, kind=kind)
    p = patch.predict(x)
    fallback = _fallback(x, p)
    assert fallback[-1].all() and not fallback[27].all()
    np.testing.assert_array_equal(p.mean[fallback], axes(x).mean[fallback])


def test_insufficient_support_no_gaps_and_no_measurements():
    image = np.arange(15.0).reshape(3, 5)
    mask = np.ones_like(image, dtype=bool)
    mask[0, 0] = False
    x = _input(image, mask)
    p = patch.predict(x)
    assert _fallback(x, p).sum() == 14
    np.testing.assert_array_equal(p.mean, axes(x).mean)
    complete = _input(image, np.zeros_like(mask))
    np.testing.assert_array_equal(patch.predict(complete).mean, image)
    with pytest.raises(ValueError, match="visible"):
        patch.predict(_input(image, np.ones_like(mask)))


def test_experiment_covers_all_groups_and_keeps_constant_scale():
    experiment = json.loads(Path("configs/patch.json").read_text())
    assert set(experiment["datasets"]) == set(DATASETS)
    assert set(experiment["masks"]) == set(MASKS)
    methods = experiment["methods"]
    assert methods["axes"]["predict"] == "trustfill.reference:axes"
    assert methods["patch"]["predict"] == "examples.patch:predict"
    assert (
        methods["axes"]["calibration"] == methods["patch"]["calibration"] == "constant"
    )


def test_missing_donor_and_unsupported_neighbors_do_not_supply_values():
    image = np.arange(49, dtype=np.float32).reshape(7, 7)
    mask = np.zeros_like(image, dtype=bool)
    mask[1, 1] = True
    mask[5, 5:7] = True
    field = patch._Matches(
        np.array([[5, 5]]), np.array([[1, 1]]), np.array([0.25]), np.array([0.0])
    )
    votes, confidence, filled = patch._vote(image, mask, field, 1)
    assert not filled[5, 5] and filled[5, 6]
    assert votes[5, 6] == pytest.approx(image[1, 2] + 0.25)
    assert confidence[5, 6] == pytest.approx(1.0)
    # Unknown pixels with no vote cannot anchor their neighbors to zero, axes,
    # or a value left behind by a previous calculation.
    votes[~filled] = 100.0
    votes[5, 6] = 1.0
    blended = patch._blend(
        np.ones_like(image), mask, votes, confidence * 0.1, filled, 5
    )
    assert blended[5, 6] == pytest.approx(1.0)


@pytest.mark.parametrize("level", [0.0, -2.0, 7.0e-11])
def test_constant_scans_keep_their_units(level):
    image = np.full((33, 37), level)
    mask = np.zeros_like(image, dtype=bool)
    mask[8:24] = True
    x = _input(image, mask)
    np.testing.assert_array_equal(patch.predict(x).mean, image)


@pytest.mark.parametrize(
    "name,bad",
    [("iterations", 0), ("stride", False), ("radius", 1.5), ("blend_steps", -1)],
)
def test_invalid_search_parameters_fail_clearly(name, bad):
    mask = np.zeros((3, 5), dtype=bool)
    with pytest.raises(ValueError, match="positive integers"):
        patch.predict(_input(np.ones(mask.shape), mask, config={name: bad}))


def test_propagation_supplies_a_match_without_a_second_random_hit():
    class OneHit:
        def integers(self, low, high=None, size=None):
            if high is None:
                # The second global proposal points to its own masked position.
                return np.array([[0, 12], [0, 8]])
            return np.zeros(size, dtype=int)

    image = np.tile(np.arange(40, dtype=np.float32).reshape(5, 8), (1, 3))
    mask = np.zeros_like(image, dtype=bool)
    mask[1, [4, 8]] = True
    field = patch._search(image, mask, 2, 4, 1, OneHit())
    np.testing.assert_array_equal(field.target, [[0, 4], [0, 8]])
    np.testing.assert_array_equal(field.source, [[0, 12], [0, 16]])
    np.testing.assert_array_equal(field.cost, [0.0, 0.0])


def test_diagnostics_separate_seams_and_interior_and_skip_original_holes():
    from research.patch_report import _edges
    from trustfill.api import Case

    truth = np.zeros((3, 5))
    truth[0, 1] = np.nan
    holdout = np.zeros_like(truth, dtype=bool)
    holdout[1, 1:3] = True
    case = Case("sample", "stem", "s", "g", 0, "blobs", 0, 1, truth, holdout)
    mean = np.zeros_like(truth)
    mean[1, 1:3] = [1, 3]
    edges = list(_edges(case, holdout, [(mean, None), (truth, None)], 10))
    assert sum(n for kind, n, _ in edges if kind == "seam") == 5
    assert sum(n for kind, n, _ in edges if kind == "interior") == 1
    assert sum(e[1] for k, _, e in edges if k == "seam") == 5
    np.testing.assert_allclose(sum(e[0] for k, _, e in edges if k == "seam"), [1.1, 0])
    np.testing.assert_allclose(
        sum(e[0] for k, _, e in edges if k == "interior"), [0.2, 0]
    )


def test_diagnostics_reject_misaligned_fallback_counts():
    from research.patch_report import fallback_map

    image = np.ones((30, 45))
    mask = np.zeros_like(image, dtype=bool)
    mask[5:] = True
    x = _input(image, mask)
    p = patch.predict(x)
    np.testing.assert_array_equal(fallback_map(mask, p.metadata), _fallback(x, p))
    with pytest.raises(ValueError, match="counts"):
        fallback_map(mask, {**p.metadata, "fallback": -1})
    with pytest.raises(ValueError, match="length"):
        fallback_map(mask, {**p.metadata, "fallback_bits": ""})


def test_edge_example_excludes_contrast_explained_by_either_control():
    from research.patch_report import _edges
    from trustfill.api import Case

    truth = np.zeros((3, 5))
    holdout = np.zeros_like(truth, dtype=bool)
    holdout[1, 0:4] = True
    case = Case("sample", "stem", "s", "g", 0, "blobs", 0, 1, truth, holdout)
    candidate, smooth, support = (truth.copy() for _ in range(3))
    candidate[1, :4] = [0, 4, 7, 9]
    smooth[1, :4] = [0, 4, 4, 4]
    support[1, :4] = [0, 0, 3, 3]
    predictions = [(candidate, None), (truth, None)]
    edges = list(_edges(case, holdout, predictions, 10, [smooth, support]))
    selected = {k: pos for k, _, pos in edges if k in ("example", "vs_controls")}
    assert selected == {"example": ((1, 0), 1), "vs_controls": ((1, 2), 1)}


def _params():
    return json.loads(Path("configs/patch.json").read_text())["methods"]["patch"][
        "params"
    ]


@pytest.mark.parametrize("cost", [1e-4, 1e-3, 1e-2])
def test_realistic_costs_leave_little_of_the_original_vote_after_smoothing(cost):
    from research.patch_train import relative_binding

    # A single gap surrounded by four observed 0.25s has a closed-form update.
    values = np.full((7, 7), 0.25)
    values[1, 1] = 0.75
    mask = np.zeros_like(values, dtype=bool)
    mask[5, 5] = True
    field = patch._Matches(
        np.array([[5, 5]]), np.array([[1, 1]]), np.array([0.0]), np.array([cost])
    )
    votes, binding, domain = patch._vote(values, mask, field, 1)
    assert votes[5, 5] == pytest.approx(0.75)
    original = 1e-6 / (cost + 1e-6)
    assert binding[5, 5] == pytest.approx(original)
    assert original < 0.01
    relative = relative_binding(binding, domain)
    assert relative[5, 5] == pytest.approx(1 / 17)
    assert not relative[~domain].any()
    for weights, expected in ((binding, original), (relative, 1 / 17)):
        out = patch._blend(values, mask, votes, weights, domain, 96)
        assert out[5, 5] == pytest.approx(0.25 + 0.5 * expected)


def test_pure_control_is_axes_then_96_updates_without_search(monkeypatch):
    from examples import patch_control

    def unexpected(*args, **kwargs):
        pytest.fail("the smoothing-only control must never request patch data")

    monkeypatch.setattr(patch, "_search", unexpected)
    monkeypatch.setattr(patch, "_vote", unexpected)
    image = np.random.default_rng(128).normal(size=(32, 29))
    mask = np.zeros_like(image, dtype=bool)
    mask[8:, :] = True
    x = _input(image, mask, kind="cutoff")
    ref = axes(x).mean.copy()
    for _ in range(96):
        z = np.pad(ref, 1, mode="edge")
        neighbor = (z[:-2, 1:-1] + z[2:, 1:-1] + z[1:-1, :-2] + z[1:-1, 2:]) / 4
        ref[mask] = neighbor[mask]
    actual = patch_control.smooth(x).mean
    np.testing.assert_allclose(actual, ref, rtol=1e-12, atol=1e-14)
    np.testing.assert_array_equal(actual[~mask], image[~mask])
    poisoned = replace(x, image=np.where(mask, -1e20, image), seed=1)
    np.testing.assert_array_equal(actual, patch_control.smooth(poisoned).mean)


def test_matched_control_keeps_domain_but_discards_votes_and_binding():
    from examples import patch_control
    from research.patch_train import compare

    image = np.random.default_rng(21).normal(size=(50, 37))
    mask = np.zeros_like(image, dtype=bool)
    mask[15:, :] = True
    x = _input(image, mask, config=_params())
    p = patch.predict(x)
    fallback = _fallback(x, p)
    assert fallback.any() and (mask & ~fallback).any()
    initial = axes(x).mean
    expected = patch_control.smooth_on(x, initial, mask & ~fallback, 96)
    supported = patch_control.support(x)
    np.testing.assert_array_equal(supported.mean, expected)
    np.testing.assert_array_equal(supported.mean[fallback], initial[fallback])
    assert supported.metadata["domain_pixels"] == p.metadata["voted"]
    means, _, _, _ = compare(x)
    np.testing.assert_array_equal(means["patch_support"], expected)
    np.testing.assert_array_equal(means["patch_smooth"], patch_control.smooth(x).mean)
    np.testing.assert_array_equal(means["patch"], p.mean)
    np.testing.assert_array_equal(means["relative"][fallback], initial[fallback])
    assert not np.array_equal(expected, p.mean)


def test_distance_changes_only_calibration_for_all_controls():
    methods = json.loads(Path("configs/patch.json").read_text())["methods"]
    for name in ("axes", "patch", "patch_smooth", "patch_support"):
        assert methods[name]["calibration"] == "constant"
        assert methods[f"{name}_distance"] == {
            **methods[name],
            "calibration": "distance",
        }
    assert methods["patch_support"]["params"] == methods["patch"]["params"]
    assert methods["patch_smooth"]["params"] == {"blend_steps": 96}


def test_gain_splits_use_signed_differences_and_group_weights():
    from research.patch_report import _contributions

    # Pure smoothing can outperform the complete method. The STEM contribution
    # belongs to the Cutoff subtotal, it is not an extra term in the ablation.
    paths = {
        "all/all": {
            "groups": 30,
            "axes": [0.20, 0.12],
            "patch_smooth": [0.08, 0.10],
            "patch_support": [0.11, 0.09],
            "patch": [0.10, 0.12],
        },
        "cutoff/all": {"groups": 5, "axes": [0.40, 0.30], "patch": [0.10, 0.25]},
        "stem_cutoff/all": {"groups": 1, "axes": [0.90, 0.80], "patch": [0.30, 0.20]},
    }
    result = _contributions(paths)
    assert result["gain"] == pytest.approx(0.10)
    assert result["fractions"] == pytest.approx(
        {
            "smoothing": 1.2,
            "domain": -0.3,
            "patch_values": 0.1,
            "cutoff": 0.5,
            "stem_cutoff": 0.2,
        }
    )
    assert set(_contributions(paths, 1)["fractions"].values()) == {None}
