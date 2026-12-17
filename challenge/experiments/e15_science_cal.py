"""
E15: do self-calibrated joint samples give honest intervals on science quantities?

E14 found joint (FFBS) samples beat independent ones but under-cover (Rq 0.63, p95-p5 0.62) with the
truth on average BELOW the sample mean (z < 0), and Rdq is badly biased (median z -10: samples too rough).
Hypothesis: the raw Kalman posterior is over-dispersed per image (E13 showed raw Kalman CalErr is poor);
shrinking sample deviations by the per-image self-calibration scale c (fitted on the OTHER hide draw of the
same image, never on draw 0's truth) fixes Rq/p95 coverage and most of the Rdq bias:
    X_cal = mu + c * (X - mu)
Variants: joint (raw, = E14), joint_cal (scaled), joint_cal_nonoise (scaled, sampled without white noise
for the hidden pixels' latent field then noise re-added at the calibrated level is identical to joint_cal
up to sn2, so instead we test removing the measurement-noise term: tests whether Rdq bias is a noise-level issue).
"""
import os
from multiprocessing import Pool

import numpy as np
import torch

import harness as H
import common as C
import e14_science as E

SCALE = {}
for ds in C.DATASETS:
    recs = H.load(os.path.join(H.CACHE, "kalman", f"{ds}_d2_s0.npz"))
    for r in recs:
        if r["draw"] == 1:
            SCALE[r["id"]] = C.fit_std_scale(np.abs(r["y"] - r["mu"]) / r["sd"])


def work(i):
    torch.set_num_threads(1)
    ds, s, h = E.HIDES[i]
    z = np.nan_to_num(s.z)
    ctx = ~s.mask & ~h
    hp = E.HP.hyper(s, z)
    ly = E.LY.get(s.id, 8)
    phi, sf2, mean = E.math.exp(-1.0 / ly), hp.sf2 + hp.sc2, float(z[ctx].mean())
    mu, sd, _ = E.kalman_rows(z, ctx, phi, sf2, hp.lx, hp.sn2, mean, "cpu")
    c = SCALE.get(s.id, 1.0)
    X = E.kalman_sample(z, ctx, phi, sf2, hp.lx, hp.sn2, mean, n=E.N, device="cpu", seed=i)
    Xn = E.kalman_sample(z, ctx, phi, sf2, hp.lx, hp.sn2, mean, n=E.N, device="cpu", seed=i, noise=False)
    S = ~s.mask
    truth = E.quantities(z, S)
    fill = lambda v: np.where(h, v, z)
    variants = {"joint": X, "joint_cal": mu + c * (X - mu), "latent_cal": mu + c * (Xn - mu)}
    out = {"id": s.id, "ds": ds, "kind": s.kind, "scale": c}
    for name, V in variants.items():
        Q = E.quantities(fill(V), S)
        for k in truth:
            t = float(truth[k])
            lo, hi = np.percentile(Q[k], [5, 95])
            out[f"{k}|{name}|cover"] = bool(lo <= t <= hi)
            out[f"{k}|{name}|z"] = float((t - Q[k].mean()) / max(Q[k].std(), 1e-12))
            out[f"{k}|{name}|relwidth"] = float((hi - lo) / max(abs(t), 1e-12))
    return out


if __name__ == "__main__":
    with Pool(36) as pool:
        rows = pool.map(work, range(len(E.HIDES)), chunksize=1)
    import pandas as pd
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(H.LOG_DIR, "e15_science_cal_rows.csv"), index=False)
    V = ["joint", "joint_cal", "latent_cal"]
    lines = [f"median per-image scale c = {df.scale.median():.3f} (IQR {df.scale.quantile(.25):.3f}-{df.scale.quantile(.75):.3f})\n",
             "| quantity | " + " | ".join(f"cov {v}" for v in V) + " | " + " | ".join(f"med z {v}" for v in V) + " |",
             "|---|" + "---|" * (2 * len(V))]
    for q in ["Rq", "Rdq", "p95-p5", "Lcorr"]:
        lines.append(f"| {q} | " + " | ".join(f"{df[f'{q}|{v}|cover'].mean():.2f}" for v in V) + " | "
                     + " | ".join(f"{df[f'{q}|{v}|z'].median():+.2f}" for v in V) + " |")
    lines.append("\nper dataset coverage joint / joint_cal / latent_cal:")
    for g, d in df.groupby("ds"):
        lines.append(f"- {g}: " + ", ".join(q + " " + "/".join(f"{d[f'{q}|{v}|cover'].mean():.2f}" for v in V)
                                             for q in ["Rq", "Rdq", "p95-p5"]))
    txt = "\n".join(lines)
    print(txt)
    open(os.path.join(H.LOG_DIR, "e15_science_cal.md"), "w").write(txt)
