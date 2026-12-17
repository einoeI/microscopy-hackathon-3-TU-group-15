"""
Cutoff lab: experiments on the cutoff (outpainting) problem, run on PSEUDO-CUTOFFS of all 122 images.

Every cutoff in the challenge hides the bottom 77 rows (30 %). A pseudo-cutoff reproduces that geometry inside
the visible part of any image:  context = visible pixels in rows 0..101, target = visible pixels in rows 102..178
(depth 1..77) -> 122 test cases instead of 18. Everything fitted per image uses only rows 0..101:
    inner blocks for per-image calibration:  (i) rows 0..57 -> 58..101 (bottom, depth 1..44)
                                             (ii) rows 44..101 -> 0..43 (top edge; GP and Kalman are time-reversible)
Experts: the GP (gp_v1 hyperparameters, tiled) and the OU Kalman smoother (phi by likelihood on the context),
fused exactly as in final_v2.

Subcommands
  predict    compute and cache expert predictions for the main task and the inner blocks
  diagnose   (proposal 1) predictable fraction along the slow axis vs the per-image cutoff Pearson deep in the band
  calibrate  (proposal 5) depth-dependent std scale and fade to the image's own value distribution, vs the current
             constant per-image scale; paired bootstrap over images
"""
import json
import math
import os
import sys
from multiprocessing import Pool

import numpy as np
import torch

import harness as H
import common as C
from kalman import kalman_rows, FixedHyper
from e12_router import fuse

OUT = os.path.join(H.LOG_DIR, "cutoff_lab")
CACHE = os.path.join(H.CACHE, "cutoff_lab")
FH = FixedHyper(os.path.join(H.LOG_DIR, "gp_hyper_v1.json"))
LY = (1, 2, 4, 8, 16, 32, 64, 128)
T0, T1 = 102, 179                         # main target rows [T0, T1)
TASKS = {"main": ((0, T0), (T0, T1)), "inner_bottom": ((0, 58), (58, T0)), "inner_top": ((44, T0), (0, 44))}
ALL = [(ds, i) for ds in C.DATASETS for i in range(len(H.samples(ds)))]
DEPTH_BINS = [(1, 5), (6, 10), (11, 20), (21, 40), (41, 77)]


def rows_mask(shape, a, b):
    m = np.zeros(shape, bool)
    m[a:b] = True
    return m


def task_masks(s, task):
    (c0, c1), (t0, t1) = TASKS[task]
    vis = ~s.mask
    return vis & rows_mask(s.mask.shape, c0, c1), vis & rows_mask(s.mask.shape, t0, t1), (t0, t1), (c0, c1)


def depth_of(rows, task):
    (c0, c1), (t0, t1) = TASKS[task]
    return rows - (c1 - 1) if t0 >= c1 else c0 - rows        # distance in rows from the last context row


# ---------------------------------------------------------------------------- predict
def kwork(j):
    torch.set_num_threads(1)
    ds, i = ALL[j]
    s = H.samples(ds)[i]
    z = np.nan_to_num(s.z)
    hp = FH.hyper(s, z)
    sf2 = hp.sf2 + hp.sc2
    out = {}
    for task in TASKS:
        ctx, tgt, *_ = task_masks(s, task)
        if tgt.sum() == 0 or ctx.sum() < 50:
            continue
        mean = float(z[ctx].mean())
        phi = max((math.exp(-1.0 / l) for l in LY),
                  key=lambda p: kalman_rows(z, ctx, p, sf2, hp.lx, hp.sn2, mean, "cpu", smooth=False)[2])
        mu, sd, _ = kalman_rows(z, ctx, phi, sf2, hp.lx, hp.sn2, mean, "cpu")
        out[task] = (mu[tgt], sd[tgt], phi)
    return s.id, out


