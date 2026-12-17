"""Local proposal only. No selection, no scores and no change to any evaluated fold."""

import argparse
from pathlib import Path
from statistics import mean
from tempfile import TemporaryDirectory

import numpy as np

from challenge.scoring_client import pack_predictions
from examples import fixedweight
from research import finalists as catalog
from research.finalists_export import verify, verify_channel
from research.lookup_oof import read
from trustfill import data
from trustfill.adapters import checked_array, checked_prediction
from trustfill.api import DATASETS, MASKS, Input, Prediction
from trustfill.calibration import Calibrator
from trustfill.storage import checksum, digest, fingerprint, save_json


def average(models):
    """Average named simplex coordinates, with zero for unadmitted TV."""
    if len(models) != data.FOLDS:
        raise ValueError("Expected five models")
    for model in models:
        fixedweight.validate(model)
    tv = any(model["tv"] for model in models)
    cells = {d: {} for d in DATASETS}
    for d in DATASETS:
        for m in MASKS:
            parts = [model["cells"][d][m] for model in models]
            routes = {cell["route"] for cell in parts}
            if len(routes) != 1:
                raise ValueError(f"{d}/{m}: cannot assign a common route")
            weights = {
                n: mean(p["weights"].get(n, 0.0) for p in parts)
                for n in fixedweight.names(d, tv)
            }
            cells[d][m] = {"weights": weights, "route": routes.pop()}
    result = {"tv": tv, "cells": cells}
    fixedweight.validate(result)
    return result


def build_mixture(folder, model, cases, spec):
    models, members = [], []
    for k in range(data.FOLDS):
        roles = {"train": data.select(cases, "full", k, "train")}
        members.append(
            catalog.check_model(model, spec["methods"]["fixedweight"], "full", k, roles)
        )
        models.append(read(model["checkpoint"].format(fold=k)))
    path = folder / "model.pt"
    save_json(path, average(models))
    # Union of actual training memberships. Never accept this for an outer fold.
    save_json(
        folder / "training.json",
        {
            "mode": "proposal",
            "manifest": spec["manifest"],
            "sources": members,
            "train_images": sorted({c.image_id for c in cases}),
            "sha256": checksum(path),
        },
    )
    return fixedweight.build(dict(model["params"], checkpoint=str(path)))


def pack_channel(folder, originals, base, records, predict, cal):
    channel = originals[0].dataset
    predictions, inputs, arrays = {}, {}, {}
    for img in originals:
        sid = img.image_id
        x = Input(
            img.truth,
            img.original_mask,
            channel,
            img.original_kind,
            {},
            records[sid]["seed"],
        )
        p = (
            checked_prediction(x, predict(x))
            if predict
            else Prediction(base[sid + "__mean"])
        )
        sd = checked_array(cal.predict(x, p), x, "std", sigma=True)
        predictions[sid] = {"mean": p.mean, "std": sd}
        inputs[sid] = {"mask": x.mask}
        arrays[sid + "__mean"], arrays[sid + "__std"] = p.mean, sd
    full = folder / f"{channel}-full.npz"
    payload = folder / f"{channel}-payload.npz"
    np.savez_compressed(full, **arrays)
    np.savez_compressed(payload, **pack_predictions(predictions, inputs))
    with (
        np.load(full, allow_pickle=False) as a,
        np.load(payload, allow_pickle=False) as b,
    ):
        return verify_channel(originals, a, b, records, cal)


def verify_files(folder):
    proof = read(folder / "proposal.json")
    spec = catalog.settings()
    expected = {f"{d}-{suffix}.npz" for d in DATASETS for suffix in ("full", "payload")}
    if proof["method"] == "fixedweight":
        expected.update(("model.pt", "training.json"))
    if (
        folder.name != digest(proof)
        or proof["status"] != "local-preview"
        or proof["manifest"] != spec["manifest"]
        or proof["catalog_sha256"] != digest(spec)
        or proof["files"].keys() != expected
        or any(checksum(folder / key) != sha for key, sha in proof["files"].items())
    ):
        raise ValueError("Changed preview or package")
    return proof


