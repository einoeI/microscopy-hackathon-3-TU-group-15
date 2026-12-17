"""The fixed choice and deployment gate are independent of Train wins."""

from types import SimpleNamespace

import numpy as np
import pytest

from examples import nearprobe, nearweight, regionweight
from research import (
    finalists_add,
    holeweight_report,
    nearprobe_report,
    nearweight_report,
    regionweight_report,
)
from research import regionprobe_finalist as export
from research import regionprobe_report as report
from research.regionprobe_report import IMAGE, MAIN, OLD
from tests.helpers import choice_file, winning_pairs
from trustfill.storage import checksum, save_json


def test_package_requires_strict_win_and_all_without_stem_omissions():
    paired = winning_pairs(report.SIMPLE)
    summary = {
        "paired": paired,
        "decision": report.decision(paired),
        "reference": report.REFERENCE,
    }
    export.eligible(summary)
    for name in report.SIMPLE:
        trial = winning_pairs(report.SIMPLE)
        trial[name]["all"]["all"]["width"][0] = 0.002
        assert not report.decision(trial)["eligible"]
    subset = paired[OLD]["all"]["without_stem"]
    subset["omissions"] -= 1
    assert not report.decision(paired)["eligible"]
    subset["omissions"] += 1
    subset["high"][0] = 0.0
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


@pytest.mark.parametrize(
    "reader,folder,names",
    [
        (regionweight_report.choices, "regionweight_report", regionweight.VARIANTS),
        (nearweight_report.choices, "nearweight_report", nearweight.VARIANTS),
        (nearprobe_report.decisions, nearprobe_report.FOLDER, nearprobe.VARIANTS),
        (
            holeweight_report.decisions,
            holeweight_report.FOLDER,
            holeweight_report.METHODS,
        ),
        (report.choices, report.FOLDER, (MAIN, IMAGE)),
    ],
)
def test_calibration_choice_checks_run_rotation_and_tolerance(
    tmp_path, reader, folder, names
):
    full, strong = tmp_path / "full", tmp_path / "strong"
    save_json(full / "run.json", {"method": names[0]})
    losses = dict(constant=1.0009, mask=1.0, distance=1.0)
    folds = {
        str(k): dict(
            calibration_fold=(k + 1) % 5,
            inner_crps=losses,
            selected="constant",
            states=dict.fromkeys(losses, {}),
        )
        for k in range(5)
    }
    record = dict(run_sha256=checksum(full / "run.json"), folds=folds)
    args = (full,)
    if reader in (regionweight_report.choices, nearweight_report.choices):
        save_json(strong / "run.json", {"method": "strongweight"})
        source = dict(record, run_sha256=checksum(strong / "run.json"))
        path = choice_file(
            strong, finalists_add.strongweight_spec(), {"strongweight": source}
        )
        args = full, strong, path
    for name in names:
        save_json(full / folder / f"calibration-{name}.json", record)
    choices = reader(*args)
    assert all(choices[n] == record for n in names)
    target = full / folder / f"calibration-{names[0]}.json"
    for bad in ({"selected": "distance"}, {"calibration_fold": 4}):
        changed = dict(record, folds=folds | {"4": folds["4"] | bad})
        save_json(target, changed)
        with pytest.raises(ValueError, match="(?i)calibration"):
            reader(*args)
    save_json(target, dict(record, run_sha256="wrong"))
    with pytest.raises(ValueError, match="(?i)calibration source"):
        reader(*args)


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
