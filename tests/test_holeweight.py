"""Small visible-only tests of #79. No Challenge archives required."""

from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest
from scipy.sparse.csgraph import connected_components
from scipy.spatial.distance import cdist

from examples import holeweight as hw
from examples import holeweight_geometry as geo
from examples import holeweight_inputs as inputs
from examples import regionweight as rw
from examples import regionweight_probes as probes
from research import holeweight_fit as fit
from research import holeweight_oracle as oracle
from trustfill.api import DATASETS, MASKS, Input
from trustfill.storage import save_json


def sample_input(kind="blobs"):
    yy, xx = np.indices((96, 96))
    gap = ((yy - 22) ** 2 + (xx - 22) ** 2 <= 9**2) | (
        (yy - 74) ** 2 + (xx - 74) ** 2 <= 9**2
    )
    if kind == "cutoff":
        gap[60:] = True
    image = np.where(gap, np.nan, 0.1 * yy + xx).astype(np.float32)
    return Input(image, gap, "topography", kind, {}, 16)


def evidence(x, count=2):
    names = ("left", "right")
    children = list(probes.probe_inputs(x))
    if count == 4:
        children.extend(inputs.extra_checks(x))
    y, z = np.indices(x.mask.shape)
    arrays = {}
    for i, (inner, child) in enumerate(children):
        assert (
            np.isnan(child.image[x.mask | inner]).all() and not (inner & x.mask).any()
        )
        for n, wrong in zip(names, (y + z >= 96, y + z < 96), strict=True):
            arrays[f"{i}_{n}"] = (x.image + wrong * 5)[inner].astype(np.float32)
    means = {n: np.where(x.mask, 50 * i, x.image) for i, n in enumerate(names)}
    return inputs.Samples(means, children, arrays, {})


@pytest.mark.parametrize("shape", [(1, 25), (25, 2), (64, 51), (32, 63), (15, 15)])
def test_exact_groups_match_euclidean_pixel_graph(shape):
    rng = np.random.default_rng(42)
    for p in (0.0, 0.003, 0.022, 0.09):
        mask = rng.random(shape) < p
        grid, count = geo.components(mask)
        xy = np.argwhere(mask)
        expected, groups = connected_components(cdist(xy, xy) < 8, directed=False)
        assert count == expected and np.array_equal(grid > 0, mask)
        v = grid[mask]
        np.testing.assert_array_equal(v[:, None] == v, groups[:, None] == groups)


def test_transitive_inclusive_diagonal_strict_threshold_and_nonwrap():
    mask = np.zeros((23, 23), dtype=bool)
    mask[0, 0] = mask[6, 5] = mask[13, 8] = mask[21, 8] = mask[22, 22] = True
    labels, count = geo.components(mask)
    assert count == 3
    assert labels[0, 0] == labels[13, 8] != labels[21, 8]
    assert labels[0, 0] != labels[22, 22]


def test_group_cap_is_deterministic_and_leaves_components_whole():
    x = sample_input()
    mask = np.zeros_like(x.mask)
    mask[::12, ::12] = True
    mask[1::12, ::12] = True
    x = replace(x, mask=mask)
    a, n = geo.groups(x)
    b, _ = geo.groups(x)
    assert n == 8 and np.array_equal(a, b) and np.array_equal(a > 0, mask)
    np.testing.assert_array_equal(a[::12, ::12], a[1::12, ::12])
    assert len(set(a[mask])) == n


@pytest.mark.parametrize("count", (2, 4))
@pytest.mark.parametrize("level", (1, 3))
def test_cutoff_equals_whole_image_even_with_an_original_island(count, level):
    x = sample_input("cutoff")
    view = hw.Image(x, evidence(x, count))
    assert view.count == 1
    for shuffle in (True, False):
        p = view.predict(f"L{level}-16-0.02", shuffle=shuffle)
        np.testing.assert_array_equal(p.mean, view.control(level))
        assert p.metadata["effective"] is None
        assert p.metadata["routes"] == [["single"] * level]


