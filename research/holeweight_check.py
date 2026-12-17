"""#79 preflight. Check the optional #93 extension and replay frozen Train probes."""

import argparse
from pathlib import Path
from time import perf_counter

import numpy as np

from examples import holeweight as hw
from research import finalmix_generate
from research import holeweight_fit as fit
from research import lookup_oof as oof
from research.regionweight_data import SEED
from trustfill import data, runner
from trustfill.adapters import checked_prediction, make_input
from trustfill.storage import checksum, digest, save_json


def anchors(root, cases):
    """Match #93's independently computed Train losses before opening Validation."""
    folder = root / "holeweight"
    memo = oof.read(folder / "memo.json")
    if memo["count"] == 2:
        return
    other = oof.read(Path(memo["extra"]).parents[1] / "train.json")
    for mode, k in fit.SPLITS:
        train = data.select(cases, mode, k, "train")
        losses = oof.read(fit.folder(root, mode, k) / "losses.json")
        for c in train:
            if losses[c.case_id]["regionweight"] != other["losses"][c.case_id]["4"]:
                raise ValueError(f"{mode}/{k}: different #93 anchor")


def check(root, source, variant):
    cases = oof.dataset(source, root)
    fit.check(root, cases)
    anchors(root, cases)
    work = root / "holeweight"
    pilot = finalmix_generate.pilot_cases(cases)
    config = fit.experiment(root, "standard")
    train = runner.split(cases, config, 0)["train"]
    params, _ = runner.model_config(config["methods"][variant], train, SEED, root, 0)
    cached = hw.build(params)
    direct = hw.build({k: v for k, v in params.items() if k != "memo"})
    records = []
    for c in pilot:
        x = make_input(c, {}, SEED)
        start = perf_counter()
        a = checked_prediction(x, direct(x))
        mid = perf_counter()
        b = checked_prediction(x, cached(x))
        end = perf_counter()
        if not np.array_equal(a.mean, b.mean) or a.metadata != b.metadata:
            raise ValueError(f"{variant}/{c.case_id}: different live prediction")
        records.append(
            {
                "id": c.case_id,
                "groups": a.metadata["groups"],
                "direct": mid - start,
                "memo": end - mid,
            }
        )
        if len(records) % 10 == 0:
            print(variant, len(records), sum(r["direct"] for r in records), flush=True)
    save_json(
        work / f"checked-{variant}.json",
        {
            "freeze": checksum(work / "freeze.json"),
            "ids": digest(sorted(c.case_id for c in pilot)),
            "records": records,
        },
    )


def verified(root, cases):
    work = root / "holeweight"
    fit.check(root, cases)
    pilot_ids = digest(sorted(c.case_id for c in finalmix_generate.pilot_cases(cases)))
    for name in hw.VARIANTS:
        record = oof.read(work / f"checked-{name}.json")
        if (
            record["freeze"] != checksum(work / "freeze.json")
            or record["ids"] != pilot_ids
            or digest(sorted(r["id"] for r in record["records"])) != pilot_ids
        ):
            raise ValueError("Different Train proof")
    return oof.read(work / "freeze.json")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("verify", *hw.VARIANTS))
    for name in ("root", "source"):
        parser.add_argument("--" + name, type=Path, required=True)
    args = parser.parse_args()
    if args.action == "verify":
        print(verified(args.root, oof.dataset(args.source, args.root)))
    else:
        check(args.root, args.source, args.action)
