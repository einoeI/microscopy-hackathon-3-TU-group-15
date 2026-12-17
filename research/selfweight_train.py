"""Select the number of inner checks and ridge strength on fold 0 Train only."""

import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

from examples.equal import load_candidates, run_candidates
from examples.selfweight import probe, weights
from research.equal_train import case_hash
from research.nlm_paths import _aggregate
from trustfill import data
from trustfill.adapters import make_input

CHECKS = (1, 2, 3)
RIDGES = (0.005, 0.02, 0.1, 0.5)
SEED = 152026


def _pair(path, name):
    config = json.loads(Path(path).read_text())
    return config["methods"][name]["params"]["candidates"]


def choose(grid):
    """Prefer fewer calls within 0.1% of the best group-balanced NRMSE."""
    limit = min(row["nrmse"] for row in grid) * 1.001
    return min(
        (row for row in grid if row["nrmse"] <= limit),
        key=lambda row: (row["checks"], row["nrmse"]),
    )


def report(cases):
    train = data.select(cases, "standard", 0, "train")
    pairs = {
        "all": _pair("configs/equal_all.json", "equal_axes"),
        "stem": _pair("configs/equal.json", "equal"),
    }
    members = load_candidates(pairs["all"] | pairs["stem"])
    scores = defaultdict(list)
    for i, case in enumerate(train):
        # The two panels share NLM, the same masks and the same per-case seed.
        panels = ["all", "stem"] if case.dataset == "stem" else ["all"]
        names = sorted({n for panel in panels for n in pairs[panel]})
        selected = {n: members[n] for n in names}
        x = make_input(case, {}, SEED)
        matrices, _ = probe(selected, x, max(CHECKS))
        if len(matrices) != max(CHECKS):
            raise ValueError(f"{case.case_id}: incomplete training grid")
        outer = run_candidates(selected, x)
        # Only the Train evaluator sees H. It never enters a probe or a weight fit.
        target = case.truth[case.holdout].astype(float)
        span = np.ptp(case.truth[np.isfinite(case.truth)].astype(float)) or 1.0
        for panel in panels:
            candidates = sorted(pairs[panel])
            indices = [names.index(n) for n in candidates]
            means = np.stack([outer[n].mean[case.holdout] for n in candidates]).astype(
                float
            )
            losses = []
            for count in CHECKS:
                gram = np.mean(matrices[:count], axis=0)[np.ix_(indices, indices)]
                for ridge in RIDGES:
                    w = weights(gram, "mix", ridge)
                    estimate = (w @ means).astype(np.float32)
                    losses.append(np.sqrt(np.mean(((estimate - target) / span) ** 2)))
            scores[panel].append((case, target.size, losses))
        if (i + 1) % 100 == 0:
            print(f"Train {i + 1}/{len(train)}", file=sys.stderr, flush=True)

    result = {}
    for panel, rows in scores.items():
        groups, count, _, *losses = _aggregate(rows)
        grid = [
            {"checks": number, "ridge": ridge, "nrmse": loss}
            for (number, ridge), loss in zip(
                [(n, r) for n in CHECKS for r in RIDGES], losses, strict=True
            )
        ]
        result[panel] = {
            "candidates": sorted(pairs[panel]),
            "train_cases": count,
            "train_sha256": case_hash(c for c, _, _ in rows),
            "groups": groups,
            "grid": grid,
            "selected": choose(grid),
        }
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    manifest, cases = data.load(args.source, args.root / "dataset")
    print(
        json.dumps({"manifest": manifest, **report(cases)}, indent=2, allow_nan=False)
    )
