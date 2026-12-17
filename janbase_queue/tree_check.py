#!/usr/bin/env python3
"""Tree-model test on cached v3.1 results (SELECT images only, offline; nothing in the model is changed).

Question: can a model trained across images on ground truth improve v3.1, either by correcting its mean (serial
residual model) or by reshaping its std? If gradient-boosted trees with honest cross-validation cannot, a CNN
trained on the same 98 images is unlikely to.

Stage 1 (per case, parallel): per-pixel features for the holdout pixels (context = visible pixels) and for the
cached self-calibration hides (context = visible minus the hide), all computable without ground truth:
  dataset, mask kind, v3.1 mean, log v3.1 raw std, GP-Kalman difference (raw and / std), distance to the nearest
  visible pixel (euclidean, vertical only, horizontal only, in correlation lengths), log activity, row / column
  position, local visible std and mean offset (15x15), ly, lx, missing fraction.
Stage 2: 5 folds by image group (AFM/PFM images with the same number together), LightGBM, fixed parameters.
  mean model:  truth - v3.1 mean                              -> corrected mean
  std model:   |truth - v3.1 mean| / raw std                  -> std shape
Variants, scored per case with harness.score_row on the holdout pixels:
  base   v3.1 (self-calibrated std, alpha + gamma)
  A0     control: raw std x per-image alpha (gamma 0)
  M      corrected mean, v3.1 std
  Sg     tree std, global (trained scale, no self-calibration)
  Ss     tree std shape x per-image alpha fitted on the hides (self-calibration keeps the scale)
  MSs    corrected mean + tree shape x per-image alpha (alpha fitted with corrected hide means)
Writes runs/tree_check/rows_<variant>.csv (adaptive_queue CSV contract) and a summary.
"""
import json
import os
import sys
import time
import zlib
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import ndimage

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import harness as H  # noqa: E402
from examples import janbase_core as K  # noqa: E402

OUT = HERE.parent / "runs" / "tree_check"
FEAT = OUT / "feat"
BASE = json.loads((HERE / "base.json").read_text())
DS = ["afm_height", "kpfm", "pfm_amplitude", "stem", "topography"]
KINDS = ["blobs", "cutoff", "dropped_pixels", "lakes", "random_lines", "scan_lines"]
NAMES = ["ds", "kind", "mu", "log_sd", "dAB", "dAB_rel", "d_e", "d_v", "d_h", "zd", "act", "row", "col",
         "loc_std", "mu_off", "ly", "lx", "miss"]
N_TRAIN_PX = 3000
SEED = 0


def feats(z, vis, idx, mu, sd, muA, muB, ly, lx, ds, kind):
    Hh, W = z.shape
    big = 1e4
    inv = ~vis
    d_e = ndimage.distance_transform_edt(inv).ravel()[idx]
    d_v = np.minimum(ndimage.distance_transform_edt(inv, sampling=(1.0, big)).ravel()[idx], 1000)
    d_h = np.minimum(ndimage.distance_transform_edt(inv, sampling=(big, 1.0)).ravel()[idx], 1000)
    zd = ndimage.distance_transform_edt(inv, sampling=(1.0 / ly, 1.0 / lx)).ravel()[idx]
    act = np.nan_to_num(K.activity(z, vis), nan=0.0).ravel()[idx]
    n = ndimage.uniform_filter(vis.astype(float), 15)
    m1 = ndimage.uniform_filter(np.where(vis, z, 0.0), 15) / np.maximum(n, 1e-9)
    m2 = ndimage.uniform_filter(np.where(vis, z * z, 0.0), 15) / np.maximum(n, 1e-9)
    ok = (n * 225 >= 5).ravel()[idx]
    loc_std = np.where(ok, np.sqrt(np.clip(m2 - m1 ** 2, 0, None)).ravel()[idx], np.nan)
    loc_mean = np.where(ok, m1.ravel()[idx], np.nan)
    r, c = np.divmod(idx, W)
    sd = np.maximum(sd, 1e-9)
    F = np.stack([np.full(idx.size, DS.index(ds)), np.full(idx.size, KINDS.index(kind)), mu, np.log(sd), muA - muB,
                  np.abs(muA - muB) / sd, np.log1p(d_e), np.log1p(d_v), np.log1p(d_h), zd, np.log1p(act),
                  r / Hh, c / W, loc_std, mu - loc_mean, np.full(idx.size, ly), np.full(idx.size, lx),
                  np.full(idx.size, inv.mean())], 1)
    return F.astype(np.float32)