def predict():
    os.makedirs(CACHE, exist_ok=True)
    with Pool(36) as p:
        K = dict(p.map(kwork, range(len(ALL)), chunksize=1))
    gp = H.GP()
    gp.hyper = lambda s, z: FH.hyper(s, z)
    arr = {}
    for ds, i in ALL:
        s = H.samples(ds)[i]
        z = np.nan_to_num(s.z)
        hp = FH.hyper(s, z)
        for task in TASKS:
            if task not in K[s.id]:
                continue
            ctx, tgt, *_ = task_masks(s, task)
            mg, sg = gp(s, z, ctx, tgt)
            mk, sk, phi = K[s.id][task]
            r, c = np.nonzero(tgt)
            key = f"{s.id}__{task}"
            arr[key + "__y"] = z[tgt]
            arr[key + "__rows"] = r
            arr[key + "__gp_mu"], arr[key + "__gp_sd"] = mg[tgt], np.maximum(sg[tgt], 1e-9)
            arr[key + "__km_mu"], arr[key + "__km_sd"] = mk, np.maximum(sk, 1e-9)
            arr[key + "__info"] = np.array([phi, hp.sf2 + hp.sc2 + hp.sn2, z[ctx].mean(), z[ctx].var(), s.vis_range_z])
        print(ds, i, flush=True) if i == 0 else None
    np.savez_compressed(os.path.join(CACHE, "pseudo_cutoff.npz"), **arr)
    print("cached", len(arr) // 9, "tasks")


def load():
    Z = np.load(os.path.join(CACHE, "pseudo_cutoff.npz"))
    T = {}
    for k in Z.files:
        sid, task, field = k.split("__")
        T.setdefault((sid, task), {})[field] = Z[k]
    out = {}
    for (sid, task), d in T.items():
        f = fuse([dict(id=sid, draw=0, mu=d["gp_mu"], sd=d["gp_sd"])], [dict(id=sid, draw=0, mu=d["km_mu"], sd=d["km_sd"])])[0]
        phi, prior_var, emp_mean, emp_var, R = d["info"]
        out[(sid, task)] = dict(id=sid, ds=sid.rsplit("_", 1)[0], task=task, y=d["y"], mu=f["mu"], sd=f["sd"],
                                km_sd=d["km_sd"], depth=depth_of(d["rows"], task), phi=phi, prior_var=prior_var,
                                emp_mean=emp_mean, emp_var=emp_var, R=R, gp_mu=d["gp_mu"], km_mu=d["km_mu"])
    return out


# ---------------------------------------------------------------------------- diagnose (proposal 1)
def predictability(z, ctx_rows=(0, T0)):
    """From the context rows only. Columns are series along the slow axis.
    acf_far   : mean |autocorrelation| at lags 20..60 (memory that survives deep into the band)
    periodic  : share of slow-axis variance in the 3 strongest non-DC periodogram bins (sharp peaks = oscillations)
    trend     : share of variance explained by a linear trend along the slow axis per column"""
    x = z[ctx_rows[0]:ctx_rows[1]]
    x = x - x.mean(0, keepdims=True)
    v = (x ** 2).mean()
    n = x.shape[0]
    acf = [abs(float((x[l:] * x[:-l]).mean() / v)) for l in range(20, min(61, n - 10))]
    P = np.abs(np.fft.rfft(x, axis=0)) ** 2
    P = P[1:].mean(1)
    periodic = float(np.sort(P)[-3:].sum() / P.sum())
    t = np.arange(n) - (n - 1) / 2
    b = (t[:, None] * x).sum(0) / (t ** 2).sum()
    trend = float(((b[None] * t[:, None]) ** 2).mean() / v)
    return float(np.mean(acf)), periodic, trend


def pearson(a, b):
    a, b = a - a.mean(), b - b.mean()
    d = math.sqrt((a * a).sum() * (b * b).sum())
    return float((a * b).sum() / d) if d > 0 else 0.0


def diagnose():
    from scipy.stats import spearmanr
    L = load()
    rows = []
    for ds, i in ALL:
        s = H.samples(ds)[i]
        r = L.get((s.id, "main"))
        if r is None:
            continue
        z = np.where(~s.mask, np.nan_to_num(s.z), np.nan)
        zc = np.where(np.isnan(z), np.nanmean(z[:T0]), z)
        acf, per, tr = predictability(zc)
        deep = r["depth"] > 20
        rows.append(dict(id=s.id, ds=ds, kind=s.kind, acf_far=acf, periodic=per, trend=tr,
                         pearson_deep=pearson(r["y"][deep], r["mu"][deep]),
                         pearson_near=pearson(r["y"][~deep], r["mu"][~deep]),
                         skill_deep=1 - float(((r["y"] - r["mu"])[deep] ** 2).mean() / ((r["y"][deep] - r["emp_mean"]) ** 2).mean())))
    import pandas as pd
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(OUT, "diagnose_rows.csv"), index=False)
    lines = ["Pseudo-cutoffs on all images (context rows 0-101, target 102-178). 'deep' = depth > 20 rows.",
             "skill_deep = 1 - MSE(fill) / MSE(context mean): > 0 means the fill beats a flat mean deep in the band.\n",
             "| dataset | n | median Pearson near (≤20) | median Pearson deep | median skill deep | images with skill deep > 0.1 | median acf_far | median periodic | median trend |",
             "|---|---|---|---|---|---|---|---|---|"]
    for ds, g in list(df.groupby("ds")) + [("ALL", df)]:
        lines.append(f"| {ds} | {len(g)} | {g.pearson_near.median():.2f} | {g.pearson_deep.median():.2f} | {g.skill_deep.median():+.3f} | "
                     f"{(g.skill_deep > 0.1).mean():.0%} | {g.acf_far.median():.2f} | {g.periodic.median():.2f} | {g.trend.median():.2f} |")
    lines.append("\nSpearman correlation of each predictability measure (context only) with the realised deep-band skill / Pearson:")
    for m in ("acf_far", "periodic", "trend"):
        r1, p1 = spearmanr(df[m], df.skill_deep)
        r2, p2 = spearmanr(df[m], df.pearson_deep)
        lines.append(f"- {m}: vs skill_deep rho = {r1:+.2f} (p = {p1:.1e}), vs pearson_deep rho = {r2:+.2f} (p = {p2:.1e})")
    txt = "\n".join(lines)
    print(txt)
    open(os.path.join(OUT, "diagnose.md"), "w").write(txt)


