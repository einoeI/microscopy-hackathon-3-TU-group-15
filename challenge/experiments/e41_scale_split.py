"""
E41 = final_v3 plan, Phase 4: scale-separated additive model instead of post-hoc fusion.
  1. coarse: the whole-image Kalman/RTS smoother (Phase 3 winner; OU slow axis, phi by likelihood, gp_v1 hyperparameters)
     -> mu_c, var_c over the whole image
  2. fine:   the tiled 2-D Matern-5/2 GP refitted (ML) on the context residual r = z - mu_c, with sc2 = 0 and mean 0
  3. mu = mu_c + mu_r;  var = (var_c - sn2_c) + var_r   (the white-noise term counted once, inside var_r)
Compared with fuse(gp, kalman) (final_v2's mean/std), both per-image self-calibrated, NON-LOCKBOX images, 5 datasets.
Restart-proof: one cache file per hide; `python e41_scale_split.py run --budget 530`, then `report`.
Gate: beats the baseline on NRMSE and CRPS in at least 4 of 5 datasets.
"""
import json
import math
import os
import sys
import time

import numpy as np
import torch

import harness as H
import common as C
from kalman import kalman_rows, FixedHyper
from e12_router import fuse

DS = ["kpfm", "stem", "afm_height", "pfm_amplitude", "topography"]
LY = (1, 2, 4, 8, 16, 32, 64, 128)
FH = FixedHyper(os.path.join(H.LOG_DIR, "gp_hyper_v1.json"))
LOCK = set(json.load(open(os.path.join(H.LOG_DIR, "lockbox.json")))["ids"])


def path(sid, d):
    return os.path.join(H.CACHE, "e41_split", f"{sid}_d{d}.npz")


def with_zero_offset(hp):
    import gp_inpaint as G
    return G.Hyper(hp.ly, hp.lx, hp.sf2, hp.sn2, 0.0, 0.0)


def run(budget):
    import gp_inpaint as G
    dev = torch.device("cuda")
    t0 = time.time()
    todo = [(ds, s, d, h) for ds in DS for s, d, h in H.hides(ds, 2) if s.id not in LOCK]
    left = [t for t in todo if not os.path.exists(path(t[1].id, t[2]))]
    print(f"{len(todo) - len(left)}/{len(todo)} done", flush=True)
    for ds, s, d, h in left:
        if time.time() - t0 > budget:
            print("budget spent; rerun to continue", flush=True)
            return
        z = np.nan_to_num(s.z)
        ctx = ~s.mask & ~h
        hp = FH.hyper(s, z)
        sf2, mean = hp.sf2 + hp.sc2, float(z[ctx].mean())
        phi = max((math.exp(-1 / l) for l in LY),
                  key=lambda p: kalman_rows(z, ctx, p, sf2, hp.lx, hp.sn2, mean, "cuda", smooth=False)[2])
        mu_c, sd_c, _ = kalman_rows(z, ctx, phi, sf2, hp.lx, hp.sn2, mean, "cuda")
        var_c = np.clip(sd_c ** 2 - hp.sn2, 0, None)
        r = np.where(ctx, z - mu_c, 0.0)
        hr = with_zero_offset(G.fit_hyper(r, ctx, np.random.default_rng(0), dev))
        mu_r, sd_r = G.gp_predict(r, ctx, h, hr, dev, rng=np.random.default_rng(0))
        mu, sd = mu_c + mu_r, np.sqrt(var_c + sd_r ** 2)
        p = path(s.id, d)
        os.makedirs(os.path.dirname(p), exist_ok=True)
        with open(p + ".tmp", "wb") as fh:
            np.savez(fh, y=z[h], mu=mu[h], sd=np.maximum(sd[h], 1e-9), mu_c=mu_c[h], phi=phi, res_lx=hr.lx, res_ly=hr.ly)
        os.replace(p + ".tmp", p)
    print("all done", flush=True)


def report():
    cal = lambda r: H.calibrate(r, "image_xdraw")
    A, B, rows, wins = [], [], [], 0
    for ds in DS:
        g = [r for r in H.load(os.path.join(H.CACHE, "gp", f"{ds}_d2_s0.npz")) if r["id"] not in LOCK]
        k = [r for r in H.load(os.path.join(H.CACHE, "kalman", f"{ds}_d2_s0.npz")) if r["id"] not in LOCK]
        sp = []
        for s, d, h in H.hides(ds, 2):
            if s.id in LOCK:
                continue
            q = np.load(path(s.id, d))
            sp.append(dict(id=s.id, kind=s.kind, draw=d, y=q["y"], mu=q["mu"], sd=q["sd"], R=s.vis_range_z))
        a, b = cal(fuse(g, k)), cal(sp)
        A += a; B += b
        r, pk = H.compare(a, b, metrics=("nrmse", "crps", "calib_error", "unc_err_corr"))
        win = r["nrmse"][2] < 0 and r["crps"][2] < 0
        wins += win
        f = lambda m: f"{r[m][2]:+.4f} [{r[m][3]:+.4f}, {r[m][4]:+.4f}]"
        rows.append(f"| {ds} | {f('nrmse')} | {f('crps')} | {f('calib_error')} | {f('unc_err_corr')} | "
                    f"{pk.get('cutoff', {}).get('nrmse', float('nan')):+.4f} | {pk.get('lakes', {}).get('nrmse', float('nan')):+.4f} | {'✓' if win else '✗'} |")
    r_all, pk_all = H.compare(A, B)
    txt = ("E41 / Phase 4 — scale split (Kalman coarse + residual GP) vs fuse(GP, Kalman) = final_v2 mean/std; non-lockbox; "
           "both per-image self-calibrated.\n\n| dataset | ΔNRMSE | ΔCRPS | ΔCalErr | ΔUncErr r | cutoff ΔNRMSE | lakes ΔNRMSE | NRMSE & CRPS better |\n"
           "|---|---|---|---|---|---|---|---|\n" + "\n".join(rows)
           + f"\n\n**datasets where both NRMSE and CRPS improve: {wins} / 5** (gate: ≥ 4)\n\n#### ALL\n\n" + H.fmt_compare(r_all, "fuse", "split")
           + "\n\nper kind ΔNRMSE/ΔCRPS: " + str({k: (round(v['nrmse'], 4), round(v['crps'], 4)) for k, v in pk_all.items()}))
    print(txt)
    open(os.path.join(H.LOG_DIR, "e41_scale_split.md"), "w").write(txt)


if __name__ == "__main__":
    torch.set_num_threads(4)
    if sys.argv[1] == "run":
        run(float(sys.argv[sys.argv.index("--budget") + 1]) if "--budget" in sys.argv else 530)
    else:
        report()