def test_parent_distance_and_probe_depth_are_different_geometries():
    x = sample_input()
    labels, count = geo.groups(x)
    assert count == 2
    inner, child = next(iter(probes.probe_inputs(x)))
    (actual,) = geo.proximity(labels, 1, [(inner, child)])
    expected = cdist(np.argwhere(inner), np.argwhere(labels == 1)).min(axis=1)
    np.testing.assert_allclose(actual, expected)
    assert not np.array_equal(actual, rw.depth(child, inner))
    np.testing.assert_allclose(geo.bands(child, inner).sum(axis=0), 1)


def test_effective_count_uses_normalized_mass_only_on_supported_probes():
    d = [np.zeros(2), np.zeros(4)]
    pi = [
        np.array([[1.0, 1.0], [0, 0], [0, 0]]),
        np.array([[1.0, 1.0, 1.0, 1.0], [1, 1, 0, 0], [0, 0, 0, 0]]),
    ]
    a = geo.local_mass(d, pi, 48)
    b = geo.local_mass(d, [p * 19 for p in pi], 48)
    np.testing.assert_allclose(geo.effective(a), [4 / (0.5 + 0.25), 2, 0])
    np.testing.assert_allclose(geo.effective(b), geo.effective(a))


def test_exact_threshold_ridge_and_base_reasons():
    anchor = np.array([0.25, 0.75])
    e = np.vstack((np.zeros(64), np.ones(64)))
    w = np.ones((4, 64))
    w[1, 0] = 0
    fits = list(hw.regional_fits([e], [w], ["fit", "fit", "deep", "few"]))
    assert [r.route for r in fits] == ["fit", "few", "base_deep", "base_few"]
    assert fits[0].effective == 64 and fits[1].effective == 63
    for r in fits[1:]:
        np.testing.assert_array_equal(r.solve(anchor, 0.1), anchor)
    # J=2*(1-t)^2+2*lambda*(t-.25)^2 for first weight t.
    for strength in (0.02, 0.1, 0.5):
        lam = strength * (1 + 256 / 64)
        np.testing.assert_allclose(
            fits[0].solve(anchor, strength)[0], (1 + 0.25 * lam) / (1 + lam), atol=1e-10
        )
    (zero,) = hw.regional_fits([e * 0], [w[:1]], ["fit"])
    assert zero.route == "zero" and np.array_equal(zero.solve(anchor, 0.02), anchor)


@pytest.mark.parametrize("count", (2, 4))
def test_visibility_simplex_derangement_and_whole_profile_control(count):
    x = sample_input()
    sample = evidence(x, count)
    view = hw.Image(x, sample)
    sentinel = replace(x, image=np.where(x.mask, 1e6, x.image))
    for level in (1, 3):
        choice = f"L{level}-16-0.02"
        result = view.predict(choice)
        shifted = view.predict(choice, shuffle=True)
        weights = np.array(result.metadata["weights"])
        assert weights.shape == (2, level, 2)
        assert np.all(weights >= 0)
        np.testing.assert_allclose(weights.sum(axis=-1), 1)
        assert weights[0, 0, 0] > weights[1, 0, 0]
        np.testing.assert_array_equal(shifted.metadata["weights"], weights[::-1])
        np.testing.assert_array_equal(result.mean[~x.mask], x.image[~x.mask])
        changed = hw.Image(sentinel, sample).predict(choice)
        np.testing.assert_array_equal(result.mean, changed.mean)
        assert result.metadata == changed.metadata
        assert np.isfinite(shifted.mean).all() and np.isfinite(result.mean).all()
        assert not np.array_equal(result.mean, shifted.mean)
    for n in range(2, 9):
        order = hw.permutation(n, x.seed)
        assert not np.any(order == np.arange(n))
        np.testing.assert_array_equal(np.sort(order), np.arange(n))
        np.testing.assert_array_equal(order, hw.permutation(n, x.seed))


def test_wrong_fourth_mask_or_nonfinite_prediction_is_rejected():
    x = sample_input()
    sample = evidence(x, 4)
    names = list(sample.means)
    checks = [
        {"input": probes.identity(child), "failed": {}, "members": names}
        for _, child in sample.children
    ]
    first = ({k: v for k, v in sample.arrays.items() if k[0] in "01"}, checks[:2])
    extra = (
        {
            str(int(k[0]) - 2) + k[1:]: v
            for k, v in sample.arrays.items()
            if k[0] in "23"
        },
        checks[2:],
    )
    combined = inputs.assemble(x, names, sample.means, first, extra)
    assert len(combined.children) == 4
    with pytest.raises(ValueError, match="Different #93"):
        inputs.assemble(x, names, sample.means, first, (extra[0], checks[2:][::-1]))
    extra[0]["1_left"][0] = np.inf
    with pytest.raises(ValueError, match="Invalid #93"):
        inputs.assemble(x, names, sample.means, first, extra)


