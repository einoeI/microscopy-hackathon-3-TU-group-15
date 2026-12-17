"""
E45: full non-lockbox validation of M1b (next-gen screen winner): the rotated-anisotropy nearest-neighbour GP
(bench_next_gen.fit_rotated / vecchia_predict: 32 nearest + 16 strided context pixels per target, no tiles) replaces
the tiled GP as expert A; the Kalman expert, fusion, sqrt model for STEM and per-image calibration are final_v3's.

Arms on the same hides (all NON-lockbox images, 5 datasets, the 6 cached hide draws per image):
  A  final_v3: fuse(tiled GP, Kalman) [STEM: sqrt experts, back-transformed, fused]
  B  M1b:      fuse(rotated NN-GP, Kalman) [STEM: same, sqrt]
Targets = the 2 seed-0 hides per image; gamma / alpha chosen on the image's OTHER hide draws (final_v3 calibration:
STEM alpha only, else gamma + alpha; cutoff -> other images of the same kind), as the final_v3 lockbox pass.
Hyperparameters as the cached experts (fitted on the image's visible pixels); the rotation is fitted from that start.
Gate (fixed before running): adopt as v4 if the overall CRPS CI < 0, NRMSE and CalErr not worse (CI), and no dataset
significantly worse in CRPS.
    python e45_m1b_full.py run [--budget S]    (resumable, one cache file per image)
    python e45_m1b_full.py report
"""
import json
import os
import sys
import time

import numpy as np
import torch

import harness as H
import common as C
import run_queue as Q
from e12_router import fuse
from final_v3 import _calib_set
import bench_next_gen as B

DS = ["kpfm", "stem", "afm_height", "pfm_amplitude", "topography"]
LOCK = set(json.load(open(os.path.join(H.LOG_DIR, "lockbox.json")))["ids"])
CDIR = os.path.join(H.CACHE, "vecchia_rot")
HP1 = json.load(open(os.path.join(H.LOG_DIR, "gp_hyper_v1.json")))


def hides6(ds):
    return H.hides(ds, 2) + [(s, d + 10, h) for s, d, h in H.hides(ds, 4, seed=1)]


def image_hyper(s):
    """the cached experts' hyperparameters: gp_hyper_v1 (original), refit on sqrt for STEM (as the sqrt caches)."""
    if s.dataset == "stem":
        st = B.V3.sqrt_sample(s)
        zw = np.nan_to_num(st.z)
        hp = B.G.fit_hyper(zw, ~s.mask, np.random.default_rng(0), B.DEV)
        return zw, hp, (lambda m, sd: B.V3.back(s, st, m, sd))
    a = HP1[s.id]
    return np.nan_to_num(s.z), B.G.Hyper(a["ly"], a["lx"], a["sf2"], a["sn2"], a["sc2"], a["mean"]), (lambda m, sd: (m, sd))


def run(budget):
    os.makedirs(CDIR, exist_ok=True)
    t0 = time.time()
    for ds in DS:
        hz = hides6(ds)
        for s in H.samples(ds):
            if s.id in LOCK:
                continue
            p = os.path.join(CDIR, f"{s.id}.npz")
            if os.path.exists(p):
                continue
            if time.time() - t0 > budget:
                print("budget spent; rerun to continue", flush=True)
                return
            t1 = time.time()
            zw, hp, back = image_hyper(s)
            rp = B.fit_rotated(zw, ~s.mask, hp, np.random.default_rng(0))
            out = {"rot": np.array([rp["l1"], rp["l2"], rp["th"], rp["sf2"], rp["sn2"]])}
            for s2, d, h in hz:
                if s2.id != s.id:
                    continue
                m, sd = B.vecchia_predict(zw, ~s.mask & ~h, h, rp, hp.sc2, hp.mean)
                m, sd = back(m, sd)
                out[f"mu_{d}"], out[f"sd_{d}"] = m[h], np.maximum(sd[h], 1e-9)
            B.atomic_savez(p, **out)
            print(f"{s.id}: theta {np.degrees(rp['th']):+.0f} deg, l1 {rp['l1']:.2f} l2 {rp['l2']:.2f} "
                  f"(axis fit ly {hp.ly:.2f} lx {hp.lx:.2f}) {time.time() - t1:.0f}s", flush=True)
    print("all done", flush=True)


