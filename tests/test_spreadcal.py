"""Small synthetic cases for the #86 selection boundary. No files from the challenge."""

from dataclasses import replace

import numpy as np
import pytest

from research import spreadcal as sc
from research.finalists_report import sigma_paths
from research.spreadcal_source import check_mixture
from trustfill.adapters import make_input
from trustfill.api import Case, Prediction
from trustfill.calibration import Calibrator
from trustfill.metrics import evaluate


def sample(key="one", group="a", error=1, width=3, dataset="stem"):
    truth = np.arange(100, dtype=np.float32).reshape(10, 10)
    truth[2, 0] = np.nan
    h = np.zeros_like(truth, dtype=bool)
    h[2 : 2 + width, 2 : 2 + width] = True
    c = Case(key, dataset, key, group, 1, "blobs", 0, 7, truth, h)
    p = Prediction(np.where(h, truth + error, np.nan_to_num(truth)))
    return c, make_input(c, {}, 152026), p


def test_whole_origin_omitted_and_single_group_skipped():
    rows = [
        sample("a1", "a", 1),
        sample("a2", "a", 3),
        sample("b", "b", 9),
        sample("k1", "k", 30, dataset="kpfm"),
        sample("k2", "k", 50, dataset="kpfm"),
    ]
    cases = [c for c, _, _ in rows]
    predictions = {c.case_id: p for c, _, p in rows if c.dataset != "kpfm"}
    fits = sc.inner_bases(cases, 0, lambda c: predictions[c.case_id])
    assert set(fits) == {"stem"}
    for (c, x, p), expected in zip(rows[:3], (9, 9, np.sqrt(5)), strict=True):
        cal = fits[c.dataset][c.group_id]
        np.testing.assert_allclose(sc.std(cal, x, p)[c.holdout], expected)
    with pytest.raises(ValueError, match="outer Calibration"):
        sc.inner_bases([replace(cases[0], fold=0)], 0, lambda _: pytest.fail())
    assert sc.inner_bases(cases[-2:], 0, lambda _: pytest.fail()) == {}


def test_distance_falls_back_to_mask_then_channel_and_survives_refit():
    first = sample("a", "a", 1, width=5, dataset="kpfm")
    second = sample("b", "b", 3, width=1, dataset="kpfm")
    c, x, p = first
    cal = Calibrator("distance")
    cal.update(x, p, c.truth, c.holdout, c.image_id, c.group_id)
    assert [name for name, _ in sigma_paths(c, x, cal.state())] == ["channel"]
    states, _ = sc.refit([(a, b, d, {}, {}) for a, b, d in (first, second)])
    dist = Calibrator.from_state(states["distance"])
    paths = dict(sigma_paths(c, x, dist.state()))
    assert paths.keys() == {"mask", "distance"}
    np.testing.assert_array_equal(paths["mask"] | paths["distance"], c.holdout)
    assert not np.any(paths["mask"] & paths["distance"])
    assert paths["mask"][4, 4]
    mask = sc.std(Calibrator.from_state(states["mask"]), x, p)
    np.testing.assert_array_equal(
        sc.std(dist, x, p)[paths["mask"]], mask[paths["mask"]]
    )
    assert sc.choose({}) == sc.IDENTITY
    assert sc.inner_summary([]) == {key: {} for key in sc.VARIANTS}


def test_population_spread_excludes_only_zero_weights_in_B_and_hides_targets():
    case, x, p = sample()
    members = {"first": p.mean, "other": p.mean + 4, "unused": p.mean + 10}
    weights = {"first": 0.99, "other": 0.01, "unused": 0}
    all_members = sc.disagreement(x, members)
    active = sc.disagreement(x, members, weights)
    np.testing.assert_allclose(all_members[x.mask], np.std([0, 4, 10], ddof=0))
    np.testing.assert_array_equal(active[x.mask], 2)
    assert not active[~x.mask].any()
    assert not sc.disagreement(x, {"first": p.mean}, {"first": 1, "other": 0}).any()
    assert not sc.disagreement(x, members, {}).any()
    with pytest.raises(ValueError, match="Missing active"):
        sc.disagreement(x, {}, weights)
    # A deliberate attempt to supply target values through Input must fail.
    with pytest.raises(ValueError, match="hide"):
        sc.disagreement(replace(x, image=case.truth), members)
    changed = replace(case, truth=np.where(case.holdout, 1e5, case.truth))
    np.testing.assert_array_equal(
        sc.disagreement(make_input(changed, {}, 152026), members), all_members
    )


