"""Geometry, visible-only prediction and selection boundaries of issue #78."""

from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest
from scipy import ndimage

from examples import equal, nearprobe, nearweight, selfweight, strongweight
from examples import nearprobe_adapter as adapter
from examples import nearprobe_masks as masks
from examples import nearprobe_memo as memo
from examples import regionweight_probes as source
from research import nearprobe_fit as fit
from research import nearprobe_geometry as geometry
from research import nearprobe_probes as generate
from trustfill.adapters import checked_prediction
from trustfill.api import DATASETS, MASKS, Input, Prediction
from trustfill.storage import checksum, save_json


def sample(kind="blobs", gap=(slice(25, 30), slice(21, 28))):
    image = np.random.default_rng(42).normal(size=(64, 80)).astype(np.float32)
    image[gap] = np.nan
    return Input(image, np.isnan(image), "kpfm", kind, {}, 295)


def panel(x):
    def predict(child):
        assert np.isnan(child.image[child.mask]).all()
        assert np.isfinite(child.image[~child.mask]).all()
        assert child.mask[x.mask].all()
        return Prediction(np.where(child.mask, child.config["v"], child.image))

    return {
        n: equal.Candidate(predict, {"v": v}, DATASETS, MASKS)
        for n, v in zip(nearweight.panel(x), (-1.0, 0.1, 0.8), strict=True)
    }


@pytest.mark.parametrize("kind", MASKS)
def test_same_random_stream_and_nested_prefix_without_accumulation(kind):
    x = sample(kind)
    if kind == "scan_lines":
        x = sample(kind, (slice(30, 34), slice(None)))
    controls = masks.random_masks(x, 4)
    assert len(controls) == 4
    np.testing.assert_array_equal(controls, list(selfweight.inner_masks(x, 4)))
    np.testing.assert_array_equal(controls[:2], [m for m, _ in source.probe_inputs(x)])
    rings = list(masks.ring_masks(x, controls))
    first = list(masks.ring_masks(x, masks.random_masks(x, 2)))
    assert len({m.tobytes() for m, _ in rings}) == 4
    for (m, info), control in zip(rings, controls, strict=True):
        assert 0 < m.sum() <= control.sum()
        assert not (m & x.mask).any()
        if kind in ("cutoff", "dropped_pixels"):
            assert info == {"path": "unchanged"}
            np.testing.assert_array_equal(m, control)
        else:
            assert info["copied"] <= m.sum()
            assert info["components"] == sum(
                info[k] for k in ("intact", "clipped", "no_space", "area_limit")
            )
    for (m, info), (n, record) in zip(first, rings[:2], strict=True):
        np.testing.assert_array_equal(m, n)
        assert info == record


def test_shortest_shifts_are_distinct_at_the_buffer_and_never_wrap():
    x = sample(gap=(32, 40))
    proposals = []
    for i in range(4):
        p = np.zeros_like(x.mask)
        p[i, 0] = True
        proposals.append(p)
    coords = []
    for m, info in masks.ring_masks(x, proposals):
        assert info["intact"] == info["copied"] == 1
        assert info["path"] == "copy"
        coords.extend(np.argwhere(m).tolist())
    assert sorted(coords) == [[28, 40], [32, 36], [32, 44], [36, 40]]
    edge = sample(gap=(0, 0))
    m, info = next(masks.ring_masks(edge, proposals))
    assert info["edge"] == info["edge_placed"] == 1
    assert np.argwhere(m).tolist()[0] in [[0, 4], [4, 0]]


def test_component_shape_coverage_and_neighbour_separation():
    gap = masks.Gap(7, 5, np.ones((1, 5), dtype=bool), 5, False)
    for count, expected in [(3, None), (4, 4), (5, 5)]:
        safe = np.zeros((25, 25), dtype=bool)
        safe[11, 5 : 5 + count] = True
        free = np.pad(safe, masks.RADIUS)
        placed = np.zeros_like(free)
        size = masks.place(
            gap, free, placed, False, 5, set(), np.random.default_rng(11)
        )
        assert size == expected
        if size:
            assert not np.any(
                free & ndimage.binary_dilation(placed, structure=np.ones((3, 3)))
            )
    # The intact but farther translation takes precedence over a closer fragment.
    safe[11, 9] = False
    safe[20, 5:10] = True
    free = np.pad(safe, masks.RADIUS)
    placed = np.zeros_like(free)
    assert (
        masks.place(gap, free, placed, False, 5, set(), np.random.default_rng(11)) == 5
    )
    assert placed[20 + masks.RADIUS].sum() == 5


