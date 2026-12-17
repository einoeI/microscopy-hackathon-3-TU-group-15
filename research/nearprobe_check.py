"""Verify the frozen Train decisions and time direct vs cached inference."""

import argparse
from collections import defaultdict
from pathlib import Path
from time import perf_counter

import numpy as np
from scipy.ndimage import distance_transform_edt

from examples import nearprobe as method
from research import finalmix_generate
from research import lookup_oof as oof
from research import nearprobe_fit as fit
from research import nearprobe_geometry as geometry
from research.regionweight_data import SEED
from trustfill import data, runner
from trustfill.adapters import checked_prediction, make_input, resolve
from trustfill.storage import checksum, digest, save_json


def verify_geometry(root, cases):
    """Reconstruct each spatial decision using only that fold's Train IDs."""
    path = root / "nearprobe"
    index = oof.read(path / "geometry-rest.json")
    if index["origin"] != geometry.origin():
        raise ValueError("Different geometry protocol")
    verified = {}
    ranges = defaultdict(list)
    for mode, k in [("full", i) for i in range(data.FOLDS)] + [("quick", 0)]:
        rows = []
        for c in data.select(cases, mode, k, "train"):
            if c.case_id not in verified:
                x = make_input(c, {}, SEED)
                masks, metrics = geometry.read_record(
                    root, x, index["files"][c.case_id]
                )
                verified[c.case_id] = metrics
                if k == 0:
                    # Match #77’s pooled g90 over two checks before averaging cases.
                    g = distance_transform_edt(~x.mask)
                    ranges[c.mask_kind].append(
                        [
                            np.percentile(
                                np.concatenate([g[m] for m in masks[i : i + 2]]),
                                [50, 90],
                            )
                            for i in (0, 4)
                        ]
                    )
            rows.append((c, verified[c.case_id]))
        expected = geometry.summarize(rows)
        stored = oof.read(fit.directory(root, mode, k) / "geometry.json")
        if any(stored[key] != value for key, value in expected.items()):
            raise ValueError("Changed geometry decision")
    save_json(
        path / "geometry-prefix.json",
        {
            key: {
                "cases": len(items),
                "median_g50_g90": np.median(items, axis=0).tolist(),
            }
            for key, items in ranges.items()
        },
    )


def check(root, source):
    cases = oof.dataset(source, root)
    fit.check(root, cases)
    verify_geometry(root, cases)
    cfg = fit.experiment(root, "standard")
    train = runner.split(cases, cfg, 0)["train"]
    pilot = finalmix_generate.pilot_cases(cases)
    records = []
    for name in method.VARIANTS:
        params, _ = runner.model_config(cfg["methods"][name], train, SEED, root, 0)
        build = resolve(cfg["methods"][name]["factory"])
        cached = build(params)
        direct = build({k: v for k, v in params.items() if k != "memo"})
        for c in pilot:
            x = make_input(c, {}, SEED)
            start = perf_counter()
            a = checked_prediction(x, direct(x))
            mid = perf_counter()
            b = checked_prediction(x, cached(x))
            end = perf_counter()
            weights = list(b.metadata["weights"].values())
            if (
                not np.array_equal(a.mean, b.mean)
                or a.metadata != b.metadata
                or min(weights) < 0
                or abs(sum(weights) - 1) > 1e-12
            ):
                raise ValueError(
                    f"{name}/{c.case_id}: different predictions or weights"
                )
            records.append(
                {
                    "id": c.case_id,
                    "method": name,
                    "live": mid - start,
                    "memo": end - mid,
                    "paths": [m["path"] for m in b.metadata["placement"]],
                }
            )
        print(name, sum(r["live"] for r in records if r["method"] == name), flush=True)
    path = root / "nearprobe"
    save_json(
        path / "checked.json",
        {
            "freeze": checksum(path / "freeze.json"),
            "ids": digest(sorted(c.case_id for c in pilot)),
            "records": records,
        },
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "source"):
        parser.add_argument("--" + name, type=Path, required=True)
    check(**vars(parser.parse_args()))
