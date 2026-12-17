"""One local #32 preview, only for the frozen image-specific #76 winner."""

import argparse
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter

import numpy as np

from examples import regionweight as rw
from research import finalists as catalog
from research import finalists_add, finalists_calibration
from research import finalists_preview as preview
from research import lookup_oof as oof
from research import regionweight_fit as fit
from research import regionweight_stats as stats
from trustfill import data
from trustfill.adapters import make_input
from trustfill.api import DATASETS, Case
from trustfill.calibration import Calibrator
from trustfill.storage import checksum, digest, save_json

NAME = "regionweight"
SIMPLER = ("harmonic", "wavelet", "fixedweight", "strongweight")


def specification():
    return finalists_add.candidate(NAME, oof.read("configs/regionweight-finalist.json"))


def eligible(report):
    """Use only the declared comparisons. Never select a different recipe here."""
    for name in SIMPLER:
        full = report["paired"][f"{NAME}-{name}"]["all"]["all"]
        if (
            full["cases"] != 3660
            or full["groups"] != full["omissions"]
            or not stats.wins(full)
        ):
            raise ValueError(f"No stable advantage over {name}")
    subset = report["paired"][f"{NAME}-strongweight"]["all"]["without_stem"]
    if subset["cases"] != 3090 or not stats.stable_without_stem(subset):
        raise ValueError("No consistent win without STEM")
    if not report["decision"]["free_prefers_image_regions"]:
        raise ValueError("Unrestricted selection prefers a simpler alternative")


def shared_recipe(root):
    """The five models differ only in unused learned anchors for this winner."""
    first = None
    for fold in range(data.FOLDS):
        folder = fit.folder(root, "full", fold)
        model = oof.read(folder / "model.pt")
        rw.validate(model)
        winner = model["choice"]
        if (
            winner["rule"] != "self"
            or winner != oof.read(folder / "training.json")["unrestricted"]
            or (first is not None and model["panels"] != first["panels"])
        ):
            raise ValueError("No shared fold-independent self-check")
        first = model
    return first["panels"]


def decision(source, info, spec):
    """Keep #32's previously computed Calibration states. No new evaluation."""
    result = oof.read(source / "regionweight_report/calibration-regionweight.json")
    if checksum(source / "run.json") != result["run_sha256"]:
        raise ValueError("Different calibration source")
    votes = Counter()
    for k in info["folds"]:
        item = result["folds"][str(k)]
        chosen = finalists_calibration.choose(item["inner_crps"], spec)
        if (
            item["calibration_fold"] != (k + 1) % data.FOLDS
            or item["selected"] != chosen
        ):
            raise ValueError("Changed fold decision")
        votes[chosen] += 1
    kind = max(spec["calibrations"], key=lambda n: votes[n])
    state = result["pooled_calibration"][kind]
    if state["kind"] != kind or state["images"] != 122 or state["cases"] != 3660:
        raise ValueError("Incomplete pooled calibration")
    return dict(result, proposed_kind=kind)


def original_record(img, seed):
    """Use the framework exporter’s original-image seed and an empty H."""
    case = Case(
        f"original/{img.dataset}/{img.image_id}",
        img.dataset,
        img.image_id,
        img.group_id,
        0,
        img.original_kind,
        0,
        0,
        img.truth,
        np.zeros_like(img.original_mask),
    )
    x = make_input(case, {}, seed)
    if not np.array_equal(img.original_mask, x.mask):
        raise ValueError("Original mask mismatch")
    return {"seed": x.seed, "mask_kind": img.original_kind}