def test_full_gap_buffer_and_random_completion():
    x = sample(gap=(slice(28, 32), slice(30, 34)))
    # An additional isolated obstacle is a real hole even when it is off-centre.
    b = x.mask.copy()
    b[35, 33] = True
    x = replace(x, mask=b, image=np.where(b, np.nan, x.image))
    random = np.zeros_like(b)
    random[:5, :7] = True
    result, info = next(masks.ring_masks(x, [random]))
    copy = result & ~random
    assert info["path"] == "mixed" and info["copied"] == 17
    assert copy.sum() == 17 and result.sum() == random.sum()
    assert ndimage.distance_transform_edt(~b)[copy].min() >= 4
    assert ndimage.distance_transform_edt(~copy)[result & random].min() >= 4
    assert ndimage.label(copy, structure=np.ones((3, 3)))[1] == 2


def test_dense_holes_area_cap_and_scan_band():
    x = sample("scan_lines", (slice(30, 32), slice(None)))
    p = np.zeros_like(x.mask)
    p[:2] = True
    copied, record = next(masks.ring_masks(x, [p]))
    assert record["intact"] == 1 and record["path"] == "copy"
    assert np.flatnonzero(copied.all(axis=1)).tolist() in [[25, 26], [35, 36]]
    p[1] = False
    fallback, record = next(masks.ring_masks(x, [p]))
    assert record["path"] == "random" and record["area_limit"] == 1
    np.testing.assert_array_equal(fallback, p)
    x = sample("scan_lines", (slice(1, None, 2), slice(None)))
    r, info = next(masks.ring_masks(x, [p]))
    assert info["path"] == "random" and info["no_space"] == 32
    np.testing.assert_array_equal(r, p)


@pytest.mark.parametrize("kind", MASKS)
def test_exact_two_random_controls_and_four_check_loss(kind):
    x = sample(kind)
    candidates = panel(x)
    checks = nearprobe.Checks(x, 4, masks.SPATIAL, members=candidates)
    old = source.probe(x, candidates)
    fits = nearweight.fits(x, old, (nearweight.BASE, "ratio"))
    for option, name in (("two", nearweight.BASE), ("two_r", "ratio")):
        trial = checks.trial(option, random=True)
        assert trial.fit.effective == fits[name].effective
        np.testing.assert_array_equal(trial.fit.gram, fits[name].gram)
        np.testing.assert_array_equal(trial.fit.weights, fits[name].weights)
    matrices, _ = selfweight.probe(candidates, x, 4)
    result = checks.trial("four", random=True)
    np.testing.assert_array_equal(result.fit.gram, np.mean(matrices, axis=0))
    assert len(checks.seen) == 4
    checks.trial("four_r", random=True)
    assert len(checks.seen) == 4


def test_support_fallback_actually_uses_two_random_masks():
    x = sample()
    checks = nearprobe.Checks(x, 4, masks.SPATIAL, members=panel(x))
    few = []
    for i in range(4):
        tiny = np.zeros_like(x.mask)
        tiny[0, i] = True
        few.append((tiny, {"path": "copy"}))
    checks.layout = few
    reference = checks.trial("two", random=True)
    trial = checks.trial("four_r")
    assert trial.fit.effective == 4 and trial.fit.route == "few"
    assert len(trial.probes) == 2
    np.testing.assert_array_equal(trial.fit.weights, reference.fit.weights)
    np.testing.assert_array_equal(trial.fit.gram, reference.fit.gram)
    checks.random = []
    assert checks.trial("two", random=True).fit.effective == 0


def test_hidden_values_unavailable_to_adapter_and_unchanged_control(
    tmp_path, monkeypatch
):
    x = sample()
    checkpoint = tmp_path / "model.pt"
    monkeypatch.setattr(equal, "load_candidates", lambda paths: panel(x))
    for active in (["blobs"], []):
        save_json(checkpoint, {"choice": "four_r", "active": active})
        values = []
        for variant in nearprobe.VARIANTS:
            f = nearprobe.build({"checkpoint": checkpoint, "variant": variant})
            p = checked_prediction(x, f(x))
            poisoned = replace(x, image=np.where(x.mask, 1e15, x.image))
            q = checked_prediction(poisoned, f(poisoned))
            np.testing.assert_array_equal(p.mean, q.mean)
            np.testing.assert_array_equal(p.mean[~x.mask], x.image[~x.mask])
            assert p.metadata == q.metadata
            values.append(p.mean)
        assert np.array_equal(*values) == (not active)
    save_json(checkpoint, {"choice": "five", "active": []})
    with pytest.raises(ValueError, match="frozen"):
        nearprobe.build({"checkpoint": checkpoint, "variant": "nearprobe"})


def test_original_runs_live_but_damaged_known_input_cannot_fall_back(
    tmp_path, monkeypatch
):
    x = sample()
    known = replace(x, seed=x.seed + 1)
    monkeypatch.setattr(equal, "load_candidates", lambda paths: panel(x))
    checkpoint = tmp_path / "model.pt"
    save_json(checkpoint, {"choice": "four_r", "active": ["blobs"]})
    parent, index = tmp_path / "parent.json", tmp_path / "index.json"
    save_json(
        parent,
        {
            "parent": ".",
            "bank": ".",
            "files": {},
            "outer": {source.identity(known): {}},
        },
    )
    save_json(
        index, {"parent": str(parent), "parent_sha256": checksum(parent), "files": {}}
    )
    config = {"variant": "nearprobe", "checkpoint": str(checkpoint)}
    predict = adapter.build(dict(config, memo=str(index)))
    np.testing.assert_array_equal(predict(x).mean, adapter.build(config)(x).mean)
    with pytest.raises(KeyError):
        predict(known)


