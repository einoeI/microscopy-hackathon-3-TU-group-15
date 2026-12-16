"""The inner checks must not reveal H, even indirectly through normalization."""

import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from examples import fourier, selfweight
from examples.equal import Candidate, load_candidates, run_candidates
from research.selfweight_train import choose, report
from trustfill.adapters import checked_prediction
from trustfill.api import MASKS, Case, Input, Prediction
from trustfill.runner import validate
from trustfill.storage import fingerprint


def _input(kind="cutoff"):
    rng = np.random.default_rng(42)
    image = rng.normal(size=(64, 71)).astype(np.float32)
    image[50:] = np.nan
    image[1:12, 4:8] = np.nan
    return Input(image, np.isnan(image), "stem", kind, {}, 123)


def _config(**kwargs):
    params = {
        "candidates": dict.fromkeys(["median", "axes"], "configs/experiment.json"),
        "rule": "mix",
        "checks": 3,
        "ridge": 0.02,
    }
    return params | kwargs


@pytest.mark.parametrize("kind", MASKS)
def test_unique_visible_checks_match_geometry(kind):
    x = _input(kind)
    masks = list(selfweight.inner_masks(x, 3))
    assert len({m.tobytes() for m in masks}) == 3
    np.testing.assert_array_equal(masks[:2], list(selfweight.inner_masks(x, 2)))
    for index, inner in enumerate(masks):
        assert not (inner & x.mask).any()
        assert 0 < inner.sum() < (~x.mask).sum()
        if kind == "cutoff":
            start = [35, 40, 30][index]
            assert not inner[:start].any()
            np.testing.assert_array_equal(inner[start:], ~x.mask[start:])
        elif kind == "scan_lines":
            rows = inner.any(axis=1)
            assert rows.sum() == 25
            np.testing.assert_array_equal(inner[rows], ~x.mask[rows])
        elif kind == "dropped_pixels":
            assert inner.sum() == round(0.3 * (~x.mask).sum())


@pytest.mark.parametrize("rule", ["hard", "mix"])
def test_inner_errors_only_on_i_and_restore_visible_before_final(monkeypatch, rule):
    x = _input()
    # Values under the input mask are deliberately finite poison.
    x = replace(x, image=np.where(x.mask, 1e20, x.image))
    original = x.image.copy()
    checks = list(selfweight.inner_masks(x, 3))
    calls = []

    def spy(child):
        name = child.config["name"]
        assert not child.image.flags.writeable and not child.mask.flags.writeable
        np.testing.assert_array_equal(np.isnan(child.image), child.mask)
        assert child.mask[x.mask].all()
        inner = child.mask & ~x.mask
        observed = x.image[~child.mask]
        np.testing.assert_array_equal(child.image[~child.mask], observed)
        calls.append((name, inner))
        prediction = np.full(x.image.shape, 7 if name == "a" else 9, dtype=float)
        if inner.any():
            # Deliberately favor b on H, and a on I. Only I may affect the fit.
            prediction[x.mask] = 1e15 if name == "a" else 0
            prediction[inner] = observed.mean() + (0 if name == "a" else 2)
        return Prediction(prediction)

    members = {n: Candidate(spy, {"name": n}, ("stem",), ("cutoff",)) for n in "ba"}
    monkeypatch.setattr(selfweight, "load_candidates", lambda _: members)
    result = selfweight.build(_config(rule=rule))(x)
    expected = []
    for i, inner in enumerate(checks):
        for j, name in enumerate("ab"):
            actual, seen = calls[i * 2 + j]
            assert actual == name
            np.testing.assert_array_equal(seen, inner)
        visible = x.image[~(x.mask | inner)]
        error = (
            visible.mean() + np.array([[0], [2]]) - x.image[inner].astype(float)
        ) / np.ptp(visible.astype(float))
        expected.append(error @ error.T / inner.sum())
    np.testing.assert_allclose(
        result.metadata["gram"], np.mean(expected, axis=0), rtol=1e-6
    )
    w = result.metadata["weights"]
    assert w["a"] > w["b"] and sum(w.values()) == pytest.approx(1)
    if rule == "hard":
        assert w["a"] == 1
    assert {name for name, _ in calls[6:]} == {n for n in w if w[n] > 0}
    assert all(not m.any() for _, m in calls[6:])
    np.testing.assert_allclose(result.mean[x.mask], 7 * w["a"] + 9 * w["b"])
    np.testing.assert_array_equal(result.mean[~x.mask], original[~x.mask])
    np.testing.assert_array_equal(x.image, original)


