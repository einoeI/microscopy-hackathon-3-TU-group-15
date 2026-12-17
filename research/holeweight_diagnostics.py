"""Descriptive #79 paths and within-image variability, never used for selection."""

from collections import Counter, defaultdict

import numpy as np

from examples import holeweight as hw
from examples.regionweight import MIN_PIXELS
from research import finalmix_metrics
from research.fixedweight_fit import case_weights
from research.patch_report import _summary
from trustfill.api import MASKS

MAIN, SHUFFLED = hw.VARIANTS


def stats(info):
    """Within a depth band, vary the hole only. Area refers to B, not H."""
    mass = np.asarray(info["mass"])
    weights = np.asarray(info["weights"])
    active = mass > 0
    anchors = np.asarray(info["base"])
    routes = np.asarray(info["routes"])
    count = info["groups"]
    multi = count > 1
    if (
        not 1 <= count <= 8
        or count != len(weights)
        or weights.shape[:2] != mass.shape
        or not np.isfinite(weights).all()
        or weights.min() < 0
        or np.max(abs(weights.sum(axis=2) - 1)) > 1e-12
    ):
        raise ValueError("Invalid spatial simplex")
    fallback = routes != "fit"
    size = info["effective"]
    if multi:
        support = np.asarray(size)
        few = support < MIN_PIXELS
        if not np.isfinite(support).all() or np.any(few & ~fallback):
            raise ValueError("Insufficient support for a local fit")
    else:
        if size is not None or not np.all(routes == "single"):
            raise ValueError("Invalid single-group control")
        few = np.zeros_like(fallback)
    departure = np.abs(weights - anchors[None]).sum(axis=2) / 2
    if np.any(departure[fallback] != 0):
        raise ValueError("A fallback changed its anchor")
    spread = 0.0
    for m, w in zip(mass.T, weights.transpose(1, 0, 2), strict=True):
        if m.sum():
            probability = m / m.sum()
            variance = probability @ (w - probability @ w) ** 2
            spread += m.sum() * np.sqrt(variance).mean()
    return {
        "groups": count,
        "active": int(active.sum()),
        "fallback": int((active & fallback).sum()),
        "few": int((active & few).sum()),
        "routes": dict(Counter(routes[active].tolist())),
        "spread": float(spread / mass.sum()),
        "departure": float((departure * mass).sum() / mass.sum()),
        "checks": info["checks"],
        "failed": len(info["failed"]),
    }


def routes(c, info, record):
    """Whole-case errors for each observed route. Overlapping events are explicit."""
    yield "choice/" + info["choice"], c.holdout
    yield "groups/" + str(info["groups"]), c.holdout
    for route in record["routes"]:
        yield "has/" + route, c.holdout
    for route in set(
        np.asarray(info["base_routes"])[np.asarray(info["mass"]).sum(axis=0) > 0]
    ):
        yield "anchor/" + route, c.holdout
    for name in info["failed"]:
        yield "failed/" + name, c.holdout
    if record["groups"] == 1:
        label = "single"
    elif record["fallback"] == record["active"]:
        label = "all_anchor"
    elif record["fallback"]:
        label = "partial_anchor"
    else:
        label = "all_local"
    yield "path/" + label, c.holdout
    if record["groups"] > 1:
        yield "support/" + ("few" if record["few"] else "sufficient"), c.holdout


def member_paths(c, name, info, metadata, arrays, rows):
    """Reuse #69 diagnostics for members with positive mass somewhere on B."""
    contribution = np.einsum("jr,jrn->n", info["mass"], info["weights"])
    active = {
        n: metadata[n]
        for n, weight in zip(info["names"], contribution, strict=True)
        if weight > 0
    }
    for label, pixels, values in finalmix_metrics.path_scores(
        c, name, {"route": "self"}, active, info, arrays, rows
    ):
        if not label.startswith("route/"):
            yield name + "/members/" + label, pixels, values


def summarize(rows):
    if not rows:
        return {"cases": 0}
    multi = [(c, r) for c, r in rows if r["groups"] > 1]
    result = {
        "cases": len(rows),
        "groups": dict(Counter(r["groups"] for _, r in rows)),
        "checks": dict(Counter(r["checks"] for _, r in rows)),
        "failures": sum(r["failed"] for _, r in rows),
        "multiple": len(multi),
        "few_cases": sum(r["few"] > 0 for _, r in multi),
        "any_anchor": sum(r["fallback"] > 0 for _, r in multi),
        "only_anchor": sum(r["fallback"] == r["active"] for _, r in multi),
        "multi_routes": dict(sum((Counter(r["routes"]) for _, r in multi), Counter())),
        **{k: sum(r[k] for _, r in multi) for k in ("active", "fallback", "few")},
    }
    if multi:
        weights = case_weights(multi)
        result["spread"], result["departure"] = (
            weights @ np.array([[r["spread"], r["departure"]] for _, r in multi])
        ).tolist()
    return result


def diagnostics(cases, records):
    paths = defaultdict(list)
    for c in cases:
        for label, n, pair in records[c.case_id]["paths"]:
            paths[label].append((c, n, pair))
    totals = {}
    for name in hw.VARIANTS:
        if sum(
            len(v) for key, v in paths.items() if key.startswith(name + "/model/path/")
        ) != len(cases):
            raise ValueError("Incomplete #79 case paths")
        rows = [(c, records[c.case_id]["info"][name]) for c in cases]
        totals[name] = {
            k: summarize([(c, r) for c, r in rows if k == "all" or c.mask_kind == k])
            for k in ("all", *MASKS)
        }
    return totals, {
        label: _summary(values, ("method", "axes")) for label, values in paths.items()
    }