def test_integrity_of_new_and_original_probes(tmp_path):
    x = sample()
    members = panel(x)
    initial = memo.original(x, source.probe(x, members))
    assert len(initial) == 2
    inner = masks.random_masks(x, 4)[2]
    child = memo.hide(x, inner)
    key, sha, _, _ = generate.generate(tmp_path, child, inner, members, "test")
    arrays, records = source.read_probes(tmp_path, child, sha)
    probe = memo.verified(child, inner, arrays, records)
    np.testing.assert_array_equal(
        probe.values, memo.fresh(child, inner, members).values
    )
    with pytest.raises(ValueError, match="origin|Incompatible"):
        generate.generate(tmp_path, child, inner, members, "changed")
    records[0]["names"].reverse()
    with pytest.raises(ValueError, match="Invalid"):
        memo.verified(child, inner, arrays, records)
    with pytest.raises(ValueError, match="strict subset"):
        memo.hide(x, x.mask)
    with (tmp_path / f"{key}.npz").open("ab") as f:
        f.write(b"changed")
    with pytest.raises(ValueError, match="Changed"):
        source.read_probes(tmp_path, child, sha)


def test_geometry_describes_pixel_weighted_components_and_post_hide_depth():
    x = sample(gap=(slice(20, 25), slice(20, 25)))
    mask = np.zeros_like(x.mask)
    mask[5:7, 5:7] = True
    mask[7, 7] = True
    mask[20:25, 25] = True
    metrics = geometry.distributions(mask, x.mask | mask, False)
    np.testing.assert_array_equal(metrics["log_area"][1], [5, 5])
    np.testing.assert_allclose(metrics["fill"][0], [5 / 9, 1])
    np.testing.assert_allclose(metrics["aspect"][0], [1, 1 / 5])
    assert geometry.describe(metrics)["log_area"] == pytest.approx(np.log2(5))
    # d must refer to the measurement remaining after masking I.
    middle = np.zeros_like(mask)
    middle[19, 20:25] = True
    middle[18, 20:25] = True
    d = geometry.distributions(middle, x.mask | middle, False)["depth"]
    assert d[0].max() == 2


def test_prefers_simpler_within_relative_band_and_balances_repeats():
    rows = []
    for d in DATASETS:
        for kind in MASKS:
            for image, copies, factor in [("i1", 5, 0), ("i2", 1, 2)]:
                for j in range(copies):
                    c = SimpleNamespace(
                        dataset=d,
                        mask_kind=kind,
                        image_id=image,
                        case_id=f"{d}/{kind}/{image}/{j}",
                    )
                    scores = dict.fromkeys(fit.OPTIONS, 2.0)
                    scores.update(
                        two=1.002,
                        two_r=1.00099,
                        four=1,
                        four_r=1.0012,
                        strongweight=1.0005,
                    )
                    rows.append((c, {k: v * factor for k, v in scores.items()}))
    selection = fit.select(rows)
    assert selection["choice"] == "two_r" and selection["free"] == nearweight.BASE
    assert selection["beats_both"] == ["four"]
    assert selection["scores"]["four"] == pytest.approx(1.0)
    with pytest.raises(ValueError, match="Incomplete"):
        fit.select(rows[:-6])
    with pytest.raises(ValueError, match="Incomplete"):
        fit.select(rows + [rows[0]])
    rows[0][1]["four"] = np.nan
    with pytest.raises(ValueError, match="Invalid"):
        fit.select(rows)


def test_config_has_explicit_sources_and_identical_standard_checkpoint(tmp_path):
    path = tmp_path / "nearprobe/probes-rest.json"
    save_json(path, {"parent": "upstream.json"})
    full = fit.experiment(tmp_path, "full")
    standard = fit.experiment(tmp_path, "standard", cached=False)
    assert set(full["methods"]) == set(nearprobe.VARIANTS) | {"axes"}
    for n in nearprobe.VARIANTS:
        method = full["methods"][n]
        assert method["calibration"] == "constant"
        assert method["checkpoint"] == standard["methods"][n]["checkpoint"]
        assert method["checkpoint"].endswith("full/{fold}/model.pt")
        assert "upstream.json" in method["sources"] and str(path) in method["sources"]
        for name, cfg in strongweight.candidates(3, True).items():
            assert (
                cfg in method["sources"] and f"examples/{name}.py" in method["sources"]
            )
    save_json(path, {"parent": str(tmp_path / "p"), "parent_sha256": checksum(path)})
    (tmp_path / "p").write_text("wrong")
    with pytest.raises(ValueError, match="Changed"):
        memo.Memo(path)