def test_simplex_ridge_and_error_cross_terms():
    # Opposite residuals -1 and 2. Derivative yields w0 = (6+2.5r)/(9+5r).
    gram = np.array([[1.0, -2.0], [-2.0, 4.0]])
    for ridge in (0.005, 0.5):
        w = selfweight.weights(gram, "mix", ridge)
        assert w[0] == pytest.approx((6 + 2.5 * ridge) / (9 + 5 * ridge))
        np.testing.assert_allclose(selfweight.weights(gram * 1e-20, "mix", ridge), w)
    boundary = np.array([[1.0, 2.0], [2.0, 4.0]])
    np.testing.assert_array_equal(selfweight.weights(boundary, "mix", 0.01), [1, 0])
    np.testing.assert_array_equal(
        selfweight.weights(np.ones((3, 3)), "hard", 0.1), [1, 0, 0]
    )
    np.testing.assert_allclose(selfweight.weights(np.ones((3, 3)), "mix", 0.1), 1 / 3)
    costs = np.array([1.0, 2.0, 3.0])
    expected = 1 / (costs + 0.2)
    np.testing.assert_allclose(
        selfweight.weights(np.diag(costs), "mix", 0.1),
        expected / expected.sum(),
        atol=1e-6,
    )


def test_too_little_context_and_ties_are_explicit():
    x = _input()
    mask = np.ones_like(x.mask)
    with pytest.raises(ValueError, match="visible"):
        selfweight.build(_config())(replace(x, mask=mask))
    mask[0, :3] = False  # one measured row cannot simulate an earlier stop
    x = replace(x, mask=mask, image=np.where(mask, np.nan, x.image))
    for rule, expected in [
        ("hard", {"axes": 1, "median": 0}),
        ("mix", {"axes": 0.5, "median": 0.5}),
    ]:
        p = selfweight.build(_config(rule=rule))(x)
        assert p.metadata["checks"] == [] and p.metadata["weights"] == expected
        assert np.isfinite(p.mean).all()
    constant = replace(_input(), image=np.ones_like(mask, dtype=float))
    assert (selfweight.smooth(constant).mean == 1).all()


@pytest.mark.parametrize(
    "bad",
    [
        {"ridge": np.nan},
        {"ridge": float("inf")},
        {"ridge": -1},
        {"ridge": 0},
        {"ridge": True},
        {"rule": "unknown"},
        {"checks": 0},
        {"checks": 6},
        {"checks": True},
    ],
)
def test_invalid_config(bad):
    with pytest.raises(ValueError):
        selfweight.build(_config(**bad))


def test_smoothing_matches_forced_fourier_fallback(monkeypatch):
    x = _input()
    monkeypatch.setattr(fourier, "_peaks", lambda *args: ([], "weak_peaks"))
    expected = fourier.predict(x).mean
    np.testing.assert_array_equal(selfweight.smooth(x).mean, expected)
    poisoned = replace(x, image=np.where(x.mask, 1e30, x.image))
    np.testing.assert_array_equal(selfweight.smooth(poisoned).mean, expected)


@pytest.mark.parametrize("suffix", ["", "_all"])
def test_identical_candidates_and_declared_sources(suffix):
    cfg = json.loads(Path(f"configs/selfweight{suffix}.json").read_text())
    validate(cfg)
    methods = cfg["methods"]
    ref = json.loads(Path(f"configs/equal{suffix}.json").read_text())["methods"]
    equal = "equal_axes" if suffix else "equal"
    mix = "selfweight_axes" if suffix else "selfweight"
    hard = mix + "_hard"
    assert methods[equal] == ref[equal]
    assert set(cfg["masks"]) == set(MASKS)
    assert all(m["calibration"] == "constant" for m in methods.values())
    params = methods[mix]["params"]
    assert params["rule"] == "mix"
    assert methods[hard]["params"] == params | {"rule": "hard"}
    paths = methods[equal]["params"]["candidates"]
    assert params["candidates"] == paths
    x = _input("lakes")
    members = load_candidates(paths)
    predicted = run_candidates(members, x)
    for name in (mix, hard):
        method = methods[name]
        for n, file in paths.items():
            entry = methods["nlm_constant" if n == "nlm" else n]
            assert entry == ref["nlm_constant" if n == "nlm" else n]
            assert file in method["sources"]
            assert (
                fingerprint(entry, [0])["files"].items()
                <= fingerprint(method, [0])["files"].items()
            )
        call = selfweight.build(method["params"])
        p = call(x)
        assert len(p.metadata["checks"]) == params["checks"]
        w = p.metadata["weights"]
        assert min(w.values()) >= 0 and sum(w.values()) == pytest.approx(1)
        expected = sum(w[n] * pred.mean.astype(float) for n, pred in predicted.items())
        np.testing.assert_array_equal(
            checked_prediction(x, p).mean, expected.astype(np.float32)
        )
        poisoned = call(replace(x, image=np.where(x.mask, -1e15, x.image)))
        assert poisoned.metadata == p.metadata
        np.testing.assert_array_equal(poisoned.mean, p.mean)


def test_only_train_labels_and_cost_tiebreak():
    x = _input("dropped_pixels")
    h = np.zeros_like(x.mask)
    h[4:9, 12:15] = True
    c = Case("train", x.dataset, "i", "g", 2, x.mask_kind, 0, 7, x.image, h)
    result = report([c, replace(c, fold=0, truth=None), replace(c, fold=1, truth=None)])
    for panel in ("stem", "all"):
        assert result[panel]["train_cases"] == 1
        assert len(result[panel]["grid"]) == 12
    grid = [
        {"nrmse": loss, "checks": i + 1} for i, loss in enumerate([1.002, 1.0009, 1])
    ]
    assert choose(grid) == grid[1]
