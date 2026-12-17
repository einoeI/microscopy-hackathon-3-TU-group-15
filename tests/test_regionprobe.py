"""Parity of the two-mask limit, independent hidden inputs and short streams."""

from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest

from examples import equal, nearprobe_masks, nearprobe_memo, nearweight, regionprobe
from examples import regionweight as rw
from examples import regionweight_probes as probes
from research import nearprobe_probes, regionprobe_probes
from research import regionprobe_prepare as prepare
from trustfill.api import DATASETS, MASKS, Input, Prediction
from trustfill.storage import checksum, digest, save_json


def sample(kind="cutoff"):
    img = np.random.default_rng(93).normal(size=(64, 64)).astype(np.float32)
    img[48:] = np.nan
    img[12:16, 5:18] = np.nan
    return Input(img, np.isnan(img), "kpfm", kind, {}, 193)


def members(x, names=("a", "b")):
    def predict(child):
        assert np.isnan(child.image[child.mask]).all()
        assert np.all(child.mask[x.mask])
        # Every probe must start at the outer measurements and hide exactly I.
        np.testing.assert_array_equal(child.image[~child.mask], x.image[~child.mask])
        return Prediction(np.where(child.mask, child.config["v"], child.image))

    return {
        n: equal.Candidate(predict, {"v": v - 0.3}, DATASETS, MASKS)
        for v, n in enumerate(names)
    }


def cell(n=2):
    weights = [1 / n] * n
    return {
        "cell": weights,
        "regions": [weights] * 3,
        "route": "cell",
        "routes": ["region"] * 3,
    }


@pytest.mark.parametrize("kind", MASKS)
@pytest.mark.parametrize("level", [1, 3])
def test_two_checks_are_bitwise_regionweight(kind, level):
    x = sample(kind)
    panel = members(x)
    masks = nearprobe_masks.random_masks(x, 4)
    for (inner, _), other in zip(probes.probe_inputs(x), masks[:2], strict=True):
        np.testing.assert_array_equal(inner, other)
    inputs = regionprobe.live(x, panel, masks[:2])
    expected, _ = rw.predict_from(
        x,
        list(panel),
        cell(),
        {"rule": "self", "level": level, "ridge": 0.02},
        inputs[0],
        probes.probe(x, panel),
    )
    got = regionprobe.mix(x, list(panel), cell(), level, masks[:2], inputs)
    np.testing.assert_array_equal(got.mean, expected.mean)
    for key in ("weights", "routes", "probe_px", "deepest", "probe_total"):
        assert got.metadata[key] == expected.metadata[key]


@pytest.mark.parametrize("count", [0, 1, 2, 3, 4])
def test_all_available_probes_only(count):
    x = sample("scan_lines")
    masks = nearprobe_masks.random_masks(x, 4)[:count]
    panel = members(x)
    raw = regionprobe.live(x, panel, masks)
    out = regionprobe.mix(x, list(panel), cell(), 3, masks, raw)
    assert out.metadata["checks"] == count
    assert out.metadata["probe_total"] == sum(int(m.sum()) for m in masks)
    assert np.isfinite(out.mean).all()
    np.testing.assert_array_equal(out.mean[~x.mask], x.image[~x.mask])
    np.testing.assert_allclose(np.sum(out.metadata["weights"], axis=1), 1)
    if count == 0:
        np.testing.assert_allclose(out.mean[x.mask], 0.2)
    if count == 4:
        with pytest.raises(ValueError, match="geometry"):
            regionprobe.mix(x, list(panel), cell(), 3, masks[::-1], raw)
        raw[2]["3_a"] = np.ones(1, np.float32)
        with pytest.raises(ValueError, match="Invalid probe"):
            regionprobe.mix(x, list(panel), cell(), 3, masks, raw)