def stage1(c):
    path = FEAT / (c.case_id.replace("/", "__") + ".npz")
    if path.exists():
        return c.case_id
    P = H.get_parts(c, BASE)
    mask = P["mask"].astype(bool)
    z = P["z"].astype(np.float64)
    ly, lx = float(P["ly"]), float(P["lx"])
    idx = np.flatnonzero(c.holdout)
    y = (np.asarray(c.truth, np.float64).ravel()[idx] - float(P["center"])) / float(P["scale"])
    tm, ts, ta, tb = (P[f"t_{k}"].ravel()[idx] for k in ("mu", "sd", "muA", "muB"))
    rec = dict(t_idx=idx, t_y=y, t_mu=tm, t_sd=np.maximum(ts, 1e-9),
               t_F=feats(z, ~mask, idx, tm, ts, ta, tb, ly, lx, c.dataset, c.mask_kind))
    hides = H.hide_records(P, c, False)
    for j, q in enumerate(hides):
        hidx = P[f"h{j}_idx"]
        h = np.zeros(mask.size, bool)
        h[hidx] = True
        ctx = ~mask & ~h.reshape(mask.shape)
        rec[f"h{j}_y"], rec[f"h{j}_mu"], rec[f"h{j}_sd"], rec[f"h{j}_a"] = q["y"], q["mu"], q["sd"], q["a"]
        rec[f"h{j}_F"] = feats(z, ctx, hidx, P[f"h{j}_mu"], P[f"h{j}_sd"], P[f"h{j}_muA"], P[f"h{j}_muB"],
                               ly, lx, c.dataset, c.mask_kind)
    rec["n_h"] = len(hides)
    tmp = path.with_suffix(".tmp.npz")
    np.savez(tmp, **rec)
    os.replace(tmp, path)
    return c.case_id


def group_of(image_id):
    ds, num = image_id.rsplit("_", 1)
    return f"afmpfm_{num}" if ds in ("afm_height", "pfm_amplitude") else image_id


def load(c):
    with np.load(FEAT / (c.case_id.replace("/", "__") + ".npz")) as f:
        return {k: f[k] for k in f.files}


