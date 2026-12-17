"""
E16: conformal intervals for science quantities.

E15: self-calibrated joint samples are centred (median z ~0 for Rq, p95-p5) but intervals are far too
narrow (coverage ~0.5-0.6): the error of an image-level statistic is dominated by model misspecification,
not by posterior spread. Hypothesis: a per-dataset conformal inflation of |z| fitted on hide draw 1 of the
OTHER images (leave-image-out) restores ~0.90 coverage on draw 0 while keeping intervals narrow
(relative width << plug-in relative error would be meaningless; we report width).
Interval: mean_s(Q) +- q * std_s(Q), q = 90 % quantile of |z| over calibration images (finite-sample corrected).
"""
import os
from multiprocessing import Pool

import numpy as np
import torch

import harness as H
import common as C
import e14_science as E
from e15_science_cal import SCALE

HIDES_ALL = [(ds, s, h, d) for ds in C.DATASETS for s, d, h in H.hides(ds, 2)]
QS = ["Rq", "Rdq", "p95-p5"]


def work(i):
    torch.set_num_threads(1)
    ds, s, h, d = HIDES_ALL[i]
    z = np.nan_to_num(s.z)
    ctx = ~s.mask & ~h
    hp = E.HP.hyper(s, z)
    ly = E.LY.get(s.id, 8)
    phi, sf2, mean = E.math.exp(-1.0 / ly), hp.sf2 + hp.sc2, float(z[ctx].mean())
    mu, sd, _ = E.kalman_rows(z, ctx, phi, sf2, hp.lx, hp.sn2, mean, "cpu")
    X = E.kalman_sample(z, ctx, phi, sf2, hp.lx, hp.sn2, mean, n=E.N, device="cpu", seed=1000 * d + i)
    S = ~s.mask
    truth = E.quantities(z, S)
    out = {"id": s.id, "ds": ds, "kind": s.kind, "draw": d}
    # draw-0 rows use the draw-1 scale; draw-1 rows (calibration only) use raw samples scaled the same way
    c = SCALE.get(s.id, 1.0)
    Q = E.quantities(np.where(h, mu + c * (X - mu), z), S)
    for k in QS:
        t = float(truth[k])
        out[f"{k}|t"] = t
        out[f"{k}|m"] = float(Q[k].mean())
        out[f"{k}|s"] = float(max(Q[k].std(), 1e-12))
    return out


if __name__ == "__main__":
    with Pool(36) as pool:
        rows = pool.map(work, range(len(HIDES_ALL)), chunksize=1)
    import pandas as pd
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(H.LOG_DIR, "e16_science_conformal_rows.csv"), index=False)
    lines = ["| quantity | coverage raw-cal (E15) | coverage conformal | median q | median rel. width conformal | median rel. error plug-in-free mean |",
             "|---|---|---|---|---|---|"]
    per_ds = []
    for k in QS:
        df[f"{k}|absz"] = (df[f"{k}|t"] - df[f"{k}|m"]).abs() / df[f"{k}|s"]
        cov_raw, cov_conf, qs, widths, relerr = [], [], [], [], []
        for _, r in df[df.draw == 0].iterrows():
            cal = df[(df.draw == 1) & (df.ds == r.ds) & (df.id != r.id)][f"{k}|absz"].values
            n = len(cal)
            q = np.quantile(cal, min(1.0, np.ceil(0.9 * (n + 1)) / n))
            cov_raw.append(r[f"{k}|absz"] <= 1.645)
            cov_conf.append(r[f"{k}|absz"] <= q)
            qs.append(q)
            widths.append(2 * q * r[f"{k}|s"] / max(abs(r[f"{k}|t"]), 1e-12))
            relerr.append(abs(r[f"{k}|t"] - r[f"{k}|m"]) / max(abs(r[f"{k}|t"]), 1e-12))
            per_ds.append((r.ds, k, cov_conf[-1]))
        lines.append(f"| {k} | {np.mean(cov_raw):.2f} | {np.mean(cov_conf):.2f} | {np.median(qs):.1f} | "
                     f"{np.median(widths):.4f} | {np.median(relerr):.4f} |")
    p = pd.DataFrame(per_ds, columns=["ds", "q", "c"]).groupby(["ds", "q"]).c.mean().unstack()
    lines.append("\nconformal coverage per dataset:\n\n" + p.round(2).to_string())
    txt = "\n".join(lines)
    print(txt)
    open(os.path.join(H.LOG_DIR, "e16_science_conformal.md"), "w").write(txt)
