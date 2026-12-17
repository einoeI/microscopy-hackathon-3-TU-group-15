"""Descriptive diagnostics, never imported by the predictor or selection code."""

from collections import Counter, defaultdict

import numpy as np

from examples import regionweight as rw
from research import finalmix_metrics, fixedweight_fit, lookup_report
from research.patch_report import _scores, _summary

MAIN, IMAGE, LEARNED = rw.VARIANTS
PAIR = (MAIN, "axes")


def boundaries(case, x, means, pi, field, candidates):
    """H–H edges. Split a jump into candidate changes and changes of weights."""
    # Unlike #40, the switch concerns the dominant *region*, not the member.
    index = np.full(x.mask.shape, -1, dtype=int)
    index[x.mask] = np.arange(x.mask.sum())
    pairs = []
    for axis in (0, 1):
        inside = case.holdout.swapaxes(0, axis)
        idx = index.swapaxes(0, axis)
        hit = inside[1:] & inside[:-1]
        pairs.append(np.stack([idx[:-1][hit], idx[1:][hit]]))
    a, b = np.concatenate(pairs, axis=1)
    if not len(a):
        return {}
    span = np.ptp(case.truth[np.isfinite(case.truth)].astype(float)) or 1.0
    values = np.stack(
        [case.truth[x.mask], *(means[n][x.mask] for n in (*rw.VARIANTS, "axes"))]
    ).astype(float)
    jumps = (values[:, b] - values[:, a]) / span
    base = np.stack([p[x.mask] for p in candidates]).astype(float)
    difference = field[:, b] - field[:, a]
    weight_term = (difference * (base[:, a] + base[:, b]) / 2).sum(axis=0) / span
    region = pi.argmax(axis=0)
    cross = region[a] != region[b]
    rows = {}
    for key, keep in (
        ("inside", np.ones_like(cross)),
        ("boundary", cross),
        ("same", ~cross),
    ):
        if not keep.any():
            continue
        observed, *predicted = jumps[:, keep]
        current = {
            "n": int(keep.sum()),
            "truth": float(np.abs(observed).mean()),
            "half_l1": float(np.abs(difference[:, keep]).sum(axis=0).mean() / 2),
            "weight_term": float(np.abs(weight_term[keep]).mean()),
        }
        for name, jump in zip((*rw.VARIANTS, "axes"), predicted, strict=True):
            current[name] = float(np.abs(jump).mean())
            current[name + "_error"] = float(np.abs(jump - observed).mean())
        rows[key] = current
    return rows


def edge_summary(rows):
    out = {}
    for key in ("boundary", "inside", "same"):
        values = [(c, r[key]) for c, r in rows if key in r]
        if values:
            mass = fixedweight_fit.case_weights(values)
            out[key] = dict(
                cases=len(values),
                edges=sum(r["n"] for _, r in values),
                **{
                    k: float(mass @ [r[k] for _, r in values])
                    for k in values[0][1]
                    if k != "n"
                },
            )
    return out


def spread(rows):
    """Use a fixed outer fit, channel, mask and region when comparing images."""
    within, between, across = (
        [],
        defaultdict(lambda: defaultdict(list)),
        defaultdict(list),
    )
    for c, meta in rows:
        masses, w = np.asarray(meta["mass"]), np.asarray(meta["weights"])
        mass = masses / masses.sum()
        centre = mass @ w
        within.append((c, float(np.sqrt(mass @ ((w - centre) ** 2)).mean())))
        for j in np.flatnonzero(mass > 0):
            between[c.dataset, c.mask_kind, c.fold, int(j)][c.image_id].append(w[j])
    for (d, mask, _, _), groups in between.items():
        if len(groups) > 1:
            per_image = [np.mean(v, axis=0) for v in groups.values()]
            across[d, mask].append(float(np.std(per_image, axis=0).mean()))
    return {
        "cases": len(rows),
        "within": float(fixedweight_fit.case_weights(within) @ [v for _, v in within]),
        "between": float(np.mean([np.mean(v) for v in across.values()]))
        if across
        else None,
        "strata": sum(len(v) for v in across.values()),
        "cells": len(across),
    }


def anchor_counts(rows):
    counts = Counter()
    for c, meta in rows:
        mass = np.asarray(meta["mass"])
        active = mass > 0
        few = np.asarray(meta["probe_px"]) < rw.MIN_PIXELS
        deep = rw.centres(c.mask_kind) > meta["deepest"]
        fallback = np.array([s != "fit" for s in meta["routes"]])
        counts["cases"] += 1
        counts["empty"] += int((~active).sum())
        counts["active"] += int(active.sum())
        counts["few"] += int((active & few).sum())
        counts["deep"] += int((active & deep).sum())
        counts["both"] += int((active & few & deep).sum())
        counts["anchor"] += int((active & fallback).sum())
        counts["all_anchor"] += int(np.all(fallback[active]))
        counts["failed_members"] += len(
            meta["failed"].keys() | meta["probe_failures"].keys()
        )
        counts["anchor_mass"] += float(mass[fallback].sum())
        counts["mass"] += float(mass.sum())
    return dict(counts)