def test_completing_checks_computes_only_missing_members(monkeypatch, tmp_path):
    x = sample()
    strong = nearweight.panel(x)
    names = sorted((set(strong) - {"biharmonic"}) | {"wavelet", "gmrf_aniso", "patch"})
    panel, other = members(x, names), members(x, strong)
    for n in set(strong) & set(names):
        other[n] = panel[n]
    masks = nearprobe_masks.random_masks(x, 4)
    index = SimpleNamespace(folder=tmp_path, hashes={})
    for m in masks[2:]:
        key, sha, _, _ = nearprobe_probes.generate(
            tmp_path, nearprobe_memo.hide(x, m), m, other, "test"
        )
        index.hashes[key] = sha
    memo = SimpleNamespace(
        extra=lambda child, inner: nearprobe_memo.Memo.extra(index, child, inner)
    )
    direct = regionprobe.live(x, panel, masks)
    first = probes.probe(x, panel)
    called = []
    original = probes.run_members

    def counted(child, pending):
        called.append(set(pending))
        return original(child, pending)

    monkeypatch.setattr(probes, "run_members", counted)
    arrays, checks = regionprobe_probes.complete(x, names, panel, first, memo)
    assert called == [{"wavelet", "gmrf_aniso", "patch"}] * 2
    assert len(checks) == 2
    for i in range(2):
        for name in names:
            np.testing.assert_array_equal(
                arrays[f"{i}_{name}"], direct[2][f"{i + 2}_{name}"]
            )
    with pytest.raises(ValueError, match="input|probe|prefix"):
        regionprobe_probes.complete(
            replace(x, seed=x.seed + 1), names, panel, first, memo
        )


def test_failure_on_last_check_removes_member_from_entire_mixture():
    x = sample()
    panel = members(x)
    masks = nearprobe_masks.random_masks(x, 4)
    raw = regionprobe.live(x, panel, masks)
    del raw[2]["3_b"]
    raw[3][3]["failed"] = {"b": "ValueError"}
    p = regionprobe.mix(x, list(panel), cell(), 3, masks, raw)
    assert p.metadata["names"] == ["a"]
    assert p.metadata["probe_failures"] == {"b": "ValueError"}
    np.testing.assert_allclose(p.mean[x.mask], -0.3)


def test_bound_indices_and_live_config(tmp_path):
    cfg = prepare.experiment(tmp_path, "standard", cached=False)
    assert set(cfg["methods"]) == {"axes", prepare.MAIN, prepare.IMAGE}
    main, control = [cfg["methods"][n] for n in (prepare.MAIN, prepare.IMAGE)]
    assert main["params"] == dict(control["params"], level=3)
    assert control["params"]["level"] == 1 and main["params"]["checks"] == 4
    assert "memo" not in main["params"]
    assert "regionweight/full/{fold}/model.pt" in main["checkpoint"]
    config = main["params"]["candidates"]
    info = {"bank": str(tmp_path), "outer": {}}
    for key in ("first", "extra"):
        path = tmp_path / f"{key}.json"
        save_json(path, {"files": {}, "params": digest(config)})
        info[key] = str(path)
        info[key + "_sha256"] = checksum(path)
    memo = tmp_path / "memo.json"
    save_json(memo, info)
    regionprobe.Memo(memo, config)
    save_json(tmp_path / "extra.json", {})
    with pytest.raises(ValueError, match="Changed probe index"):
        regionprobe.Memo(memo, config)


def test_skip_fourth_mask_in_the_adapter_and_reject_other_policies(
    tmp_path, monkeypatch
):
    x = sample()
    panels = {
        d: sorted(
            [
                "gmrf_aniso",
                "harmonic",
                "wavelet",
                "nlm",
                "fourier" if d == "stem" else "patch",
            ]
        )
        for d in DATASETS
    }
    checkpoint = tmp_path / "model.pt"
    model = {
        "choice": {"level": 3, "rule": "self", "ridge": 0.02},
        "panels": panels,
        "cells": {d: {kind: cell(5) for kind in MASKS} for d in DATASETS},
    }
    save_json(checkpoint, model)
    params = {"candidates": {}, "level": 3, "checks": 4, "checkpoint": str(checkpoint)}
    monkeypatch.setattr(probes, "candidates", lambda _: members(x, panels[x.dataset]))
    found = nearprobe_masks.random_masks(x, 4)[:3]
    monkeypatch.setattr(
        nearprobe_masks, "random_masks", lambda _x, count: found[:count]
    )
    got = regionprobe.build(params)(x)
    assert got.metadata["checks"] == 3
    for extra in ({"level": 6}, {"checks": 3}):
        with pytest.raises(ValueError, match="frozen"):
            regionprobe.build(params | extra)
    model["choice"]["rule"] = "both"
    save_json(checkpoint, model)
    with pytest.raises(ValueError, match="frozen"):
        regionprobe.build(params)
