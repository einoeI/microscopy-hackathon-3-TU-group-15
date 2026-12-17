"""
E37 (proposal 2) + E38 gate (proposal 4), on the cached hides (2 draws, all images).
E37: Matern-3/2 across scan lines (2 states/pixel) instead of OU, which E30's likelihood strongly prefers on
     AFM / PFM / topography. Arms: kalman_m32 (forced) and kalman_sel (nu and ell chosen per hide by likelihood
     on the context, from OU ell in {1..128} and M3/2 ell in {1..64}). Fusion with the GP as in final_v2.
E38 gate: correlated fast-scan noise R = sn2 I + sc2 rho^|i-j|, sc2 in {.01,.03,.1} sf2, rho in {.5,.9}, at the OU optimum;
     report how often the likelihood prefers it (Δll > 5). Build the predictive version only if it does.
Decision: adopt kalman_sel if fuse(gp, kalman_sel) beats fuse(gp, kalman) on CRPS with CI < 0.
"""
import json
import os
from multiprocessing import Pool
import numpy as np
import torch
import harness as H
import common as C
from kalman import FixedHyper
from kalman_ss import smoother
from e12_router import fuse

FH = FixedHyper(os.path.join(H.LOG_DIR, "gp_hyper_v1.json"))
L_OU = (1, 2, 4, 8, 16, 32, 64, 128)
L_M32 = (1, 2, 4, 8, 16, 32, 64)
HIDES = [(ds, s, d, h) for ds in C.DATASETS for s, d, h in H.hides(ds, 2)]


def work(i):
    torch.set_num_threads(1)
    ds, s, d, h = HIDES[i]
    z = np.nan_to_num(s.z)
    ctx = ~s.mask & ~h
    hp = FH.hyper(s, z)
    sf2, mean = hp.sf2 + hp.sc2, float(z[ctx].mean())
    ll = lambda nu, e, sc=0.0, rho=0.0: smoother(z, ctx, nu, e, sf2, hp.lx, hp.sn2, mean, sc, rho, smooth=False)[2]
    ou = {e: ll("1/2", e) for e in L_OU}
    m32 = {e: ll("3/2", e) for e in L_M32}
    e_ou, e_m = max(ou, key=ou.get), max(m32, key=m32.get)
    noise = {(f, rho): ll("1/2", e_ou, f * sf2, rho) - ou[e_ou] for f in (0.01, 0.03, 0.1) for rho in (0.5, 0.9)}
    mu_m, sd_m, _ = smoother(z, ctx, "3/2", e_m, sf2, hp.lx, hp.sn2, mean)
    rec = lambda mu, sd: dict(id=s.id, kind=s.kind, draw=d, y=z[h], mu=mu[h], sd=np.maximum(sd[h], 1e-9), R=s.vis_range_z)
    return rec(mu_m, sd_m), m32[e_m] - ou[e_ou], e_m, max(noise.values())


if __name__ == "__main__":
    with Pool(32) as p:
        res = p.map(work, range(len(HIDES)), chunksize=1)
    by, info = {}, {}
    for (ds, s, d, h), (r, dll, e, dn) in zip(HIDES, res):
        by.setdefault(ds, []).append(r)
        info.setdefault(ds, []).append((dll, e, dn))
    for ds, rr in by.items():
        H.save(rr, os.path.join(H.CACHE, "kalman_m32", f"{ds}_d2_s0.npz"))
    cal = lambda r: H.calibrate(r, "image_xdraw")
    lines = ["| dataset | hides preferring M3/2 (Δll>0) | median Δll | median M3/2 ell | corr. noise preferred (Δll>5) | "
             "fuse(gp,m32) − fuse ΔNRMSE | ΔCRPS | fuse(gp,sel) − fuse ΔNRMSE | ΔCRPS | ΔCalErr |", "|---|---|---|---|---|---|---|---|---|---|"]
    A, B, Sl = [], [], []
    for ds in C.DATASETS:
        g = H.load(os.path.join(H.CACHE, "gp", f"{ds}_d2_s0.npz"))
        k = H.load(os.path.join(H.CACHE, "kalman", f"{ds}_d2_s0.npz"))
        m = by[ds]
        sel = [mm if inf[0] > 0 else kk for mm, kk, inf in zip(m, k, info[ds])]
        H.save(sel, os.path.join(H.CACHE, "kalman_sel", f"{ds}_d2_s0.npz"))
        f0, f1, f2 = cal(fuse(g, k)), cal(fuse(g, m)), cal(fuse(g, sel))
        A += f0; B += f1; Sl += f2
        r1 = H.compare(f0, f1, metrics=("nrmse", "crps"))[0]
        r2 = H.compare(f0, f2, metrics=("nrmse", "crps", "calib_error"))[0]
        fm = lambda v: f"{v[2]:+.4f} [{v[3]:+.4f}, {v[4]:+.4f}]"
        I = np.array(info[ds])
        lines.append(f"| {ds} | {(I[:, 0] > 0).mean():.0%} | {np.median(I[:, 0]):+.0f} | {np.median(I[:, 1]):g} | {(I[:, 2] > 5).mean():.0%} | "
                     f"{fm(r1['nrmse'])} | {fm(r1['crps'])} | {fm(r2['nrmse'])} | {fm(r2['crps'])} | {fm(r2['calib_error'])} |")
    lines.append("\n#### ALL: fuse(gp, kalman_sel) vs fuse(gp, kalman)\n\n" + H.fmt_compare(H.compare(A, Sl)[0], "fuse", "fuse_sel"))
    r, pk = H.compare(A, Sl)
    lines.append("\nper kind ΔNRMSE/ΔCRPS: " + str({k: (round(v['nrmse'], 4), round(v['crps'], 4)) for k, v in pk.items()}))
    txt = "\n".join(lines)
    print(txt)
    open(os.path.join(H.LOG_DIR, "e37_m32_slow.md"), "w").write(txt)
