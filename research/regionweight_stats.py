"""Paired, image-balanced differences under complete provenance-group deletions.

Command line (#103): jackknife standard errors for saved case scores, e.g.

    python -m research.regionweight_stats --scores cases.json case_scores.json \
        --pair regionweight_distance regionprobe_distance
"""

import argparse
import csv
import gzip
import json
import math
from pathlib import Path
from types import SimpleNamespace

import numpy as np

from research.fixedweight_fit import case_weights

METRICS = ("nrmse", "crps")
META = ("dataset", "mask_kind", "image_id", "group_id")


def jackknife(estimates):
    """Delete-one standard error sqrt((n-1)/n * sum((t_i - mean)^2)) per column.

    Rows are the n leave-one-group-out estimates. Fewer than two give NaN.
    """
    theta = np.asarray(estimates, dtype=float)
    if theta.ndim == 1:
        theta = theta[:, None]
    n = len(theta)
    if n < 2:
        return np.full(theta.shape[1:], np.nan)
    spread = ((theta - theta.mean(axis=0)) ** 2).sum(axis=0)
    return np.sqrt((n - 1) / n * spread)


def ratio(delta, se):
    """Gap in standard errors. Zero SE gives +-inf, or NaN for a zero gap."""
    delta = np.asarray(delta, dtype=float)
    se = np.asarray(se, dtype=float)
    with np.errstate(divide="ignore", invalid="ignore"):
        out = delta / se
    return np.where((se == 0) & (delta == 0), np.nan, out)


def paired(rows, *, jackknife_se=False):
    """Rows hold (case, [A NRMSE, A CRPS, B NRMSE, B CRPS]). Negative favours A.

    With ``jackknife_se`` the result also holds ``se`` and ``gap_over_se`` over
    the same leave-one-group-out estimates that define the range.
    """
    if not rows or len({c.case_id for c, _ in rows}) != len(rows):
        raise ValueError("Missing or repeated case in a paired comparison")
    values = np.asarray([v for _, v in rows])
    if values.shape != (len(rows), 4) or not np.isfinite(values).all():
        raise ValueError("Incomplete paired metrics")
    groups = sorted({c.group_id for c, _ in rows})
    cells = {(c.dataset, c.mask_kind) for c, _ in rows}
    means = case_weights(rows) @ values
    diff = means[:2] - means[2:]
    dropped = []
    for group in groups:
        keep = [(c, v) for c, v in rows if c.group_id != group]
        if len({(c.dataset, c.mask_kind) for c, _ in keep}) != len(cells):
            continue
        mu = case_weights(keep) @ np.asarray([v for _, v in keep])
        dropped.append(mu[:2] - mu[2:])
    out = {
        "cases": len(rows),
        "cells": len(cells),
        "groups": len(groups),
        "omissions": len(dropped),
        "left": means[:2].tolist(),
        "right": means[2:].tolist(),
        "delta": diff.tolist(),
    }
    if jackknife_se:
        se = jackknife(dropped) if dropped else np.full(2, np.nan)
        out.update(se=se.tolist(), gap_over_se=ratio(diff, se).tolist())
    if not dropped:
        return dict(out, inconclusive=[True, True])
    lo = np.min(dropped, axis=0)
    hi = np.max(dropped, axis=0)
    return dict(
        out,
        low=lo.tolist(),
        high=hi.tolist(),
        width=(hi - lo).tolist(),
        inconclusive=((np.abs(diff) <= hi - lo) | ((lo <= 0) & (hi >= 0))).tolist(),
    )


def subsets(rows, *, jackknife_se=False):
    return {
        key: paired(selected, jackknife_se=jackknife_se)
        for key, selected in {
            "all": rows,
            "without_stem": [(c, v) for c, v in rows if c.dataset != "stem"],
            "without_cutoff": [(c, v) for c, v in rows if c.mask_kind != "cutoff"],
            "stem_cutoff": [
                (c, v)
                for c, v in rows
                if c.mask_kind == "cutoff" and c.dataset == "stem"
            ],
        }.items()
        if selected
    }


def wins(comparison):
    """#32 prioritizes NRMSE. A tie with the deletion width favours simplicity."""
    return (
        comparison["omissions"] > 0
        and comparison["delta"][0] < -comparison["width"][0]
        and comparison["high"][0] < 0
    )


def stable_without_stem(comparison):
    """The extra #76 condition is a strict advantage in *every* omission."""
    return (
        comparison["groups"] == comparison["omissions"] > 0
        and comparison["delta"][0] < 0
        and comparison["high"][0] < 0
    )


def _store(values, case_id, method, metrics, source, keep):
    if keep is not None and method not in keep:
        return
    if metrics.get("status", "ok") != "ok":
        raise ValueError(f"{source}: {case_id} {method} has status {metrics['status']}")
    point = tuple(float(metrics[m]) for m in METRICS)
    key = (str(case_id), str(method))
    if key in values and values[key] != point:
        raise ValueError(f"{source}: conflicting scores for {key}")
    values[key] = point


