"""
final_v3 (Phase 5 of the final_v2 -> final_v3 plan). FROZEN recipe:

  mean   = final_v2 everywhere except STEM:
             afm_height, pfm_amplitude, topography, kpfm: precision fusion of tiled Matern-5/2 GP and OU x Matern-5/2 Kalman
             stem: the same fusion computed on sqrt(x), exact moment back-transform (E32)
  std    = afm_height, pfm_amplitude, topography, kpfm: E36  sigma = alpha * sigma_fused * (1 + gamma * a(x, y)),
             gamma in {0, .25, .5, 1, 2} and alpha chosen per image on its 6 own hide draws (CRPS, coverage fit)
           stem: E32 fused sqrt-model std x per-image alpha (6 draws)   [user decision at Checkpoint A: option B]
  Not adopted (Phases 3, 4 and E42 failed their gates): Matern-3/2/5/2 Kalman, scale-split model, IAAFT.

    python final_v3.py build      -> outputs/final/final_v3/predictions_<ds>.npz (+ final_v3_params.json)
    python final_v3.py server     -> one server check, logs/validation/final_v3_server.json, table vs final_v2 (E25)
    python final_v3.py lockbox    -> ONE local pass on the 34 lockbox images, logs/validation/final_v3_lockbox.md
"""
import json
import os
import sys

import numpy as np

import harness as H
import common as C
import run_queue as Q
from e12_router import fuse

DS = ["afm_height", "pfm_amplitude", "topography", "kpfm", "stem"]
SRC = {ds: ("e32" if ds == "stem" else "e36") for ds in DS}
OUT = os.path.join(C.DEFAULT_OUT_DIR, "final", "final_v3")
LOCK = set(json.load(open(os.path.join(H.LOG_DIR, "lockbox.json")))["ids"])
MET = ["nrmse", "nmae", "psnr", "ssim", "pearson", "crps", "calib_error", "coverage_90", "unc_err_corr"]


def build():
    params = {}
    for ds in DS:
        exp = SRC[ds]
        if not Q.done(exp, ds):                       # recompute the unit if the queue output is missing
            preds, info = Q.UNITS[exp](ds)
        else:
            z = np.load(os.path.join(Q.QDIR, exp, f"{ds}.npz"))
            ids = sorted({k.split("__")[0] for k in z.files})
            preds = {i: {"mean": z[f"{i}__mean"], "std": z[f"{i}__std"]} for i in ids}
            info = json.load(open(os.path.join(Q.QDIR, exp, f"{ds}_scores.json")))["info"]
        S = {s.id: s for s in H.samples(ds)}
        assert set(preds) == set(S), ds
        for i, p in preds.items():
            m = S[i].mask
            assert np.isfinite(p["mean"][m]).all() and (p["std"][m] > 0).all(), i
        C.save_predictions(preds, os.path.join(OUT, f"predictions_{ds}.npz"))
        params[ds] = {"source": exp, "per_image": info}
    C.save_json(params, os.path.join(OUT, "final_v3_params.json"))


def server():
    v2 = json.load(open(os.path.join(H.LOG_DIR, "e25_server.json")))
    res = {}
    for ds in DS:
        preds = C.load_predictions(os.path.join(OUT, f"predictions_{ds}.npz"))
        r = C.server_check(preds, ds, maps_per_group=0, method="final_v3", tag="final_v3")
        res[ds] = {k: v for k, v in r.items() if k != "maps"}
    C.save_json(res, os.path.join(H.LOG_DIR, "final_v3_server.json"))
    keys = [m for m in MET if m in res[DS[0]]["overall"]]
    L = ["| dataset | " + " | ".join(f"{m} v2 → v3" for m in keys) + " |", "|---|" + "---|" * len(keys)]
    for ds in DS + ["mean"]:
        a = {m: np.mean([v2[d][m] for d in DS]) for m in keys} if ds == "mean" else v2[ds]
        b = {m: np.mean([res[d]["overall"][m] for d in DS]) for m in keys} if ds == "mean" else res[ds]["overall"]
        L.append(f"| {ds} | " + " | ".join(f"{a[m]:.4f} → {b[m]:.4f}" for m in keys) + " |")
    txt = "\n".join(L)
    print(txt)
    open(os.path.join(H.LOG_DIR, "final_v3_server.md"), "w").write(txt)


