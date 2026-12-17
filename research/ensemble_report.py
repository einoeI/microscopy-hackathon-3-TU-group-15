"""Shared run checks and paired summaries for the probe ensembles."""

import numpy as np

from research import finalists, finalists_calibration
from research import finalists_report as audit
from research import lookup_oof as oof
from research.lookup_fit import id_hash
from trustfill import data
from trustfill.storage import checksum


def native_run(run, config, cases):
    """Check all paired rows before summarising the archived constant calibration."""
    info, pairs = oof.checked_run(run, config, cases)
    rows = [row for pair in pairs.values() for row in pair.values()]
    if any(
        row["psnr"] > 100 or not np.isfinite([row["nrmse"], row["crps"]]).all()
        for row in rows
    ):
        raise ValueError(f"{run.name}: invalid native metrics")
    return pairs, {
        "cases": len(pairs),
        "ids_sha256": id_hash(pairs),
        "commit": info["environment"]["commit"],
        "summary": audit.summaries(rows)["all/all"],
        "inference_s": {
            name: sum(pair[name]["inference_s"] for pair in pairs.values())
            for name in config["methods"]
        },
    }


def native_runs(experiment, root, cases, quick, standard, full):
    """Summarise all three modes. Keep only the Full pairs for the comparison."""
    runs = {}
    for mode, run in (("quick", quick), ("standard", standard), ("full", full)):
        pairs, summary = native_run(run, experiment(root, mode), cases)
        runs[mode] = {
            "name": run.name,
            "results_sha256": checksum(run / "results.json"),
            **summary,
        }
        if mode == "full":
            full_pairs = pairs
    return full_pairs, runs


def checked_records(folder, cases):
    """Require the exact case IDs in each fold, even when the union is complete."""
    records = {}
    for fold in range(data.FOLDS):
        part = oof.read(folder / f"checked-{fold}.json")
        if part.keys() != {c.case_id for c in cases if c.fold == fold}:
            raise ValueError(f"{folder.name}: inconsistent case IDs in fold {fold}")
        records.update(part)
    return records


def calibration_choices(full, folder, methods):
    """Bind the saved choice to this run and the next fold's inner scores."""
    choices = {}
    spec = finalists.settings()
    for name in methods:
        record = oof.read(full / folder / f"calibration-{name}.json")
        if record["run_sha256"] != checksum(full / "run.json"):
            raise ValueError(f"{name}: different calibration source")
        for fold in range(data.FOLDS):
            item = record["folds"][str(fold)]
            if item["calibration_fold"] != (fold + 1) % data.FOLDS:
                raise ValueError(f"{name}/{fold}: wrong Calibration fold")
            expected = finalists_calibration.choose(item["inner_crps"], spec)
            if item["selected"] != expected:
                raise ValueError(f"{name}/{fold}: different Calibration-only choice")
        choices[name] = record
    return choices
