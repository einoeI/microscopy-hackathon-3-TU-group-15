"""
E31: per-scan-line offset term (AFM levelling / drift), exact, in the Kalman expert.
y = x + o_r + e, o_r ~ N(0, soff2): partially visible lines estimate their own offset; fully missing lines carry
its variance. phi chosen by likelihood with soff2 = 0 (= current kalman), then soff2 in {0, .003, .01, .03, .1, .3} x sf2
by likelihood on the context pixels. Expected to matter for AFM height / topography (expert prior), tested on all
datasets. Decision: adopt (for the datasets where it helps) if fuse(gp, kalman_off) beats fuse(gp, kalman) on CRPS,
CI < 0, and the likelihood actually selects soff2 > 0 there.
"""
import math
import os
from collections import Counter
from multiprocessing import Pool
import numpy as np
import torch
import harness as H
import common as C
from kalman import kalman_rows, FixedHyper
from kalman_off import kalman_off
from e12_router import fuse

FH = FixedHyper(os.path.join(H.LOG_DIR, "gp_hyper_v1.json"))
LY = (1, 2, 4, 8, 16, 32, 64, 128)
SOFF = (0.0, 0.003, 0.01, 0.03, 0.1, 0.3)
HIDES = [(ds, s, d, h) for ds in C.DATASETS for s, d, h in H.hides(ds, 2)]


def work(i):
    torch.set_num_threads(1)
    ds, s, d, h = HIDES[i]
    z = np.nan_to_num(s.z)
    ctx = ~s.mask & ~h
    hp = FH.hyper(s, z)
    sf2, mean = hp.sf2 + hp.sc2, float(z[ctx].mean())
    phi = max((math.exp(-1.0 / l) for l in LY),
              key=lambda p: kalman_rows(z, ctx, p, sf2, hp.lx, hp.sn2, mean, "cpu", smooth=False)[2])
    lls = {f: kalman_off(z, ctx, phi, sf2, hp.lx, hp.sn2, f * sf2, mean, smooth=False)[2] for f in SOFF}
    f = max(lls, key=lls.get)
    mu, sd, _ = kalman_off(z, ctx, phi, sf2, hp.lx, hp.sn2, f * sf2, mean)
    return dict(id=s.id, kind=s.kind, draw=d, y=z[h], mu=mu[h], sd=np.maximum(sd[h], 1e-9), R=s.vis_range_z), f, lls[f] - lls[0.0]


if __name__ == "__main__":
    with Pool(36) as p:
        res = p.map(work, range(len(HIDES)), chunksize=1)
    by, picks = {}, {}
    for (ds, *_), (r, f, dll) in zip(HIDES, res):
        by.setdefault(ds, []).append(r)
        picks.setdefault(ds, []).append((f, dll))
    for ds, rr in by.items():
        H.save(rr, os.path.join(H.CACHE, "kalman_off", f"{ds}_d2_s0.npz"))
    cal = lambda r: H.calibrate(r, "image_xdraw")
    lines = ["| dataset | soff2/sf2 picks | median Δll vs no offset | kalman_off − kalman ΔNRMSE | ΔCRPS | fuse_off − fuse ΔNRMSE | ΔCRPS | ΔCalErr | ΔUncErr r |",
             "|---|---|---|---|---|---|---|---|---|"]
    for ds in C.DATASETS:
        g = H.load(os.path.join(H.CACHE, "gp", f"{ds}_d2_s0.npz"))
        k = H.load(os.path.join(H.CACHE, "kalman", f"{ds}_d2_s0.npz"))
        ko = by[ds]
        r1 = H.compare(cal(k), cal(ko), metrics=("nrmse", "crps"))[0]
        r2 = H.compare(cal(fuse(g, k)), cal(fuse(g, ko)), metrics=("nrmse", "crps", "calib_error", "unc_err_corr"))[0]
        fmt = lambda v: f"{v[2]:+.4f} [{v[3]:+.4f}, {v[4]:+.4f}]"
        c = Counter(f for f, _ in picks[ds])
        lines.append(f"| {ds} | {dict(sorted(c.items()))} | {np.median([x for _, x in picks[ds]]):.1f} | {fmt(r1['nrmse'])} | {fmt(r1['crps'])} | "
                     f"{fmt(r2['nrmse'])} | {fmt(r2['crps'])} | {fmt(r2['calib_error'])} | {fmt(r2['unc_err_corr'])} |")
    txt = "\n".join(lines)
    print(txt)
    open(os.path.join(H.LOG_DIR, "e31_row_offset.md"), "w").write(txt)