def arms(ds):
    """fused records of both arms on the 6 draws (non-lockbox), same order, with activity."""
    hz = hides6(ds)
    pre = "" if ds != "stem" else "_sqrt"
    load6 = lambda name: (H.load(os.path.join(H.CACHE, name, f"{ds}_d2_s0.npz"))
                          + H.load(os.path.join(H.CACHE, name, f"{ds}_d4_s1.npz")))
    g, k = load6("gp" + pre), load6("kalman" + pre)
    A, Bm = [], []
    for rg, rk, (s, d, h) in zip(g, k, hz):
        assert rg["id"] == rk["id"] == s.id
        if s.id in LOCK:
            continue
        q = np.load(os.path.join(CDIR, f"{s.id}.npz"))
        rv = rg | {"mu": q[f"mu_{d}"], "sd": q[f"sd_{d}"]}
        base = dict(id=s.id, kind=s.kind, draw=d, y=rg["y"], R=s.vis_range_z,
                    a=B.V3.activity(np.nan_to_num(s.z), ~s.mask & ~h)[h] if ds != "stem" else 0.0)
        fa = fuse([rg | {"draw": d}], [rk | {"draw": d}])[0]
        fb = fuse([rv | {"draw": d}], [rk | {"draw": d}])[0]
        A.append(base | {"mu": fa["mu"], "sd": fa["sd"]})
        Bm.append(base | {"mu": fb["mu"], "sd": fb["sd"]})
    return A, Bm


def calibrated(recs, ds):
    out = []
    for r in recs:
        if r["draw"] >= 10:
            continue
        own = _calib_set(r, recs, recs)
        if ds == "stem":
            out.append(r | {"sd": r["sd"] * Q.fit_scale(own)})
        else:
            g = Q.choose_gamma(own)
            out.append(r | {"sd": r["sd"] * Q.fit_scale(own, g) * (1 + g * r["a"])})
    return out


def report():
    mets = ("nrmse", "crps", "pearson", "calib_error", "coverage_90", "unc_err_corr")
    AA, BB, rows = [], [], []
    for ds in DS:
        A, Bm = arms(ds)
        a, b = calibrated(A, ds), calibrated(Bm, ds)
        AA += a; BB += b
        r, pk = H.compare(a, b, metrics=mets)
        f = lambda m: f"{r[m][2]:+.4f} [{r[m][3]:+.4f}, {r[m][4]:+.4f}]"
        rows.append(f"| {ds} ({len({q['id'] for q in a})}) | {f('nrmse')} | {f('crps')} | {f('calib_error')} | "
                    f"{f('unc_err_corr')} | {100 * r['crps'][2] / r['crps'][0]:+.1f} % |")
        print(ds, "done", flush=True)
    r, pk = H.compare(AA, BB, metrics=mets)
    rot = [np.load(os.path.join(CDIR, f))["rot"] for f in sorted(os.listdir(CDIR)) if f.endswith(".npz")]
    th = np.abs(np.degrees([x[2] for x in rot]))
    txt = ("E45 — full non-lockbox validation of M1b (rotated NN-GP replacing the tiled GP) vs final_v3; 2 target hides per "
           "image, calibration on the other draws. Δ = M1b − final_v3, paired bootstrap 95 % CI.\n\n"
           "| dataset (images) | ΔNRMSE | ΔCRPS | ΔCalErr | ΔUncErr r | ΔCRPS rel. |\n|---|---|---|---|---|---|\n"
           + "\n".join(rows) + "\n\n#### ALL (5 datasets)\n\n" + H.fmt_compare(r, "final_v3", "M1b")
           + "\n\nper kind ΔNRMSE / ΔCRPS: " + ", ".join(f"{k} {v['nrmse']:+.4f} / {v['crps']:+.4f}" for k, v in pk.items())
           + f"\n\nfitted rotation |θ|: median {np.median(th):.0f}°, {int((th > 10).sum())}/{len(th)} images > 10°")
    print(txt)
    open(os.path.join(H.LOG_DIR, "e45_m1b_full.md"), "w").write(txt)


if __name__ == "__main__":
    torch.set_num_threads(int(os.environ.get("OMP_NUM_THREADS", 4)))
    if sys.argv[1] == "run":
        run(float(sys.argv[sys.argv.index("--budget") + 1]) if "--budget" in sys.argv else 1e9)
    else:
        report()
