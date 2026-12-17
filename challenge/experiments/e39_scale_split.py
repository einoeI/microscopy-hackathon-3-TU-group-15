"""
E39 (proposal 3): scale-separated model instead of post-hoc fusion.
coarse: whole-image Kalman (OU across lines, phi by likelihood) with a 3x longer along-line length (lx_c = 3 lx) -> mu_c, var_c
fine:   tiled GP refitted (hyperparameters by ML) on the context RESIDUAL r = z - mu_c, with mean 0
combined: mu = mu_c + mu_r,  var = (var_c - sn2_c) + var_r   (one noise term)
No double counting of the shared low-frequency content, so no disagreement term is needed.
Decision: adopt if it beats fuse(gp, kalman) on CRPS (CI < 0), all per-image self-calibrated.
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


def coarse(i):
    torch.set_num_threads(1)
    ds, s, d, h = HIDES[i]
    z = np.nan_to_num(s.z)
    ctx = ~s.mask & ~h
    hp = FH.hyper(s, z)
    sf2, lx, mean = hp.sf2 + hp.sc2, 3 * hp.lx, float(z[ctx].mean())
    phi = max((math.exp(-1 / l) for l in LY), key=lambda p: kalman_rows(z, ctx, p, sf2, lx, hp.sn2, mean, "cpu", smooth=False)[2])
    mu, sd, _ = kalman_rows(z, ctx, phi, sf2, lx, hp.sn2, mean, "cpu")
    return mu, sd ** 2 - hp.sn2


if __name__ == "__main__":
    with Pool(32) as p:
        CO = p.map(coarse, range(len(HIDES)), chunksize=1)
    import gp_inpaint as G
    dev = torch.device("cuda")
    out = {}
    for (ds, s, d, h), (mu_c, var_c) in zip(HIDES, CO):
        z = np.nan_to_num(s.z)
        ctx = ~s.mask & ~h
        r = np.where(ctx, z - mu_c, 0.0)
        hp = G.fit_hyper(r, ctx, np.random.default_rng(0), dev)
        mu_r, sd_r = G.gp_predict(r, ctx, h, hp, dev, rng=np.random.default_rng(0))
        mu = mu_c + mu_r
        sd = np.sqrt(np.clip(var_c, 0, None) + sd_r ** 2)
        out.setdefault(ds, []).append(dict(id=s.id, kind=s.kind, draw=d, y=z[h], mu=mu[h], sd=np.maximum(sd[h], 1e-9), R=s.vis_range_z))
    for ds, rr in out.items():
        H.save(rr, os.path.join(H.CACHE, "split", f"{ds}_d2_s0.npz"))
    cal = lambda r: H.calibrate(r, "image_xdraw")
    A, B, lines = [], [], []
    for ds in C.DATASETS:
        f0 = cal(fuse(H.load(os.path.join(H.CACHE, "gp", f"{ds}_d2_s0.npz")), H.load(os.path.join(H.CACHE, "kalman", f"{ds}_d2_s0.npz"))))
        f1 = cal(out[ds])
        A += f0; B += f1
        rr = H.compare(f0, f1, metrics=("nrmse", "crps", "calib_error", "unc_err_corr"))[0]
        lines.append(f"- {ds}: " + ", ".join(f"Δ{k} {v[2]:+.4f} [{v[3]:+.4f}, {v[4]:+.4f}]" for k, v in rr.items()))
    r, pk = H.compare(A, B)
    txt = ("#### scale split vs fuse(gp, kalman) (final_v2 mean), both self-calibrated\n\n" + H.fmt_compare(r, "fuse", "split")
           + "\n\n" + "\n".join(lines) + "\n\nper kind ΔNRMSE/ΔCRPS: " + str({k: (round(v['nrmse'], 4), round(v['crps'], 4)) for k, v in pk.items()}))
    print(txt)
    open(os.path.join(H.LOG_DIR, "e39_scale_split.md"), "w").write(txt)
