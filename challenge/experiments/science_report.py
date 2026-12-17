"""
"Trust the fill" for analysis: for every challenge image, the image-level quantities a microscopist would
report from the inpainted image (Rq, Rdq, p95-p5), with honest 90 % intervals for the effect of the fill.

Method (validated in E14-E16):
  1. whole-line Kalman/OU smoother (likelihood-chosen ly), 64 joint posterior samples (FFBS) of the missing pixels
  2. per-image self-calibration of the sample deviations (scale c fitted on re-hidden visible pixels)
  3. interval = sample mean +- q * sample std, q = per-dataset conformal quantile of |z| from E16 (all hide draws)
Output: outputs/final/science_report.csv  (one row per image; plug-in value = statistic of the final_v1 mean fill)
Cutoff band (Phase 6 / E43, `e43_cutoff_quilting.py science`, run after this script): for the 18 cutoff images the csv also
holds band_<Q>_{ffbs,quilt}[_lo90,_hi90] and band_<Q>_meanfill for the missing 77 rows alone: 64 Kalman FFBS samples and
64 patch-quilted realisations (quilting.py), conformal 90 % intervals from 26 synthetic 77-row holdout bands. For Rdq
(slope) use the quilted interval (validated rel. error 0.07 vs 0.47 for FFBS); for Rq and p95-p5 FFBS is more accurate.
Caveat: q was calibrated on hides of ~4-15 % of the visible pixels shaped like each image's mask; the real
masks have similar size by construction of the hide generator.
"""
import json
import math
import os
from multiprocessing import Pool

import numpy as np
import pandas as pd
import torch

import harness as H
import common as C
import e14_science as E
from e15_science_cal import SCALE

QS = ["Rq", "Rdq", "p95-p5"]
rows16 = pd.read_csv(os.path.join(H.LOG_DIR, "e16_science_conformal_rows.csv"))
Q = {}
for ds, g in rows16.groupby("ds"):
    for k in QS:
        a = ((g[f"{k}|t"] - g[f"{k}|m"]).abs() / g[f"{k}|s"]).values
        n = len(a)
        Q[(ds, k)] = float(np.quantile(a, min(1.0, math.ceil(0.9 * (n + 1)) / n)))
ALL = [(ds, i) for ds in C.DATASETS for i in range(len(H.samples(ds)))]


def work(j):
    torch.set_num_threads(1)
    ds, i = ALL[j]
    s = H.samples(ds)[i]
    z = np.nan_to_num(s.z)
    vis = ~s.mask
    hp = E.HP.hyper(s, z)
    ly = E.LY.get(s.id, 8)
    phi, sf2, mean = math.exp(-1.0 / ly), hp.sf2 + hp.sc2, float(z[vis].mean())
    mu, _, _ = E.kalman_rows(z, vis, phi, sf2, hp.lx, hp.sn2, mean, "cpu")
    X = E.kalman_sample(z, vis, phi, sf2, hp.lx, hp.sn2, mean, n=E.N, device="cpu", seed=j)
    c = SCALE.get(s.id, 1.0)
    full = np.ones_like(s.mask)
    Qs = E.quantities(np.where(s.mask, mu + c * (X - mu), z), full)
    fin = C.load_predictions(os.path.join(C.DEFAULT_OUT_DIR, "final", "final_v1", f"predictions_{ds}.npz"))[s.id]["mean"]
    plug = E.quantities((fin - s.center) / s.scale, full)
    vis_only = E.quantities(z, vis)
    out = {"id": s.id, "dataset": ds, "mask_kind": s.kind, "missing_frac": float(s.mask.mean())}
    for k in QS:
        m, sd, q = float(Qs[k].mean()), float(Qs[k].std()), Q[(ds, k)]
        f = s.scale     # all three quantities scale linearly with the height unit
        out[f"{k}"] = float(plug[k]) * f
        out[f"{k}_lo90"] = (m - q * sd) * f
        out[f"{k}_hi90"] = (m + q * sd) * f
        out[f"{k}_visible_only"] = float(vis_only[k]) * f
    return out


if __name__ == "__main__":
    with Pool(36) as p:
        rows = p.map(work, range(len(ALL)), chunksize=1)
    df = pd.DataFrame(rows)
    path = os.path.join(C.DEFAULT_OUT_DIR, "final", "science_report.csv")
    df.to_csv(path, index=False)
    for k in QS:
        df[f"{k}_relwidth"] = (df[f"{k}_hi90"] - df[f"{k}_lo90"]) / df[k].abs()
        df[f"{k}_in"] = (df[f"{k}_lo90"] <= df[k]) & (df[k] <= df[f"{k}_hi90"])
    print(df.groupby("mask_kind")[[f"{k}_relwidth" for k in QS]].median().round(4).to_string())
    print("plug-in inside interval:", {k: round(df[f"{k}_in"].mean(), 2) for k in QS})
    print("conformal q:", {f"{a}|{b}": round(v, 1) for (a, b), v in Q.items()})
    print("->", path)