def _row(meta, values, row, source, keep):
    info = tuple(str(row[k]) for k in META)
    if meta.setdefault(str(row["case_id"]), info) != info:
        raise ValueError(f"{source}: conflicting metadata for {row['case_id']}")
    _store(values, row["case_id"], row["method"], row, source, keep)


def _nested(values, case_id, scores, source, keep):
    """case_scores.json {method: metrics} or jsonl {method: {calibration: metrics}}."""
    for method, entry in scores.items():
        if all(m in entry for m in METRICS):
            _store(values, case_id, method, entry, source, keep)
            continue
        for kind, metrics in entry.items():
            if isinstance(metrics, dict) and all(m in metrics for m in METRICS):
                _store(values, case_id, f"{method}_{kind}", metrics, source, keep)


def _source(spec, keep):
    """``file#a,b`` reads only methods a and b from that file."""
    path, _, only = str(spec).partition("#")
    if only:
        chosen = set(only.split(","))
        keep = chosen if keep is None else keep & chosen
    return Path(path), keep


def load(paths, keep=None):
    """Read cases.csv, cases.json, case_scores.json or scores/*.jsonl.gz.

    Returns case metadata {case_id: (dataset, mask_kind, image_id, group_id)}
    and scores {(case_id, method): (nrmse, crps)} for the methods in ``keep``
    (all if None). Only row tables carry the metadata, so give at least one
    cases.csv or cases.json. The same score from two files must agree exactly.
    """
    meta, values = {}, {}
    for spec in paths:
        path, only = _source(spec, keep)
        name = path.name
        if name.endswith(".csv"):
            with path.open(newline="", encoding="utf-8") as file:
                for row in csv.DictReader(file):
                    _row(meta, values, row, path, only)
        elif name.endswith((".jsonl", ".jsonl.gz")):
            opener = gzip.open if name.endswith(".gz") else open
            with opener(path, "rt", encoding="utf-8") as file:
                for line in file:
                    if line.strip():
                        row = json.loads(line)
                        _nested(values, row["case_id"], row["scores"], path, only)
        else:
            data = json.loads(path.read_text(encoding="utf-8"))
            if isinstance(data, list):
                for row in data:
                    _row(meta, values, row, path, only)
            else:
                for case_id, scores in data.items():
                    _nested(values, case_id, scores, path, only)
    return meta, values


def pair_rows(meta, values, left, right):
    """Paired rows for ``paired``. Both methods must cover the same cases."""
    cases = {
        m: {c for c, n in values if n == m} for m in (left, right)
    }
    for m, ids in cases.items():
        if not ids:
            known = sorted({n for _, n in values})
            raise ValueError(f"No scores for {m}. Known: {', '.join(known)}")
    if cases[left] != cases[right]:
        raise ValueError(f"Unpaired cases between {left} and {right}")
    missing = cases[left] - meta.keys()
    if missing:
        raise ValueError(f"{len(missing)} cases without metadata, e.g. {min(missing)}")
    return [
        (
            SimpleNamespace(case_id=c, **dict(zip(META, meta[c], strict=True))),
            [*values[c, left], *values[c, right]],
        )
        for c in sorted(cases[left])
    ]


def _finite(value):
    if isinstance(value, float) and not math.isfinite(value):
        return None
    if isinstance(value, dict):
        return {k: _finite(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_finite(v) for v in value]
    return value


def table(results):
    lines = [
        "left | right | subset | metric | cases | n | gap | range | se | gap/se"
    ]
    for (left, right), scopes in results.items():
        for scope, r in scopes.items():
            for i, metric in enumerate(METRICS):
                width = r["width"][i] if "width" in r else float("nan")
                lines.append(
                    f"{left} | {right} | {scope} | {metric} | {r['cases']} | "
                    f"{r['omissions']} | {r['delta'][i]:+.7f} | {width:.7f} | "
                    f"{r['se'][i]:.7f} | {r['gap_over_se'][i]:+.2f}"
                )
    return "\n".join(lines)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Full gap, leave-one-group-out range and jackknife SE (#103)."
    )
    parser.add_argument(
        "--scores",
        nargs="+",
        required=True,
        help="cases.csv, cases.json, case_scores.json or *.jsonl.gz; "
        "FILE#a,b reads only methods a and b from FILE",
    )
    parser.add_argument(
        "--pair", nargs=2, action="append", required=True, metavar=("LEFT", "RIGHT")
    )
    parser.add_argument("--json", type=Path, help="optional output file")
    args = parser.parse_args(argv)
    if args.json and args.json.exists():
        raise SystemExit(f"{args.json} exists")
    meta, values = load(args.scores, {m for pair in args.pair for m in pair})
    results = {
        (left, right): subsets(pair_rows(meta, values, left, right), jackknife_se=True)
        for left, right in args.pair
    }
    print(table(results))
    if args.json:
        payload = [
            {"left": a, "right": b, "subsets": _finite(r)}
            for (a, b), r in results.items()
        ]
        args.json.write_text(json.dumps(payload, indent=1) + "\n", encoding="utf-8")
    return results


if __name__ == "__main__":
    main()
