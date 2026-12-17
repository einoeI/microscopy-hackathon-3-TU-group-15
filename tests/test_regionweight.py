"""Contract tests for the shared #76 kernels and the live adapter."""

from dataclasses import replace

import numpy as np
import pytest

from examples import (
    equal,
    selfweight,
)
from examples import (
    regionweight as rw,
)
from examples import (
    regionweight_probes as checks,
)
from trustfill.adapters import checked_prediction
from trustfill.api import DATASETS, MASKS, Input, Prediction
from trustfill.storage import checksum, digest, encode, save_json


def sample(kind="cutoff"):
    rng = np.random.default_rng(16)
    image = rng.normal(size=(64, 64)).astype(np.float32)
    mask = np.zeros_like(image, dtype=bool)
    mask[38:] = True
    mask[:12, 14:31] = True
    return Input(np.where(mask, np.nan, image), mask, "kpfm", kind, {}, 17)


def fake_members():
    def predict(x):
        assert np.isnan(x.image[x.mask]).all()
        return Prediction(np.where(x.mask, x.config["value"], x.image))

    return {
        n: equal.Candidate(predict, {"value": v}, DATASETS, MASKS)
        for n, v in zip(("first", "last"), (-1.0, 0.75), strict=True)
    }


def prior():
    return {
        "cell": [0.6, 0.4],
        "regions": [[0.4, 0.6], [0.2, 0.8], [0.1, 0.9]],
        "route": "cell",
        "routes": ["region"] * 3,
    }


def evidence():
    return rw.Evidence(
        np.diag([1.0, 3.0]),
        (np.diag([2.0, 1.0]),) * 3,
        np.array([64.0, 63.99, 70.0]),
        198,
        10.0,
        "lakes",
    )


@pytest.mark.parametrize("kind", MASKS)
def test_partition_of_unity_and_continuity(kind):
    centres = rw.centres(kind)
    assert np.array_equal(rw.membership(kind, 3, centres), np.eye(3))
    midpoints = np.expm1((np.log1p(centres[:-1]) + np.log1p(centres[1:])) / 2)
    d = np.r_[0.0, centres, midpoints, 800.0]
    spread = np.linspace(0, 2, len(d))
    for k in (1, 3, 6):
        w = rw.membership(kind, k, d, spread, 1)
        assert np.all(w >= 0)
        np.testing.assert_allclose(w.sum(axis=0), 1)
        # Probe either side of every crossover and knot with fixed candidate values.
        d = np.r_[centres, midpoints]
        spread = np.linspace(0, 2, len(d))
        a = rw.membership(kind, k, d - 1e-8, spread, 1)
        b = rw.membership(kind, k, d + 1e-8, spread, 1)
        np.testing.assert_allclose(a, b, atol=3e-8)
    np.testing.assert_allclose(
        rw.membership(kind, 6, centres, np.ones(3), 1)[:3], np.eye(3) / 2
    )


def test_cutoff_tracks_last_measured_row_and_inner_masks_are_fresh():
    x = sample()
    np.testing.assert_array_equal(
        rw.depth(x, x.mask), np.maximum(0, np.where(x.mask)[0] - 37)
    )
    seen = []
    for inner, child in checks.probe_inputs(x):
        assert not np.any(inner & x.mask)
        assert np.array_equal(child.mask, x.mask | inner)
        assert np.isnan(child.image[child.mask]).all()
        assert rw.depth(child, inner).max() > rw.depth(x, inner).max()
        seen.append(inner)
    assert len(seen) == 2 and not np.array_equal(*seen)


@pytest.mark.parametrize("kind", ("cutoff", "dropped_pixels", "scan_lines", "blobs"))
def test_l1_matches_strongweight_rule_on_fresh_masks(kind):
    x = sample(kind)
    members = fake_members()
    matrices, _ = selfweight.probe(members, x, 2)
    expected = selfweight.weights(np.mean(matrices, axis=0), "mix", 0.02)
    p = checked_prediction(x, rw.baseline(x, members))
    np.testing.assert_array_equal(p.metadata["weights"][0], expected)
    assert np.all(p.mean[x.mask] == np.float32(expected @ [-1.0, 0.75]))
    assert p.mean[~x.mask].tobytes() == x.image[~x.mask].tobytes()


@pytest.mark.parametrize("rule", ("self", "both", "learned"))
def test_hidden_values_do_not_affect_outputs_or_cache(rule):
    x = sample("lakes")
    altered = replace(x, image=np.where(x.mask, 1e6, x.image))
    members = fake_members()
    policy = {"rule": rule, "level": 3, "ridge": rw.RIDGE}

    def invoke(z):
        raw = checks.probe(z, members)
        means = {n: p.mean for n, p in equal.run_candidates(members, z).items()}
        return rw.predict_from(z, list(members), prior(), policy, means, raw)

    p, field = invoke(x)
    q, other = invoke(altered)
    assert checks.identity(x) == checks.identity(altered)
    assert checks.identity(x) != checks.identity(replace(x, seed=x.seed + 1))
    np.testing.assert_array_equal(p.mean, q.mean)
    np.testing.assert_array_equal(field, other)
    assert (field >= 0).all() and (field <= 1).all()
    np.testing.assert_allclose(field.sum(axis=0), 1)
    assert np.array_equal(p.mean[~x.mask], x.image[~x.mask])
    assert p.mean[x.mask].min() >= -1 and p.mean[x.mask].max() <= 0.75


