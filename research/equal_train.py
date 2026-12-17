"""Measure pairwise residual correlation exclusively on rotation 1 Train."""

import argparse
import hashlib
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from examples.equal import load_candidates, run_candidates
from research.nlm_paths import _aggregate
from trustfill import data
from trustfill.adapters import make_input


def case_hash(cases):
    ids = sorted(case.case_id for case in cases)
    return hashlib.sha256("".join(key + "\n" for key in ids).encode()).hexdigest()


def correlation(case, first, second):
    target = case.truth[case.holdout].astype(np.float64)
    a = first.mean[case.holdout] - target
    b = second.mean[case.holdout] - target
    if not np.ptp(a) or not np.ptp(b):
        return None
    return float(np.corrcoef(a, b)[0, 1])


def report(config, cases):
    (method,) = (
        m
        for m in config["methods"].values()
        if m.get("factory") == "examples.equal:build"
    )
    members = load_candidates(method["params"]["candidates"])
    if len(members) != 2:
        raise ValueError("the correlation diagnostic requires one pair")
    train = [
        c
        for c in data.select(cases, "standard", 0, "train")
        if c.dataset in config["datasets"] and c.mask_kind in config["masks"]
    ]
    rows = defaultdict(list)
    for case in train:
        x = make_input(case, {}, config["seed"])
        r = correlation(case, *run_candidates(members, x).values())
        if r is not None:
            for key in ("overall", case.dataset, case.mask_kind):
                rows[key].append((case, int(case.holdout.sum()), [r]))
    return {
        "train_cases": len(train),
        "train_sha256": case_hash(train),
        "methods": list(members),
        "correlations": {
            name: {"cases": len(items), "r": float(_aggregate(items)[-1])}
            for name, items in rows.items()
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--config", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    manifest, cases = data.load(args.source, args.root / "dataset")
    result = report(json.loads(args.config.read_text()), cases)
    print(json.dumps({"manifest": manifest, **result}, indent=2, allow_nan=False))