def test_one_zero_identity_and_every_grid_score_matches_full_frame():
    c, x, p = sample(error=0.25, width=6)
    d = np.where(x.mask, 0.2, 0).astype(np.float32)
    d[3, 3] = 1e-8
    s = np.where(x.mask, np.arange(100).reshape(10, 10) / 100, 0)
    before = p.mean.tobytes()
    assert sc.combine(d, None, sc.IDENTITY).tobytes() == d.tobytes()
    scores = sc.point_scores(c, p.mean, d, {"A": s, "B": s * 0})
    assert len(scores) == 45
    for (variant, (a, b)), pair in scores.items():
        expected = np.sqrt(
            (a * d.astype(float)) ** 2 + (b * s if variant == "A" else 0) ** 2
        )
        reference = evaluate(c.truth, c.holdout, p.mean, expected)
        assert pair == (reference["crps"], reference["coverage_90"])
    assert p.mean.tobytes() == before


def test_both_coverage_gates_and_order_of_relative_ties():
    def row(crps, overall=0.89, cutoff=0.86):
        return {"crps": crps, "coverage_90": overall, "cutoff_90": cutoff}

    scores = {
        sc.IDENTITY: row(1),
        (0.5, 0): row(0.1, 0.92),
        (0.75, 1): row(0.2, cutoff=0.95),
    }
    assert sc.choose(scores) == sc.IDENTITY
    scores.update({(1, 2): row(0.5), (1.5, 1): row(0.5004), (0.75, 0.5): row(0.5006)})
    assert sc.choose(scores) == (1.5, 1)
    scores[(1.25, 1)] = row(0.5001)
    assert sc.choose(scores) == (1.25, 1)
    scores[(0.75, 1)] = row(0.5004)
    assert sc.choose(scores) == (0.75, 1)
    scores[sc.IDENTITY] = row(0.50045)
    assert sc.choose(scores) == sc.IDENTITY


def test_equal_repeats_images_cells_and_cutoff_weight():
    c, _, _ = sample()
    key = ("A", sc.IDENTITY)
    rows = [
        (c, {key: (0.1, 0.3)}),
        (replace(c, replicate=1), {key: (0.3, 0.5)}),
        (replace(c, image_id="two"), {key: (0.6, 0.8)}),
        (replace(c, mask_kind="cutoff"), {key: (0.2, 1)}),
    ]
    result = sc.inner_summary(rows)["A"][sc.IDENTITY]
    assert result == pytest.approx({"crps": 0.3, "coverage_90": 0.8, "cutoff_90": 1})


def test_mixed_mean_and_weights_must_match_archive():
    _, x, p = sample(dataset="kpfm")
    members = {n: p.mean.copy() for n in ("biharmonic", "harmonic", "nlm")}
    p.metadata = {
        "weights": dict.fromkeys(members, 1 / 3),
        "gram": np.zeros((3, 3)),
        "checks": [{}, {}],
        "candidates": dict.fromkeys(members),
    }
    check_mixture(x, p, members)
    members["nlm"][3, 3] += 1
    with pytest.raises(ValueError, match="reproduce"):
        check_mixture(x, p, members)
    p.metadata["weights"]["nlm"] = 0
    with pytest.raises(ValueError, match="weights"):
        check_mixture(x, p, members)


