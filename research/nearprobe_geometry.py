"""Measure geometry on the grouped Train inputs before fitting #78."""

import argparse
import json
from pathlib import Path
from time import perf_counter

import numpy as np
from scipy import ndimage
from scipy.stats import wasserstein_distance

from examples import nearprobe_masks as masks
from examples.regionweight_probes import identity
from research import finalmix_generate, regionweight_stats
from research import lookup_oof as oof
from research.fixedweight_fit import case_weights
from research.regionweight_data import SEED
from trustfill import data
from trustfill.adapters import make_input
from trustfill.api import MASKS
from trustfill.storage import atomic, checksum, digest, encode, save_json

FEATURES = ("depth", "log_area", "fill", "aspect")


def distributions(mask, missing, bands, *, target=False):
    """Describe the component of a uniformly sampled hidden pixel, not its ID."""
    depth = ndimage.distance_transform_edt(missing)[mask]
    if bands:
        rows = mask.all(axis=1) if target else mask.any(axis=1)
        marked, n = ndimage.label(rows)
        area = np.bincount(marked, weights=mask.sum(axis=1))[1:]
        height = np.bincount(marked)[1:]
        width = mask.shape[1]
    else:
        marked, n = masks.labels(mask)
        area = np.bincount(marked.ravel())[1:]
        rects = ndimage.find_objects(marked)
        height = np.array([s.stop - s.start for s, _ in rects])
        width = np.array([s.stop - s.start for _, s in rects])
    if not n or not len(depth):
        raise ValueError("Missing components for Train diagnosis")
    levels, counts = np.unique(depth, return_counts=True)
    return {
        "depth": (levels, counts),
        "log_area": (np.log2(area), area),
        "fill": (area / (height * width), area),
        "aspect": (np.minimum(height, width) / np.maximum(height, width), area),
    }


def describe(values):
    out = {}
    for key, (levels, mass) in values.items():
        out[key] = float(np.average(levels, weights=mass))
    return out


def measure(x, inner, g, target):
    dist = distributions(inner, x.mask | inner, x.mask_kind == "scan_lines")
    metrics = describe(dist)
    for k in FEATURES:
        p, a = dist[k]
        q, b = target[k]
        metrics["w_" + k] = wasserstein_distance(p, q, a, b)
    metrics["g50"], metrics["g90"] = np.percentile(g[inner], (50, 90))
    metrics["pixels"] = int(inner.sum())
    return metrics


def diagnose(x):
    random = masks.random_masks(x, 4)
    if len(random) != 4:
        raise ValueError("Expected four independent proposals on v3")
    proposed = list(masks.ring_masks(x, random))
    g = ndimage.distance_transform_edt(~x.mask)
    target = distributions(x.mask, x.mask, x.mask_kind == "scan_lines", target=True)
    rows = {"ring": [], "random": []}
    for control, (ring, _) in zip(random, proposed, strict=True):
        base = measure(x, control, g, target)
        rows["random"].append(base)
        rows["ring"].append(
            base if np.array_equal(control, ring) else measure(x, ring, g, target)
        )
    info = {"target": describe(target), "paths": [m for _, m in proposed]}
    for key, items in rows.items():
        info[key] = {k: float(np.mean([d[k] for d in items])) for k in items[0]}
    return np.packbits(random + [p for p, _ in proposed], axis=None), info


def origin():
    return digest(
        [
            oof.settings()["manifest"],
            SEED,
            checksum(masks.__file__),
            checksum("examples/selfweight.py"),
            checksum("trustfill/masks.py"),
            checksum(__file__),
        ]
    )


def file_for(root, key):
    return root / "nearprobe/geometry" / f"{key}.npz"


def collect(root, selected, signature):
    start = perf_counter()
    records = {}
    for i, c in enumerate(selected, 1):
        x = make_input(c, {}, SEED)
        key = identity(x)
        path = file_for(root, key)
        if not path.exists():
            packed, metrics = diagnose(x)
            with atomic(path) as tmp:
                np.savez_compressed(
                    tmp, key=key, origin=signature, masks=packed, info=encode(metrics)
                )
        with np.load(path, allow_pickle=False) as z:
            if str(z["key"]) != key or str(z["origin"]) != signature:
                raise ValueError("Changed case or geometry code")
        records[c.case_id] = [key, checksum(path)]
        if i % 100 == 0:
            print(i, len(selected), round(perf_counter() - start, 1), flush=True)
    return {"origin": signature, "files": records, "seconds": perf_counter() - start}


