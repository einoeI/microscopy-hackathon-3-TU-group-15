"""Checks on the geometry gate, paired estimates, paths and deployment rule."""

from types import SimpleNamespace

import pytest

from examples import nearprobe
from research import nearprobe_fit as fit
from research import nearprobe_geometry as geometry
from research import nearprobe_report as report
from trustfill.api import MASKS


def cases():
    for mask in MASKS:
        for i in range(3):
            yield SimpleNamespace(
                case_id=f"{mask}-{i}",
                dataset="kpfm",
                mask_kind=mask,
                group_id=f"g{i}",
                image_id=f"im{i}",
                fold=2,
            )


def test_distance_alone_cannot_activate_a_mask_and_one_group_cannot_decide():
    rows = []
    for c in cases():
        metrics = {f"w_{k}": 1.0 for k in geometry.FEATURES}
        control = dict(metrics, g90=10.0)
        ring = dict(metrics, g90=3.0)
        if c.mask_kind == "lakes":
            ring["w_depth"] = 0.9
        if c.mask_kind == "random_lines" and c.image_id == "im0":
            ring["w_fill"] = 0.5
        if c.mask_kind == "blobs":
            ring["w_aspect"] = 1.1
        rows.append(
            (
                c,
                {
                    "target": {"depth": 2.0},
                    "random": control,
                    "ring": ring,
                    "paths": [{"copied": 1}],
                },
            )
        )
    result = geometry.summarize(rows)
    assert result["active"] == ["lakes"]
    assert result["masks"]["lakes"]["closer"] == ["depth"]
    assert result["masks"]["random_lines"]["comparison"]["fill"]["high"] == 0


def test_four_vs_two_is_paired_with_and_without_depth_matching():
    rows = []
    for c in cases():
        scores = dict.fromkeys(fit.OPTIONS, 1.0)
        scores.update(random_four=0.9, random_four_r=1.5, four=0.7, four_r=0.95)
        rows.append((c, scores))
    result = fit.contrasts(rows)
    random = result["random_count"]["all"]
    assert random["cases"] == 18 and random["omissions"] == 3
    assert random["delta"] == pytest.approx([-0.1, 0.5])
    assert result["four"]["blobs"]["delta"] == pytest.approx([-0.2, -0.55])
    assert result["two"]["lakes"]["inconclusive"] == [True, True]


def test_fallback_partitions_are_disjoint_and_against_paired_axes():
    assert (
        report.placement({"placement": [{"path": "copy"}, {"path": "random"}]})
        == "mixed"
    )
    with pytest.raises(ValueError, match="Unexpected"):
        report.placement({"placement": [{"path": "unknown"}]})
    subset = list(cases())
    records = {}
    for c in subset:
        info, paths = {}, []
        for n in nearprobe.VARIANTS:
            fallback = c.image_id == "im0"
            route = "few" if fallback else "fit"
            path = (
                "control"
                if n == report.CONTROL
                else ("random" if fallback else "mixed")
            )
            info[n] = {
                "route": route,
                "effective": 63 if fallback else 64,
                "placement": [{"path": path, "copied": 0 if fallback else 4}],
            }
            for category in ("placement/" + path, "support/" + route):
                paths.append((n + "/model/" + category, 5, [1, 2, 3, 4]))
        records[c.case_id] = {"info": info, "paths": paths}
    counts, paths = report.diagnostics(subset, records)
    assert counts[report.MAIN]["lakes"]["routes"] == {"fit": 2, "few": 1}
    route = paths[report.MAIN + "/model/placement/random"]
    assert route["cases"] == len(MASKS) and route["pixels"] == len(MASKS) * 5
    assert route["method"] == [1, 2] and route["axes"] == [3, 4]
    records[subset[0].case_id]["info"][report.MAIN]["effective"] = 64
    with pytest.raises(ValueError, match="support"):
        report.diagnostics(subset, records)


def test_decision_needs_full_margin_train_consent_and_no_stem_stability():
    win = {"delta": [-2.0], "width": [1.0], "high": [-0.1], "omissions": 3, "groups": 3}
    pairs = {
        name + "-" + n: {"all": {"all": win.copy(), "without_stem": win.copy()}}
        for name in nearprobe.VARIANTS
        for n in ("wavelet", "fixedweight", "harmonic", fit.BASE, report.CONTROL)
        if name != n
    }
    free = {report.MAIN: ["four"] * 5, report.CONTROL: ["random_four"] * 5}
    assert report.decision(pairs, free)["proposal"] == report.MAIN
    assert report.decision(pairs, {n: [fit.BASE] for n in free})["proposal"] is None
    # A tie in the ring comparison leaves the simpler control in front.
    pairs[report.MAIN + "-" + report.CONTROL]["all"]["all"]["width"] = [2.0]
    assert report.decision(pairs, free)["proposal"] == report.CONTROL
    pair = pairs[report.CONTROL + "-" + fit.BASE]["all"]
    pair["without_stem"]["high"] = [0.0]
    assert report.decision(pairs, free)["proposal"] is None
    pair["without_stem"] = win
    pair["all"]["width"] = [2.0]
    assert report.decision(pairs, free)["proposal"] is None


def test_control_must_beat_baseline_itself_and_cannot_switch_to_better_r():
    log = {
        "free": fit.BASE,
        "choice": "four",
        "scores": {fit.BASE: 1.001, "random_four": 1.0, "random_four_r": 0.5},
    }
    assert report.train_decisions([log])[report.CONTROL] == [fit.BASE]
    log["scores"][fit.BASE] = 1.002
    assert report.train_decisions([log]) == {
        report.MAIN: [fit.BASE],
        report.CONTROL: ["random_four"],
    }
