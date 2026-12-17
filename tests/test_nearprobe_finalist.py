"""Offline gate and majority vote for #78."""

import pytest

from research import nearprobe_finalist as export
from research import nearprobe_report as report


def test_rehearsal_checks_gate_and_rejects_missing_or_altered_decision():
    logs = [
        {
            "free": report.BASE,
            "choice": "four",
            "scores": {"random_four": 1.0, report.BASE: 1.1},
        }
        for _ in range(5)
    ]
    win = {
        "cases": 3660,
        "delta": [-2.0],
        "width": [1.0],
        "high": [-0.1],
        "omissions": 3,
        "groups": 3,
    }
    pairs = {
        left + "-" + right: {
            "all": {"all": win.copy(), "without_stem": dict(win, cases=3090)}
        }
        for left in (report.MAIN, report.CONTROL)
        for right in ("harmonic", "wavelet", "fixedweight", report.BASE, report.CONTROL)
        if left != right
    }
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
