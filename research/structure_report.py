"""Tabulate the frozen per-case records and select illustrations, without inference."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from research import midterm
from research.equal_train import case_hash
from research.lookup_oof import read, settings
from research.midterm import BANDS, FIELDS
from research.nlm_paths import _aggregate
from research.structure import METHODS, inputs, saved_mean
from research.structure_figures import plot
from research.structure_metrics import height_variation, wall_pixels
from trustfill.adapters import checked_array, make_input
from trustfill.api import Prediction
from trustfill.calibration import Calibrator
from trustfill.metrics import evaluate
from trustfill.storage import checksum, save_json

PRIMARY = ("wall", "peak", "rms", "depth")
MAIN = ("strongweight", "harmonic")
# Protect exact fractions such as 3/20 - 2/20 against roundoff.
LOSS_THRESHOLD = 0.05 - 1e-14
PAIRS = [MAIN] + sorted(
    (m, r) for m in METHODS for r in ("axes", "harmonic") if m != r and (m, r) != MAIN
)


def records(folder):
    source = read(folder / "sources.json")
    path = folder / "cases.jsonl"
    if (
        source["manifest"] != settings()["manifest"]
        or checksum(path) != source["records"]
    ):
        raise ValueError("Unexpected manifest or modified records")
    with path.open(encoding="utf-8") as file:
        rows = [SimpleNamespace(**json.loads(line)) for line in file]
    if (
        case_hash(rows) != source["cases"]["full"]
        or len({c.case_id for c in rows}) != 3660
    ):
        raise ValueError("Expected the complete set of held-out pairs")
    return rows


def average(rows, get):
    """Use the team hierarchy, retaining the denominator for conditional quantities."""
    items = [(c, 1, [v]) for c in rows if (v := get(c)) is not None]
    return {"n": len(items), "mean": _aggregate(items)[3] if items else None}


def scopes(rows):
    yield "full", rows
    yield "no_stem", [c for c in rows if c.dataset != "stem"]
    yield "no_cutoff", [c for c in rows if c.mask_kind != "cutoff"]
    yield (
        "stem_cutoff",
        [c for c in rows if c.dataset == "stem" and c.mask_kind == "cutoff"],
    )
    yield "stem", [c for c in rows if c.dataset == "stem"]


def performance(rows, name):
    values = [(c, 1, [c.scores[name][f] for f in FIELDS]) for c in rows]
    cells, count, _, *scores = _aggregate(values)
    return {
        "cells": cells,
        "n": count,
        **dict(zip(FIELDS, scores, strict=True)),
        "seconds": sum(c.scores[name]["inference_s"] for c in rows),
    }


def score_tables(rows):
    tables, paths = {}, {}
    for m in METHODS:
        use = [c for c in rows if m in c.scores]
        folds = {"full": use, "quick": [c for c in use if c.quick]}
        folds.update({str(f): [c for c in use if c.fold == f] for f in range(5)})
        tables[m] = {
            f"{fold}/{scope}": performance(subset, m)
            for fold, part in folds.items()
            for scope, subset in scopes(part)
            if subset
        }
        by_path = defaultdict(list)
        for c in use:
            by_path[c.scores[m]["path"]].append(c)
            if m == "strongweight":
                by_path["active/" + c.scores[m]["active"]].append(c)
        paths[m] = {
            key: {"method": performance(part, m), "axes": performance(part, "axes")}
            for key, part in by_path.items()
        }
    return tables, paths


def describe(rows, key):
    use = [c for c in rows if key in c.diagnostics]
    stable = [c for c in use if "values" in c.diagnostics[key]]
    report = {
        "total": len(use),
        "n": len(stable),
        "images": len({c.image_id for c in stable}),
        "elements": sum(c.diagnostics[key]["n"] for c in stable),
        "excluded": Counter(
            c.diagnostics[key]["excluded"]
            for c in use
            if "excluded" in c.diagnostics[key]
        ),
        "masks": Counter(c.mask_kind for c in stable),
        "folds": Counter(c.fold for c in stable),
        "methods": {},
    }
    if key == "peak":
        repeat = [
            d["scale_f1"] for c in use if (d := c.diagnostics[key]).get("n", 0) >= 5
        ]
        report["scale_f1_at_least_five"] = {
            "n": len(repeat),
            "median": float(np.median(repeat)) if repeat else None,
            "max": max(repeat, default=None),
        }
    for m in METHODS:
        part = [c for c in stable if m in c.scores]
        if not part:
            continue

        def at(c, method=m):
            return c.diagnostics[key]["values"][method]

        d = {
            "n": len(part),
            "h_coverage": average(
                part, lambda c, method=m: c.scores[method]["coverage_90"]
            ),
        }
        for field in at(part[0]):
            if field in {"matched", "failures", "extra", "unclear", "failed_hits"}:
                d[field] = sum(at(c)[field] for c in part)
            else:
                d[field] = average(part, lambda c, f=field: at(c)[f])
        if "failed_coverage" in d:
            on_fail = [c for c in part if at(c)["failures"]]
            d["h_when_failed"] = average(
                on_fail, lambda c, method=m: c.scores[method]["coverage_90"]
            )
        report["methods"][m] = d
    return report


def depth_curves(rows):
    complete = [
        c
        for c in rows
        if c.mask_kind == "cutoff"
        and tuple(b["first"] for b in c.scores["axes"]["cutoff"]) == BANDS
    ]
    stable = [c for c in complete if "values" in c.diagnostics["depth"]]
    report = {}
    for label, subset in (("complete", complete), ("stable", stable)):
        for scope, part in scopes(subset):
            if scope in ("stem_cutoff", "no_cutoff"):
                continue
            series = {}
            for m in METHODS:
                selected = [c for c in part if m in c.scores]
                if not selected:
                    continue

                def vector(c, name=m, kind=label):
                    s = c.scores[name]
                    v = [s["sigma"] / s["data_range"]]
                    for band, lo in zip(s["cutoff"], BANDS, strict=True):
                        if band["first"] != lo:
                            raise ValueError("Different depth support")
                        v.extend((band["nrmse"], band["coverage_90"]))
                        if kind == "stable":
                            d = c.diagnostics["depth"]["values"][name]
                            v.extend((d[f"ratio_{lo}"], d[f"error_{lo}"]))
                    return v

                cells, n, _, sigma, *values = _aggregate(
                    [(c, 1, vector(c)) for c in selected]
                )
                series[m] = {
                    "n": n,
                    "cells": cells,
                    "sigma": sigma,
                    "bands": np.array(values).reshape(len(BANDS), -1).tolist(),
                }
            report[f"{label}/{scope}"] = series
    return report


def difference(c, pair, key):
    """Only compare losses that have a common reference-defined support."""
    vals = c.diagnostics.get(key, {}).get("values")
    if vals is None or pair[0] not in c.scores:
        return None
    return vals[pair[0]]["loss"] - vals[pair[1]]["loss"]


def wins(c, pair):
    return c.scores[pair[1]]["nrmse"] - c.scores[pair[0]]["nrmse"] > 1e-6


def conflicts(rows, pair, keys=PRIMARY):
    """One case once, even if a cutoff has several measurable diagnoses."""
    subset = [
        c
        for c in rows
        if pair[0] in c.scores
        and (keys == PRIMARY or any(k in c.diagnostics for k in keys))
    ]
    eligible = 0
    victories = 0
    events = []
    for c in subset:
        deltas = [v for k in keys if (v := difference(c, pair, k)) is not None]
        if not deltas:
            continue
        eligible += 1
        if wins(c, pair):
            victories += 1
            if max(deltas) >= LOSS_THRESHOLD:
                events.append((max(deltas), c))
    events.sort(key=lambda t: (t[0], t[1].case_id))
    return {
        "total": len(subset),
        "eligible": eligible,
        "wins": victories,
        "conflicts": len(events),
    }, [c for _, c in events]


def illustration(rows, key):
    for pair in PAIRS:
        _, events = conflicts(rows, pair, (key,))
        if events:
            return events[(len(events) - 1) // 2], pair, True
    candidates = sorted(
        (c for c in rows if difference(c, MAIN, key) is not None),
        key=lambda c: c.case_id,
    )
    if candidates:
        return candidates[(len(candidates) - 1) // 2], MAIN, False
    return None


def conflict_tables(rows):
    summaries, events = {}, {}
    scopes_by_key = {scope: (part, PRIMARY) for scope, part in scopes(rows)}
    scopes_by_key.update({key: (rows, (key,)) for key in (*PRIMARY, "high")})
    cutoffs = [c for c in rows if c.mask_kind == "cutoff"]
    scopes_by_key["cutoff/rms"] = cutoffs, ("rms",)
    for f in range(5):
        part = [c for c in rows if c.fold == f]
        for scope, subset in scopes(part):
            scopes_by_key[f"{f}/{scope}"] = subset, PRIMARY
    for ds in ("afm_height", "topography"):
        for key in ("rms", "high"):
            scopes_by_key[ds + "/" + key] = [c for c in rows if c.dataset == ds], (key,)
        scopes_by_key[ds + "/cutoff/rms"] = (
            [c for c in cutoffs if c.dataset == ds],
            ("rms",),
        )
    for pair in PAIRS:
        name = "/".join(pair)
        summaries[name] = {}
        for label, (subset, keys) in scopes_by_key.items():
            counts, found = conflicts(subset, pair, keys)
            if not counts["total"]:
                continue
            if label == "full":
                events[name] = [c.case_id for c in found]
            if found:
                counts["images"] = len({c.image_id for c in found})
                counts["lower_crps"] = sum(
                    c.scores[pair[0]]["crps"] < c.scores[pair[1]]["crps"] for c in found
                )
                if keys in (("rms",), ("high",)):
                    counts["below_reference"] = {
                        m: sum(
                            c.diagnostics[keys[0]]["values"][m]["ratio"] < 1
                            for c in found
                        )
                        for m in pair
                    }
                counts["coverage"] = {
                    m: average(
                        found, lambda c, method=m: c.scores[method]["coverage_90"]
                    )["mean"]
                    for m in pair
                }
                if label == "depth":
                    counts["far_coverage"] = {
                        m: average(
                            found,
                            lambda c, method=m: c.scores[method]["cutoff"][-1][
                                "coverage_90"
                            ],
                        )["mean"]
                        for m in pair
                    }
            summaries[name][label] = counts
    return summaries, events


def diagnosis_tables(rows):
    diagnostics = {k: describe(rows, k) for k in ("wall", "peak", "depth")}
    for dataset in ("afm_height", "topography"):
        part = [c for c in rows if c.dataset == dataset]
        for key in ("rms", "low", "mid", "high"):
            diagnostics[dataset + "/" + key] = describe(part, key)
    return diagnostics


def cutoff_rates(rows):
    """Post hoc. A non-win includes ties, a loss excludes them."""
    groups = {k: {"n": 0, "worse": 0} for k in ("win", "loss", "tie", "non_win")}
    for row in rows:
        if row.mask_kind != "cutoff" or (delta := difference(row, MAIN, "rms")) is None:
            continue
        outcome = "loss" if wins(row, MAIN[::-1]) else "tie"
        for key in ("win",) if wins(row, MAIN) else ("non_win", outcome):
            groups[key]["n"] += 1
            groups[key]["worse"] += int(delta >= LOSS_THRESHOLD)
    return groups


def plane_check(rows, cases, runs):
    """Retain the original RMS conflicts and pixel scores, change only levelling."""
    _, original = conflicts(rows, MAIN, ("rms",))
    changes, excluded = {}, {}
    for row in original:
        c = cases[row.case_id]
        estimates = {m: saved_mean(row, m, runs) for m in MAIN}
        scale = np.ptp(np.percentile(c.truth[c.holdout], [5, 95]))
        result = height_variation(
            c.truth, c.holdout, scale, estimates, remove_plane=True
        )
        if "excluded" in result:
            excluded[c.case_id] = result["excluded"]
            continue
        a, b = [result["values"][m]["loss"] for m in MAIN]
        changes[c.case_id] = {"raw": difference(row, MAIN, "rms"), "levelled": a - b}
    return {
        "original": len(original),
        "retained": sum(int(x["levelled"] >= LOSS_THRESHOLD) for x in changes.values()),
        "excluded": excluded,
        "changes": changes,
    }


def pfm_coverage(c, row, detail, mean, std):
    """Use exactly the original PFM sites, including minima absent in the estimate."""
    m = MAIN[0]
    wall = row.diagnostics["wall"]
    pixels = wall_pixels(np.asarray(detail["coords"]), np.asarray(detail["reference"]))
    if len(pixels[0]) != wall["n"] or not c.holdout[pixels].all():
        raise ValueError(f"Different reference support for {c.case_id}")
    error = np.abs(mean[pixels].astype(float) - c.truth[pixels])
    constant = np.mean(error <= 1.645 * row.scores[m]["sigma"])
    if constant != wall["values"][m]["coverage"]:
        raise ValueError(f"Different constant coverage for {c.case_id}")
    sigma = np.maximum(std[pixels].astype(float), 1e-6 * row.scores[m]["data_range"])
    return constant, np.mean(error <= 1.645 * sigma)


def distance_check(folder, rows, cases, runs, adaptive, folds):
    """Replay #32's frozen Strongweight dispersion on the fixed 130 PFM cases."""
    models = {
        int(k): Calibrator.from_state(f["states"]["distance"]) for k, f in folds.items()
    }
    seed = settings()["seed"]
    groups = []
    for row in rows:
        if "values" not in row.diagnostics.get("wall", {}):
            continue
        c = cases[row.case_id]
        mean = saved_mean(row, MAIN[0], runs)
        x = make_input(c, {}, seed)
        std = checked_array(
            models[c.fold].predict(x, Prediction(mean)), x, "std", sigma=True
        )
        metrics = evaluate(c.truth, c.holdout, mean, std)
        if any(metrics[k] != adaptive[c.case_id][k] for k in FIELDS):
            raise ValueError(f"Different #32 distance result for {c.case_id}")
        detail = read(folder / "details" / (c.case_id + ".json"))
        rates = pfm_coverage(c, row, detail, mean, std)
        groups.append(
            (c, row.diagnostics["wall"]["n"], [*rates, metrics["coverage_90"]])
        )
    result = midterm.summarize(groups, ("constant", "distance", "distance_h"))
    result["minima"] = result.pop("pixels")
    return result