# ---------------------------------------------------------------------------- calibrate (proposal 5)
def metrics(y, mu, sd, R):
    return C.image_metrics(y, mu, sd, R)


def fade(r):
    """Proposal 5b, Gaussian (moment) version: blend toward the image's own value distribution with depth.
    w = Kalman posterior variance / prior variance (0 at the edge, -> 1 deep)."""
    w = np.clip(r["km_sd"] ** 2 / r["prior_var"], 0, 1)
    mu = (1 - w) * r["mu"] + w * r["emp_mean"]
    # moment-matched mixture of the model Gaussian and the image value distribution (mean, variance)
    var = (1 - w) * (r["sd"] ** 2 + (r["mu"] - mu) ** 2) + w * (r["emp_var"] + (r["emp_mean"] - mu) ** 2)
    return mu, np.sqrt(var)


def bin_of(depth):
    b = np.zeros(depth.shape, int)
    for k, (lo, hi) in enumerate(DEPTH_BINS):
        b[(depth >= lo) & (depth <= hi)] = k
    return b


def calibrate():
    L = load()
    ids = [sid for (sid, task) in L if task == "main"]
    ds_of = {sid: sid.rsplit("_", 1)[0] for sid in ids}
    variants = {}

    def az(r, mu, sd):
        return np.abs(r["y"] - mu) / sd

    # base predictions for each task: plain fuse and faded fuse
    base = {"fuse": lambda r: (r["mu"], r["sd"]), "fade": fade}
    for bname, fn in base.items():
        P = {k: fn(r) for k, r in L.items()}
        # per-image constant scale from the inner blocks (rows 0..101 only)
        a_img = {}
        for sid in ids:
            zs = [az(L[(sid, t)], *P[(sid, t)]) for t in ("inner_bottom", "inner_top") if (sid, t) in L]
            a_img[sid] = C.fit_std_scale(np.concatenate(zs)) if zs else 1.0
        # pooled depth shape from OTHER images' main tasks (same dataset), relative to their overall scale
        shape = {}
        for sid in ids:
            others = [o for o in ids if o != sid and ds_of[o] == ds_of[sid]]
            zall = np.concatenate([az(L[(o, "main")], *P[(o, "main")]) for o in others])
            ball = np.concatenate([bin_of(L[(o, "main")]["depth"]) for o in others])
            sub = np.random.default_rng(0).choice(zall.size, min(zall.size, 60000), replace=False)   # speed: 60k pooled pixels
            zall, ball = zall[sub], ball[sub]
            a_all = C.fit_std_scale(zall)
            shape[sid] = np.array([C.fit_std_scale(zall[ball == k]) / a_all if (ball == k).sum() > 50 else 1.0
                                   for k in range(len(DEPTH_BINS))])
        for sid in ids:
            r = L[(sid, "main")]
            mu, sd = P[(sid, "main")]
            b = bin_of(r["depth"])
            variants.setdefault(f"{bname} raw", {})[sid] = (mu, sd)
            variants.setdefault(f"{bname} × per-image α (inner blocks)", {})[sid] = (mu, sd * a_img[sid])
            variants.setdefault(f"{bname} × per-image α × pooled depth shape", {})[sid] = (mu, sd * a_img[sid] * shape[sid][b])
    ref = "fuse × per-image α (inner blocks)"
    M = {v: {sid: metrics(L[(sid, "main")]["y"], mu, sd, L[(sid, "main")]["R"]) for sid, (mu, sd) in P.items()}
         for v, P in variants.items()}
    mets = ("nrmse", "crps", "pearson", "calib_error", "coverage_90", "unc_err_corr")
    rng = np.random.default_rng(0)

    def agg(Mv, sel):          # mean per dataset, then over datasets (server style)
        return {m: float(np.mean([np.mean([Mv[s][m] for s in sel if ds_of[s] == d]) for d in C.DATASETS
                                  if any(ds_of[s] == d for s in sel)])) for m in mets}

    def boot(v, m, n=2000):
        diffs = []
        groups = {d: [s for s in ids if ds_of[s] == d] for d in C.DATASETS}
        for _ in range(n):
            sel = [s for d, g in groups.items() for s in rng.choice(g, len(g))]
            a, b = agg(M[ref], sel)[m], agg(M[v], sel)[m]
            diffs.append(abs(b - .9) - abs(a - .9) if m == "coverage_90" else b - a)
        return np.percentile(diffs, [2.5, 97.5])

    lines = ["Pseudo-cutoffs, 122 images; per-image α fitted on inner blocks of rows 0-101 only; depth shape pooled over the "
             "OTHER images of the dataset. Server-style aggregation. Δ vs '" + ref + "' with 95 % bootstrap CI (Cov90: Δ|cov−0.9|).\n",
             "| variant | NRMSE | CRPS | Pearson | CalErr | Cov90 | UncErr r | ΔCRPS [CI] | ΔCalErr [CI] |", "|---|---|---|---|---|---|---|---|---|"]
    for v in variants:
        o = agg(M[v], ids)
        cr = boot(v, "crps", 500) if v != ref else (0, 0)
        ce = boot(v, "calib_error", 500) if v != ref else (0, 0)
        oref = agg(M[ref], ids)
        lines.append(f"| {v} | {o['nrmse']:.4f} | {o['crps']:.4f} | {o['pearson']:.3f} | {o['calib_error']:.4f} | {o['coverage_90']:.3f} | "
                     f"{o['unc_err_corr']:.3f} | {o['crps'] - oref['crps']:+.4f} [{cr[0]:+.4f}, {cr[1]:+.4f}] | "
                     f"{o['calib_error'] - oref['calib_error']:+.4f} [{ce[0]:+.4f}, {ce[1]:+.4f}] |")
    # coverage by depth for the reference and the best variants
    lines.append("\nCov90 by depth bin (all images pooled):\n\n| variant | " + " | ".join(f"{a}-{b}" for a, b in DEPTH_BINS) + " |")
    lines.append("|---|" + "---|" * len(DEPTH_BINS))
    for v in variants:
        cov = []
        for k in range(len(DEPTH_BINS)):
            hit = np.concatenate([(np.abs(L[(s, 'main')]["y"] - variants[v][s][0]) <= 1.645 * variants[v][s][1])[bin_of(L[(s, 'main')]["depth"]) == k] for s in ids])
            cov.append(hit.mean())
        lines.append(f"| {v} | " + " | ".join(f"{c:.3f}" for c in cov) + " |")
    txt = "\n".join(lines)
    print(txt)
    open(os.path.join(OUT, "calibrate.md"), "w").write(txt)


if __name__ == "__main__":
    os.makedirs(OUT, exist_ok=True)
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    if cmd in ("predict", "all") and not (cmd == "all" and os.path.exists(os.path.join(CACHE, "pseudo_cutoff.npz"))):
        predict()
    if cmd in ("diagnose", "all"):
        diagnose()
    if cmd in ("calibrate", "all"):
        calibrate()
