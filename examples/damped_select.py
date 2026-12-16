"""damped_select: choose k, phi, rho and fallback for examples.damped on Train cutoff cases only.

    python -m examples.damped_select --source DATA --root runs [--fold 0] [--workers 8] [--out sel.json]

Uses the Train role of the given zero-based rotation (Standard uses rotation 0, i.e. rotation 1 of the
contract), all replicates, mask kind cutoff. Calibration and Validation cases are never loaded into the
score. For every grid point the mean forecast is scored by NRMSE on the held-out rows (error divided by
the case's known data range, as in the evaluator), averaged over cases per dataset. Writes the best
setting per dataset, the best single setting (mean over datasets), and the scores of the two baselines
"last row" (k = 1, phi = 0, rho = 1) and "median" (rho -> 0 towards the image median).
"""

import argparse
import itertools
import json
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from examples import damped as D
from trustfill import data as TD

GRID = {"k": (1, 2, 4, 8, 16, 32), "phi": (0.0, 0.5, 0.8, 0.9, 0.95, 0.98, 1.0),
        "rho": (1.0, 0.995, 0.98, 0.95, 0.9, 0.8), "fallback": ("image_median", "column_mean")}


def case_scores(case):
    vis = ~(np.isnan(case.truth) | case.holdout)
    h = case.holdout & ~np.isnan(case.truth)
    known = case.truth[~np.isnan(case.truth)]
    dr = float(np.ptp(known)) or 1.0
    image = np.where(vis, case.truth, np.nan)
    center, scale = float(np.median(image[vis])), float(image[vis].std()) or 1.0
    z = np.nan_to_num((image - center) / scale)
    truth_z = (case.truth - center) / scale
    out = {}
    for k in GRID["k"]:
        t0, L, b, cm = D.column_state(z, vis, k)
        rows, cols = np.nonzero(h)
        d = rows - t0[cols]
        ok = t0[cols] >= 0
        y = truth_z[rows, cols]
        for phi in GRID["phi"]:
            lev = L[cols] + b[cols] * D.trend_factor(np.maximum(d, 0), phi)
            for rho, fb in itertools.product(GRID["rho"], GRID["fallback"]):
                g = cm[cols] if fb == "column_mean" else 0.0
                f = np.where(ok, g + rho ** np.maximum(d, 0) * (lev - g), 0.0)
                out[(k, phi, rho, fb)] = float(np.sqrt(np.mean((f - y) ** 2)) * scale / dr)
    med = float(np.sqrt(np.mean((0.0 - truth_z[h]) ** 2)) * scale / dr)
    return case.dataset, out, med


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", required=True)
    ap.add_argument("--root", default="runs")
    ap.add_argument("--fold", type=int, default=0)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--out", default="damped_selection.json")
    a = ap.parse_args()
    manifest, cases = TD.load(Path(a.source), Path(a.root) / "dataset")
    train = [c for c in TD.select(cases, "standard", a.fold, "train") if c.mask_kind == "cutoff"]
    with Pool(a.workers) as pool:
        res = pool.map(case_scores, train, chunksize=4)
    per = {}
    for ds, sc, med in res:
        acc = per.setdefault(ds, {"n": 0, "scores": {}, "median": 0.0})
        acc["n"] += 1
        acc["median"] += med
        for key, v in sc.items():
            acc["scores"][key] = acc["scores"].get(key, 0.0) + v
    best, table = {}, {}
    for ds, acc in sorted(per.items()):
        mean = {key: v / acc["n"] for key, v in acc["scores"].items()}
        key = min(mean, key=mean.get)
        best[ds] = dict(zip(("k", "phi", "rho", "fallback"), key))
        table[ds] = {"n_cases": acc["n"], "best_nrmse": mean[key], "median_nrmse": acc["median"] / acc["n"],
                     "last_row_nrmse": mean[(1, 0.0, 1.0, "image_median")], "means": mean}
    keys = next(iter(table.values()))["means"].keys()
    overall = {key: float(np.mean([table[ds]["means"][key] for ds in table])) for key in keys}
    gkey = min(overall, key=overall.get)
    result = {
        "manifest": manifest, "fold": a.fold, "role": "train", "mask_kind": "cutoff", "grid": GRID,
        "by_dataset": best,
        "global": dict(zip(("k", "phi", "rho", "fallback"), gkey)),
        "global_nrmse": overall[gkey],
        "summary": {ds: {k: v for k, v in t.items() if k != "means"} | {"global_nrmse": t["means"][gkey]}
                    for ds, t in table.items()},
    }
    Path(a.out).write_text(json.dumps(result, indent=2))
    print(json.dumps({k: result[k] for k in ("by_dataset", "global", "global_nrmse", "summary")}, indent=2))


if __name__ == "__main__":
    main()