def test_permutation_is_the_audit_seed_on_h_only_and_respects_upper_edges():
    from research.spreadcal_evaluate import permuted

    truth = np.full((3, 34), np.nan)
    truth[:, 0] = 0
    h = np.zeros_like(truth, dtype=bool)
    h[:, [1, 2, 4, 8, 16, 32]] = True
    truth[h] = 1
    c = Case("one", "stem", "one", "g", 0, "cutoff", 0, 7, truth, h)
    x = make_input(c, {}, 152026)
    spread = np.full_like(truth, -1.0)
    spread[h] = np.arange(18).reshape(6, 3).T.ravel()
    original = spread.copy()
    # SHA-256("152026/one")[:8] in little endian = 13069486118051929585.
    expected = [
        [0, 1, 2],
        [3, 5, 4],
        [6, 7, 8],
        [11, 10, 9],
        [14, 12, 13],
        [15, 16, 17],
    ]
    result = permuted(c, x, spread)
    np.testing.assert_array_equal(result[h].reshape(3, 6).T, expected)
    np.testing.assert_array_equal(result[~h], original[~h])
    np.testing.assert_array_equal(spread, original)


def test_replaceable_ensemble_identity_and_retention(tmp_path):
    from research.spreadcal_evaluate import PAIRED, SW, predictions, retain

    c, x, p = sample()
    p.metadata = {"weights": {"left": 1.0, "right": 0.0}}
    members = {"left": p.mean, "right": p.mean + 3}
    extra = {"axes": p.mean.copy()}
    states, _ = sc.refit([(c, x, p, members, extra)])
    models = {n: Calibrator.from_state(state) for n, state in states.items()}
    pairs = {"A": (1, 1), "B": (1, 1), "factor": (1, 0)}
    arrays = predictions(c, x, p, members, extra, models, pairs)
    assert all(arrays[k][0] is p.mean for k in SW)
    for k in ("B", "factor"):
        np.testing.assert_array_equal(arrays[k][1], arrays["distance"][1])
    assert np.all(arrays["A"][1][x.mask] > arrays["distance"][1][x.mask])
    path = tmp_path / "standard.npz"
    retain(path, arrays, p)
    with np.load(path, allow_pickle=False) as archive:
        assert archive["mean"].tobytes() == p.mean.tobytes()
        assert "std_permuted" not in archive
        for key in set(PAIRED) - {"permuted"}:
            assert archive["std_" + key].tobytes() == arrays[key][1].tobytes()


def test_choice_cannot_be_silently_modified(tmp_path):
    from trustfill.storage import digest, save_json

    d = {
        "code": sc.selection_code(),
        "proof": digest({}),
        "choices": {k: {} for k in ("quick", "0", "1", "2", "3", "4")},
    }
    path = tmp_path / f"choices-{digest(d)}.json"
    save_json(path, d)
    assert sc.locked(path, {}) == d["choices"]
    d["choices"]["0"] = {"A": [1.0, 2.0]}
    save_json(path, d)
    with pytest.raises(ValueError, match="decisions"):
        sc.locked(path, {})


def test_deletion_stability_sign_width_coverage_and_cheaper_tie():
    from research.spreadcal_report import decide

    summaries = {
        key: {k: {"coverage_90": 0.88, "crps": 0.02} for k in ("A", "B", "distance")}
        for key in ("all/all", "all/mask/cutoff")
    }
    comparisons = {
        scope: {
            f"{left}-{right}": {"delta": -0.01, "width": 0.009, "max": -0.001}
            for left in ("A", "B")
            for right in ("factor", "distance")
        }
        for scope in ("all", "without_stem")
    }
    assert decide(summaries, comparisons)["proposal"] == "B"
    comparisons["without_stem"]["B-factor"]["width"] = 0.01
    assert decide(summaries, comparisons)["proposal"] == "A"
    comparisons["all"]["A-distance"]["max"] = 0
    assert decide(summaries, comparisons)["proposal"] is None
    comparisons["all"]["A-distance"]["max"] = -0.001
    summaries["all/mask/cutoff"]["A"]["coverage_90"] = 0.93
    assert decide(summaries, comparisons)["proposal"] is None


