"""
E46 / final_v3.1: STEM-only swap of expert A. On STEM the tiled GP is replaced by the rotated-anisotropy nearest-neighbour GP
(E45: STEM CRPS -9.7 %, NRMSE -0.0083 on non-lockbox hides). Everything else is final_v3: sqrt model, each expert
back-transformed exactly, precision fusion with the sqrt Kalman, per-image alpha on the image's 6 hide draws (no gamma).
Other datasets: final_v3's files, unchanged.
    python e46_v31_stem.py build     -> outputs/final/final_v3_1/predictions_<ds>.npz (stem recomputed, others copied)
    python e46_v31_stem.py server    -> STEM server check vs final_v3 (logs/validation/final_v3_1_server.json)
"""
import json
import os
import shutil
import sys
import time

import numpy as np
import torch

import harness as H
import common as C
import bench_next_gen as B
import e45_m1b_full as E

OUT = os.path.join(C.DEFAULT_OUT_DIR, "final", "final_v3_1")
REF = os.path.join(C.DEFAULT_OUT_DIR, "final", "final_v3")


def build():
    os.makedirs(OUT, exist_ok=True)
    for ds in ("afm_height", "pfm_amplitude", "topography", "kpfm"):
        shutil.copy(os.path.join(REF, f"predictions_{ds}.npz"), os.path.join(OUT, f"predictions_{ds}.npz"))
    hz = E.hides6("stem")
    load6 = lambda n: H.load(os.path.join(H.CACHE, n, "stem_d2_s0.npz")) + H.load(os.path.join(H.CACHE, n, "stem_d4_s1.npz"))
    k6 = load6("kalman_sqrt")
    preds, info = {}, {}
    for s in H.samples("stem"):
        t0 = time.time()
        zw, hp, back = E.image_hyper(s)
        rp = B.fit_rotated(zw, ~s.mask, hp, np.random.default_rng(0))
        recs = []
        for (s2, d, h), rk in zip(hz, k6):
            if s2.id != s.id:
                continue
            assert rk["id"] == s.id
            m, sd = B.vecchia_predict(zw, ~s.mask & ~h, h, rp, hp.sc2, hp.mean)
            m, sd = back(m, sd)
            mu, sdf = B.V3.fuse(m[h], np.maximum(sd[h], 1e-9), rk["mu"], rk["sd"])
            recs.append(dict(y=rk["y"], mu=mu, sd=sdf, a=0.0))
        alpha = B.V3.fit_scale(recs)
        mv, sv = B.vecchia_predict(zw, ~s.mask, s.mask, rp, hp.sc2, hp.mean)
        mk, sk = B.V3.kalman_expert(zw, ~s.mask, hp)
        (mv, sv), (mk, sk) = back(mv, sv), back(mk, sk)
        mu, sd = B.V3.fuse(mv, np.maximum(sv, 1e-9), mk, np.maximum(sk, 1e-9))
        preds[s.id] = C.to_prediction(s, mu, sd * alpha)
        info[s.id] = {"alpha": alpha, "theta_deg": float(np.degrees(rp["th"])), "l1": rp["l1"], "l2": rp["l2"]}
        print(f"{s.id}: alpha {alpha:.3f}, theta {np.degrees(rp['th']):+.0f} deg ({time.time() - t0:.0f}s)", flush=True)
    for i, p in preds.items():
        m = H.samples("stem")[[x.id for x in H.samples("stem")].index(i)].mask
        assert np.isfinite(p["mean"][m]).all() and (p["std"][m] > 0).all(), i
    C.save_predictions(preds, os.path.join(OUT, "predictions_stem.npz"))
    json.dump(info, open(os.path.join(OUT, "stem_params.json"), "w"), indent=1)


def server():
    preds = C.load_predictions(os.path.join(OUT, "predictions_stem.npz"))
    r = C.server_check(preds, "stem", maps_per_group=0, method="final_v3_1", tag="final_v3_1")
    res = {k: v for k, v in r.items() if k != "maps"}
    json.dump(res, open(os.path.join(H.LOG_DIR, "final_v3_1_server.json"), "w"), indent=1, default=float)
    v3 = json.load(open(os.path.join(H.LOG_DIR, "final_v3_server.json")))["stem"]
    keys = ["nrmse", "nmae", "psnr", "ssim", "pearson", "crps", "calib_error", "coverage_90", "unc_err_corr"]
    L = ["| STEM | " + " | ".join(keys) + " |", "|---|" + "---|" * len(keys)]
    L.append("| final_v3 | " + " | ".join(f"{v3['overall'][k]:.4f}" for k in keys) + " |")
    L.append("| final_v3.1 | " + " | ".join(f"{res['overall'][k]:.4f}" for k in keys) + " |")
    L.append("\nper mask kind (CRPS / CalErr / NRMSE) v3 → v3.1:")
    for g in res["by_group"]:
        a, b = v3["by_group"][g], res["by_group"][g]
        L.append(f"- {g}: {a['crps']:.4f} → {b['crps']:.4f} / {a['calib_error']:.4f} → {b['calib_error']:.4f} / "
                 f"{a['nrmse']:.4f} → {b['nrmse']:.4f}")
    txt = "\n".join(L)
    print(txt)
    open(os.path.join(H.LOG_DIR, "final_v3_1_server.md"), "w").write(txt)


if __name__ == "__main__":
    torch.set_num_threads(int(os.environ.get("OMP_NUM_THREADS", 4)))
    {"build": build, "server": server}[sys.argv[1]]()
