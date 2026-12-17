"""#79 technical preview only. Preserve the frozen Train decision and shared catalog."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from examples import holeweight as hw
from research import finalists, finalists_add, finalists_calibration, finalists_preview
from research import holeweight_compare as comparison
from research import holeweight_fit as fit
from research import holeweight_report as report
from research import lookup_oof as oof
from research.nearprobe_finalist import pooled
from research.regionweight_finalist import package
from trustfill import data
from trustfill.storage import checksum, digest, save_json

NAME = report.MAIN
REFERENCE = "regionprobe"


def technical_gate(summary, free):
    """The requested external checks authorize local files, never a new choice."""
    pairs = summary["paired"]
    gate = comparison.decision(pairs, free, REFERENCE)
    if (
        summary["decision"] != gate
        or summary["reference"] != REFERENCE
        or not all(gate["wins"].values())
        or not gate["stable_without_stem"]
        or pairs[REFERENCE]["without_stem"]["cases"] != 3090
        or pairs[REFERENCE]["without_stem"]["omissions"] != 75
        or pairs[REFERENCE] != pairs["single"]
    ):
        raise ValueError("Unverified external comparison against #93")
    for name in gate["wins"]:
        row = pairs[name]["all"]
        if not (row["cases"] == 3660 and row["groups"] == row["omissions"] == 94):
            raise ValueError("Incomplete paired comparison")


def prepare(root, source, quick, standard, full):
    folder = root / NAME / "finalist"
    if folder.exists():
        raise FileExistsError(folder)
    path = full / report.FOLDER / "comparison.json"
    summary = oof.read(path)
    cases = oof.dataset(source, root)
    info, freeze = report.verified(root, full, cases)
    free = [
        oof.read(fit.folder(root, "full", k) / "training.json")["free"]
        for k in info["folds"]
    ]
    technical_gate(summary, free)
    entry = oof.read("configs/holeweight-finalist.json")
    if (
        entry["entry"] != NAME
        or entry["usage"] != "technical-preview-only"
        or summary["manifest"] != info["manifest"]
        or freeze["count"] != 4
        or len(set(entry["quick"] + entry["full"])) != 1
        or checksum(path.parent / "case_scores.json") != entry["case_scores_sha256"]
        or summary["sources"]["tables"] != comparison.TABLES
    ):
        raise ValueError("Different frozen comparison or recipe")
    spec = finalists_add.candidate(NAME, entry)
    finalists_calibration.full_inputs([full], cases, spec)
    checks = {}
    for mode, run in (("quick", quick), ("standard", standard), ("full", full)):
        ref = summary["runs"][mode]
        if (
            run.parent.resolve() != root.resolve()
            or run.name != ref["name"]
            or checksum(run / "results.json") != ref["results_sha256"]
            or oof.read(run / "run.json")["environment"]["commit"] != ref["commit"]
        ):
            raise ValueError("Different native run")
        if mode != "full":
            checks[mode] = finalists_add.checked_native(run, mode, NAME, spec, cases)
    selection = pooled(report.decisions(full)[NAME], summary["calibration"][NAME])
    state = selection["pooled_calibration"][selection["proposed_kind"]]
    if digest(state) != entry["pooled_sha256"]:
        raise ValueError("Changed pooled Calibration state")
    method = fit.experiment(root, "standard", cached=False)["methods"][NAME]
    params = dict(method["params"], checkpoint=method["checkpoint"].format(fold=0))
    predict = hw.build(params)
    with TemporaryDirectory(dir=folder.parent) as tmp:
        stage = Path(tmp) / "finalist"
        record = {
            "manifest": spec["manifest"],
            "catalog_sha256": digest(spec),
            "methods": {NAME: selection},
        }
        choice = stage / f"calibration-{digest(record)}.json"
        save_json(choice, record)
        finalists.read_choices(choice, spec)
        save_json(stage / "entry.json", {"choice": choice.name, "catalog": spec})
        save_json(stage / "native.json", checks)
        base = stage / "package"
        start = perf_counter()
        channels, images = package(
            base, list(data._images(source)), predict, spec, state
        )
        elapsed = perf_counter() - start
        if sum(r["missing"] for r in channels.values()) != 1_655_409 or any(
            row["metadata"]["failed"]
            or row["metadata"]["checks"] != 4
            or row["metadata"]["choice"] != "L3-48-0.5"
            for row in images.values()
        ):
            raise ValueError("Different original inputs or missing members")
        proof = {
            "status": "local-preview",
            "method": NAME,
            "usage": entry["usage"],
            "selection": summary["decision"],
            "manifest": spec["manifest"],
            "channels": channels,
            "mean": "standard-fold-0",
            "checkpoint_sha256": entry["full"][0],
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
                "usage": entry["usage"],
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