def paths(case, arrays, rows, meta, base_meta, pi_h, policy):
    """Exact member routes from #69 and every local rule against axes on the same H."""
    info = meta[MAIN]
    cell = {"route": info["anchor"] if policy["rule"] == "both" else "image"}
    # An attempted candidate can have zero total weight. As in #69 the
    # member paths describe only proposals contributing to this mixture.
    contribution = np.asarray(info["mass"]) @ np.asarray(info["weights"])
    active = {
        n: base_meta[n]
        for n, value in zip(info["names"], contribution, strict=True)
        if value > 0
    }
    yield from finalmix_metrics.path_scores(
        case, MAIN, cell, active, info, arrays, rows
    )
    pair = lookup_report.scores(rows, PAIR)
    count = int(case.holdout.sum())
    yield "choice/" + policy["rule"] + f"/{policy['ridge']}", count, pair
    for where in ("failed", "probe_failures"):
        for member in info[where]:
            yield f"{where}/{member}", count, pair
    labels = np.asarray(info["routes"])
    mass = np.asarray(info["mass"])
    for route in sorted(set(labels[mass > 0])):
        yield "has_region/" + route, count, pair
    for i, label in enumerate(labels):
        if mass[i] > 0:
            yield f"region_{i}/{label}", count, pair
    if np.all(labels[mass > 0] != "fit"):
        yield "case/all_anchor", count, pair
    elif np.all(labels[mass > 0] == "fit"):
        yield "case/all_fit", count, pair
    else:
        yield "case/partial_anchor", count, pair
    if policy["rule"] == "both":
        for key in np.unique(np.asarray(info["anchor_regions"])[mass > 0]):
            yield "learned/" + key, count, pair
    few = np.asarray(info["probe_px"]) < rw.MIN_PIXELS
    deep = rw.centres(case.mask_kind) > info["deepest"]
    for key, subset in (
        ("few_only", few & ~deep),
        ("deep_only", deep & ~few),
        ("both", few & deep),
    ):
        if (subset & (mass > 0)).any():
            yield "reason/" + key, count, pair
    winner = pi_h.argmax(axis=0)
    for i in np.unique(winner):
        selected = np.zeros_like(case.holdout)
        selected[case.holdout] = winner == i
        n = int(selected.sum())
        scores = (
            pair if n == count else _scores(case, selected, [arrays[m] for m in PAIR])
        )
        yield f"dominant/{i}/{labels[i]}", n, scores


def controls(case, rows, meta):
    """Report each control's own error against axes on its supported cases."""
    count = int(case.holdout.sum())
    l1 = meta[IMAGE]
    yield (
        "l1/" + l1["routes"][0],
        count,
        lookup_report.scores(rows, (IMAGE, "axes")),
    )
    learned = meta[LEARNED]
    pair = lookup_report.scores(rows, (LEARNED, "axes"))
    yield "control/" + learned["anchor"], count, pair
    for j, (route, mass) in enumerate(
        zip(learned["anchor_regions"], learned["mass"], strict=True)
    ):
        if mass > 0:
            yield f"control/{j}/{route}", count, pair


def aligned_weights(info, panel):
    """Keep weight variances comparable if a member fails in only one image."""
    result = {k: v for k, v in info.items() if k != "candidates"}
    padded = np.zeros((len(info["weights"]), len(panel)))
    padded[:, [panel.index(n) for n in info["names"]]] = info["weights"]
    result.update(names=panel, weights=padded.tolist())
    return result


def region_errors(case, arrays, pi_h):
    """Nearest centre defines disjoint diagnostics only. Prediction always stays soft."""
    winner = pi_h.argmax(axis=0)
    for j in np.unique(winner):
        hit = np.zeros_like(case.holdout)
        hit[case.holdout] = winner == j
        values = _scores(case, hit, [arrays[m] for m in (*rw.VARIANTS, "axes")])
        yield str(j), int(hit.sum()), values


def group_by_mask(rows, function):
    masks = sorted({c.mask_kind for c, _ in rows})
    return {
        "all": function(rows),
        **{k: function([(c, v) for c, v in rows if c.mask_kind == k]) for k in masks},
    }


def reduce_diagnostics(cases, values):
    by_id = {c.case_id: c for c in cases}
    metadata, edges = [], []
    regions, routes = defaultdict(list), defaultdict(list)
    for key, report in values.items():
        c = by_id[key]
        metadata.append((c, report["weights"]))
        edges.append((c, report["edges"]))
        for region, n, scores in report["regions"]:
            regions[region].append((c, n, scores))
            regions[c.mask_kind + "/" + region].append((c, n, scores))
        for route, n, scores in report["paths"]:
            routes[route].append((c, n, scores))
            if route.startswith(
                ("has_region/", "case/", "dominant/", "reason/", "control/", "l1/")
            ):
                routes[c.mask_kind + "/" + route].append((c, n, scores))
    return {
        "weights": group_by_mask(metadata, spread),
        "anchors": group_by_mask(metadata, anchor_counts),
        "edges": group_by_mask(edges, edge_summary),
        "regions": {k: _summary(v, (*rw.VARIANTS, "axes")) for k, v in regions.items()},
        "paths": finalmix_metrics.reduce_paths(routes),
    }
