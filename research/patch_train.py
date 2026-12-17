"""One predeclared relative-binding trial. Only fold-zero Train, replicate zero."""

import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from examples import patch
from examples.patch_control import normalized, smooth_on
from trustfill import data
from trustfill.adapters import make_input
from trustfill.reference import axes
from trustfill.storage import encode


def relative_binding(confidence, domain):
    """For alpha = eps/(cost+eps), (1-alpha)/alpha is cost in units of eps."""
    result = np.zeros_like(confidence)
    if domain.any():
        alpha = confidence[domain]
        cost = np.maximum(1 / alpha - 1, 0)
        scale = max(1.0, np.median(cost) / 16)
        result[domain] = scale / (scale + cost)
    return result


def compare(x):
    """Share one frozen search across ablations. No held-out values enter here."""
    old, field, _ = patch._reconstruct(x, **x.config)
    values, lo, scale = normalized(x)
    votes, confidence, domain = patch._vote(values, x.mask, field, x.config["radius"])
    relative = relative_binding(confidence, domain)
    steps = x.config["blend_steps"]
    initial = axes(x).mean
    update = patch._blend(values, x.mask, votes, relative, domain, steps)
    trial = initial.astype(float)
    trial[domain] = lo + scale * update[domain].clip(0, 1)
    means = {
        "axes": initial,
        "patch_smooth": smooth_on(x, initial, x.mask, steps),
        "patch_support": smooth_on(x, initial, domain, steps),
        "patch": old.mean,
        "relative": trial,
    }
    per_match = patch._COST_FLOOR / (field.cost + patch._COST_FLOOR)
    return means, per_match, confidence[domain], relative[domain]


def _aggregate(records):
    # One realization per image, equal image weights within every group.
    groups = defaultdict(list)
    for dataset, mask, scores in records:
        groups[dataset, mask].append(scores)
    by_kind = defaultdict(list)
    for (_, mask), scores in groups.items():
        by_kind[mask].append(np.mean(scores, axis=0))
    return {mask: np.mean(scores, axis=0) for mask, scores in by_kind.items()}


def _nrmse(delta, span):
    return np.sqrt(np.mean((delta / span) ** 2))


def run(source, root):
    config = json.loads(Path("configs/patch.json").read_text())
    manifest, cases = data.load(source, root / "dataset")
    train = data.select(cases, "quick", 0, "train")
    if not manifest.startswith("a0640ec1") or len(train) != 444:
        raise ValueError("Expected fold-zero Train on the verified v3 manifest")
    records, first_three = [], []
    counts = defaultdict(int)
    weights = defaultdict(list)
    for c in train:
        x = make_input(c, config["methods"]["patch"]["params"], config["seed"])
        means, per_match, binding, relative = compare(x)
        target = c.truth[c.holdout].astype(float)
        span = np.ptp(c.truth[np.isfinite(c.truth)].astype(float)) or 1.0
        predictions = {
            k: a[c.holdout].astype(np.float32).astype(float) for k, a in means.items()
        }

        scores = {k: _nrmse(a - target, span) for k, a in predictions.items()}
        scores["change_rms"] = _nrmse(
            predictions["relative"] - predictions["patch"], span
        )
        row = (c.dataset, c.mask_kind, list(scores.values()))
        records.append(row)
        counts[c.dataset, c.mask_kind] += 1
        if counts[c.dataset, c.mask_kind] <= 3:
            first_three.append(row)
            weights[c.mask_kind].append((per_match, binding, relative))

    def summarize(rows):
        by_kind = _aggregate(rows)
        by_kind["lakes_blobs"] = (by_kind["lakes"] + by_kind["blobs"]) / 2
        return {
            key: dict(zip(scores, values, strict=True))
            for key, values in by_kind.items()
        }

    result = summarize(records)
    primary = result["lakes_blobs"]
    return {
        "manifest": manifest,
        "cases": len(records),
        "first_three": summarize(first_three),
        "train": result,
        "improves": all(
            primary["relative"] < primary[k]
            for k in ("patch_smooth", "patch_support", "patch")
        ),
        "first_three_median_p99": {
            mask: {
                key: np.quantile(np.concatenate(samples), [0.5, 0.99]).tolist()
                for key, samples in zip(
                    ("per_match", "pixel", "relative_pixel"),
                    zip(*rows, strict=True),
                    strict=True,
                )
            }
            for mask, rows in weights.items()
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, default=Path("challenge/data"))
    parser.add_argument("--root", type=Path, default=Path("runs/patch"))
    args = parser.parse_args()
    print(encode(run(args.source, args.root)))
