"""Small examples for paired influence, seams and the variation of the weights."""

from types import SimpleNamespace

import numpy as np
import pytest

from examples import regionweight as rw
from research import regionweight_diagnostics as diag
from research import regionweight_stats as stats


def item(i, image, group, mask="lakes"):
    return SimpleNamespace(
        case_id=str(i),
        image_id=str(image),
        group_id=str(group),
        fold=0,
        dataset="kpfm",
        mask_kind=mask,
    )


def test_paired_uses_images_and_intact_cells():
    rows = [
        (item(i, im, im, k), [v, v / 2, 0, 0])
        for i, (im, k, v) in enumerate(
            (
                (0, "cutoff", 1.0),
                (1, "lakes", 0.3),
                (2, "lakes", 0.6),
                (2, "lakes", 0.8),
            )
        )
    ]
    result = stats.paired(rows)
    assert result["groups"] == 3 and result["omissions"] == 2
    np.testing.assert_allclose(result["delta"], [0.75, 0.375])
    np.testing.assert_allclose(result["low"], [0.65, 0.325])
    np.testing.assert_allclose(result["high"], [0.85, 0.425])
    with pytest.raises(ValueError):
        stats.paired(rows * 2)


def test_paired_flags_sign_changes_and_small_differences():
    rows = [(item(i, i, i), [v, 0.0, 0.5, 0.0]) for i, v in enumerate((0.1, 0.9, 0.51))]
    assert stats.paired(rows)["inconclusive"] == [True, True]


def test_region_change_does_not_create_a_jump_for_agreeing_members():
    mask = np.array([[False, True, True, True]])
    case = SimpleNamespace(holdout=mask, truth=np.array([[0.0, 1.0, 2.0, 3.0]]))
    x = SimpleNamespace(mask=mask)
    pi = rw.membership("lakes", 3, np.array([1.0, 4.0, 12.0]))
    means = {k: case.truth for k in (*rw.VARIANTS, "axes")}
    edges = diag.boundaries(case, x, means, pi, pi, [case.truth] * 3)
    assert edges["boundary"]["n"] == 2
    assert edges["boundary"]["weight_term"] == 0
    assert edges["boundary"]["regionweight_error"] == 0
    assert edges["boundary"]["regionweight"] == pytest.approx(1 / 3)


def test_spread_separates_images_from_replicates_and_regions():
    values = []
    for i, w in enumerate((0.0, 1.0, 0.5, 0.5)):
        values.append(
            (
                item(i, i // 2, i // 2),
                {
                    "mass": [1.0, 1.0, 0.0],
                    "weights": [[w, 1 - w], [1 - w, w], [0.5, 0.5]],
                    "probe_px": [0.0, 200.0, 0.0],
                    "deepest": 2.0,
                    "routes": ["few", "deep", "deep"],
                    "failed": {},
                    "probe_failures": {},
                },
            )
        )
    result = diag.spread(values)
    assert result["between"] == 0
    assert result["within"] == pytest.approx(0.25)
    counts = diag.anchor_counts(values)
    assert counts["anchor"] == 8 and counts["empty"] == 4
    assert counts["few"] == counts["deep"] == 4
    assert counts["both"] == 0 and counts["all_anchor"] == 4


def test_routes_count_only_contributing_members_and_separate_overlap():
    c = item(0, 0, 0)
    c.holdout = np.ones((1, 2), dtype=bool)
    main = rw.VARIANTS[0]
    meta = {
        "names": ["harmonic", "wavelet"],
        "weights": [[1, 0], [1, 0], [0, 1]],
        "mass": [1, 1, 0],
        "routes": ["fit", "deep", "deep"],
        "probe_px": [70.0, 1.0, 0.0],
        "deepest": 2.0,
        "failed": {},
        "probe_failures": {},
    }
    rows = {n: {"nrmse": k, "crps": 0.1} for k, n in enumerate((main, "axes"))}
    labels = {
        label: scores
        for label, _, scores in diag.paths(
            c,
            {main: None, "axes": None},
            rows,
            {main: meta},
            {"harmonic": {"fallback_reason": None}, "wavelet": {}},
            np.array([[0.7, 0.9], [0.3, 0.1], [0, 0]]),
            {"rule": "self", "ridge": 0.02},
        )
    }
    assert labels["active/1"] == labels["reason/both"] == [0, 0.1, 1, 0.1]
    assert "member/wavelet" not in labels
    assert "reason/deep_only" not in labels
    assert "case/partial_anchor" in labels


def test_member_failure_does_not_shift_columns_between_images():
    result = diag.aligned_weights(
        {"names": ["a", "c"], "weights": [[0.25, 0.75]], "candidates": {}},
        ["a", "b", "c"],
    )
    assert result == {"names": ["a", "b", "c"], "weights": [[0.25, 0, 0.75]]}


def test_control_routes_score_the_corresponding_control():
    _, image, learned = rw.VARIANTS
    c = item(0, 0, 0)
    c.holdout = np.ones((1, 2), dtype=bool)
    rows = {
        n: {"nrmse": k, "crps": 0.1} for k, n in enumerate((image, learned, "axes"))
    }
    meta = {
        image: {"routes": ["fit"]},
        learned: {
            "anchor": "cell",
            "anchor_regions": ["region", "fallback_cell", "fallback_cell"],
            "mass": [1.5, 0.5, 0],
        },
    }
    pairs = {label: pair for label, _, pair in diag.controls(c, rows, meta)}
    assert pairs["l1/fit"] == [0, 0.1, 2, 0.1]
    assert pairs["control/1/fallback_cell"] == [1, 0.1, 2, 0.1]
    assert "control/2/fallback_cell" not in pairs


def test_deployment_width_tie_or_single_group_flip_is_not_a_win():
    group = {
        "groups": 4,
        "omissions": 4,
        "delta": [-0.125, -0.02],
        "high": [-0.01, 0],
        "width": [0.125, 0],
    }
    assert not stats.wins(group)
    assert stats.stable_without_stem(group)
    assert stats.wins(dict(group, width=[0.1, 0]))
    assert not stats.stable_without_stem(dict(group, high=[0, 0]))
    assert not stats.stable_without_stem(dict(group, omissions=3))


def test_changed_calibration_decision_does_not_reach_validation(tmp_path, monkeypatch):
    from research import regionweight_report as report
    from trustfill.storage import checksum, save_json

    full = tmp_path / "full"
    save_json(full / "run.json", {"folds": list(range(5))})
    record = {
        "run_sha256": checksum(full / "run.json"),
        "folds": {
            str(k): {
                "calibration_fold": (k + 1) % 5,
                "selected": "constant",
                "states": {"constant": {}, "mask": {}, "distance": {}},
                "inner_crps": {"constant": 1.0009, "mask": 1.0, "distance": 1.0},
            }
            for k in range(5)
        },
        "pooled_calibration": {"constant": {"kind": "constant"}},
    }
    folder = full / "regionweight_report"
    for name in rw.VARIANTS:
        save_json(folder / f"calibration-{name}.json", record)
    monkeypatch.setattr(report.finalists, "read_choices", lambda *_: {})
    assert report.choices(full, full, None)[rw.VARIANTS[0]] == record
    record["folds"]["2"]["selected"] = "distance"
    save_json(folder / "calibration-regionweight.json", record)
    with pytest.raises(ValueError, match="different calibration rule"):
        report.choices(full, full, None)
