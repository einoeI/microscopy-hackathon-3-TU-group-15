"""Train-only timing/equivalence pilot, then stateless mean generation for #69."""

import argparse
from pathlib import Path
from time import perf_counter

import numpy as np

from examples import gmrf
from research import lookup_oof as oof
from research.strongweight_oof import RAW
from trustfill import data
from trustfill.adapters import checked_prediction, make_input, resolve
from trustfill.api import DATASETS, MASKS
from trustfill.storage import digest, fingerprint, save_json, save_prediction

COMMITS = {
    "gmrf_aniso": "bab9298293272515e36b0be69277db298169ca9a",
    "wavelet": "eb2c6f72f6cb631301f1f656423e6ee489e730f5",
    "cs": "412c3546efc100f9c9d282384cbff3adf75b3d38",
}
CS_LIMIT = 1800


def method(name):
    config = oof.read(f"configs/{'gmrf' if name == 'gmrf_aniso' else name}.json")
    entry = config["methods"][name]
    if name == "gmrf_aniso":
        if entry["predict"] != "examples.gmrf:predict_aniso":
            raise ValueError("Unexpected GMRF adapter")
        return dict(
            entry, predict="examples.finalmix_gmrf:predict", calibration="constant"
        )
    if name == "cs":
        if config["methods"]["cs_constant"] != dict(entry, calibration="constant"):
            raise ValueError("CS parameters differ from the live candidate")
        return config["methods"]["cs_constant"]
    return entry


def candidate(name):
    entry = method(name)
    return {
        "commit": COMMITS[name],
        "method": entry,
        "model": fingerprint(entry, range(data.FOLDS)),
    }


def pilot_cases(cases):
    cells = {}
    for c in data.select(cases, "full", 0, "train"):
        cells.setdefault((c.dataset, c.mask_kind), c)
    if len(cells) != len(DATASETS) * len(MASKS):
        raise ValueError("Missing pilot cells")
    return list(cells.values())


def pilot(root, cases):
    """No losses or hidden targets. Compare native and fast paths before rounding."""
    seed = oof.settings()["seed"]
    adapters = {n: method(n) for n in COMMITS}
    rows = []
    for c in pilot_cases(cases):
        record = {"case_id": c.case_id}
        for name, cfg in adapters.items():
            if name == "cs" and c.dataset != "stem":
                continue
            x = make_input(c, cfg["params"], seed)
            predict = resolve(cfg["predict"])
            start = perf_counter()
            p = predict(x)
            record[name] = perf_counter() - start
            checked = checked_prediction(x, p)
            if name == "gmrf_aniso":
                start = perf_counter()
                native = gmrf.predict_aniso(x)
                record["native"] = perf_counter() - start
                if not np.array_equal(native.mean, p.mean) or any(
                    native.metadata[k] != v for k, v in p.metadata.items()
                ):
                    raise ValueError(f"GMRF mean/path mismatch on {c.case_id}")
            record[name + "_hash"] = oof.mean_hash(checked.mean)
        rows.append(record)
        print(c.case_id, record["gmrf_aniso"], record["native"], flush=True)
    estimate = np.mean([r["cs"] for r in rows if "cs" in r]) * sum(
        c.dataset == "stem" for c in cases
    )
    proof = {
        "catalog": {n: candidate(n) for n in COMMITS},
        "rows": rows,
        "cs_estimate_s": float(estimate),
    }
    save_json(root / RAW / "pilot.json", proof)
    print("Estimated CS seconds", estimate, flush=True)


def checked_pilot(root, cases):
    proof = oof.read(root / RAW / "pilot.json")
    if proof["catalog"] != {n: candidate(n) for n in COMMITS} or [
        r["case_id"] for r in proof["rows"]
    ] != [c.case_id for c in pilot_cases(cases)]:
        raise ValueError("Different pilot candidates or cases")
    return proof


def generate(root, cases, name, shard, shards):
    if not 0 <= shard < shards <= 4 or (name == "cs" and shards != 1):
        raise ValueError("Expected 1–4 disjoint shards and a single CS job")
    proof = checked_pilot(root, cases)
    if name == "cs":
        if proof["cs_estimate_s"] >= CS_LIMIT:
            raise ValueError("CS pilot over budget")
        cases = [c for c in cases if c.dataset == "stem"]
    cfg = proof["catalog"][name]["method"]
    predict = resolve(cfg["predict"])
    spec = oof.settings()
    origin = digest([proof["catalog"][name], spec["manifest"], spec["seed"]])
    selected = cases[shard::shards]
    begin = perf_counter()
    for i, c in enumerate(selected, 1):
        path = root / RAW / name / f"{c.case_id}.npz"
        if not path.exists():
            x = make_input(c, cfg["params"], spec["seed"])
            start = perf_counter()
            prediction = checked_prediction(x, predict(x))
            save_prediction(
                path,
                prediction,
                perf_counter() - start,
                origin=origin,
                case_id=c.case_id,
                candidate=name,
                seed=x.seed,
            )
        if name == "cs" and perf_counter() - begin >= CS_LIMIT:
            print("CS: time limit reached", flush=True)
            break
        if i % 100 == 0 or i == len(selected):
            print(name, shard, i, len(selected), perf_counter() - begin, flush=True)
    if name == "cs":
        save_json(
            root / RAW / "cs.json",
            {"seconds": perf_counter() - begin, "origin": origin},
        )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", choices=("pilot", "gmrf_aniso", "cs"))
    for key in ("source", "root"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--shard", type=int, default=0)
    parser.add_argument("--shards", type=int, default=1)
    args = parser.parse_args()
    cases = oof.dataset(args.source, args.root)
    if args.task == "pilot":
        pilot(args.root, cases)
    else:
        generate(args.root, cases, args.task, args.shard, args.shards)
