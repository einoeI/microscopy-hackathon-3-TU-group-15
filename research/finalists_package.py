"""Rehearse the added method on the real masks, never writing to its source run."""

import argparse
import time
from pathlib import Path

from research import finalists as catalog
from research.finalists_export import export_verified
from research.finalists_preview import pack_verified, verify_files
from research.lookup_oof import mean_hash, read
from trustfill import data
from trustfill.adapters import checked_array, make_input
from trustfill.calibration import Calibrator
from trustfill.storage import (
    checksum,
    digest,
    encode,
    load_prediction,
    save_json,
    save_prediction,
)


def stage(root, standard, name, hashes, expected_constant):
    """Copy the exact signed-off Standard metadata needed by trustfill.export."""
    if standard.parent.resolve() == root.resolve():
        raise ValueError("Use a separate output directory")
    folder = root / f"export-source-{name}-{hashes['run.json'][:16]}"
    cal = f"{name}/0/calibration.json"
    if read(standard / cal) != expected_constant:
        raise ValueError("Standard calibration does not match Full fold 0")
    for rel, sha in {**hashes, cal: checksum(standard / cal)}.items():
        if rel not in ("run.json", "splits.json", "results.json", cal):
            raise ValueError("Unexpected export input")
        target = folder / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            with target.open("xb") as out:
                out.write((standard / rel).read_bytes())
        if checksum(target) != sha or checksum(standard / rel) != sha:
            raise ValueError(f"{rel}: different Standard artifact")
    return folder


def original_cutoffs(records, images):
    """Only describe the original three STEM cutoffs. No access to their truth."""
    rows = {}
    for img in images:
        if (img.dataset, img.original_kind) != ("stem", "cutoff"):
            continue
        meta = records[img.image_id]["metadata"]
        w = meta["weights"]
        if (
            w.keys() != {"harmonic", "biharmonic", "nlm", "fourier"}
            or any(not 0 <= v <= 1 for v in w.values())
            or abs(sum(w.values()) - 1) > 1e-12
            or {k for k, v in w.items() if v > 0} != meta["candidates"].keys()
        ):
            raise ValueError("Inconsistent original weights")
        rows[img.image_id] = {
            "weights": w,
            "fourier": (meta["candidates"]["fourier"]["fallback"] or "lattice")
            if w["fourier"]
            else "inactive",
            "checks": [
                part["fourier_fallback"] or "lattice" for part in meta["checks"]
            ],
        }
    if len(rows) != 3:
        raise ValueError("Incomplete original STEM cutoffs")
    return rows


def retain_standard(work, standard, name, fold, native, cases, seed):
    """Keep the selected Fold 0 arrays as a subset, never synthesize a runner log."""
    kind = fold["selected"]
    state = fold["states"][kind]
    cal = Calibrator.from_state(state)
    label = catalog.variant(name, kind)
    rows = {
        r["case_id"]: r
        for r in read(work / "cases.json")
        if r["method"] == label and r["fold"] == 0
    }
    out = work / "standard" / label / "0"
    hashes = {}
    files = {}
    for c in data.select(cases, "standard", 0, "validation"):
        key = c.case_id
        p, seconds = load_prediction(standard / name / "0" / f"{key}.npz")
        x = make_input(c, {}, seed)
        sd = checked_array(cal.predict(x, p), x, "std", sigma=True)
        path = out / f"{key}.npz"
        save_prediction(path, p, seconds, std=sd, row=encode(rows[key]))
        hashes[key] = mean_hash(p.mean)
        files[key] = checksum(path)
    if hashes.keys() != rows.keys() or digest(hashes) != native["means"][name]:
        raise ValueError("Different Standard means or case membership")
    save_json(out / "calibration.json", state)
    save_json(
        work / "standard" / "index.json",
        {
            "method": label,
            "fold": 0,
            "source": native["files"],
            "means_sha256": digest(hashes),
            "calibration_sha256": digest(state),
            "files": files,
        },
    )


def rehearse(root, standard, method):
    work = root / ("comparison-" + method)
    entry, results = read(work / "entry.json"), read(work / "summary.json")
    choice = root / entry["choice"]
    if checksum(choice) != results["choice_sha256"]:
        raise ValueError("Different predeclared selection")
    decision = catalog.read_choices(choice, entry["catalog"])[method]
    run = stage(
        root,
        standard,
        method,
        results["standard_files"],
        decision["folds"]["0"]["states"]["constant"],
    )
    start = time.perf_counter()
    receipt = export_verified(run, method)
    trial = read(receipt)
    base = run / "exports" / method / "0" / trial["export"]
    proof = {"receipt": receipt.name, "source": run.name, "packages": {}}
    for scope in ["fold0", "pooled"] if method == "strongweight" else ["fold0"]:
        before = time.perf_counter()
        folder = pack_verified(
            run, base, method, method, decision, choice, pooled=scope == "pooled"
        )
        record = verify_files(folder)
        if record["channels"] != trial["channels"]:
            raise ValueError("Incomplete recalibrated preview")
        proof["packages"][scope] = {
            "folder": str(folder.relative_to(root)),
            "seconds": time.perf_counter() - before,
            "kind": record["calibration"]["kind"],
            "sha256": checksum(folder / "proposal.json"),
        }
        print(folder, flush=True)
    if method == "strongweight":
        images = data._images(Path(read(run / "run.json")["source"]))
        proof["cutoff"] = original_cutoffs(read(base / "export.json")["images"], images)
    proof["total_s"] = time.perf_counter() - start
    manifest, cases = data.load(
        Path(read(run / "run.json")["source"]), root / "dataset"
    )
    if manifest != results["manifest"]:
        raise ValueError("Changed inputs")
    retain_standard(
        work,
        standard,
        method,
        decision["folds"]["0"],
        read(work / "native.json")["standard"],
        cases,
        entry["catalog"]["seed"],
    )
    save_json(work / "rehearsal.json", proof)
    return proof


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("method", choices=("strongweight", "finalmix"))
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--standard", type=Path, required=True)
    rehearse(**vars(parser.parse_args()))