# ----------------------------------------------------------------------------- lockbox
def _sqrt6():
    f, hz = Q.recs6("stem")
    g = H.load(os.path.join(H.CACHE, "gp_sqrt", "stem_d2_s0.npz")) + H.load(os.path.join(H.CACHE, "gp_sqrt", "stem_d4_s1.npz"))
    k = H.load(os.path.join(H.CACHE, "kalman_sqrt", "stem_d2_s0.npz")) + H.load(os.path.join(H.CACHE, "kalman_sqrt", "stem_d4_s1.npz"))
    for lst in (g, k):
        for r, (s, d, h) in zip(lst, hz):
            assert r["id"] == s.id
            r["draw"] = d
    return fuse(g, k), hz


def _calib_set(r, recs, pool):
    """the image's OTHER draws (different hide); none (cutoff: one possible hide) -> same kind, other images of the
    dataset (calibration data only, no selection); none -> the image's own draws (as the submitted E36/E32 units)."""
    own = [q for q in recs if q["id"] == r["id"] and q["draw"] != r["draw"]
           and not (q["y"].size == r["y"].size and np.array_equal(q["y"], r["y"]))]
    return (own or [q for q in pool if q["kind"] == r["kind"] and q["id"] != r["id"] and q["draw"] < 10]
            or [q for q in recs if q["id"] == r["id"]])


def lockbox():
    """Targets: the 2 seed-0 hide draws of each lockbox image. Each arm calibrates on the image's other (up to 5) draws,
    as the submitted predictions do on all 6. v2 arm: final_v2 (fused, alpha). v3 arm: final_v3 recipe."""
    A, B, rows = [], [], []
    for ds in DS:
        f2, hz = Q.recs6(ds)
        f2 = Q.add_activity(f2, hz)
        f3 = _sqrt6()[0] if ds == "stem" else f2
        lk2 = [r for r in f2 if r["id"] in LOCK]
        lk3 = [r for r in f3 if r["id"] in LOCK]
        a_ds, b_ds = [], []
        for r2, r3 in zip(lk2, lk3):
            if r2["draw"] >= 10:
                continue
            own2 = _calib_set(r2, lk2, f2)
            a_ds.append(r2 | {"sd": r2["sd"] * Q.fit_scale(own2)})
            if ds == "stem":
                own3 = _calib_set(r3, lk3, f3)
                b_ds.append(r3 | {"sd": r3["sd"] * Q.fit_scale(own3)})
            else:
                gm = Q.choose_gamma(own2)
                b_ds.append(r2 | {"sd": r2["sd"] * Q.fit_scale(own2, gm) * (1 + gm * r2["a"])})
        if not a_ds:
            continue
        A += a_ds; B += b_ds
        r, _ = H.compare(a_ds, b_ds)
        n = len({q["id"] for q in a_ds})
        f = lambda m: f"{r[m][0]:.4f} → {r[m][1]:.4f} ({r[m][2]:+.4f} [{r[m][3]:+.4f}, {r[m][4]:+.4f}])"
        rows.append(f"| {ds} ({n}) | {f('nrmse')} | {f('crps')} | {f('calib_error')} | {f('|cov90-0.9|')} | {f('unc_err_corr')} |")
    r, pk = H.compare(A, B)
    txt = ("final_v3 lockbox pass (34 lockbox images, never used for selection; 2 target hides per image, each arm calibrated on "
           "the image's other hide draws).\n\n| dataset (images) | NRMSE v2 → v3 | CRPS | CalErr | \\|Cov90−0.9\\| | UncErr r |\n"
           "|---|---|---|---|---|---|\n" + "\n".join(rows) + "\n\n#### ALL\n\n" + H.fmt_compare(r, "final_v2", "final_v3"))
    print(txt)
    open(os.path.join(H.LOG_DIR, "final_v3_lockbox.md"), "w").write(txt)


if __name__ == "__main__":
    {"build": build, "server": server, "lockbox": lockbox}[sys.argv[1]]()
