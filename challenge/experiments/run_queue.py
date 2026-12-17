"""
Restart-proof experiment queue (final_v2 -> final_v3).

Work is split into units (experiment, dataset). Each finished unit writes, atomically,
    outputs/queue/<exp>/<dataset>.npz            test predictions (mean, std) in original units
    outputs/queue/<exp>/<dataset>_scores.json    server scores (overall + by mask kind) and unit info
and is skipped on the next call. One call processes pending units until a time budget is spent, then exits, so a session
restart loses at most the unit in progress.

    python run_queue.py <exp> [--budget SECONDS] [--only ds1,ds2]      exp in: e36, v2, e32, e32e36
    python run_queue.py status

Experiments (Phases 1-2 of the final_v3 plan):
  v2      final_v2 predictions re-scored (reference for the ablation; identical files)
  e36     final_v2 mean, std x alpha x (1 + gamma a(x,y)); gamma, alpha per image on its 6 cached hide draws
  e32     STEM only: GP and Kalman on sqrt(x), exact moment back-transform, fused, per-image alpha on 6 draws
  e32e36  STEM only: e32 + the e36 activity modulation
"""
import json
import os
import sys
import time

import numpy as np

import harness as H
import common as C

DATASETS = ["kpfm", "stem", "afm_height", "pfm_amplitude", "topography"]     # smallest first
ONLY = {"e32": ["stem"], "e32e36": ["stem"]}
QDIR = os.path.join(C.DEFAULT_OUT_DIR, "queue")


# ---------------------------------------------------------------------------- atomic io
def _atomic(path, writer):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    tmp = path + ".tmp"
    writer(tmp)
    os.replace(tmp, path)


def save_unit(exp, ds, preds, scores, info):
    def w_npz(tmp):
        with open(tmp, "wb") as fh:
            np.savez_compressed(fh, **{f"{k}__{f}": v[f].astype(np.float32) for k, v in preds.items() for f in ("mean", "std")})
    _atomic(os.path.join(QDIR, exp, f"{ds}.npz"), w_npz)
    _atomic(os.path.join(QDIR, exp, f"{ds}_scores.json"),
            lambda tmp: json.dump({"scores": scores, "info": info}, open(tmp, "w"), indent=1, default=float))


def done(exp, ds):
    return os.path.exists(os.path.join(QDIR, exp, f"{ds}_scores.json"))


def server(preds, ds, tag):
    res = C.server_check(preds, ds, maps_per_group=0, method=tag, tag=tag)
    return {k: v for k, v in res.items() if k != "maps"}


# ---------------------------------------------------------------------------- shared pieces
def recs6(ds, prefix=""):
    """fused hide records for the 6 cached draws (seed 0 x2, seed 1 x4), with hide masks."""
    from e12_router import fuse
    g = H.load(os.path.join(H.CACHE, prefix + "gp", f"{ds}_d2_s0.npz")) + H.load(os.path.join(H.CACHE, prefix + "gp", f"{ds}_d4_s1.npz"))
    k = H.load(os.path.join(H.CACHE, prefix + "kalman", f"{ds}_d2_s0.npz")) + H.load(os.path.join(H.CACHE, prefix + "kalman", f"{ds}_d4_s1.npz"))
    hz = H.hides(ds, 2) + [(s, d + 10, h) for s, d, h in H.hides(ds, 4, seed=1)]
    assert len(g) == len(k) == len(hz)
    for lst in (g, k):
        for r, (s, d, h) in zip(lst, hz):
            assert r["id"] == s.id
            r["draw"] = d
    return fuse(g, k), hz


def add_activity(f, hz):
    from e36_activity_std import activity
    for r, (s, d, h) in zip(f, hz):
        r["a"] = activity(np.nan_to_num(s.z), ~s.mask & ~h)[h]
    return f


def fit_scale(own, gamma=0.0):
    zs = np.concatenate([np.abs(q["y"] - q["mu"]) / (q["sd"] * (1 + gamma * q.get("a", 0))) for q in own])
    if zs.size > 8000:
        zs = np.random.default_rng(0).choice(zs, 8000, replace=False)
    return C.fit_std_scale(zs)


def choose_gamma(own):
    from e36_activity_std import crps_g, GAMMAS

    def score(gm):
        a = fit_scale(own, gm)
        return np.mean([crps_g(q["y"][:4000], q["mu"][:4000], a * q["sd"][:4000] * (1 + gm * q["a"][:4000])) for q in own])
    return min(GAMMAS, key=score)


def experts_test():
    return np.load(os.path.join(C.DEFAULT_OUT_DIR, "final", "experts", "experts_test.npz"))


# ---------------------------------------------------------------------------- units
def unit_v2(ds):
    P = C.load_predictions(os.path.join(C.DEFAULT_OUT_DIR, "final", "final_v2", f"predictions_{ds}.npz"))
    preds = {k: {"mean": v["mean"].astype(np.float64), "std": v["std"].astype(np.float64)} for k, v in P.items()}
    return preds, {}