def test_clairvoyant_optima_are_joint_across_bands_but_separable_by_hole():
    errors = np.array([[0.0, 0.0, 1.0], [1.0, 1.0, 0.0]])
    pi = np.tile([[0.3], [0.7], [0]], (1, 3))
    base, local = oracle.optima(errors, pi, np.array([1, 1, 2]))
    assert local < 1e-6 and np.isclose(base, np.sqrt(2) / 3)
    a, b = oracle.optima(errors, pi, np.ones(3))
    assert a == b


def test_frozen_choice_and_balanced_cell_mean():
    assert len(hw.GRID) == 12 and len({t[1:] for t in hw.GRID.values()}) == 6
    rows = []
    for d in DATASETS:
        for m in MASKS:
            c = SimpleNamespace(dataset=d, mask_kind=m, image_id=d, case_id=d + m)
            scores = dict.fromkeys(fit.ORDER, 1.1)
            scores.update(
                {"regionweight": 1.0008, "L1-48-0.5": 1.0009, "L3-16-0.02": 1.0}
            )
            rows.append((c, scores))
    a = fit.select(rows)
    assert a["choice"] == "L1-48-0.5" and a["free"] == "regionweight"
    rows[-1][1]["L1-48-0.5"] = 1.5
    assert fit.select(rows)["choice"] == "L3-16-0.02"
    with pytest.raises(ValueError):
        fit.select(rows[:-1])
    with pytest.raises(ValueError):
        fit.select(rows + rows[:1])


def test_checkpoint_rejects_other_panel_or_search(tmp_path):
    path = tmp_path / "model.pt"
    valid = {
        "count": 2,
        "choice": "L3-48-0.5",
        "panels": {d: hw.panel(d) for d in DATASETS},
    }
    cfg = {"variant": "holeweight", "checkpoint": str(path)}
    save_json(path, valid)
    assert callable(hw.build(cfg))
    for key, value in (("choice", "other"), ("count", 3), ("panels", {})):
        save_json(path, {**valid, key: value})
        with pytest.raises(ValueError):
            hw.build(cfg)


def test_memo_rejects_mismatched_hash_or_membership(tmp_path):
    from trustfill.storage import checksum, digest

    first, extra, memo = (tmp_path / name for name in ("first", "extra", "memo"))
    save_json(first, {"params": digest({}), "files": {"key": "abc"}})
    save_json(extra, {"params": digest({}), "files": {"key": "def"}})
    index = {
        "parent": str(first),
        "parent_sha256": checksum(first),
        "extra": str(extra),
        "extra_sha256": checksum(extra),
        "outer": {"key": {}},
        "count": 4,
        "bank": str(tmp_path),
    }
    save_json(memo, index)
    assert inputs.Memo(memo, {}, 4).extra.hashes == {"key": "def"}
    with pytest.raises(ValueError, match="Incompatible"):
        inputs.Memo(memo, {}, 2)
    save_json(memo, dict(index, outer={}))
    with pytest.raises(ValueError, match="Incomplete"):
        inputs.Memo(memo, {}, 4)
    save_json(memo, index)
    save_json(extra, {"params": digest({}), "files": {"key": "xyz"}})
    with pytest.raises(ValueError, match="Incompatible"):
        inputs.Memo(memo, {}, 4)


def test_failed_member_excluded_from_all_group_fits():
    x = sample_input()
    sample = evidence(x)
    checks = [
        {
            "input": probes.identity(child),
            "failed": {"right": "ValueError"} if i else {},
            "members": list(sample.means),
        }
        for i, (_, child) in enumerate(sample.children)
    ]
    allowed = inputs.assemble(x, sample.means, sample.means, (sample.arrays, checks))
    view = hw.Image(x, allowed)
    result = view.predict("L3-16-0.1")
    assert result.metadata["names"] == ["left"]
    assert result.metadata["failed"] == {"right": "ValueError"}
    np.testing.assert_array_equal(result.mean, sample.means["left"])


