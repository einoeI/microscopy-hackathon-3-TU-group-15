"""Freeze the two comparisons in #62 using only Train of rotation 1."""

import argparse
from pathlib import Path

import numpy as np

from research.equal_train import case_hash
from research.lookup_oof import dataset, read
from research.nlm_paths import _aggregate
from trustfill import data, storage
from trustfill.runner import Predictor

EXPERIMENTS = {
    "cascade": ("cascade_nlm", "cascade_patch"),
    "cascade_stem": ("cascade_lattice", "cascade_gaussian"),
}


def predictors(root, config, names):
    """Use the runner's raw cache for the same stateless calls in later rotations."""
    env = storage.environment()
    software = {k: env[k] for k in ("python", "packages", "platform")}
    manifest = (root / "dataset/manifest.sha256").read_text().strip()
    seed = config["seed"]
    for name in names:
        spec = config["methods"][name]
        if spec["factory"] != "examples.cascade:build" or spec.keys() != {
            "factory",
            "params",
            "calibration",
            "sources",
        }:
            raise ValueError(f"{name}: expected an untrained cascade")
        # Same identity as runner.run_method, with no checkpoint or training.
        model = storage.fingerprint(spec, [0])
        raw = {k: v for k, v in spec.items() if k != "calibration"}
        key = storage.digest([manifest, software, model, raw, seed, ""])
        yield Predictor(spec, spec["params"], seed, root / "cache" / key)


def select(cases, datasets, models):
    train = [
        c for c in data.select(cases, "standard", 0, "train") if c.dataset in datasets
    ]
    rows = []
    for case in train:
        h = case.holdout
        target = case.truth[h].astype(float)
        span = np.ptp(case.truth[np.isfinite(case.truth)].astype(float)) or 1.0
        scores = []
        for model in models.values():
            _, prediction, _ = model(case)
            error = (prediction.mean[h] - target) / span
            scores.append(float(np.sqrt(np.mean(error**2))))
        rows.append((case, int(h.sum()), scores))
    groups, count, _, *averages = _aggregate(rows)
    scores = dict(zip(models, averages, strict=True))
    return {
        "cases": count,
        "groups": groups,
        "train_sha256": case_hash(train),
        "nrmse": scores,
        "primary": min(scores, key=scores.get),  # first listed on exact ties
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    args = parser.parse_args()
    cases = dataset(args.source, args.root)
    for experiment, names in EXPERIMENTS.items():
        config = read(f"configs/{experiment}.json")
        models = dict(zip(names, predictors(args.root, config, names), strict=True))
        result = select(cases, config["datasets"], models)
        result["cache"] = {name: p.cache.name for name, p in models.items()}
        storage.save_json(args.root / f"{experiment}_train.json", result)
        print(experiment, storage.encode(result), flush=True)


if __name__ == "__main__":
    main()
