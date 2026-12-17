"""Offline-only #93 preview. Pool raw Calibration errors only after the #32 gate."""

import argparse
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from examples import regionprobe
from research import finalists, finalists_add, finalists_calibration, finalists_preview
from research import lookup_oof as oof
from research import regionprobe_report as report
from research import regionweight_finalist as previous
from research.regionprobe_prepare import MAIN, experiment
from trustfill import data
from trustfill.adapters import make_input
from trustfill.calibration import Calibrator
from trustfill.storage import checksum, digest, load_prediction, save_json


def eligible(summary):
    gate = report.decision(summary["paired"])
    if (
        gate != summary["decision"]
        or not gate["eligible"]
        or summary["reference"] != report.REFERENCE
    ):
        raise ValueError("No verified win against #76 and all simpler controls")


def pool(full, info, cases, summary, spec):
    record = report.choices(full)[MAIN]
    votes = [record["folds"][str(k)]["selected"] for k in info["folds"]]
    if (
        votes != summary["calibration"][MAIN]
        or checksum(full / report.FOLDER / f"calibration-{MAIN}.json")
        != summary["calibration_sha256"][MAIN]
    ):
        raise ValueError("Changed fold decisions")
    kind = max(spec["calibrations"], key=Counter(votes).__getitem__)
    cal = Calibrator(kind)
    for k in info["folds"]:
        cache = finalists_calibration.raw_folder(full, info, MAIN, k)
        hashes = {}
        for c in data.select(cases, "full", k, "calibration"):
            x = make_input(c, {}, spec["seed"])
            pred, _ = load_prediction(cache / f"{c.case_id}.npz")
            hashes[c.case_id] = oof.mean_hash(pred.mean)
            cal.update(x, pred, c.truth, c.holdout, c.image_id, c.group_id)
        if digest(hashes) != record["folds"][str(k)]["means_sha256"]:
            raise ValueError("Changed Calibration means")
    state = cal.state()
    if state["cases"] != 3660 or state["images"] != 122:
        raise ValueError("Incomplete pooled calibration")
    return dict(record, proposed_kind=kind, pooled_calibration={kind: state})


def prepare(root, source, quick, standard, full):
    folder = root / MAIN / "finalist"
    if folder.exists():
        raise FileExistsError(folder)
    path = full / report.FOLDER / "comparison.json"
    summary = oof.read(path)
    eligible(summary)
    cases = oof.dataset(source, root)
    entry = report.catalog(summary["runs"]["full"]["commit"])["methods"][MAIN]
    spec = finalists_add.candidate(MAIN, entry)
    _, info = finalists_calibration.full_inputs([full], cases, spec)[MAIN]
    checks = {}
    for mode, run in (("quick", quick), ("standard", standard), ("full", full)):
        ref = summary["runs"][mode]
        if (
            run.parent.resolve() != root.resolve()
            or run.name != ref["name"]
            or checksum(run / "results.json") != ref["results_sha256"]
            or oof.read(run / "run.json")["environment"]["commit"] != ref["commit"]
        ):
            raise ValueError("Changed native run")
        if mode != "full":
            checks[mode] = finalists_add.checked_native(run, mode, MAIN, spec, cases)
    panels = previous.shared_recipe(root)
    selection = pool(full, info, cases, summary, spec)
    state = selection["pooled_calibration"][selection["proposed_kind"]]
    method = experiment(root, "standard", cached=False)["methods"][MAIN]
    predict = regionprobe.build(
        dict(method["params"], checkpoint=method["checkpoint"].format(fold=0))
    )
    with TemporaryDirectory(dir=folder.parent) as tmp:
        stage = Path(tmp) / "finalist"
        record = {
            "manifest": spec["manifest"],
            "catalog_sha256": digest(spec),
            "methods": {MAIN: selection},
        }
        choice = stage / f"calibration-{digest(record)}.json"
        save_json(choice, record)
        finalists.read_choices(choice, spec)
        save_json(stage / "entry.json", {"choice": choice.name, "catalog": spec})
        save_json(stage / "native.json", checks)
        base = stage / "package"
        start = perf_counter()
        channels, images = previous.package(
            base, list(data._images(source)), predict, spec, state
        )
        elapsed = perf_counter() - start
        if sum(r["missing"] for r in channels.values()) != 1_655_409:
            raise ValueError("Different original masks")
        proof = {
            "status": "local-preview",
            "method": MAIN,
            "manifest": spec["manifest"],
            "channels": channels,
            "mean": "shared-self-L3-4",
            "panels": panels,
            "calibration": state,
            "calibration_scope": "all-five",
            "choice_sha256": checksum(choice),
            "source_run_sha256": checksum(full / "run.json"),
            "source_comparison_sha256": checksum(path),
            "preview_code_sha256": checksum(__file__),
            "catalog_sha256": digest(finalists.settings()),
            "candidate_catalog_sha256": digest(spec),
            "files": {p.name: checksum(p) for p in base.iterdir()},
        }
        save_json(base / "proposal.json", proof)
        destination = stage / digest(proof)
        base.rename(destination)
        finalists_preview.verify_files(destination)
        seconds = sum(r["seconds"] for r in images.values())
        save_json(
            stage / "receipt.json",
            {
                "preview": destination.name,
                "images": images,
                "inference_s": seconds,
                "export_s": elapsed,
                "per_image_s": seconds / len(images),
            },
        )
        stage.rename(folder)
    print(destination.name, len(images), seconds, elapsed, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "source", "quick", "standard", "full"):
        parser.add_argument("--" + name, type=Path, required=True)
    prepare(**vars(parser.parse_args()))
