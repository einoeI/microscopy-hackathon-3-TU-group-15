"""
E28b (wider grid, sn2 x {1/16..1}, lx x {0.35..1}): refit the Kalman expert's own hyperparameters.
kalman (E10) borrows lx, sf2, sn2 from the tiled GP fit and only chooses phi. E15: the borrowed noise level is too
high (Rdq of samples > truth). Hypothesis: after the phi grid, a 3x3 grid over sn2 x {0.5,1,2} and lx x {0.7,1,1.4}
by the Kalman marginal likelihood (on the context pixels only) gives a better expert and a better fusion.
Decision: adopt if fuse(gp, kalman_refit) beats fuse(gp, kalman) on CRPS with CI < 0.
"""
import math
import os
from multiprocessing import Pool
import numpy as np
import torch
import harness as H
import common as C
from kalman import kalman_rows, FixedHyper
from e12_router import fuse

FH = FixedHyper(os.path.join(H.LOG_DIR, "gp_hyper_v1.json"))
LY = (1, 2, 4, 8, 16, 32, 64, 128)
HIDES = [(ds, s, d, h) for ds in C.DATASETS for s, d, h in H.hides(ds, 2)]


def predict(s, z, ctx):
    hp = FH.hyper(s, z)
    sf2, mean = hp.sf2 + hp.sc2, float(z[ctx].mean())
    ll = lambda phi, lx, sn2: kalman_rows(z, ctx, phi, sf2, lx, sn2, mean, "cpu", smooth=False)[2]
    phi = max((math.exp(-1.0 / l) for l in LY), key=lambda p: ll(p, hp.lx, hp.sn2))
    best = max(((a, b) for a in (0.0625, 0.125, 0.25, 0.5, 1) for b in (0.35, 0.5, 0.7, 1)), key=lambda ab: ll(phi, hp.lx * ab[1], hp.sn2 * ab[0]))
    mu, sd, _ = kalman_rows(z, ctx, phi, sf2, hp.lx * best[1], hp.sn2 * best[0], mean, "cpu")
    return mu, sd, best


def work(i):
    torch.set_num_threads(1)
    ds, s, d, h = HIDES[i]
    z = np.nan_to_num(s.z)
    mu, sd, best = predict(s, z, ~s.mask & ~h)
    return dict(id=s.id, kind=s.kind, draw=d, y=z[h], mu=mu[h], sd=np.maximum(sd[h], 1e-9), R=s.vis_range_z), best


if __name__ == "__main__":
    path = lambda ds: os.path.join(H.CACHE, "kalman_refit2", f"{ds}_d2_s0.npz")
    with Pool(36) as p:
        res = p.map(work, range(len(HIDES)), chunksize=1)
    by, picks = {}, []
    for (ds, *_), (r, b) in zip(HIDES, res):
        by.setdefault(ds, []).append(r)
        picks.append(b)
    for ds, rr in by.items():
        H.save(rr, path(ds))
    from collections import Counter
    cal = lambda r: H.calibrate(r, "image_xdraw")
    G = {ds: H.load(os.path.join(H.CACHE, "gp", f"{ds}_d2_s0.npz")) for ds in C.DATASETS}
    K = {ds: H.load(os.path.join(H.CACHE, "kalman", f"{ds}_d2_s0.npz")) for ds in C.DATASETS}
    k_old = sum((cal(K[ds]) for ds in C.DATASETS), [])
    k_new = sum((cal(by[ds]) for ds in C.DATASETS), [])
    f_old = sum((cal(fuse(G[ds], K[ds])) for ds in C.DATASETS), [])
    f_new = sum((cal(fuse(G[ds], by[ds])) for ds in C.DATASETS), [])
    lines = ["(sn2 factor, lx factor) picks: " + str(Counter(picks).most_common()),
             "\n#### kalman_refit vs kalman\n", H.fmt_compare(H.compare(k_old, k_new)[0], "kalman", "refit"),
             "\n#### fuse(gp,kalman_refit) vs fuse(gp,kalman)\n", H.fmt_compare(H.compare(f_old, f_new)[0], "fuse", "fuse_refit")]
    for ds in C.DATASETS:
        rr = H.compare(cal(fuse(G[ds], K[ds])), cal(fuse(G[ds], by[ds])), metrics=("nrmse", "crps"))[0]
        lines.append(f"- {ds}: " + ", ".join(f"Δ{m} {v[2]:+.4f} [{v[3]:+.4f}, {v[4]:+.4f}]" for m, v in rr.items()))
    txt = "\n".join(lines)
    print(txt)
    open(os.path.join(H.LOG_DIR, "e28b_kalman_refit2.md"), "w").write(txt)
