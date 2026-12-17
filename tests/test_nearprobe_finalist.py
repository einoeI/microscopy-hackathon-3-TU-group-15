"""Offline gate and majority vote for #78."""

import pytest

from research import nearprobe_finalist as export
from research import nearprobe_report as report
from tests.helpers import winning_pairs


def contrasts():
    controls = ("harmonic", "wavelet", "fixedweight", report.BASE, report.CONTROL)
    return winning_pairs(
        f"{left}-{right}"
        for left in (report.MAIN, report.CONTROL)
        for right in controls
        if left != right
    )


def test_decision_needs_full_margin_train_consent_and_no_stem_stability():
    pairs = contrasts()
    free = {report.MAIN: ["four"] * 5, report.CONTROL: ["random_four"] * 5}
    assert report.decision(pairs, free)["proposal"] == report.MAIN
    assert report.decision(pairs, {n: [report.BASE] for n in free})["proposal"] is None
    # A tie in the ring comparison leaves the simpler control in front.
    pairs[report.MAIN + "-" + report.CONTROL]["all"]["all"]["width"] = [0.002]
    assert report.decision(pairs, free)["proposal"] == report.CONTROL
    pair = pairs[report.CONTROL + "-" + report.BASE]["all"]
    pair["without_stem"]["high"] = [0.0]
    assert report.decision(pairs, free)["proposal"] is None
    pair["without_stem"]["high"] = [-0.001]
    pair["all"]["width"] = [0.002]
    assert report.decision(pairs, free)["proposal"] is None


def test_rehearsal_checks_gate_and_rejects_missing_or_altered_decision():
    logs = [
        {
            "free": report.BASE,
            "choice": "four",
            "scores": {"random_four": 1.0, report.BASE: 1.1},
        }
        for _ in range(5)
    ]
    pairs = contrasts()
    evidence = {
        "paired": pairs,
        "decision": report.decision(pairs, report.train_decisions(logs)),
    }
    assert export.eligible(evidence, logs) == report.CONTROL
    subset = pairs[report.CONTROL + "-" + report.BASE]["all"]["without_stem"]
    subset["cases"] -= 1
    with pytest.raises(ValueError, match="without STEM"):
        export.eligible(evidence, logs)
    subset["cases"] += 1
    subset["high"] = [0.1]
    with pytest.raises(ValueError, match="eligible"):
        export.eligible(evidence, logs)
    evidence["decision"] = report.decision(pairs, report.train_decisions(logs))
    with pytest.raises(ValueError, match="eligible"):
        export.eligible(evidence, logs)


def test_pooled_vote_uses_frozen_calibrations_and_simpler_tie_break():
    votes = ["constant", "distance", "mask", "distance", "mask"]
    record = {"folds": {str(k): {"selected": v} for k, v in enumerate(votes)}}
    record["pooled_calibration"] = {
        "mask": {"kind": "mask", "cases": 3660, "images": 122}
    }
    assert export.pooled(record, votes)["proposed_kind"] == "mask"
    with pytest.raises(ValueError, match="votes"):
        export.pooled(record, ["distance"] * 5)
