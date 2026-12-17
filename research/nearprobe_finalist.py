"""Rehearse the eligible #78 control offline using the signed #32 and #76 paths."""

import argparse
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

from examples import nearprobe_adapter
from research import finalists, finalists_add, finalists_calibration, finalists_preview
from research import lookup_oof as oof
from research import nearprobe_fit as fit
from research import nearprobe_report as report
from research.regionweight_finalist import package
from trustfill import data
from trustfill.storage import checksum, digest, save_json


def eligible(summary, logs):
    gate = report.decision(summary["paired"], report.train_decisions(logs))
    if gate != summary["decision"] or gate["proposal"] is None:
        raise ValueError("No matching eligible #78 procedure")
    name = gate["proposal"]
    for simpler in gate[name]["wins"]:
        row = summary["paired"][f"{name}-{simpler}"]["all"]["all"]
        if row["cases"] != 3660 or row["groups"] != row["omissions"]:
            raise ValueError("Incomplete paired comparison")
    subset = summary["paired"][f"{name}-{report.BASE}"]["all"]["without_stem"]
    if subset["cases"] != 3090:
        raise ValueError("Incomplete paired comparison without STEM")
    return name


def pooled(record, votes):
    observed = [record["folds"][str(k)]["selected"] for k in range(5)]
    if votes != observed:
        raise ValueError("The audited calibration votes changed")
    counts = Counter(observed)
    kind = max(finalists.settings()["calibrations"], key=lambda n: counts[n])
    state = record["pooled_calibration"][kind]
    if state["kind"] != kind or state["images"] != 122 or state["cases"] != 3660:
        raise ValueError("Incomplete pooled calibration")
    return dict(record, proposed_kind=kind)


def prepare(root, source, quick, standard, full):
    runs = {"quick": quick, "standard": standard, "full": full}
    if any(run.parent.resolve() != root.resolve() for run in runs.values()):
        raise ValueError("Use a single #78 root")
    folder = root / "nearprobe/finalist"
    if folder.exists():
        raise FileExistsError(folder)
    cases = oof.dataset(source, root)
    info = report.verified(root, full, cases)
    evidence = full / report.FOLDER
    summary = oof.read(evidence / "comparison.json")
    logs = [
        oof.read(fit.directory(root, "full", k) / "training.json") for k in range(5)
    ]
    name = eligible(summary, logs)
    entry = oof.read("configs/nearprobe-finalist.json")
    if name != entry["entry"] or summary["manifest"] != info["manifest"]:
        raise ValueError("Different candidate or manifest")
    spec = finalists_add.candidate(name, entry)
    finalists_calibration.full_inputs([full], cases, spec)
    checks = {}
    for mode, run in runs.items():
        ref = summary["runs"][mode]
        if (
            run.name != ref["name"]
            or checksum(run / "results.json") != ref["results_sha256"]
            or oof.read(run / "run.json")["environment"]["commit"] != ref["commit"]
        ):
            raise ValueError("Different source run")
        if mode != "full":
            checks[mode] = finalists_add.checked_native(run, mode, name, spec, cases)
    if (
        checksum(evidence / f"calibration-{name}.json")
        != summary["calibration_sha256"][name]
    ):
        raise ValueError("The audited calibration state changed")
    selection = pooled(report.decisions(full)[name], summary["calibration"][name])
    if selection["folds"]["0"]["states"]["constant"] != oof.read(
        standard / name / "0/calibration.json"
    ):
        raise ValueError("Different Standard calibration")
    state = selection["pooled_calibration"][selection["proposed_kind"]]
    # The predeclared Standard recipe is not a new fit on the pooled cases.
    method = fit.experiment(root, "standard", cached=False)["methods"][name]
    params = dict(method["params"], checkpoint=method["checkpoint"].format(fold=0))
    predict = nearprobe_adapter.build(params)
    with TemporaryDirectory(dir=folder.parent) as tmp:
        stage = Path(tmp) / "finalist"
        stage.mkdir()
        record = {
            "manifest": spec["manifest"],
            "catalog_sha256": digest(spec),
            "methods": {name: selection},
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
            image["metadata"]["choice"] != logs[0]["choice"]
            or image["metadata"]["random"] != (name == report.CONTROL)
            for image in images.values()
        ):
            raise ValueError("Different masks or exported rule")
        proof = {
            "status": "local-preview",
            "method": name,
            "manifest": info["manifest"],
            "channels": channels,
            "mean": "standard-fold-0",
            "checkpoint_sha256": logs[0]["sha256"],
            "calibration": state,
            "calibration_scope": "all-five",
            "choice_sha256": checksum(choice),
            "source_run_sha256": checksum(full / "run.json"),
            "source_comparison_sha256": checksum(evidence / "comparison.json"),
            "preview_code_sha256": checksum(Path(__file__)),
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
    return folder / destination.name


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "source", "quick", "standard", "full"):
        parser.add_argument("--" + name, type=Path, required=True)
    prepare(**vars(parser.parse_args()))
