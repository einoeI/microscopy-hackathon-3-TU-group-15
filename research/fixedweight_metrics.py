"""Matched diagnostics for #39. These values never enter model selection."""

from collections import defaultdict
from itertools import product

import numpy as np

from examples import fixedweight
from research import lookup_oof as oof
from research import lookup_report
from research.patch_report import _scores, _summary
from trustfill import data, report
from trustfill.api import DATASETS, MASKS

PAIR = ("fixedweight", "axes")
FIELDS = ("nrmse", "crps", "ssim", "edge_rmse", "contrast_bias", "coverage_90")


def edges(case, mean, span):
    """Signed first-difference errors on known pairs touching H, pooled within case."""
    truth = case.truth.astype(float)
    reconstructed = np.where(case.holdout, mean, truth)
    ref, estimate = [], []
    for axis in (0, 1):
        diff = np.diff(truth, axis=axis)
        h = case.holdout if axis == 0 else case.holdout.T
        touched = h[1:] | h[:-1]
        use = np.isfinite(diff) & (touched if axis == 0 else touched.T)
        ref.append(diff[use])
        estimate.append(np.diff(reconstructed, axis=axis)[use])
    ref, estimate = np.concatenate(ref), np.concatenate(estimate)
    if not ref.size:
        return {"edge_rmse": None, "contrast_bias": None, "edge_pairs": 0}
    return {
        "edge_rmse": float(np.sqrt(np.mean(((estimate - ref) / span) ** 2))),
        "contrast_bias": float(np.mean(np.abs(estimate) - np.abs(ref)) / span),
        "edge_pairs": int(ref.size),
    }


def subsets(dataset, mask):
    stem, cutoff = dataset == "stem", mask == "cutoff"
    yield "all"
    yield f"dataset/{dataset}"
    yield f"mask/{mask}"
    if not stem:
        yield "without_stem"
    if not cutoff:
        yield "without_cutoff"
    if not stem and not cutoff:
        yield "without_both"
    yield "stem_cutoff" if stem and cutoff else "without_stem_cutoff"


def summaries(rows):
    """Reuse the central reporter's NA handling at each of its three levels."""
    cells = defaultdict(list)
    for row in rows:
        fold = row["fold"]
        for scope in ("all", f"fold/{fold}", "folds/01" if fold < 2 else "folds/234"):
            key = scope, row["method"], row["dataset"], row["mask_kind"]
            cells[key].append(row)
    result = defaultdict(dict)
    grouped = defaultdict(list)
    for (scope, method, dataset, mask), cases in cells.items():
        images = report._image_fields(cases, FIELDS)
        entry = {
            **report._aggregate(list(images.values()), FIELDS),
            "cases": len(cases),
            "ssim_cases": sum(r["ssim"] is not None for r in cases),
            "edge_cases": sum(r["edge_rmse"] is not None for r in cases),
        }
        result[f"{scope}/cell/{dataset}/{mask}"][method] = entry
        for subset in subsets(dataset, mask):
            if method == "fourier" and subset not in ("dataset/stem", "stem_cutoff"):
                continue
            grouped[f"{scope}/{subset}", method].append(entry)
    for (scope, method), parts in grouped.items():
        result[scope][method] = {
            **report._aggregate(parts, FIELDS),
            "cells": len(parts),
            **{
                key: sum(p[key] for p in parts)
                for key in ("cases", "ssim_cases", "edge_cases")
            },
        }
    return result


def path_scores(case, cell, metadata, arrays, rows):
    """Report the *mixture* vs axes on each path, including partial fallback pixels."""
    n = int(case.holdout.sum())
    pair = lookup_report.scores(rows, PAIR)
    route = cell["route"]
    yield "route/" + route, n, pair
    if route == "fallback_channel":
        yield "fallback_channel/" + case.dataset, n, pair
    yield f"active/{len(metadata)}", n, pair
    for name, info in metadata.items():
        yield "member/" + name, n, pair
        if name == "harmonic":
            yield "harmonic/" + (info["fallback_reason"] or "solved"), n, pair
        elif name == "tv":
            yield "tv/" + ("converged" if info["converged"] else "limit"), n, pair
        elif name == "biharmonic":
            # #54 supplies counts on the total mask, not a bitmap. Never infer
            # which H pixels fell back from numerical equality with axes.
            reasons = sorted(info["fallback_reasons"])
            if info["depth_fallback_pixels"]:
                reasons.append("depth")
            yield "biharmonic/" + ("+".join(reasons) or "solved"), n, pair
        else:
            count = 0
            supported = 0
            for key, pixels in lookup_report.pixel_routes(case, name, info):
                size = int(pixels.sum())
                if size:
                    values = (
                        pair
                        if size == n
                        else _scores(case, pixels, [arrays[m] for m in PAIR])
                    )
                    yield "pixels/" + key, size, values
                    count += size
                    if key.endswith("/supported"):
                        supported += size
            if count != n:
                raise ValueError(f"{case.case_id}: incomplete {name} paths")
            if name in ("patch", "nlm"):
                label = (
                    "supported"
                    if supported == n
                    else "mixed"
                    if supported
                    else "fallback"
                )
                yield f"cases/{name}/{label}", n, pair


def reduce_paths(paths):
    return {name: _summary(rows, PAIR) for name, rows in paths.items()}


def leave_one_out(rows):
    """Descriptive group sensitivity at frozen parameters and calibration."""
    results = {}
    for key in ("all", "without_stem", "fold1", "fold1_without_stem"):
        subset = [
            r
            for r in rows
            if (not key.startswith("fold1") or r[0].fold == 1)
            and (not key.endswith("without_stem") or r[0].dataset != "stem")
        ]
        groups = sorted({c.group_id for c, _, _ in subset})
        deltas = []
        for group in groups:
            remaining = [r for r in subset if r[0].group_id != group]
            stats = _summary(remaining, ("delta",))
            if stats["groups"] == (24 if key.endswith("without_stem") else 30):
                deltas.append(stats["delta"])
        if deltas:
            results[key] = {
                "groups": len(deltas),
                "min": np.min(deltas, axis=0).tolist(),
                "max": np.max(deltas, axis=0).tolist(),
            }
    return results


def _weight(model, dataset, mask, key):
    vector = model["cells"][dataset][mask]["weights"]
    return sum(vector.get(n, 0) for n in key.split("+"))


def stability(folder):
    """Compare the same cell across refits. A non-admitted TV column carries zero."""
    models = [oof.read(folder / str(k) / "model.pt") for k in range(data.FOLDS)]
    inner = [
        oof.read(folder / str(k) / "inner.json")["winner_models"]
        for k in range(data.FOLDS)
    ]
    values = {}
    for d, m in product(DATASETS, MASKS):
        for name in (*fixedweight.names(d, True), "harmonic+patch_smooth"):
            outer = [_weight(model, d, m, name) for model in models]
            folds = [[_weight(v, d, m, name) for v in group] for group in inner]
            values[f"{d}/{m}/{name}"] = {
                "weights": outer,
                "outer_sd": float(np.std(outer)),
                "inner_sd": [float(np.std(v)) for v in folds],
                "inner_range": [float(np.ptp(v)) for v in folds],
            }
    return values
