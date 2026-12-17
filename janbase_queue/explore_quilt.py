#!/usr/bin/env python3
"""Explore the cached quilting runs (parts/quilt-v1) against v3.1 on the selection cutoff cases, by depth.

  python janbase_queue/explore_quilt.py --images IDS --out DIR [--quilt-dir parts/quilt-v1]

Uses only cached parts (v3.1 model parts and quilted ensemble moments); a case without cached quilt moments is
skipped unless --compute is given. Per depth bin below the first held-out row and per dataset it reports:
  rmse_v31, rmse_quilt         NRMSE of the v3.1 mean and the quilted ensemble mean (data-range units)
  w_star, oracle_gain          best fixed blend weight of the quilt mean and its relative NRMSE gain (oracle bound)
  err_corr                     correlation of the two error fields
  uec_v31, uec_qsd             Pearson(|error of v3.1|, std): v3.1 calibrated std vs raw quilt spread
  cov90_v31                    coverage of the v3.1 90 % interval
  qsd_over_rmse                raw quilt spread / v3.1 RMSE (dispersion of the quilt ensemble)
Selection images only; no validation image should be passed here.
"""
import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import harness as Hn  # noqa: E402

BINS = ((1, 4), (5, 8), (9, 16), (17, 32), (33, 10 ** 6))
Z90 = 1.6448536269514722


def stats(rows):
    eb, eq, sd, qsd = (np.concatenate([r[k] for r in rows]) for k in ("eb", "eq", "sd", "qsd"))
    o = Hn.CE.oracle_fusion_bound(eb, eq, np.zeros_like(eb))
    corr = lambda a, b: float(np.corrcoef(a, b)[0, 1]) if a.std() > 0 and b.std() > 0 else np.nan  # noqa: E731
    rmse = float(np.sqrt(np.mean(eb ** 2)))
    return {"n_px": int(eb.size), "rmse_v31": rmse, "rmse_quilt": float(np.sqrt(np.mean(eq ** 2))),
            "w_star": o["w_star"], "oracle_gain": o["rel_gain"], "err_corr": o["err_corr"],
            "uec_v31": corr(np.abs(eb), sd), "uec_qsd": corr(np.abs(eb), qsd),
            "cov90_v31": float(np.mean(np.abs(eb) <= Z90 * sd)), "qsd_over_rmse": float(np.mean(qsd) / rmse)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--images", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--compute", action="store_true", help="compute missing quilts (GPU)")
    a = ap.parse_args()
    ids = [s.strip() for s in open(a.images) if s.strip()]
    cfg = json.loads((Path(__file__).resolve().parent / "base.json").read_text())
    cases = [c for c in Hn.load_cases(ids) if c.mask_kind == "cutoff"]
    acc = defaultdict(list)
    skipped = 0
    dump = {}
    for c in cases:
        qpath = Hn.PARTS / Hn.QUILT_VERSION / (c.case_id.replace("/", "__") + ".npz")
        if not qpath.exists() and not a.compute:
            skipped += 1
            continue
        P = Hn.get_parts(c, cfg)
        Q = Hn.get_quilt(c, P)
        sd_n = Hn.calibrate(P, c, cfg)[0]                      # v3.1 calibrated std, normalised units
        h = c.holdout & np.isfinite(Q["t_qmu"]) & np.isfinite(c.truth)
        if not h.any():
            skipped += 1
            continue
        dr = float(np.ptp(c.truth[~np.isnan(c.truth)])) or 1.0
        sc, ce = float(P["scale"]), float(P["center"])
        to = lambda m: (m * sc + ce) / dr  # noqa: E731
        rows = np.nonzero(c.holdout)[0]
        depth = (np.arange(c.holdout.shape[0]) - rows.min() + 1)[:, None] * np.ones((1, c.holdout.shape[1]), int)
        t = c.truth / dr
        rec_all = dict(eb=(to(P["t_mu"]) - t)[h], eq=(to(Q["t_qmu"]) - t)[h], sd=(sd_n * sc / dr)[h],
                       qsd=(Q["t_qsd"] * sc / dr)[h], d=depth[h])
        for lo, hi in BINS:
            s = (rec_all["d"] >= lo) & (rec_all["d"] <= hi)
            if s.any():
                part = {k: v[s] for k, v in rec_all.items()}
                acc[("all", lo)].append(part); acc[(c.dataset, lo)].append(part)
        acc[("all", 0)].append(rec_all); acc[(c.dataset, 0)].append(rec_all)
        dump[c.case_id] = dict(rec_all, dataset=c.dataset, image=c.image_id)
    out = Path(a.out); out.mkdir(parents=True, exist_ok=True)
    import pickle
    pickle.dump(dump, open(out / "pixels.pkl", "wb"))     # per-case pixel arrays for cross-fitting
    res = []
    for (ds, lo), rows in sorted(acc.items(), key=lambda kv: (kv[0][0] != "all", kv[0][0], kv[0][1])):
        res.append({"dataset": ds, "depth_from": lo or "all", "cases": len(rows), **stats(rows)})
    import csv
    with open(out / "quilt_by_depth.csv", "w", newline="") as fh:
        w = csv.DictWriter(fh, list(res[0])); w.writeheader(); w.writerows(res)
    print(f"{len(cases) - skipped} cases used, {skipped} skipped -> {out / 'quilt_by_depth.csv'}")
    for r in res:
        print("  ".join(f"{k}={v:.4f}" if isinstance(v, float) else f"{k}={v}" for k, v in r.items()))


if __name__ == "__main__":
    main()
