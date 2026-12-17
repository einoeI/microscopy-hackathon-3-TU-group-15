"""Paired v3 checks for the local #32 experiments. Only reads finished runs."""

import argparse
import re
from collections import defaultdict
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from research.fixedweight_fit import case_weights
from research.jan_configs import MANIFEST
from research.jan_setup import read
from research.regionweight_stats import paired, stable_without_stem, wins
from trustfill import data
from trustfill.adapters import make_input
from trustfill.storage import checksum, digest, save_json

SEED = 152026
HISTORY = {
    "regionweight": (
        76,
        {
            "quick": "7ab36caa044f92d1",
            "standard": "e2105a52a0db2c2c",
            "full": "2d5380123a07afb4",
        },
    ),
    "regionprobe": (
        93,
        {
            "quick": "1c1daa12169d453a",
            "standard": "937d308b455fcd1f",
            "full": "c73363086071e9a5",
        },
    ),
}
ID = (
    "case_id",
    "fold",
    "group_id",
    "image_id",
    "dataset",
    "mask_kind",
    "replicate",
    "seed",
)
METRICS = ("nrmse", "crps", "coverage_90")


def logged(root, log):
    line = (root / f"{log}.log").read_text()
    (path,) = re.findall(
        r"^(/\S+/(?:quick|standard|full)-[a-f0-9]{16}) " + MANIFEST, line, re.MULTILINE
    )
    path = Path(path)
    if path.parent.resolve() != root.resolve():
        raise ValueError(f"{log}: unexpected output directory")
    return path


def parent(root, name, mode):
    issue, hashes = HISTORY[name]
    return root.resolve().parents[1] / f"issue-{issue}" / f"{mode}-{hashes[mode]}"


def validate_info(run, mode):
    info = read(run / "run.json")
    cfg = info["config"]
    if (
        info["manifest"] != MANIFEST
        or cfg["mode"] != mode
        or info["folds"] != (list(range(5)) if mode == "full" else [0])
        or cfg["seed"] != SEED
    ):
        raise ValueError(f"{run}: unexpected manifest, folds or seed")
    return info


def index(run, cases, mode, only=None):
    info = validate_info(run, mode)
    cfg = info["config"]
    expected = {}
    for fold in info["folds"]:
        for c in data.select(cases, mode, fold, "validation"):
            if c.mask_kind in cfg["masks"] and c.dataset in cfg["datasets"]:
                expected[c.case_id] = (
                    c.case_id,
                    fold,
                    c.group_id,
                    c.image_id,
                    c.dataset,
                    c.mask_kind,
                    c.replicate,
                    make_input(c, {}, SEED).seed,
                )
    bank = defaultdict(dict)
    for row in read(run / "results.json"):
        name, key = row["method"], row["case_id"]
        if only and name not in only:
            continue
        if (
            row["status"] != "ok"
            or key in bank[name]
            or tuple(row[k] for k in ID) != expected[key]
            or not np.isfinite([row[k] for k in METRICS]).all()
        ):
            raise ValueError(f"{name} incompatible with {key}")
        bank[name][key] = row
    if set(bank) != (set(only) if only else set(cfg["methods"])):
        raise ValueError(f"{run}: unexpected methods")
    if any(v.keys() != expected.keys() for v in bank.values()):
        raise ValueError(f"{run}: incomplete methods")
    return dict(bank)


def means_equal(a, b):
    with (
        np.load(a["prediction"], allow_pickle=False) as one,
        np.load(b["prediction"], allow_pickle=False) as two,
    ):
        return np.array_equal(one["mean"], two["mean"])


def check_controls(root, cases, bank, mode):
    counts = {}
    for name in HISTORY:
        if name not in bank:
            continue
        older = index(parent(root, name, mode), cases, mode, [name])[name]
        for k, row in bank[name].items():
            if row["nrmse"] != older[k]["nrmse"] or not means_equal(row, older[k]):
                raise ValueError(f"Different control mean for {mode} {name} {k}")
        counts[name] = len(bank[name])
    return counts


