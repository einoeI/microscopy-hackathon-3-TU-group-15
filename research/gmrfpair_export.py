"""Verified local #87 preview, only after both predeclared comparisons pass."""

import argparse
from pathlib import Path
from statistics import mean
from tempfile import TemporaryDirectory

import numpy as np

from research import gmrfpair as pair
from research import gmrfpair_fit as fit
from research import gmrfpair_inputs as inputs
from research.finalists_preview import pack_channel
from research.gmrfpair_report import winner
from research.lookup_oof import read
from trustfill import data
from trustfill.adapters import make_input
from trustfill.api import DATASETS, MASKS, Case
from trustfill.calibration import Calibrator
from trustfill.storage import checksum, digest, save_json


def average(models):
    if len(models) != data.FOLDS:
        raise ValueError("Expected five tables")
    for model in models:
        pair.validate(model)
    result = {
        name: {
            d: {m: mean(v[name][d][m] for v in models) for m in MASKS} for d in DATASETS
        }
        for name in pair.PARTNERS
    }
    pair.validate(result)
    return result


def pack(args):
    root, source = args.root, args.source
    report = read(root / "report.json")
    receipt = root / "scores/receipt.json"
    if (
        checksum(root / "report.json") != args.report
        or report["winner"] != pair.FIT
        or winner(report["sensitivity"]) != pair.FIT
        or report["receipt"] != checksum(receipt)
        or report["freeze"] != args.freeze
        or read(receipt)["freeze"] != args.freeze
        or read(receipt)["calibration"] != checksum(root / "calibration.json")
    ):
        raise ValueError("No verified win for the fitted pair")
    cases = inputs.cases_for(args)
    models = fit.frozen(root, cases, args.freeze)
    state = read(root / "calibration.json")["pooled"]
    images = list(data._images(source))
    if (state["kind"], state["cases"], state["images"]) != (
        "distance",
        len(cases),
        len(images),
    ):
        raise ValueError("Incomplete pooled calibration")
    cal = Calibrator.from_state(state)
    records = {}
    for img in images:
        # Same input and deterministic seed as trustfill.export, with H empty.
        c = Case(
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
        records[img.image_id] = {
            "mask_kind": img.original_kind,
            "seed": make_input(c, {}, inputs.SEED).seed,
        }
    parent = root / "previews" / pair.FIT
    parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=parent) as tmp:
        folder = Path(tmp) / "package"
        folder.mkdir()
        path = folder / "model.pt"
        save_json(path, average(models))
        save_json(
            folder / "training.json",
            {
                "mode": "proposal",
                "manifest": inputs.MANIFEST,
                "train_images": sorted({c.image_id for c in cases}),
                "sha256": checksum(path),
                "freeze": args.freeze,
            },
        )
        predict = pair.build({"checkpoint": str(path)})
        channels = {}
        for d in DATASETS:
            originals = [i for i in images if i.dataset == d]
            channels[d] = pack_channel(folder, originals, None, records, predict, cal)
            print(d, channels[d], flush=True)
        if (
            len(records) != 122
            or sum(v["missing"] for v in channels.values()) != 1655409
        ):
            raise ValueError("Wrong set of original inputs or missing pixels")
        proof = {
            "status": "local-preview",
            "method": pair.FIT,
            "manifest": inputs.MANIFEST,
            "channels": channels,
            "images": records,
            "freeze": args.freeze,
            "report": args.report,
            "mean": "average-of-five",
            "calibration": state,
            "calibration_scope": "all-five",
            "preview_code_sha256": checksum(__file__),
            "files": {p.name: checksum(p) for p in folder.iterdir()},
        }
        save_json(folder / "proposal.json", proof)
        target = parent / digest(proof)
        if not target.exists():
            folder.rename(target)
    if read(target / "proposal.json") != proof or any(
        checksum(target / file) != sha for file, sha in proof["files"].items()
    ):
        raise ValueError("Changed preview")
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--freeze", required=True)
    parser.add_argument("--report", required=True)
    print(pack(parser.parse_args()))
