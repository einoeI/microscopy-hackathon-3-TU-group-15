"""The fixed choice and deployment gate are independent of Train wins."""

from types import SimpleNamespace

import numpy as np
import pytest

from research import regionprobe_finalist as export
from research import regionprobe_report as report
from research.regionprobe_report import IMAGE, MAIN, OLD
from trustfill.storage import checksum, save_json


def comparisons():
    def block(n, groups):
        return {
            "cases": n,
            "groups": groups,
            "omissions": groups,
            "delta": [-0.002, 0],
            "width": [0.001, 0],
            "high": [-0.001, 0],
        }

    return {
        name: {"all": {"all": block(3660, 94), "without_stem": block(3090, 75)}}
        for name in report.SIMPLE
    }


def test_package_requires_strict_win_and_all_without_stem_omissions():
    paired = comparisons()
    summary = {
        "paired": paired,
        "decision": report.decision(paired),
        "reference": report.REFERENCE,
    }
    export.eligible(summary)
    for name in report.SIMPLE:
        trial = comparisons()
        trial[name]["all"]["all"]["width"][0] = 0.002
        assert not report.decision(trial)["eligible"]
    paired[OLD]["all"]["without_stem"]["high"][0] = 0.0
    assert not report.decision(paired)["eligible"]
    with pytest.raises(ValueError, match="verified win"):
        export.eligible(summary)
    paired[OLD]["all"]["all"]["omissions"] -= 1
    with pytest.raises(ValueError, match="Incomplete"):
        report.decision(paired)


def test_overlapping_reasons_and_empty_regions_count_once():
    c = SimpleNamespace(
        case_id="id",
        image_id="one",
        dataset="stem",
        mask_kind="lakes",
        holdout=np.ones((1, 3), bool),
    )
    two = {
        "checks": 2,
        "routes": ["fit", "deep", "deep"],
        "probe_px": [64, 32, 0],
        "mass": [2, 1, 0],
        "deepest": 3,
        "failed": {},
        "probe_failures": {},
    }
    four = dict(
        two, checks=4, routes=["fit", "fit", "deep"], probe_px=[128, 64, 0], deepest=5
    )
    info = {OLD: two, MAIN: four, IMAGE: dict(four, routes=["fit"])}
    scores = {
        "id": {
            n: {"nrmse": k, "crps": k / 2}
            for k, n in enumerate((MAIN, OLD, IMAGE, "axes"))
        }
    }
    result = report.diagnostics([c], {"id": {"support": info, "paths": []}}, scores)
    prev, now = (result["regions"][n]["lakes"] for n in (OLD, MAIN))
    assert prev["active"] == 2 and prev["empty"] == 1
    assert prev["few"] == prev["both"] == prev["anchor"] == 1
    assert now["few"] == now["anchor"] == 0
    assert result["change"]["released"]["axes"] == [3, 1.5]


def test_calibration_choice_rejects_leakage_and_uses_tolerance(tmp_path):
    save_json(tmp_path / "run.json", {})
    record = {
        "run_sha256": checksum(tmp_path / "run.json"),
        "folds": {
            str(k): {
                "calibration_fold": (k + 1) % 5,
                "inner_crps": {"constant": 1.0009, "mask": 1.0, "distance": 1.0},
                "selected": "constant",
            }
            for k in range(5)
        },
    }
    for n in (MAIN, IMAGE):
        save_json(tmp_path / report.FOLDER / f"calibration-{n}.json", record)
    assert report.choices(tmp_path)[MAIN] == record
    for bad in ({"selected": "distance"}, {"calibration_fold": 0}):
        modified = dict(
            record, folds=record["folds"] | {"0": record["folds"]["0"] | bad}
        )
        save_json(tmp_path / report.FOLDER / f"calibration-{MAIN}.json", modified)
        with pytest.raises(ValueError, match="Calibration"):
            report.choices(tmp_path)


def test_reject_modified_control_file_before_reading_any_results(tmp_path):
    save_json(tmp_path / "regionweight_report/case_scores.json", {})
    with pytest.raises(ValueError, match="controls"):
        report.reference(tmp_path, [], {})


def test_reference_catalog_keeps_quick_and_all_five_pins():
    from research import lookup_oof as oof

    frozen = oof.read("configs/regionweight-finalist.json")
    spec = report.catalog("test")
    assert set(spec["methods"]) == {"axes", MAIN, IMAGE}
    for name in (MAIN, IMAGE):
        for key in ("checkpoint", "quick", "full"):
            assert spec["methods"][name][key] == frozen[key]