def summarize(rows):
    """Use only the incoming Train cases. g never enters the placement decision."""
    out = {}
    for kind in MASKS:
        part = [(c, m) for c, m in rows if c.mask_kind == kind]
        if not part:
            raise ValueError(f"No Train cases for {kind}")
        weights = case_weights(part)
        entry = {"cases": len(part), "closer": [], "comparison": {}}
        for name in ("target", "random", "ring"):
            entry[name] = {
                k: weights @ [m[name][k] for _, m in part] for k in part[0][1][name]
            }
            if name != "target":
                entry[name]["median_g90"] = np.median([m[name]["g90"] for _, m in part])
        for pair in (FEATURES[:2], FEATURES[2:]):
            result = regionweight_stats.paired(
                [
                    (
                        c,
                        [
                            m[place]["w_" + k]
                            for place in ("ring", "random")
                            for k in pair
                        ],
                    )
                    for c, m in part
                ]
            )
            for j, key in enumerate(pair):
                entry["comparison"][key] = {
                    k: result[k][j]
                    for k in ("delta", "low", "high", "width")
                    if k in result
                }
                if (
                    result["omissions"]
                    and result["delta"][j] < -result["width"][j]
                    and result["high"][j] < 0
                ):
                    entry["closer"].append(key)
        paths = [r for _, m in part for r in m["paths"]]
        entry["copied"] = sum(r.get("copied", 0) > 0 for r in paths)
        entry["checks"] = len(paths)
        out[kind] = entry
    return {"active": [k for k in masks.SPATIAL if out[k]["closer"]], "masks": out}


def read_record(root, x, record):
    key, sha = record
    path = file_for(root, key)
    if key != identity(x) or checksum(path) != sha:
        raise ValueError("Changed geometry or input")
    with np.load(path, allow_pickle=False) as z:
        if str(z["key"]) != key:
            raise ValueError("Mismatched geometry")
        packed, info = z["masks"], json.loads(str(z["info"]))
    all_masks = (
        np.unpackbits(packed, count=8 * x.mask.size)
        .reshape(8, *x.mask.shape)
        .astype(bool)
    )
    if (all_masks & x.mask).any() or not all_masks.any(axis=(1, 2)).all():
        raise ValueError("Invalid probe pixels")
    return all_masks, info


def index(root, cases, stage, signature, shards):
    path = root / "nearprobe"
    files = {}
    for s in range(shards):
        record = oof.read(path / f"geometry-{stage}-{s}.json")
        if record["origin"] != signature or files.keys() & record["files"].keys():
            raise ValueError("Incompatible geometry shards")
        files.update(record["files"])
    if stage == "rest":
        first = oof.read(path / "geometry-train.json")
        if first["origin"] != signature or files.keys() & first["files"].keys():
            raise ValueError("Different or overlapping geometry sources")
        files.update(first["files"])
    selected = data.select(cases, "full", 0, "train") if stage == "train" else cases
    if files.keys() != {c.case_id for c in selected}:
        raise ValueError("Incomplete geometry")
    rows = {}
    for c in selected:
        _, rows[c.case_id] = read_record(
            root, make_input(c, {}, SEED), files[c.case_id]
        )
    stages = (
        [("full", 0), ("quick", 0)]
        if stage == "train"
        else [("full", k) for k in range(1, 5)]
    )
    for mode, k in stages:
        subset = data.select(cases, mode, k, "train")
        result = summarize([(c, rows[c.case_id]) for c in subset])
        result["ids"] = digest(sorted(c.case_id for c in subset))
        save_json(path / mode / str(k) / "geometry.json", result)
        print(mode, k, result["active"], flush=True)
    save_json(path / f"geometry-{stage}.json", {"origin": signature, "files": files})


def main(root, source, stage, shard, shards, merge):
    if not 0 <= shard < shards <= 4:
        raise ValueError("Expected 1 to 4 disjoint shards")
    cases = oof.dataset(source, root)
    path = root / "nearprobe"
    signature = origin()
    pilot = finalmix_generate.pilot_cases(cases)
    if stage == "pilot":
        result = collect(root, pilot, signature)
        save_json(path / "geometry-pilot.json", result)
        print(len(result["files"]), result["seconds"])
        return
    gate = oof.read(path / "geometry-pilot.json")
    if gate["origin"] != signature or gate["files"].keys() != {
        c.case_id for c in pilot
    }:
        raise ValueError("Expected matching pilot on 30 Train examples")
    if merge:
        return index(root, cases, stage, signature, shards)
    train = data.select(cases, "full", 0, "train")
    selected = train if stage == "train" else [c for c in cases if c.fold in (0, 1)]
    result = collect(root, selected[shard::shards], signature)
    save_json(path / f"geometry-{stage}-{shard}.json", result)
    print(len(result["files"]), result["seconds"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("pilot", "train", "rest"))
    for name in ("root", "source"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--shard", type=int, default=0)
    parser.add_argument("--shards", type=int, default=1)
    parser.add_argument("--merge", action="store_true")
    main(**vars(parser.parse_args()))
