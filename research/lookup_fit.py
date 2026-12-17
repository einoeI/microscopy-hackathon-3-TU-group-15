"""Fit the preregistered #37 lookup and fixed controls on inner data only."""

import argparse
import hashlib
import math
import time
from collections import defaultdict
from pathlib import Path
from statistics import mean

from examples.lookup import PREDICT, candidates
from research.lookup_oof import catalog, dataset, experiments, inner_rows, settings
from trustfill import data
from trustfill.api import DATASETS, MASKS
from trustfill.storage import checksum, save_json


def id_hash(ids):
    return hashlib.sha256(
        "".join(f"{key}\n" for key in sorted(ids)).encode()
    ).hexdigest()


def rank(scores):
    """Stable sort preserves the preregistered candidate order on exact ties."""
    return sorted(scores, key=scores.get)


def fit(rows, minimum_groups):
    """Each training example contributes once, each image once per cell."""
    if type(minimum_groups) is not int or minimum_groups < 1:
        raise ValueError("Expected a positive group minimum")
    by_cell = defaultdict(list)
    seen = set()
    for case, members in rows:
        names = candidates(case.dataset)
        if (
            case.case_id in seen
            or members.keys() != set(names)
            or any(
                not math.isfinite(m["nrmse"]) or m["nrmse"] < 0
                for m in members.values()
            )
        ):
            raise ValueError(f"Invalid paired scores on {case.case_id}")
        seen.add(case.case_id)
        by_cell[case.dataset, case.mask_kind].append((case, members))

    cells, channels, channel_scores = {}, {}, {}
    for channel in DATASETS:
        cells[channel] = {}
        names = candidates(channel)
        for mask in MASKS:
            examples = by_cell[channel, mask]
            groups = {c.group_id for c, _ in examples}
            images = defaultdict(list)
            for case, members in examples:
                images[case.image_id].append(members)
            scores = {
                name: mean(
                    mean(r[name]["nrmse"] for r in repeats)
                    for repeats in images.values()
                )
                for name in names
                if images
            }
            cells[channel][mask] = {
                "groups": len(groups),
                "images": len(images),
                "cases": len(examples),
                "scores": scores,
                "rank": rank(scores),
            }
        masks = [cell["scores"] for cell in cells[channel].values() if cell["scores"]]
        scores = {n: mean(s[n] for s in masks) for n in names if masks}
        channel_scores[channel] = scores
        channels[channel] = rank(scores)[0] if scores else "axes"
        for cell in cells[channel].values():
            if cell["groups"] >= minimum_groups:
                cell.update(selected=cell["rank"][0], route="cell")
            elif scores:
                cell.update(selected=channels[channel], route="channel")
            else:
                cell.update(selected="axes", route="no_support")

    # The all-channel control must be a single method covering every cell.
    complete = all(
        cell["scores"] for masks in cells.values() for cell in masks.values()
    )
    fixed_scores = {
        n: mean(channel_scores[d][n] for d in DATASETS)
        for n in PREDICT
        if complete and all(n in channel_scores[d] for d in DATASETS)
    }
    return {
        "cells": cells,
        "channels": channels,
        "channel_scores": channel_scores,
        "fixed": rank(fixed_scores)[0] if fixed_scores else "axes",
        "fixed_scores": fixed_scores,
    }


def model_from_table(table, members):
    """Keep provenance, counts and score tables out of the inference artifact."""
    return {
        "params": {n: m["method"].get("params", {}) for n, m in members.items()},
        "channels": table["channels"],
        "fixed": table["fixed"],
        "cells": {
            d: {m: {k: c[k] for k in ("selected", "route")} for m, c in masks.items()}
            for d, masks in table["cells"].items()
        },
    }


def train(root, cases, mode, fold, folder):
    start = time.perf_counter()
    spec = settings()
    rows = list(inner_rows(root, cases, mode, fold))
    selected = [c for c, _ in rows]
    if not selected or {c.case_id for c in selected} != {
        c.case_id for c in data.select(cases, mode, fold, "train")
    }:
        raise ValueError("Incomplete Train cases")
    table = fit(rows, spec["minimum_groups"])
    members = catalog()
    model = model_from_table(table, members)
    checkpoint = folder / "model.pt"
    save_json(folder / "selection.json", table)
    save_json(checkpoint, model)
    save_json(
        folder / "training.json",
        {
            "sha256": checksum(checkpoint),
            "seconds": time.perf_counter() - start,
            "manifest": spec["manifest"],
            "seed": spec["seed"],
            "outer_fold": fold,
            "mode": mode,
            "train_folds": sorted({c.fold for c in selected}),
            "train_images": sorted({c.image_id for c in selected}),
            "train_groups": sorted({c.group_id for c in selected}),
            "train_cases": len(selected),
            "train_ids_sha256": id_hash(c.case_id for c in selected),
            "minimum_groups": spec["minimum_groups"],
            "catalog": members,
        },
    )
    print(f"{mode} fold {fold}: {len(selected)} Train cases, fixed={model['fixed']}")


def experiment(root, mode):
    """Materialize an ordinary runner configuration for a user-selected root."""
    common, _ = experiments()
    base = common["methods"]
    policies = ["lookup"]
    methods = {"axes": base["axes"]}
    if mode != "full":
        # Verify the controls with live inference in Quick and Standard. In
        # Full the same constant-per-channel controls are in the candidate bank.
        policies.extend(["fixed", "channel"])
        methods["patch_smooth"] = base["patch_smooth"]
    for policy in policies:
        methods[policy] = dict(
            settings()["method"],
            params={"policy": policy},
            checkpoint=str(root.resolve() / "lookup" / mode / "{fold}" / "model.pt"),
        )
    return dict(common, mode=mode, methods=methods)


def prepare(root, cases):
    for mode in ("quick", "standard", "full"):
        for fold in range(data.FOLDS if mode == "full" else 1):
            folder = root / "lookup" / mode / str(fold)
            train(root, cases, mode, fold, folder)
        save_json(root / "lookup" / f"{mode}.json", experiment(root, mode))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    args = parser.parse_args()
    prepare(args.root, dataset(args.source, args.root))
