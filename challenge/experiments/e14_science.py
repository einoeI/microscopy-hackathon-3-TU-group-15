"""
E14 (P4 / H): uncertainty on science quantities, not pixels.

For every image (hide draw 0): fill the hidden pixels and compute, over the originally visible pixels,
quantities a microscopist reports:
    Rq      RMS roughness (std)
    Rdq     RMS slope (sqrt mean squared neighbour difference, both axes)
    Lcorr   correlation length along the fast axis (lag where the row autocorrelation falls below 1/e)
    p95-p5  height range (robust peak-to-valley)
The truth uses the real hidden values. Three ways to get an interval:
    joint   : 64 joint posterior samples of the whole-line Kalman/OU smoother (FFBS)
    indep   : 64 samples with the same per-pixel mean/std but independent pixels
              (what any method that outputs only a per-pixel std allows)
    plugin  : the posterior mean only (interval of width 0)
Score: coverage of the central 90 % interval over images (target 0.90) and |z| of the truth.
"""
import json
import math
import os
from multiprocessing import Pool

import numpy as np
import torch

import harness as H  # noqa
import common as C
from kalman import FixedHyper, kalman_rows, kalman_sample

N = 64
HP = FixedHyper(os.path.join(H.LOG_DIR, "gp_hyper_v1.json"))
LY = json.load(open(os.path.join(H.LOG_DIR, "e10_kalman.json")))["ly"] if os.path.exists(
    os.path.join(H.LOG_DIR, "e10_kalman.json")) else {}
HIDES = [(ds, s, h) for ds in C.DATASETS for s, d, h in H.hides(ds, 2) if d == 0]


def quantities(img, S):
    """img (..., H, W) filled image; S bool region (originally visible)."""
    x = np.where(S, img, np.nan)
    q = {}
    q["Rq"] = np.nanstd(x, axis=(-2, -1))
    dx = np.diff(x, axis=-1)
    dy = np.diff(x, axis=-2)
    q["Rdq"] = np.sqrt(0.5 * (np.nanmean(dx ** 2, axis=(-2, -1)) + np.nanmean(dy ** 2, axis=(-2, -1))))
    q["p95-p5"] = np.nanpercentile(x, 95, axis=(-2, -1)) - np.nanpercentile(x, 5, axis=(-2, -1))
    xc = x - np.nanmean(x, axis=(-2, -1), keepdims=True)
    v = np.nanmean(xc ** 2, axis=(-2, -1))
    L = np.full(v.shape, 40.0)
    found = np.zeros(v.shape, bool)
    for lag in range(1, 41):
        c = np.nanmean(xc[..., lag:] * xc[..., :-lag], axis=(-2, -1)) / v
        hit = (~found) & (c < math.exp(-1))
        L = np.where(hit, lag, L)
        found |= hit
    q["Lcorr"] = L
    return q


def work(i):
    torch.set_num_threads(1)
    ds, s, h = HIDES[i]
    z = np.nan_to_num(s.z)
    ctx = ~s.mask & ~h
    hp = HP.hyper(s, z)
    ly = LY.get(s.id, 8)
    phi, sf2, mean = math.exp(-1.0 / ly), hp.sf2 + hp.sc2, float(z[ctx].mean())
    mu, sd, _ = kalman_rows(z, ctx, phi, sf2, hp.lx, hp.sn2, mean, "cpu")
    X = kalman_sample(z, ctx, phi, sf2, hp.lx, hp.sn2, mean, n=N, device="cpu", seed=i)
    S = ~s.mask
    truth = quantities(z, S)
    fill = lambda vals: np.where(h, vals, z)
    joint = quantities(fill(X), S)
    rng = np.random.default_rng(i)
    indep = quantities(fill(mu[None] + sd[None] * rng.normal(size=(N,) + z.shape)), S)
    plug = quantities(fill(mu), S)
    out = {"id": s.id, "ds": ds, "kind": s.kind, "hidden_frac": float(h.sum() / S.sum())}
    for k in truth:
        t = float(truth[k])
        for name, Q in (("joint", joint[k]), ("indep", indep[k])):
            lo, hi = np.percentile(Q, [5, 95])
            out[f"{k}|{name}|cover"] = bool(lo <= t <= hi)
            out[f"{k}|{name}|z"] = float((t - Q.mean()) / max(Q.std(), 1e-12))
            out[f"{k}|{name}|relwidth"] = float((hi - lo) / max(abs(t), 1e-12))
        out[f"{k}|plugin|cover"] = bool(abs(float(plug[k]) - t) < 1e-12)
        out[f"{k}|plugin|relerr"] = float(abs(float(plug[k]) - t) / max(abs(t), 1e-12))
        out[f"{k}|joint|relerr"] = float(abs(float(np.median(joint[k])) - t) / max(abs(t), 1e-12))
    return out


if __name__ == "__main__":
    with Pool(36) as pool:
        rows = pool.map(work, range(len(HIDES)), chunksize=1)
    import pandas as pd
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(H.LOG_DIR, "e14_science_rows.csv"), index=False)
    Qs = ["Rq", "Rdq", "p95-p5", "Lcorr"]
    lines = ["| quantity | coverage joint | coverage indep | coverage plug-in | median |z| joint / indep | median rel. width joint | median rel. error plug-in |",
             "|---|---|---|---|---|---|---|"]
    for q in Qs:
        lines.append(f"| {q} | {df[f'{q}|joint|cover'].mean():.2f} | {df[f'{q}|indep|cover'].mean():.2f} | "
                     f"{df[f'{q}|plugin|cover'].mean():.2f} | {df[f'{q}|joint|z'].abs().median():.2f} / "
                     f"{df[f'{q}|indep|z'].abs().median():.2f} | {df[f'{q}|joint|relwidth'].median():.4f} | "
                     f"{df[f'{q}|plugin|relerr'].median():.4f} |")
    lines.append("\nper dataset, coverage joint / indep:")
    for ds, g in df.groupby("ds"):
        lines.append(f"- {ds} (n={len(g)}): " + ", ".join(
            f"{q} {g[f'{q}|joint|cover'].mean():.2f}/{g[f'{q}|indep|cover'].mean():.2f}" for q in Qs))
    lines.append("\nper mask kind, coverage joint / indep:")
    for k, g in df.groupby("kind"):
        lines.append(f"- {k} (n={len(g)}): " + ", ".join(
            f"{q} {g[f'{q}|joint|cover'].mean():.2f}/{g[f'{q}|indep|cover'].mean():.2f}" for q in Qs))
    txt = "\n".join(lines)
    print(txt)
    open(os.path.join(H.LOG_DIR, "e14_science.md"), "w").write(txt)