def report(source, root, store, wavelet, finalists):
    folder = root / "structure"
    rows = records(folder)
    cases, _, runs, archived, provenance = inputs(source, root, store, wavelet)
    frozen = read(folder / "sources.json")
    if any(frozen[k] != v for k, v in provenance.items()):
        raise ValueError("Original measurement sources changed")
    methods = {MAIN[0]: frozen["methods"][MAIN[0]]}
    _, sources, (adaptive, folds, _) = midterm.distance_results(
        finalists, cases, methods, runs, archived
    )
    by_id = {c.case_id: c for c in cases}
    scores, paths = score_tables(rows)
    comparisons, ids = conflict_tables(rows)
    examples = {}
    for key in (*PRIMARY, "high"):
        example = illustration(rows, key)
        if example is None:
            continue
        c, pair, event = example
        examples[key] = {
            "case_id": c.case_id,
            "pair": pair,
            "conflict": event,
            "delta": difference(c, pair, key),
        }
    save_json(folder / "conflicts.json", ids)
    save_json(
        folder / "summary.json",
        {
            "posthoc": {
                "cutoff_rms": cutoff_rates(rows),
                "plane": plane_check(rows, by_id, runs),
                "pfm": distance_check(folder, rows, by_id, runs, adaptive, folds),
                "sources": sources,
            },
            "scores": scores,
            "paths": paths,
            "diagnostics": diagnosis_tables(rows),
            "diagnostics_by_fold": {
                str(f): diagnosis_tables([c for c in rows if c.fold == f])
                for f in range(5)
            },
            "depth": depth_curves(rows),
            "comparisons": comparisons,
            "examples": examples,
        },
    )
    plot(folder, by_id, rows, examples, runs)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("source", "root", "store", "wavelet", "finalists"):
        parser.add_argument("--" + arg, required=True, type=Path)
    report(**vars(parser.parse_args()))