def preview(receipt, name, choice):
    selection = catalog.read_choices(choice)[name]
    run = receipt.parent.parent
    info = read(run / "run.json")
    cfg = info["config"]
    trial = read(receipt)
    label = catalog.variant(name, selection["folds"]["0"]["selected"])
    if (
        cfg != catalog.experiment(run.parent, "standard")
        or trial["method"] != label
        or info["models"][label] != fingerprint(cfg["methods"][label], [0])
    ):
        raise ValueError("Different source model")
    base = run / "exports" / label / "0" / trial["export"]
    if (
        checksum(base / "export.json") != trial["export_json_sha256"]
        or verify(base, run, label) != trial["channels"]
    ):
        raise ValueError("Invalid source package")
    return pack_verified(run, base, label, name, selection, choice)


def pack_verified(run, base, label, name, selection, choice, *, pooled=True):
    """Reuse a checked export, applying pooled or fold-specific sigma in isolation."""
    spec = catalog.settings()
    info = read(run / "run.json")
    cfg = info["config"]
    records = read(base / "export.json")["images"]
    source = Path(info["source"])
    manifest, cases = data.load(source, run.parent / "dataset")
    images = list(data._images(source))
    if pooled:
        if name == "finalmix":
            raise ValueError("A single finalmix fold cannot represent a final mixture")
        kind = selection["proposed_kind"]
        state = selection["pooled_calibration"][kind]
        expected = cases
    else:
        fold = selection["folds"]["0"]
        kind = fold["selected"]
        state = fold["states"][kind]
        expected = data.select(cases, "full", 0, "calibration")
    if (
        manifest != spec["manifest"]
        or state["kind"] != kind
        or state["cases"] != len(expected)
        or state["images"] != len({c.image_id for c in expected})
    ):
        raise ValueError("Incomplete calibration")
    parent = run.parent / ("previews" if pooled else "fold0-packages") / name
    parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=parent) as tmp:
        folder = Path(tmp) / "package"
        folder.mkdir()
        predict = None
        if name == "fixedweight" and pooled:
            predict = build_mixture(folder, cfg["methods"][label], cases, spec)
        summaries = {}
        for d in DATASETS:
            with np.load(base / f"{d}-full.npz", allow_pickle=False) as full:
                summaries[d] = pack_channel(
                    folder,
                    [i for i in images if i.dataset == d],
                    full,
                    records,
                    predict,
                    Calibrator.from_state(state),
                )
        proof = {
            "status": "local-preview",
            "method": name,
            "manifest": manifest,
            "channels": summaries,
            "mean": "average-of-five" if predict else "unchanged",
            "calibration": state,
            "calibration_scope": "all-five" if pooled else "fold-0",
            "choice_sha256": checksum(choice),
            "source_export": base.name,
            "source_run_sha256": checksum(run / "run.json"),
            "preview_code_sha256": checksum(Path(__file__)),
            "catalog_sha256": digest(spec),
            "files": {p.name: checksum(p) for p in folder.iterdir()},
        }
        save_json(folder / "proposal.json", proof)
        target = parent / digest(proof)
        if not target.exists():
            folder.rename(target)
    verify_files(target)
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    pack = commands.add_parser("pack", help="Build one local preview")
    pack.add_argument("receipt", type=Path)
    pack.add_argument(
        "--method", required=True, choices=("harmonic", "wavelet", "fixedweight")
    )
    pack.add_argument("--choice", type=Path, required=True)
    check = commands.add_parser("verify", help="Read back hashes without new inference")
    check.add_argument("folder", type=Path)
    args = parser.parse_args()
    if args.action == "verify":
        proof = verify_files(args.folder)
        print(proof["method"], proof["status"], args.folder.name)
    else:
        print(preview(args.receipt, args.method, args.choice))