def test_weight_spread_keeps_depth_fixed_and_counts_occupied_rows_only():
    from research import holeweight_diagnostics as diag

    # Two equal areas near the boundary and one occupied deep region.
    # Near-band SD is 1/2 per member. The deep band has no variation.
    info = {
        "mass": [[1.0, 2.0, 0.0], [1.0, 0.0, 0.0]],
        "weights": [
            [[1.0, 0.0], [1.0, 0.0], [0.0, 1.0]],
            [[0.0, 1.0], [1.0, 0.0], [0.0, 1.0]],
        ],
        "base": [[0.5, 0.5], [1.0, 0.0], [0.0, 1.0]],
        "routes": [["fit", "base_deep", "few"], ["fit", "base_deep", "few"]],
        "effective": [[100, 0, 0], [100, 0, 0]],
        "groups": 2,
        "failed": {},
        "checks": 4,
    }
    result = diag.stats(info)
    assert result["spread"] == 0.25 and result["departure"] == 0.25
    assert (result["active"], result["few"], result["fallback"]) == (3, 1, 1)
    info["effective"][0][0] = 63
    with pytest.raises(ValueError, match="Insufficient"):
        diag.stats(info)
    info["routes"][0][0] = "few"
    with pytest.raises(ValueError, match="changed its anchor"):
        diag.stats(info)


def test_single_and_multiple_paths_exhaust_cases_even_when_events_overlap():
    from research import holeweight_diagnostics as diag

    rows = []
    for kind in ("cutoff", "blobs"):
        x = sample_input(kind)
        prediction = hw.Image(x, evidence(x, 4)).predict("L3-48-0.5")
        info = prediction.metadata
        c = SimpleNamespace(
            holdout=x.mask, dataset=x.dataset, mask_kind=kind, image_id="i"
        )
        record = diag.stats(info)
        rows.append((c, record))
        labels = [tag for tag, _ in diag.routes(c, info, record)]
        assert len(set(labels)) == len(labels)
        assert sum(label.startswith("path/") for label in labels) == 1
        assert ("path/single" in labels) == (kind == "cutoff")
    summary = diag.summarize(rows)
    assert summary["cases"] == 2 and summary["multiple"] == 1
    assert summary["active"] == sum(summary["multi_routes"].values())


def test_deployment_requires_every_simpler_contrast_group_and_inner_win():
    from research import holeweight_compare as comparison

    win = {
        "delta": [-0.002, 0.0],
        "width": [0.001, 0.0],
        "high": [-0.001, 0.0],
        "groups": 3,
        "omissions": 3,
    }
    paired = {
        n: {"all": win, "without_stem": win}
        for n in (
            "harmonic",
            "wavelet",
            "fixedweight",
            "strongweight",
            "regionweight",
            "regionprobe",
            "single",
        )
    }
    choices = ["L3-48-0.5"] * 5

    def allowed():
        return comparison.decision(paired, choices, "regionprobe")["eligible"]

    assert allowed()
    choices[0] = "regionweight"
    assert not allowed()
    choices[0] = "L3-48-0.5"
    paired["regionprobe"]["without_stem"] = dict(win, high=[0.0, 0.0])
    assert not allowed()
    paired["regionprobe"]["without_stem"] = win
    paired["regionprobe"]["all"] = dict(win, width=[0.002, 0.01])
    assert not allowed()


def test_selection_averages_repeats_then_images_then_cells():
    rows = []
    for dataset in DATASETS:
        for kind in MASKS:
            n = 2 if dataset == DATASETS[0] and kind == MASKS[0] else 1
            for i in range(n):
                for repeat in range(1 + 2 * i):
                    c = SimpleNamespace(
                        dataset=dataset,
                        mask_kind=kind,
                        image_id=str(i),
                        case_id=f"{dataset}/{kind}/{i}/{repeat}",
                    )
                    rows.append((c, dict.fromkeys(fit.ORDER, 1.0 + repeat)))
    scores = fit.select(rows)
    assert np.isclose(scores["scores"]["strongweight"], 1 + 0.5 / 30)
    assert scores["free"] == "strongweight"


