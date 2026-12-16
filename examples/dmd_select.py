"""dmd_select: choose rank, eigenvalue limit and centring for examples.dmd on Train cutoff cases only.

    python -m examples.dmd_select --source DATA --root runs [--fold 0] [--workers 8] [--out sel.json]

Same protocol as examples.damped_select: Train role of the zero-based rotation, all replicates, cutoff
only; NRMSE of the mean on the held-out rows (error / known data range), averaged per dataset. Also counts,
per grid point, cases with stabilised (pulled-back) eigenvalues and cases that fell back to the level.
"""

import argparse
import itertools
import json
from multiprocessing import Pool
from pathlib import Path

import numpy as np

from examples import dmd as DMD
from trustfill import data as TD

GRID = {"rank": (1, 2, 4, 8, 16, 32), "max_root": (0.9, 0.95, 0.99, 1.0), "center": ("image_median", "column_mean")}


def case_scores(case):
    vis = ~(np.isnan(case.truth) | case.holdout)
    h = case.holdout & ~np.isnan(case.truth)
    dr = float(np.ptp(case.truth[~np.isnan(case.truth)])) or 1.0
    image = np.where(vis, case.truth, np.nan)
    center, scale = float(np.median(image[vis])), float(image[vis].std()) or 1.0
    z = np.nan_to_num((image - center) / scale)
    out = {}
    for rank, mr, c in itertools.product(*GRID.values()):
        mu, _, meta = DMD.forecast(z, vis, {"rank": rank, "max_root": mr, "center": c, "min_row_cover": 0.5})
        e = (mu[h] * scale + center - case.truth[h]) / dr
        out[(rank, mr, c)] = (float(np.sqrt(np.mean(e ** 2))), meta["unstable_modes"] > 0, bool(meta["fallback"]))
    return case.dataset, out


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--source", required=True)
    ap.add_argument("--root", default="runs")
    ap.add_argument("--fold", type=int, default=0)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--out", default="dmd_selection.json")
    a = ap.parse_args()
    manifest, cases = TD.load(Path(a.source), Path(a.root) / "dataset")
    train = [c for c in TD.select(cases, "standard", a.fold, "train") if c.mask_kind == "cutoff"]
    with Pool(a.workers) as pool:
        res = pool.map(case_scores, train, chunksize=2)
    per = {}
    for ds, sc in res:
        acc = per.setdefault(ds, {"n": 0, "s": {}, "u": {}, "f": {}})
        acc["n"] += 1
        for key, (v, u, f) in sc.items():
            acc["s"][key] = acc["s"].get(key, 0.0) + v
            acc["u"][key] = acc["u"].get(key, 0) + int(u)
            acc["f"][key] = acc["f"].get(key, 0) + int(f)
    best, summary, means = {}, {}, {}
    for ds, acc in sorted(per.items()):
        means[ds] = {key: v / acc["n"] for key, v in acc["s"].items()}
        key = min(means[ds], key=means[ds].get)
        best[ds] = dict(zip(GRID, key))
        summary[ds] = {"n_cases": acc["n"], "best_nrmse": means[ds][key], "stabilised_cases_at_best": acc["u"][key],
                       "fallback_cases_at_best": acc["f"][key],
                       "nrmse_rank8_unstabilised": means[ds][(8, 1.0, "image_median")]}
    overall = {key: float(np.mean([means[ds][key] for ds in means])) for key in next(iter(means.values()))}
    gkey = min(overall, key=overall.get)
    for ds in summary:
        summary[ds]["global_nrmse"] = means[ds][gkey]
    result = {"manifest": manifest, "fold": a.fold, "role": "train", "mask_kind": "cutoff", "grid": GRID,
              "by_dataset": best, "global": dict(zip(GRID, gkey)), "global_nrmse": overall[gkey], "summary": summary}
    Path(a.out).write_text(json.dumps(result, indent=2))
    print(json.dumps({k: result[k] for k in ("by_dataset", "global", "global_nrmse", "summary")}, indent=2))


if __name__ == "__main__":
    main()
