"""
E20: forecast-tuned smoother for cutoff (bottom 30 % of rows missing in every cutoff image).

Kalman ly is chosen by likelihood (fit to all visible rows), not for forecasting 77 rows ahead. E5/E6 found the
column profile carries information into the band. Hypothesis: choosing, per image, (ly, reversion target)
with target in {flat mean, column mean of the visible rows} by a PSEUDO-CUTOFF forecast inside the visible
rows lowers cutoff NRMSE/CRPS vs the likelihood-chosen smoother and vs the GP, and improves the fused model.
Nested honesty: validation hide = rows 102..178 (context 0..101); selection uses only rows 0..101
(pseudo context 0..57, pseudo target 58..101, same 43 % depth ratio). The test path selects on 0..178.
"""
import json
import math
import os
from multiprocessing import Pool

import numpy as np
import torch

import harness as H
import common as C
from kalman import kalman_rows, FixedHyper
from e12_router import fuse

HP = FixedHyper(os.path.join(H.LOG_DIR, "gp_hyper_v1.json"))
LY = (2, 4, 8, 16, 32, 64, 128, 256, 1024)
RATIO = 77 / 179


def crps_g(y, mu, sd):
    from scipy.stats import norm
    w = (y - mu) / sd
    return float(np.mean(sd * (w * (2 * norm.cdf(w) - 1) + 2 * norm.pdf(w) - 1 / math.sqrt(math.pi))))


def predict(z, T, hp, ly, target):
    """visible rows 0..T-1 -> mu, sd for the whole image (rows >= T are forecast)."""
    vis = np.zeros(z.shape, bool)
    vis[:T] = True
    m = z[:T].mean(0, keepdims=True) if target == "col" else np.full((1, z.shape[1]), z[:T].mean())
    mu, sd, _ = kalman_rows(z - m, vis, math.exp(-1.0 / ly), hp.sf2 + hp.sc2, hp.lx, hp.sn2, 0.0, "cpu")
    return mu + m, sd


def choose(z, T, hp):
    d = int(round(T * RATIO))
    Tc = T - d
    best = None
    for target in ("flat", "col"):
        for ly in LY:
            mu, sd = predict(z[:T], Tc, hp, ly, target)
            c = crps_g(z[Tc:T], mu[Tc:T], sd[Tc:T])
            if best is None or c < best[0]:
                best = (c, ly, target)
    return best[1], best[2]


CUT = [(ds, s, d, h) for ds in C.DATASETS for s, d, h in H.hides(ds, 2) if s.kind == "cutoff" and d == 0]


def work(i):
    torch.set_num_threads(1)
    ds, s, d, h = CUT[i]
    z = np.nan_to_num(s.z)
    hp = HP.hyper(s, z)
    rows = np.where(h.any(1))[0]
    T = rows.min()                      # 102
    ly, tg = choose(z, T, hp)
    mu, sd = predict(z, T, hp, ly, tg)
    # also each fixed config for the record
    fixed = {}
    for target in ("flat", "col"):
        for l in (16, 128, 1024):
            m2, s2 = predict(z, T, hp, l, target)
            fixed[f"{target}{l}"] = (m2[h], s2[h])
    return dict(id=s.id, kind=s.kind, draw=d, y=z[h], mu=mu[h], sd=np.maximum(sd[h], 1e-9), R=s.vis_range_z), (ly, tg), fixed


if __name__ == "__main__":
    with Pool(36) as p:
        res = p.map(work, range(len(CUT)))
    fc = [r for r, _, _ in res]
    chosen = {r["id"]: c for r, c, _ in res}
    ids = {r["id"] for r in fc}
    g = [r for ds in C.DATASETS for r in H.load(os.path.join(H.CACHE, "gp", f"{ds}_d2_s0.npz")) if r["id"] in ids and r["draw"] == 0]
    k = [r for ds in C.DATASETS for r in H.load(os.path.join(H.CACHE, "kalman", f"{ds}_d2_s0.npz")) if r["id"] in ids and r["draw"] == 0]
    arms = {"gp": g, "kalman(lik ly)": k, "kalman_fc": fc, "fuse(gp,kalman)": fuse(g, k), "fuse(gp,kalman_fc)": fuse(g, fc)}
    for name in ("flat16", "flat128", "flat1024", "col16", "col128", "col1024"):
        arms["fixed " + name] = [r | {"mu": f[name][0], "sd": np.maximum(f[name][1], 1e-9)} for r, _, f in res]
    lines = ["| arm (18 cutoff images, raw std) | NRMSE | CRPS | Cov90 | ΔNRMSE vs fuse(gp,kalman) [95% CI] |", "|---|---|---|---|---|"]
    for n, a in arms.items():
        pi = H.per_image(a)
        o = {m: np.mean([v[1][m] for v in pi.values()]) for m in ("nrmse", "crps", "coverage_90")}
        cmp = H.compare(arms["fuse(gp,kalman)"], a, metrics=("nrmse",))[0]["nrmse"]
        lines.append(f"| {n} | {o['nrmse']:.4f} | {o['crps']:.4f} | {o['coverage_90']:.3f} | {cmp[2]:+.4f} [{cmp[3]:+.4f}, {cmp[4]:+.4f}] |")
    lines.append("\nchosen (ly, target): " + json.dumps(chosen))
    txt = "\n".join(lines)
    print(txt)
    open(os.path.join(H.LOG_DIR, "e20_cutoff_forecast.md"), "w").write(txt)