def test_exact_support_threshold_and_depth_fallback():
    stats = evidence()
    cell = prior()
    w, paths = rw.weights_for(stats, {"rule": "both", "level": 3, "ridge": 0.02}, cell)
    assert paths == ["fit", "few", "deep"]
    np.testing.assert_array_equal(w[1:], cell["regions"][1:])
    assert not np.allclose(w[0], cell["regions"][0])
    w, _ = rw.weights_for(stats, {"rule": "self", "level": 3, "ridge": 0.02}, cell)
    l1, _ = rw.weights_for(stats, {"rule": "self", "level": 1, "ridge": 0.02}, cell)
    np.testing.assert_allclose(w[1:], np.repeat(l1, 2, axis=0))
    zero = replace(stats, total=0, maximum=0, pixels=np.zeros(3))
    w, _ = rw.weights_for(zero, {"rule": "self", "level": 3, "ridge": 0.02}, cell)
    np.testing.assert_allclose(w, 0.5)
    w, _ = rw.weights_for(zero, {"rule": "both", "level": 3, "ridge": 0.02}, cell)
    np.testing.assert_allclose(w, cell["regions"])


def test_ridge_towards_nonuniform_anchor_and_scale_invariance():
    g = np.diag([1.0, 4.0])
    anchor = np.array([0.15, 0.85])
    for ridge in (0.02, 0.2):
        w = rw.anchored(g, anchor, ridge)
        # Direct derivative on the two-member simplex.
        expected = (4 / 2.5 + 2 * ridge * anchor[0]) / (5 / 2.5 + 2 * ridge)
        assert w[0] == pytest.approx(expected, abs=1e-7)
        np.testing.assert_allclose(w, rw.anchored(g * 61, anchor, ridge))
    np.testing.assert_array_equal(rw.anchored(np.zeros((2, 2)), anchor, 0.2), anchor)


def test_failure_drops_only_that_member_and_keeps_other_inputs():
    def broken(x):
        raise RuntimeError("no estimate")

    x = sample()
    members = fake_members()
    members["first"] = replace(members["first"], predict=broken)
    pp, failed, _ = checks.run_members(x, members)
    assert failed == {"first": "RuntimeError"}
    raw = checks.probe(x, members)
    for rule in ("self", "both", "learned"):
        policy = {"rule": rule, "level": 3, "ridge": rw.RIDGE}
        p, w = rw.predict_from(
            x, list(members), prior(), policy, {"last": pp["last"].mean}, raw
        )
        assert p.metadata["names"] == ["last"]
        assert np.all(w == 1) and np.all(p.mean[x.mask] == 0.75)
    assert len(checks.run_members(x, fake_members())[0]) == 2


def test_inner_memo_rejects_modified_file_wrong_seed_and_wrong_mask(tmp_path):
    x = sample()
    members = fake_members()
    arrays, meta = checks.probe(x, members)
    identity = checks.identity(x)
    path = tmp_path / f"{identity}.npz"
    np.savez(path, key=identity, checks=encode(meta), **arrays)
    params = {"first": "a", "last": "b"}
    save_json(
        tmp_path / "index.json",
        {"params": digest(params), "files": {identity: checksum(path)}},
    )
    memo = checks.Memo(tmp_path / "index.json", params)
    loaded, records = memo(x)
    children, failures = checks.verify(x, loaded, records, members)
    assert len(children) == 2 and not failures
    with pytest.raises(KeyError):
        memo(replace(x, seed=2))
    with pytest.raises(ValueError, match="parameters"):
        checks.Memo(tmp_path / "index.json", {})
    records[0]["input"] = "bad"
    with pytest.raises(ValueError, match="mismatch"):
        checks.verify(x, loaded, records, members)
    path.write_bytes(b"modified")
    with pytest.raises(ValueError, match="Changed"):
        memo(x)


def test_live_factory_can_process_a_new_image_without_a_probe_bank(tmp_path):
    pytest.importorskip("pywt")
    from research import regionweight_fit as fit

    config = fit.experiment(tmp_path, "full", cached=False)["methods"]["regionweight"]
    assert "probe_index" not in config["params"]
    panel = ["gmrf_aniso", "harmonic", "nlm", "wavelet"]
    cell = {
        "cell": [0.2] * 5,
        "regions": [[0.2] * 5] * 3,
        "route": "cell",
        "routes": ["region"] * 3,
    }
    model = {
        "panels": {
            d: sorted([*panel, "fourier" if d == "stem" else "patch"]) for d in DATASETS
        },
        "cells": {d: {k: cell for k in MASKS} for d in DATASETS},
        "choice": fit.GRID[4],
    }
    path = tmp_path / "model.pt"
    save_json(path, model)
    predict = rw.build(dict(config["params"], checkpoint=path))
    x = sample()
    p = checked_prediction(x, predict(x))
    q = predict(replace(x, image=np.where(x.mask, -1e5, x.image)))
    np.testing.assert_array_equal(p.mean, q.mean.astype(np.float32))
    assert p.mean[~x.mask].tobytes() == x.image[~x.mask].tobytes()
    assert p.metadata["checks"] == 2
    assert not p.metadata["probe_failures"] and not p.metadata["failed"]
    assert p.metadata["names"] == model["panels"]["kpfm"]