def package(folder, images, predict, spec, state):
    records = {img.image_id: original_record(img, spec["seed"]) for img in images}
    if len(images) != 122 or len(records) != len(images):
        raise ValueError("Expected 122 unique originals")
    cal = Calibrator.from_state(state)
    channels = {}
    elapsed = []

    def timed(x):
        start = perf_counter()
        p = predict(x)
        elapsed.append((perf_counter() - start, p.metadata))
        return p

    folder.mkdir()
    for d in DATASETS:
        group = [img for img in images if img.dataset == d]
        elapsed.clear()
        # Live probes on each original mask. No validation lookup is available.
        channels[d] = preview.pack_channel(folder, group, None, records, timed, cal)
        for img, (seconds, meta) in zip(group, elapsed, strict=True):
            records[img.image_id].update(seconds=seconds, metadata=meta)
        print(d, len(group), sum(t for t, _ in elapsed), flush=True)
    return channels, records


def rehearse(root, source, quick, standard, full):
    runs = {"quick": quick, "standard": standard, "full": full}
    if not all(run.parent.resolve() == root.resolve() for run in runs.values()):
        raise ValueError("Use one native root")
    folder = root / NAME / "finalist"
    if folder.exists():
        raise FileExistsError(folder)
    report_path = full / "regionweight_report/comparison.json"
    report = oof.read(report_path)
    eligible(report)
    spec = specification()
    cases = oof.dataset(source, root)
    sources = finalists_calibration.full_inputs([full], cases, spec)
    _, info = sources[NAME]
    checks = {
        mode: finalists_add.checked_native(run, mode, NAME, spec, cases)
        for mode, run in runs.items()
        if mode != "full"
    }
    for mode, run in runs.items():
        if run.name != report["runs"][mode]["run"]:
            raise ValueError("Result provenance mismatch")
    members = shared_recipe(root)
    selection = decision(full, info, spec)
    state = selection["pooled_calibration"][selection["proposed_kind"]]
    # The validated fold-0 checkpoint has exactly the common self-only recipe.
    method = fit.experiment(root, "standard", cached=False)["methods"][NAME]
    params = dict(method["params"], checkpoint=method["checkpoint"].format(fold=0))
    predict = rw.build(params)
    with TemporaryDirectory(dir=folder.parent) as tmp:
        stage = Path(tmp) / "finalist"
        stage.mkdir()
        record = {
            "manifest": spec["manifest"],
            "catalog_sha256": digest(spec),
            "methods": {NAME: selection},
        }
        choice = stage / f"calibration-{digest(record)}.json"
        save_json(choice, record)
        catalog.read_choices(choice, spec)
        save_json(stage / "entry.json", {"choice": choice.name, "catalog": spec})
        save_json(stage / "native.json", checks)
        base = stage / "package"
        start = perf_counter()
        channels, images = package(
            base, list(data._images(source)), predict, spec, state
        )
        elapsed = perf_counter() - start
        proof = {
            "status": "local-preview",
            "method": NAME,
            "manifest": spec["manifest"],
            "channels": channels,
            "mean": "shared-self-L3",
            "panels": members,
            "calibration": state,
            "calibration_scope": "all-five",
            "choice_sha256": checksum(choice),
            "source_run_sha256": checksum(full / "run.json"),
            "source_comparison_sha256": checksum(report_path),
            "preview_code_sha256": checksum(Path(__file__)),
            "catalog_sha256": digest(catalog.settings()),
            "candidate_catalog_sha256": digest(spec),
            "files": {p.name: checksum(p) for p in base.iterdir()},
        }
        save_json(base / "proposal.json", proof)
        destination = stage / digest(proof)
        base.rename(destination)
        preview.verify_files(destination)
        seconds = sum(r["seconds"] for r in images.values())
        receipt = {
            "preview": destination.name,
            "images": images,
            "inference_s": seconds,
            "export_s": elapsed,
            "per_image_s": seconds / len(images),
        }
        save_json(stage / "receipt.json", receipt)
        stage.rename(folder)
    print(destination.name, len(images), seconds, elapsed, receipt["per_image_s"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("root", "source", "quick", "standard", "full"):
        parser.add_argument("--" + key, type=Path, required=True)
    rehearse(**vars(parser.parse_args()))
