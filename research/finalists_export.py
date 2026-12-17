"""Rehearse one predeclared Standard export offline and verify both saved NPZs."""

import argparse
import resource
import sys
import time
from collections import Counter
from pathlib import Path

import numpy as np

from challenge.scoring_client import pack_predictions
from research import finalists as catalog
from research.lookup_oof import read
from trustfill import data
from trustfill.api import DATASETS, Input, Prediction
from trustfill.calibration import Calibrator
from trustfill.export import export
from trustfill.storage import checksum, digest, save_json


def verify_channel(images, full, payload, records, calibrator):
    keys = {f"{i.image_id}__{field}" for i in images for field in ("mean", "std")}
    if sorted(full) != sorted(keys) or sorted(payload) != sorted(keys):
        raise ValueError("Missing or unexpected archive keys")
    predictions, inputs = {}, {}
    missing = 0
    kinds = Counter()
    for img in images:
        sid, mask, signal = img.image_id, img.original_mask, img.truth
        info = records[sid]
        if info["mask_kind"] != img.original_kind:
            raise ValueError(f"{sid}: wrong original mask type")
        mu, sd = full[sid + "__mean"], full[sid + "__std"]
        if any(
            a.dtype != np.float32 or a.shape != signal.shape or not np.isfinite(a).all()
            for a in (mu, sd)
        ):
            raise ValueError(f"{sid}: wrong shape, precision or nonfinite value")
        if (
            not np.array_equal(mu[~mask], signal[~mask].astype(np.float32))
            or (sd[~mask] != 0).any()
            or (sd[mask] <= 0).any()
        ):
            raise ValueError(f"{sid}: modified measurements or invalid sigma")
        x = Input(signal, mask, img.dataset, img.original_kind, {}, info["seed"])
        expected = calibrator.predict(x, Prediction(mu)).astype(np.float32)
        if not np.array_equal(sd, expected):
            raise ValueError(f"{sid}: sigma not in the original measurement scale")
        inputs[sid] = {"mask": mask}
        predictions[sid] = {"mean": mu, "std": sd}
        kinds[img.original_kind] += 1
        missing += int(mask.sum())
    for key, values in pack_predictions(predictions, inputs).items():
        actual = payload[key]
        if actual.dtype != np.float32 or not np.array_equal(actual, values):
            raise ValueError(f"{key}: payload differs from the original mask order")
    return {"images": len(images), "missing": missing, "kinds": dict(kinds)}


def verify(folder, run, name):
    records = read(folder / "export.json")
    info = read(run / "run.json")
    model = info["config"]["methods"][name]
    expected_files = {
        f"{d}-{suffix}.npz" for d in DATASETS for suffix in ("full", "payload")
    }
    if (
        folder.name != digest(records)
        or records["manifest"] != catalog.settings()["manifest"]
        or records["method"] != name
        or records["fold"] != 0
        or records["mode"] != "standard"
        or records["model"] != info["models"][name]
        or records["calibration"] != read(run / name / "0/calibration.json")
        or records["files"].keys() != expected_files
        or any(checksum(folder / key) != sha for key, sha in records["files"].items())
    ):
        raise ValueError("Inconsistent export, calibration or file checksum")
    if (
        "checkpoint" in model
        and checksum(model["checkpoint"].format(fold=0)) != records["checkpoint_sha256"]
    ):
        raise ValueError("Checkpoint changed")
    originals = list(data._images(Path(info["source"])))
    if (
        len(originals) != 122
        or any(i.truth.shape != (256, 256) for i in originals)
        or sorted(records["images"]) != sorted(i.image_id for i in originals)
    ):
        raise ValueError("Wrong set of original images")
    cal = Calibrator.from_state(records["calibration"])
    summary = {}
    for channel in DATASETS:
        with (
            np.load(folder / f"{channel}-full.npz", allow_pickle=False) as full,
            np.load(folder / f"{channel}-payload.npz", allow_pickle=False) as payload,
        ):
            images = [i for i in originals if i.dataset == channel]
            summary[channel] = verify_channel(
                images, full, payload, records["images"], cal
            )
    return summary


def rehearse(run, name, choice):
    spec = catalog.settings()
    info = read(run / "run.json")
    if info["config"] != catalog.experiment(run.parent, "standard"):
        raise ValueError("Expected the matching Standard run")
    if name not in spec["controls"]:
        fold = catalog.read_choices(choice)[name]["folds"]["0"]
        kind = fold["selected"]
        name = catalog.variant(name, kind)
        if read(run / name / "0/calibration.json") != fold["states"][kind]:
            raise ValueError("Standard calibration differs from the prespecified model")
    return export_verified(run, name)


def export_verified(run, name):
    """Time the stock offline export separately from package verification."""
    start = time.perf_counter()
    folder = export(run, name, 0)
    elapsed = time.perf_counter() - start
    summary = verify(folder, run, name)
    count = sum(d["images"] for d in summary.values())
    result = {
        "method": name,
        "images": count,
        "channels": summary,
        "export": folder.name,
        "export_json_sha256": checksum(folder / "export.json"),
        "export_s": elapsed,
        "export_s_per_image": elapsed / count,
        "verify_s": time.perf_counter() - start - elapsed,
        "peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        * (1 if sys.platform == "darwin" else 1024),
    }
    receipt = run / "exports" / f"checked-{name}-{folder.name}.json"
    save_json(receipt, result)
    print(receipt)
    return receipt


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument(
        "--method", required=True, choices=catalog.settings()["methods"]
    )
    parser.add_argument("--choice", type=Path, required=True)
    args = parser.parse_args()
    rehearse(args.run, args.method, args.choice)
