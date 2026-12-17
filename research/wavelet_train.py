"""Predeclared global wavelet choice on fold-zero Train, replicate zero only."""

import argparse
import json
from collections import Counter
from itertools import product
from pathlib import Path

import numpy as np

from examples import wavelet
from examples.patch_control import smooth
from research.equal_train import case_hash
from research.nlm_paths import _aggregate
from research.patch_train import _nrmse
from trustfill import data
from trustfill.adapters import checked_prediction, make_input
from trustfill.storage import save_json

MANIFEST = "a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615"
SEED = 152026
STARTS = ("axes", "harmonic")
GRID = [
    {"wavelet": w, "level": level, "end_threshold": end, "start": start}
    for (w, level), end, start in product(
        (("db2", 1), ("db2", 2), ("sym4", 2)), (0.003, 0.030), STARTS
    )
]


def experiment(selected):
    patch = json.loads(Path("configs/patch.json").read_text())
    harmonic = json.loads(Path("configs/harmonic.json").read_text())
    methods = patch["methods"]
    other = next(s for s in STARTS if s != selected["start"])
    candidate = {
        "predict": "examples.wavelet:predict",
        "params": selected,
        "calibration": "constant",
        "sources": ["configs/wavelet-requirements.txt"],
    }
    return dict(
        patch,
        methods={
            "axes": methods["axes"],
            "harmonic": harmonic["methods"]["harmonic_constant"],
            "patch_smooth": methods["patch_smooth"],
            "wavelet": candidate,
            "wavelet_swap": dict(candidate, params=dict(selected, start=other)),
        },
    )


def train_cases(manifest, cases):
    if manifest != MANIFEST:
        raise ValueError("Expected the pinned v3 manifest")
    train = data.select(cases, "quick", 0, "train")
    if (
        len(train) != 444
        or len({c.case_id for c in train}) != 444
        or len({c.image_id for c in train}) != 74
        or any(c.fold not in (2, 3, 4) or c.replicate != 0 for c in train)
    ):
        raise ValueError("Expected fold-zero Train with replicate zero")
    return train


def compare(case):
    x = make_input(case, {}, SEED)
    starts = {s: wavelet.initial(x, s) for s in STARTS}
    predictions = [*starts.values(), smooth(x)]
    predictions.extend(wavelet.refine(x, starts[p["start"]], **p) for p in GRID)
    target = case.truth[case.holdout].astype(float)
    span = np.ptp(case.truth[np.isfinite(case.truth)].astype(float)) or 1.0
    scores = []
    for p in predictions:
        mean = checked_prediction(x, p).mean
        scores.append(_nrmse(mean[case.holdout].astype(float) - target, span))
    return scores, [p.metadata["path"] for p in predictions[3:]]


def select(train):
    rows = []
    paths = [Counter() for _ in GRID]
    for i, c in enumerate(train, 1):
        scores, routes = compare(c)
        rows.append((c, int(c.holdout.sum()), scores))
        for count, path in zip(paths, routes, strict=True):
            count[path] += 1
        if i % 60 == 0:
            print(f"Train {i}/{len(train)}", flush=True)
    groups, n, _, *values = _aggregate(rows)
    if groups != 30 or not np.isfinite(values).all():
        raise ValueError("Incomplete Train grid")
    scores = values[3:]
    # np.argmin returns the first exact tie in the declared order.
    best = int(np.argmin(scores))
    return {
        "manifest": MANIFEST,
        "train_sha256": case_hash(train),
        "cases": n,
        "groups": groups,
        "controls": dict(zip((*STARTS, "patch_smooth"), values[:3], strict=True)),
        "trials": [
            {"params": params, "nrmse": score, "paths": count}
            for params, score, count in zip(GRID, scores, paths, strict=True)
        ],
        "selected": GRID[best],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    train = train_cases(*data.load(args.source, args.root / "dataset"))
    result = select(train)
    save_json(args.root / "wavelet_train.json", result)
    config = experiment(result["selected"])
    (args.root / "wavelet.json").write_text(json.dumps(config, indent=2) + "\n")
    print(json.dumps(result, indent=2))


if __name__ == "__main__":
    main()