def test_paired_omissions_remove_all_related_channels():
    from research.spreadcal_report import CONTRASTS, paired
    from trustfill.api import DATASETS, MASKS

    c, _, _ = sample()
    rows = []
    for channel in DATASETS:
        for kind in MASKS:
            for g in ("a", "b"):
                key = channel + g
                case = replace(
                    c, image_id=key, dataset=channel, mask_kind=kind, group_id=g
                )
                vals = {name: {"crps": 0.5} for pair in CONTRASTS for name in pair}
                vals["A"]["crps"] += (0.25 if g == "a" else -0.125) * (
                    2 if channel == "stem" else 1
                )
                rows.append((case, {"scores": vals}))
    result = paired(rows)
    assert result["all"]["A-factor"]["omitted"] == pytest.approx({"a": -0.15, "b": 0.3})
    assert result["without_stem"]["A-factor"]["delta"] == pytest.approx(0.0625)


def test_pixel_routes_use_the_same_support_and_drop_undefined_correlations():
    from research.spreadcal_report import PAIRED, matched_paths

    c, _, _ = sample()
    scores = {label: {"nrmse": 1, "crps": 2, "unc_err_corr": 0.6} for label in PAIRED}
    partial = {label: {"nrmse": 2, "crps": 3, "unc_err_corr": None} for label in PAIRED}
    row = {
        "scores": scores,
        "paths": [
            {"pixels": 8, "tags": ["support/distance"], "scores": scores},
            {"pixels": 1, "tags": ["support/fallback"], "scores": partial},
        ],
    }
    paths = matched_paths([(c, row)])
    fallback = paths["support/fallback"]
    assert fallback["pixels"] == 1
    assert fallback["axes"]["crps"] == fallback["A"]["crps"] == 3
    assert fallback["B"]["unc_err_corr"] is None
    row["paths"].pop()
    with pytest.raises(ValueError, match="Unpaired"):
        matched_paths([(c, row)])


def test_original_export_accepts_only_verified_active_means():
    from research.spreadcal_export import ActiveSigma

    c, x, p = sample()
    states, _ = sc.refit([(c, x, p, {}, {})])
    cal = ActiveSigma({"states": states, "pairs": {"B": [1, 1]}})
    weights = {"a": 0.25, "b": 0.75, "unused": 0.0}
    members = {"a": p.mean - 3, "b": p.mean + 1}
    with pytest.raises(ValueError, match="active"):
        cal.add(x, p.mean, dict(members, unused=p.mean), weights)
    with pytest.raises(ValueError, match="original mean"):
        cal.add(x, p.mean + 1, members, weights)
    cal.add(x, p.mean, members, weights)
    expected = sc.combine(
        sc.std(cal.distance, x, p), sc.disagreement(x, members), (1, 1)
    )
    np.testing.assert_array_equal(cal.predict(x, p), expected)
    with pytest.raises(ValueError, match="duplicate"):
        cal.add(x, p.mean, members, weights)


def test_path_contributions_preserve_full_cell_weights():
    from research.spreadcal_report import contributions

    c, _, _ = sample()
    rows = []
    for mask, zero, val in (
        ("lakes", [], 0.1),
        ("blobs", ["a"], 0.2),
        ("blobs", ["a", "b"], 0.3),
    ):
        scores = {"A": {"crps": val}, "B": {"crps": val}, "distance": {"crps": 0.3}}
        rows.append(
            (
                replace(c, mask_kind=mask),
                {
                    "scores": scores,
                    "members": 3,
                    "zero": zero,
                    "signatures": {"A": val, "B": val, "distance": 0.3},
                },
            )
        )
    parts = contributions(rows)
    assert parts["all_active"]["B_delta"] == pytest.approx(-0.1)
    assert parts["some_zero"]["B_delta"] == pytest.approx(-0.025)
    assert parts["one_active"]["B_changed"] == 0
    assert sum(r["A_delta"] for r in parts.values()) == pytest.approx(-0.125)