def unit_e36(ds, sqrt=False):
    from e12_router import fuse
    from e36_activity_std import activity
    if sqrt:
        f, hz, test = sqrt_bundle(ds)
    else:
        f, hz = recs6(ds)
        E = experts_test()
        test = {}
        for s in H.samples(ds):
            r = fuse([dict(id=s.id, draw=0, mu=E[f"{s.id}__gp_mu"], sd=E[f"{s.id}__gp_sd"])],
                     [dict(id=s.id, draw=0, mu=E[f"{s.id}__km_mu"], sd=E[f"{s.id}__km_sd"])])[0]
            test[s.id] = (r["mu"], r["sd"])
    f = add_activity(f, hz)
    preds, info = {}, {}
    for s in H.samples(ds):
        own = [q for q in f if q["id"] == s.id]
        gm = choose_gamma(own)
        al = fit_scale(own, gm)
        mu, sd = test[s.id]
        a_map = activity(np.nan_to_num(s.z), ~s.mask)
        preds[s.id] = C.to_prediction(s, mu, sd * al * (1 + gm * a_map))
        info[s.id] = {"gamma": gm, "alpha": al}
    return preds, info


# ---- E32: sqrt transform (STEM) ----
def _sqrt_cache_path(name):
    return os.path.join(H.CACHE, name, "stem_d4_s1.npz")


def sqrt_bundle(ds):
    """fused sqrt-model records on 6 draws + fused sqrt-model test predictions (normalised original units)."""
    import dataclasses
    import torch
    from e12_router import fuse
    from e32_stem_sqrt import tsample, back
    from kalman import KalmanRows
    assert ds == "stem"
    gp = H.GP()
    km = KalmanRows(gp, device="cuda")
    # 4 extra draws (seed 1) for the sqrt experts, cached
    if not (os.path.exists(_sqrt_cache_path("gp_sqrt")) and os.path.exists(_sqrt_cache_path("kalman_sqrt"))):
        recs = {"gp_sqrt": [], "kalman_sqrt": []}
        for s, d, h in H.hides("stem", 4, seed=1):
            st = tsample(s)
            zt, z = np.nan_to_num(st.z), np.nan_to_num(s.z)
            ctx = ~s.mask & ~h
            for name, pred in (("gp_sqrt", gp), ("kalman_sqrt", km)):
                mu_t, sd_t = pred(st, zt, ctx, h)
                mu, sd = back(s, st, mu_t, sd_t)
                recs[name].append(dict(id=s.id, kind=s.kind, draw=d, y=z[h], mu=mu[h], sd=np.maximum(sd[h], 1e-9), R=s.vis_range_z))
        for n, r in recs.items():
            H.save(r, _sqrt_cache_path(n))
    f, hz = recs6("stem", prefix="")   # geometry / order of the 6 draws
    g = H.load(os.path.join(H.CACHE, "gp_sqrt", "stem_d2_s0.npz")) + H.load(_sqrt_cache_path("gp_sqrt"))
    k = H.load(os.path.join(H.CACHE, "kalman_sqrt", "stem_d2_s0.npz")) + H.load(_sqrt_cache_path("kalman_sqrt"))
    for lst in (g, k):
        for r, (s, d, h) in zip(lst, hz):
            assert r["id"] == s.id
            r["draw"] = d
    fs = fuse(g, k)
    test = {}
    for s in H.samples("stem"):
        st = tsample(s)
        zt = np.nan_to_num(st.z)
        out = []
        for pred in (gp, km):
            mu_t, sd_t = pred(st, zt, ~s.mask, s.mask)
            mu, sd = back(s, st, mu_t, sd_t)
            out.append(dict(id=s.id, draw=0, mu=mu, sd=np.maximum(sd, 1e-9)))
        r = fuse([out[0]], [out[1]])[0]
        test[s.id] = (r["mu"], r["sd"])
    return fs, hz, test


def unit_e32(ds):
    f, hz, test = sqrt_bundle(ds)
    preds, info = {}, {}
    for s in H.samples(ds):
        al = fit_scale([q for q in f if q["id"] == s.id])
        mu, sd = test[s.id]
        preds[s.id] = C.to_prediction(s, mu, sd * al)
        info[s.id] = {"alpha": al, "min_mean": float(preds[s.id]["mean"][s.mask].min())}
    return preds, info


UNITS = {"v2": unit_v2, "e36": unit_e36, "e32": unit_e32, "e32e36": lambda ds: unit_e36(ds, sqrt=True)}


def status():
    for exp in UNITS:
        dss = ONLY.get(exp, DATASETS)
        print(f"{exp:8s}", " ".join(f"{ds}:{'✓' if done(exp, ds) else '·'}" for ds in dss))


def summary(exp):
    rows = {}
    for ds in ONLY.get(exp, DATASETS):
        if done(exp, ds):
            rows[ds] = json.load(open(os.path.join(QDIR, exp, f"{ds}_scores.json")))["scores"]["overall"]
    return rows


if __name__ == "__main__":
    if sys.argv[1] == "status":
        status()
        sys.exit()
    exp = sys.argv[1]
    budget = float(sys.argv[sys.argv.index("--budget") + 1]) if "--budget" in sys.argv else 480
    t0 = time.time()
    dss = ONLY.get(exp, DATASETS)
    if "--only" in sys.argv:
        dss = [d for d in dss if d in sys.argv[sys.argv.index("--only") + 1].split(",")]
    for ds in dss:
        if done(exp, ds):
            continue
        if time.time() - t0 > budget:
            print("budget spent; rerun to continue")
            break
        t1 = time.time()
        preds, info = UNITS[exp](ds)
        scores = server(preds, ds, f"q_{exp}")
        save_unit(exp, ds, preds, scores, info)
        print(f"[{exp}] {ds} done in {time.time() - t1:.0f}s:",
              {m: round(v, 4) for m, v in scores["overall"].items() if m != "n"}, flush=True)
    status()