def test_archived_compares_native_manifest_even_if_legacy_table_omits_it(
    tmp_path, monkeypatch
):
    from research import holeweight_compare as comparison
    from trustfill.storage import checksum

    folder = tmp_path / "regionweight_report"
    scores = {"case": {}}
    ids = scores.keys()
    run = {"run": tmp_path.name, "ids_sha256": comparison.id_hash(ids)}
    proof = {"runs": {"full": run}}
    manifest = comparison.oof.settings()["manifest"]
    save_json(tmp_path / "run.json", {"manifest": manifest})
    save_json(folder / "comparison.json", proof)
    save_json(folder / "case_scores.json", scores)
    sha = checksum(folder / "case_scores.json")
    monkeypatch.setitem(comparison.TABLES, "regionweight", sha)
    assert comparison.archived(tmp_path, "regionweight", ids) == (scores, sha)
    save_json(folder / "comparison.json", dict(proof, manifest="other"))
    with pytest.raises(ValueError, match="incompatible archived"):
        comparison.archived(tmp_path, "regionweight", ids)
    save_json(folder / "comparison.json", proof)
    save_json(tmp_path / "run.json", {"manifest": "other"})
    with pytest.raises(ValueError, match="incompatible archived"):
        comparison.archived(tmp_path, "regionweight", ids)


def test_technical_preview_preserves_free_choice_and_requires_both_external_checks():
    from research import holeweight_compare as comparison
    from research.holeweight_finalist import technical_gate

    free = ["regionweight"] * 5
    win = {
        "cases": 3660,
        "groups": 94,
        "omissions": 94,
        "delta": [-2e-6, -1e-6],
        "width": [1.5e-6, 1e-6],
        "high": [-1e-6, 0],
    }
    # The extra check without STEM is the sign after each omission.
    subset = dict(win, cases=3090, groups=75, omissions=75, width=[3e-6, 1e-6])
    pairs = {
        n: {"all": win.copy(), "without_stem": subset.copy()}
        for n in (
            "harmonic",
            "wavelet",
            "fixedweight",
            "strongweight",
            "regionweight",
            "regionprobe",
            "single",
        )
    }

    def summary():
        return {
            "paired": pairs,
            "reference": "regionprobe",
            "decision": comparison.decision(pairs, free, "regionprobe"),
        }

    record = summary()
    technical_gate(record, free)
    assert record["decision"]["eligible"] is False
    record["decision"]["eligible"] = True
    with pytest.raises(ValueError, match="external"):
        technical_gate(record, free)
    pairs["harmonic"]["all"]["omissions"] -= 1
    with pytest.raises(ValueError, match="Incomplete"):
        technical_gate(summary(), free)
    pairs["harmonic"]["all"] = win.copy()
    for name in ("regionprobe", "single"):
        pairs[name]["without_stem"]["high"] = [0, 0]
    with pytest.raises(ValueError, match="external"):
        technical_gate(summary(), free)
    for name in ("regionprobe", "single"):
        pairs[name]["without_stem"] = subset
        pairs[name]["all"]["width"] = [2e-6, 1e-6]
    with pytest.raises(ValueError, match="external"):
        technical_gate(summary(), free)


def test_separate_preview_catalog_and_live_adapter_pin_the_frozen_recipe(tmp_path):
    from research import finalists, finalists_add, lookup_oof

    entry = lookup_oof.read("configs/holeweight-finalist.json")
    assert entry["usage"] == "technical-preview-only"
    assert len(entry["quick"]) == 1 and len(entry["full"]) == 5
    assert len(set(entry["quick"] + entry["full"])) == 1
    spec = finalists_add.candidate("holeweight", entry)
    assert set(spec["methods"]) == {"axes", "holeweight"}
    config = fit.experiment(tmp_path, "standard", cached=False)["methods"]["holeweight"]
    assert config["params"]["variant"] == "holeweight"
    assert "memo" not in config["params"]
    assert config["checkpoint"] == str(
        tmp_path / entry["checkpoint"].replace("{stage}", "full")
    )
    assert finalists.settings()["methods"]["axes"] == spec["methods"]["axes"]
