"""kalman_report: error and coverage by depth behind the last measured row and by vertical gap width.

    python -m examples.kalman_report RUN [--methods kalman axes] [--out depth.csv]

For every validation case of the chosen methods in a finished run, each held-out pixel gets
  depth  rows since the last visible pixel above it in the same column (input visibility, i.e. without
         the original gaps and the held-out pixels); "none" if the column has no visible pixel above
  gap    length of the vertical run of missing pixels that contains it, and whether that run is closed
         below by a visible pixel ("interior") or reaches the bottom ("open", as at a cutoff)
Errors are divided by the case's data range (as in nrmse); coverage_90 uses the calibrated std of the
stored prediction. Pixels are pooled within a bin; n_cases counts the cases contributing to it.
Reads stored predictions and the local truth only; nothing is recomputed or sent anywhere.
"""

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from trustfill import data as TD

DEPTH_BINS = ((1, 1), (2, 2), (3, 4), (5, 8), (9, 16), (17, 32), (33, 64), (65, 10 ** 6))
Z90 = 1.6448536269514722


def depth_and_gap(visible):
    """-> depth (H, W) int (-1: no visible pixel above), gap length (H, W), interior (H, W) bool."""
    H, W = visible.shape
    depth = np.full((H, W), -1)
    gap = np.zeros((H, W), int)
    interior = np.zeros((H, W), bool)
    for c in range(W):
        last = -1
        col = visible[:, c]
        for t in range(H):
            if col[t]:
                last = t
            elif last >= 0:
                depth[t, c] = t - last
        t = 0
        while t < H:
            if col[t]:
                t += 1
                continue
            s = t
            while t < H and not col[t]:
                t += 1
            gap[s:t, c] = t - s
            interior[s:t, c] = s > 0 and col[s - 1] and t < H
    return depth, gap, interior


def bin_name(d):
    if d < 0:
        return "none"
    for lo, hi in DEPTH_BINS:
        if lo <= d <= hi:
            return f"{lo}" if lo == hi else (f"{lo}-{hi}" if hi < 10 ** 6 else f">{lo - 1}")
    return "none"


def analyse(run, methods):
    run = Path(run)
    meta = json.loads((run / "run.json").read_text())
    _, cases = TD.load(Path(meta["source"]), run.parent / "dataset")
    by_id = {c.case_id: c for c in cases}
    acc = defaultdict(lambda: [0, 0.0, 0, set()])
    for row in json.loads((run / "results.json").read_text()):
        if row["method"] not in methods or row.get("status") != "ok" or not row.get("prediction"):
            continue
        case = by_id[row["case_id"]]
        with np.load(row["prediction"], allow_pickle=False) as f:
            mean, std = f["mean"].astype(float), f["std"].astype(float)
        visible = ~(np.isnan(case.truth) | case.holdout)
        depth, gap, interior = depth_and_gap(visible)
        h = case.holdout & ~np.isnan(case.truth)
        e = (mean[h] - case.truth[h]) / (row["data_range"] or 1.0)
        inside = np.abs(mean[h] - case.truth[h]) <= Z90 * std[h]
        for kind, values in (("depth", depth[h]), ("gap_interior", np.where(interior[h], gap[h], -1)),
                             ("gap_open", np.where(~interior[h], gap[h], -1))):
            names = np.array([bin_name(v) for v in values])
            for name in np.unique(names):
                if kind != "depth" and name == "none":
                    continue
                sel = names == name
                a = acc[(row["method"], row["calibration"], row["mask_kind"], kind, name)]
                a[0] += int(sel.sum())
                a[1] += float(np.sum(e[sel] ** 2))
                a[2] += int(inside[sel].sum())
                a[3].add(row["case_id"])
    order = {bin_name(lo): i for i, (lo, _) in enumerate(DEPTH_BINS)}
    out = []
    for (m, cal, mk, kind, name), (n, sse, cov, ids) in sorted(
            acc.items(), key=lambda kv: (*kv[0][:4], order.get(kv[0][4], 99))):
        out.append(dict(method=m, calibration=cal, mask_kind=mk, measure=kind, bin=name, n_pixels=n,
                        n_cases=len(ids), nrmse=float(np.sqrt(sse / n)), coverage_90=cov / n))
    return out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("run")
    ap.add_argument("--methods", nargs="+", default=["kalman", "axes"])
    ap.add_argument("--out")
    a = ap.parse_args()
    rows = analyse(a.run, set(a.methods))
    out = Path(a.out) if a.out else Path(a.run) / "kalman_depth.csv"
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    print(out)


if __name__ == "__main__":
    main()