def main():
    import lightgbm as lgb
    import multiprocessing as mp
    FEAT.mkdir(parents=True, exist_ok=True)
    sel = [tuple(x) for x in json.loads((HERE / "split.json").read_text())["select"]]
    cases = H.load_cases([i for i, _ in sel])
    t0 = time.time()
    todo = [c for c in cases if not (FEAT / (c.case_id.replace("/", "__") + ".npz")).exists()]
    if todo:
        with mp.get_context("spawn").Pool(int(os.environ.get("TREE_WORKERS", "12"))) as pool:
            for i, cid in enumerate(pool.imap_unordered(stage1, todo, chunksize=2)):
                if (i + 1) % 50 == 0:
                    print(f"  features {i + 1}/{len(todo)} {time.time() - t0:.0f}s", flush=True)
    D = {c.case_id: load(c) for c in cases}
    print(f"features ready {time.time() - t0:.0f}s", flush=True)

    groups = sorted({group_of(c.image_id) for c in cases})
    rng = np.random.default_rng(SEED)
    fold_of_group = {g: k % 5 for k, g in enumerate(rng.permutation(groups))}
    fold = {c.case_id: fold_of_group[group_of(c.image_id)] for c in cases}
    params = dict(objective="regression", learning_rate=0.05, num_leaves=63, min_data_in_leaf=200,
                  feature_fraction=0.8, bagging_fraction=0.8, bagging_freq=1, lambda_l2=1.0, verbose=-1,
                  num_threads=int(os.environ.get("TREE_THREADS", "16")), seed=SEED)
    pred = {}
    imp = []
    for k in range(5):
        tr = [c for c in cases if fold[c.case_id] != k]
        X, ym, ys = [], [], []
        for c in tr:
            d = D[c.case_id]
            s = np.random.default_rng(zlib.crc32(c.case_id.encode())).choice(d["t_y"].size, min(N_TRAIN_PX, d["t_y"].size), replace=False)
            X.append(d["t_F"][s]); e = d["t_y"][s] - d["t_mu"][s]
            ym.append(e); ys.append(np.abs(e) / d["t_sd"][s])
        X = np.concatenate(X); ym = np.concatenate(ym); ys = np.concatenate(ys)
        cat = [0, 1]
        mm = lgb.train(params, lgb.Dataset(X, ym, feature_name=NAMES, categorical_feature=cat), 400)
        ms = lgb.train(params, lgb.Dataset(X, ys, feature_name=NAMES, categorical_feature=cat), 400)
        imp.append(pd.DataFrame({"feature": NAMES, "mean_gain": mm.feature_importance("gain"),
                                 "std_gain": ms.feature_importance("gain"), "fold": k}))
        for c in cases:
            if fold[c.case_id] != k:
                continue
            d = D[c.case_id]
            p = dict(t_dm=mm.predict(d["t_F"]), t_r=np.maximum(ms.predict(d["t_F"]), 0.05))
            for j in range(int(d["n_h"])):
                p[f"h{j}_dm"] = mm.predict(d[f"h{j}_F"])
                p[f"h{j}_r"] = np.maximum(ms.predict(d[f"h{j}_F"]), 0.05)
            pred[c.case_id] = p
        print(f"fold {k}: {len(tr)} train cases, {X.shape[0]} px, {time.time() - t0:.0f}s", flush=True)
    pd.concat(imp).groupby("feature")[["mean_gain", "std_gain"]].mean().sort_values("std_gain", ascending=False) \
        .to_csv(OUT / "feature_importance.csv")

    rows = {v: [] for v in ("base", "A0", "M", "Sg", "Ss", "MSs")}
    k2 = np.sqrt(np.pi / 2)
    for c in cases:
        d, p = D[c.case_id], pred[c.case_id]
        P = H.get_parts(c, BASE)
        sd_b, _, _, _, mu_b = H.calibrate(P, c, BASE)
        idx = d["t_idx"]

        def full(base_arr, vals):
            a = np.array(base_arr, dtype=np.float64, copy=True)
            a.ravel()[idx] = vals
            return a

        nh = int(d["n_h"])

        def alpha(sd_list, mu_list):
            recs = [dict(y=d[f"h{j}_y"], mu=mu_list[j], sd=np.maximum(sd_list[j], 1e-9), a=d[f"h{j}_a"]) for j in range(nh)]
            return K.fit_scale(recs, 0.0) if recs else 1.0

        hmu = [d[f"h{j}_mu"] for j in range(nh)]
        hmu_c = [d[f"h{j}_mu"] + p[f"h{j}_dm"] for j in range(nh)]
        hsd = [d[f"h{j}_sd"] for j in range(nh)]
        hsd_s = [d[f"h{j}_sd"] * p[f"h{j}_r"] for j in range(nh)]
        mu_c = full(mu_b, d["t_mu"] + p["t_dm"])
        sd_shape = d["t_sd"] * p["t_r"]
        a0 = alpha(hsd, hmu)
        a_s = alpha(hsd_s, hmu)
        a_ms = alpha(hsd_s, hmu_c)
        rows["base"].append(H.score_row(c, P, sd_b, mu_b))
        rows["A0"].append(H.score_row(c, P, full(sd_b, a0 * d["t_sd"]), mu_b))
        rows["M"].append(H.score_row(c, P, sd_b, mu_c))
        rows["Sg"].append(H.score_row(c, P, full(sd_b, k2 * sd_shape), mu_b))
        rows["Ss"].append(H.score_row(c, P, full(sd_b, a_s * sd_shape), mu_b))
        rows["MSs"].append(H.score_row(c, P, full(sd_b, a_ms * sd_shape), mu_c))
    for v, r in rows.items():
        pd.DataFrame(r).to_csv(OUT / f"rows_{v}.csv", index=False)
    print(f"done {time.time() - t0:.0f}s", flush=True)


if __name__ == "__main__":
    main()