def summarize(bank, refs=("regionweight", "regionprobe")):
    first = next(iter(bank.values()))
    if not first or any(rows.keys() != first.keys() for rows in bank.values()):
        raise ValueError("Unpaired cases")
    result = {"ids_sha256": digest(sorted(first)), "methods": {}, "comparisons": {}}
    for side in ("all", "without_stem"):
        keys = sorted(
            k for k, row in first.items() if side == "all" or row["dataset"] != "stem"
        )
        if not keys:
            continue
        cases = [SimpleNamespace(**first[k]) for k in keys]
        mass = case_weights([(c, None) for c in cases])
        result[side] = {
            "cases": len(keys),
            "images": len({c.image_id for c in cases}),
            "groups": len({c.group_id for c in cases}),
            "cells": len({(c.mask_kind, c.dataset) for c in cases}),
        }
        values = {}
        for name, rows in bank.items():
            values[name] = np.asarray([[rows[k][m] for m in METRICS] for k in keys])
            result["methods"].setdefault(name, {})[side] = dict(
                zip(METRICS, (mass @ values[name]).tolist(), strict=True)
            )
        for ref in refs:
            if ref not in values:
                continue
            for name in values:
                if name == ref:
                    continue
                both = np.column_stack((values[name][:, :2], values[ref][:, :2]))
                stats = paired(list(zip(cases, both, strict=True)))
                stats["passes"] = bool(
                    wins(stats) if side == "all" else stable_without_stem(stats)
                )
                result["comparisons"].setdefault(name + "-" + ref, {})[side] = stats
    return result


def compare(root, cases, mode, logs, output):
    bank, sources = {}, {}
    for log in logs:
        run = logged(root, log)
        sources[run.name] = {
            n: checksum(run / n) for n in ("run.json", "results.json", "splits.json")
        }
        new = index(run, cases, mode)
        for name in bank.keys() & new.keys():
            if bank[name].keys() != new[name].keys() or any(
                any(r[k] != new[name][i][k] for k in (*ID, *METRICS))
                for i, r in bank[name].items()
            ):
                raise ValueError(f"Conflicting results for {name} in {run.name}")
        bank.update(new)
    references = ["regionweight", "regionprobe"]
    if any(n.endswith("_serial") for n in bank):
        references.extend(
            n
            for n in bank
            if n.endswith(("_half", "_ar", "_rts")) or n in ("ar", "harmonic", "axes")
        )
    if "fourier_gp_half" in bank:
        references.extend(
            ["fourier", "gp_distance", "fourier_gp_half", "harmonic", "axes"]
        )
        if mode in ("quick", "standard"):
            ref = logged(
                root,
                "panel-gpu-quick" if mode == "quick" else "panel-controls-standard",
            )
            lookup = index(ref, cases, mode, list(HISTORY))
            for n in HISTORY:
                bank[n] = {k: v for k, v in lookup[n].items() if v["dataset"] == "stem"}
            sources[ref.name] = {
                n: checksum(ref / n)
                for n in ("run.json", "results.json", "splits.json")
            }
    parity = check_controls(root, cases, bank, mode)
    result = dict(
        summarize(bank, refs=list(dict.fromkeys(references))),
        parity=parity,
        sources=sources,
        mode=mode,
        manifest=MANIFEST,
    )
    save_json(root / "checks" / f"{output}.json", result)
    print(output, result["all"], "verified means", parity)
    for name, stats in sorted(result["methods"].items()):
        print(
            name,
            *[
                f"{stats[side][m]:.6f}"
                for side in ("all", "without_stem")
                if side in stats
                for m in ("nrmse", "crps")
            ],
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("root", type=Path)
    p.add_argument("mode", choices=("quick", "standard", "full"))
    p.add_argument("output")
    p.add_argument("logs", nargs="+")
    a = p.parse_args()
    manifest, cases = data.load(a.source, a.root / "dataset")
    if manifest != MANIFEST or len(cases) != 3660:
        raise ValueError("Unexpected data")
    compare(a.root, cases, a.mode, a.logs, a.output)
