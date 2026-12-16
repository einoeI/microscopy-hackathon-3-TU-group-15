"""
GP-Kalman fusion v3.1 (= final_v3.1), standalone: the whole method in one script (needs only common.py and gp_inpaint.py).
Identical to gp_kalman_fusion_v3.py (final_v3) except on STEM, where expert A is a rotated-anisotropy nearest-neighbour GP
(E45/E46: atomic lattices are tilted against the scan axes; server STEM CRPS 0.0496 -> 0.0481, NRMSE 0.0870 -> 0.0854).
Experiment-pipeline twin: experiments/e46_v31_stem.py (same predictions).

Per image (normalised units z = (x - median) / std of the visible pixels):
  1. hyperparameters: anisotropic Matern-5/2 GP fitted by marginal likelihood on random visible windows (seed 0)
  2. expert A: tiled exact GP (tile 24, margin 12, <= 2500 context pixels, constant local-mean term)
  3. expert B: whole-image Kalman / RTS smoother: Matern-5/2 along each line (GP's lx, sf2 + sc2, sn2), OU from line to
     line, phi = exp(-1/ly) with ly in {1, ..., 128} chosen by the marginal likelihood of the context pixels
  4. fusion: precision-weighted mean; variance 1 / (w_A + w_B) + 1/4 (mu_A - mu_B)^2
  5. STEM: steps 1-3 on sqrt(x) (own hyperparameters), each expert back-transformed exactly (E[x] = m^2 + s^2,
     Var = 4 m^2 s^2 + 2 s^4), then fused in original units. v3.1: on STEM expert A is the rotated nearest-neighbour GP:
     Matern-5/2 with lengths (l1, l2) along axes rotated by theta (ML on visible windows, started at the axis-aligned
     fit), each pixel conditioned on its 32 nearest + 16 strided farther context pixels (no tiles)
  6. std shape (not STEM): sigma = alpha * sigma_fused * (1 + gamma * a(x, y)), a = local std of the observed context
     (9 / 21 / 61 px windows) / its median
  7. self-calibration: 6 hide draws per image shaped like its own mask (seed 0 x 2, seed 1 x 4), predicted exactly as the
     test pixels; gamma in {0, .25, .5, 1, 2} by CRPS, alpha by coverage at 50/80/90/95 % (STEM: alpha only)

In the notebook (inpainting_scan_prediction.ipynb), after `data, manifest = ch.get_data(DATASET)`:
    import gp_kalman_fusion_v3_1 as v3
    predictions = v3.predict(data, manifest, DATASET)      # {image_id: {"mean", "std"}}, the ch.check format
    scores = v3.check(predictions, DATASET)                 # = ch.check + saves scores, error maps, results.csv row
  ~30 s per image on a GPU (much slower on CPU). Results are cached per image in outputs/final/gp_kalman_fusion_v3_1/work/,
  so a second call (or an interrupted one) only computes what is missing; cache=False recomputes everything.

Command line:
    python gp_kalman_fusion_v3_1.py run [--budget SECONDS] [--datasets kpfm,stem]   per-image results, resumable
    python gp_kalman_fusion_v3_1.py assemble                                          -> predictions_<dataset>.npz
    python gp_kalman_fusion_v3_1.py check [--server]                                compare with outputs/final/final_v3_1
Outputs: outputs/final/gp_kalman_fusion_v3_1/ (work/<id>.npz per image, predictions_<dataset>.npz, params.json).
"""
import dataclasses
import json
import math
import os
import sys
import time

import numpy as np
import torch
from scipy.ndimage import uniform_filter
from scipy.stats import norm

import common as C
import gp_inpaint as G

DEV = torch.device("cuda" if torch.cuda.is_available() else "cpu")
OUT = os.path.join(C.DEFAULT_OUT_DIR, "final", "gp_kalman_fusion_v3_1")
REF = os.path.join(C.DEFAULT_OUT_DIR, "final", "final_v3_1")
LY = (1, 2, 4, 8, 16, 32, 64, 128)
GAMMAS = (0.0, 0.25, 0.5, 1.0, 2.0)
HIDES = ((0, 2), (1, 4))          # (seed, n_draws): 6 self-calibration draws per image


# ----------------------------------------------------------------------------- expert B: Kalman / RTS smoother
def matern52_1d(n, l, device):
    x = torch.arange(n, device=device, dtype=torch.float64)
    s = math.sqrt(5.0) * (x[:, None] - x[None, :]).abs() / l
    return (1 + s + s * s / 3) * torch.exp(-s)


@torch.no_grad()
def kalman_rows(z, vis, phi, sf2, lx, sn2, mean=0.0, smooth=True):
    """Rows = time steps, state = one line (W pixels). -> mu, sd (H, W) and the log-likelihood of the visible pixels."""
    H, W = z.shape
    I = torch.eye(W, device=DEV, dtype=torch.float64)
    Kc = sf2 * matern52_1d(W, lx, DEV) + 1e-9 * I
    Q = (1 - phi ** 2) * Kc
    Y, V = torch.tensor(z - mean, device=DEV), torch.tensor(vis, device=DEV)
    m, P = torch.zeros(W, device=DEV, dtype=torch.float64), Kc.clone()
    mf, Pf, mp, Pp, ll = [], [], [], [], 0.0
    for r in range(H):
        if r > 0:
            m, P = phi * m, phi * phi * P + Q
        mp.append(m); Pp.append(P)
        o = torch.nonzero(V[r]).squeeze(1)
        if o.numel():
            L = torch.linalg.cholesky(P[o][:, o] + sn2 * torch.eye(o.numel(), device=DEV, dtype=torch.float64))
            innov = Y[r, o] - m[o]
            a = torch.cholesky_solve(innov[:, None], L)[:, 0]
            ll += float(-0.5 * innov @ a - torch.log(torch.diagonal(L)).sum() - 0.5 * o.numel() * math.log(2 * math.pi))
            PHt = P[:, o]
            m = m + PHt @ a
            P = P - PHt @ torch.cholesky_solve(PHt.T, L)
            P = 0.5 * (P + P.T)
        mf.append(m); Pf.append(P)
    if not smooth:
        return None, None, ll
    ms, Ps = mf[-1], Pf[-1]
    out_m, out_v = [ms], [torch.diagonal(Ps).clone()]
    for r in range(H - 2, -1, -1):
        Lp = torch.linalg.cholesky(Pp[r + 1] + 1e-9 * I)
        Gn = torch.cholesky_solve(phi * Pf[r], Lp).T
        ms = mf[r] + Gn @ (ms - mp[r + 1])
        Ps = Pf[r] + Gn @ (Ps - Pp[r + 1]) @ Gn.T
        Ps = 0.5 * (Ps + Ps.T)
        out_m.append(ms); out_v.append(torch.diagonal(Ps).clone())
    mu = torch.stack(out_m[::-1]).cpu().numpy() + mean
    var = torch.stack(out_v[::-1]).clamp_min(0).cpu().numpy() + sn2
    return mu, np.sqrt(var), ll


def kalman_expert(z, ctx, hp):
    sf2, mean = hp.sf2 + hp.sc2, float(z[ctx].mean())
    best = None
    for ly in LY:
        phi = math.exp(-1.0 / ly)
        ll = kalman_rows(z, ctx, phi, sf2, hp.lx, hp.sn2, mean, smooth=False)[2]
        if best is None or ll > best[1]:
            best = (phi, ll)
    mu, sd, _ = kalman_rows(z, ctx, best[0], sf2, hp.lx, hp.sn2, mean)
    return mu, sd


# ----------------------------------------------------------------------------- fusion, sqrt transform, activity
def fuse(ma, sa, mb, sb):
    sa, sb = np.maximum(sa, 1e-9), np.maximum(sb, 1e-9)
    wa, wb = 1 / sa ** 2, 1 / sb ** 2
    return (wa * ma + wb * mb) / (wa + wb), np.sqrt(1 / (wa + wb) + 0.25 * (ma - mb) ** 2)


def predict_fused(z, ctx, tgt, hp, tr=None):
    """fused expert prediction (full-size arrays, meaningful at tgt). tr: optional back-transform applied to EACH
    expert before fusing (STEM: sqrt space -> original units; fusion happens in original units, as validated)."""
    mg, sg = G.gp_predict(z, ctx, tgt, hp, DEV, 24, 12, rng=np.random.default_rng(0))
    mk, sk = kalman_expert(z, ctx, hp)
    if tr is not None:
        (mg, sg), (mk, sk) = tr(mg, sg), tr(mk, sk)
    return fuse(mg, sg, mk, sk)


# ----------------------------------------------------------------------------- v3.1, STEM expert A: rotated NN-GP
def _m52t(r):
    s = math.sqrt(5.0) * r
    return (1 + s + s * s / 3) * torch.exp(-s)


def _rot_dist(X1, X2, l1, l2, th):
    dy = X1[..., :, None, 0] - X2[..., None, :, 0]
    dx = X1[..., :, None, 1] - X2[..., None, :, 1]
    c, s = torch.cos(th), torch.sin(th)
    a, b = (dy * c + dx * s) / l1, (-dy * s + dx * c) / l2
    return torch.sqrt((a * a + b * b).clamp_min(1e-12))


def fit_rotated(z, vis, hp0, rng, n_windows=6, win=40, n_pts=350, steps=100, lr=0.05):
    """Rotated anisotropic Matern-5/2 (l1, l2, theta, sf2, sn2) by ML on random visible windows (as G.fit_hyper),
    started at the axis-aligned fit (l1 = ly, l2 = lx, theta = 0)."""
    Hh, W = z.shape
    Xs, Ys = [], []
    for _ in range(200):
        if len(Xs) >= n_windows:
            break
        y0, x0 = rng.integers(0, Hh - win + 1), rng.integers(0, W - win + 1)
        r, cc = np.nonzero(vis[y0:y0 + win, x0:x0 + win])
        if r.size < n_pts:
            continue
        idx = rng.choice(r.size, n_pts, replace=False)
        r, cc = r[idx] + y0, cc[idx] + x0
        Xs.append(np.stack([r, cc], -1).astype(float))
        v = z[r, cc]
        Ys.append(v - v.mean())
    if not Xs:
        return dict(l1=hp0.ly, l2=hp0.lx, th=0.0, sf2=hp0.sf2, sn2=hp0.sn2)
    X = torch.tensor(np.stack(Xs), device=DEV)
    Y = torch.tensor(np.stack(Ys), device=DEV)
    n = X.shape[1]
    raw = torch.tensor([math.log(hp0.ly), math.log(hp0.lx), 0.0, math.log(hp0.sf2), math.log(max(hp0.sn2, 1e-6))],
                       device=DEV, dtype=torch.float64, requires_grad=True)
    opt = torch.optim.Adam([raw], lr=lr)
    eye = torch.eye(n, device=DEV, dtype=torch.float64)
    for _ in range(steps):
        opt.zero_grad()
        l1, l2 = raw[0].exp().clamp(0.3, 60), raw[1].exp().clamp(0.3, 60)
        K = raw[3].exp() * _m52t(_rot_dist(X, X, l1, l2, raw[2])) + (raw[4].exp() + 1e-6) * eye
        L = torch.linalg.cholesky(K)
        a = torch.cholesky_solve(Y[..., None], L)
        nll = 0.5 * (Y[..., None] * a).sum((-1, -2)) + torch.log(torch.diagonal(L, dim1=-2, dim2=-1)).sum(-1)
        (nll.mean() / n).backward()
        opt.step()
    p = raw.detach()
    return dict(l1=float(p[0].exp().clamp(0.3, 60)), l2=float(p[1].exp().clamp(0.3, 60)), th=float(p[2]),
                sf2=float(p[3].exp()), sn2=float(p[4].exp()))


@torch.no_grad()
def vecchia_predict(z, ctx, tgt, rp, sc2, mean, m_near=32, m_far=16, k_pool=160, batch=4096):
    """Nearest-neighbour GP: each target conditioned on its 32 nearest + 16 strided farther context pixels."""
    from scipy.spatial import cKDTree
    cr, cc = np.nonzero(ctx)
    tr, tc = np.nonzero(tgt)
    tree = cKDTree(np.stack([cr, cc], -1))
    _, idx = tree.query(np.stack([tr, tc], -1), k=k_pool)
    idx = np.concatenate([idx[:, :m_near], idx[:, m_near::(k_pool - m_near) // m_far][:, :m_far]], 1)
    Xc_all = torch.tensor(np.stack([cr, cc], -1).astype(float), device=DEV)
    yc_all = torch.tensor(z[cr, cc] - mean, device=DEV)
    Xt_all = torch.tensor(np.stack([tr, tc], -1).astype(float), device=DEV)
    I_all = torch.tensor(idx, device=DEV)
    th = torch.tensor(rp["th"], device=DEV, dtype=torch.float64)
    prior = rp["sf2"] + sc2 + rp["sn2"]
    mu, var = [], []
    for b in range(0, len(tr), batch):
        I = I_all[b:b + batch]
        Xn, yn, Xt = Xc_all[I], yc_all[I], Xt_all[b:b + batch][:, None, :]
        m = I.shape[1]
        K = rp["sf2"] * _m52t(_rot_dist(Xn, Xn, rp["l1"], rp["l2"], th)) + sc2 \
            + (rp["sn2"] + 1e-6) * torch.eye(m, device=DEV, dtype=torch.float64)
        k = (rp["sf2"] * _m52t(_rot_dist(Xt, Xn, rp["l1"], rp["l2"], th)) + sc2)[:, 0, :]
        L = torch.linalg.cholesky(K)
        a = torch.cholesky_solve(yn[..., None], L)[..., 0]
        v = torch.linalg.solve_triangular(L, k[..., None], upper=False)[..., 0]
        mu.append((k * a).sum(1) + mean)
        var.append((prior - (v * v).sum(1)).clamp_min(rp["sn2"]))
    out_m, out_s = np.zeros(z.shape), np.zeros(z.shape)
    out_m[tr, tc] = torch.cat(mu).cpu().numpy()
    out_s[tr, tc] = torch.cat(var).sqrt().cpu().numpy()
    return out_m, out_s


def predict_fused_rot(z, ctx, tgt, hp, rp, tr):
    """v3.1 STEM: rotated NN-GP + Kalman, each back-transformed (tr), then fused."""
    mg, sg = vecchia_predict(z, ctx, tgt, rp, hp.sc2, hp.mean)
    mk, sk = kalman_expert(z, ctx, hp)
    (mg, sg), (mk, sk) = tr(mg, sg), tr(mk, sk)
    return fuse(mg, sg, mk, sk)


def sqrt_sample(s):
    t = np.sqrt(np.clip(s.image, 0, None))
    v = ~s.mask
    return dataclasses.replace(s, image=t, center=float(np.median(t[v])), scale=float(t[v].std()) or 1.0)


def back(s, st, mu_t, sd_t):
    m, sd = mu_t * st.scale + st.center, sd_t * st.scale
    return (m ** 2 + sd ** 2 - s.center) / s.scale, np.sqrt(4 * m ** 2 * sd ** 2 + 2 * sd ** 4) / s.scale


def activity(z, ctx):
    out = None
    for w in (9, 21, 61):
        n = uniform_filter(ctx.astype(float), w)
        m1 = uniform_filter(np.where(ctx, z, 0), w) / np.maximum(n, 1e-9)
        m2 = uniform_filter(np.where(ctx, z * z, 0), w) / np.maximum(n, 1e-9)
        s = np.sqrt(np.clip(m2 - m1 ** 2, 0, None))
        ok = n * w * w >= 10
        out = np.where(ok, s, np.nan) if out is None else np.where(np.isnan(out) & ok, s, out)
    out = np.where(np.isnan(out), np.nanmedian(out), out)
    return out / max(np.median(out[ctx]), 1e-12)


# ----------------------------------------------------------------------------- self-calibration
def crps(y, mu, sd):
    w = (y - mu) / sd
    return float(np.mean(sd * (w * (2 * norm.cdf(w) - 1) + 2 * norm.pdf(w) - 1 / np.sqrt(np.pi))))


def fit_scale(recs, gamma=0.0):
    zs = np.concatenate([np.abs(q["y"] - q["mu"]) / (q["sd"] * (1 + gamma * q["a"])) for q in recs])
    if zs.size > 8000:
        zs = np.random.default_rng(0).choice(zs, 8000, replace=False)
    return C.fit_std_scale(zs)


def choose_gamma(recs):
    def score(g):
        a = fit_scale(recs, g)
        return np.mean([crps(q["y"][:4000], q["mu"][:4000], a * q["sd"][:4000] * (1 + g * q["a"][:4000])) for q in recs])
    return min(GAMMAS, key=score)


# ----------------------------------------------------------------------------- per image
def hides_by_image(samples):
    pool = C.build_pool(samples)
    out = {}
    for seed, n in HIDES:
        for s, h in C.validation_hides(samples, pool, seed=seed, n_draws=n):
            out.setdefault(s.id, []).append(h)
    return out


def process(s, hides):
    stem = s.dataset == "stem"
    z = np.nan_to_num(s.z)
    m = st = None
    if stem:
        st = sqrt_sample(s)
        zw = np.nan_to_num(st.z)
    else:
        zw = z
    hp = G.fit_hyper(zw, ~s.mask, np.random.default_rng(0), DEV)

    if stem:
        rp = fit_rotated(zw, ~s.mask, hp, np.random.default_rng(0))

    def run(ctx, tgt):
        if stem:
            return predict_fused_rot(zw, ctx, tgt, hp, rp, lambda m, sd: back(s, st, m, sd))
        return predict_fused(zw, ctx, tgt, hp)

    recs = []
    for h in hides:
        ctx = ~s.mask & ~h
        mu, sd = run(ctx, h)
        recs.append(dict(y=z[h], mu=mu[h], sd=np.maximum(sd[h], 1e-9), a=0.0 if stem else activity(z, ctx)[h]))
    mu, sd = run(~s.mask, s.mask)
    if stem:
        gamma, alpha = 0.0, fit_scale(recs)
        sd_out = sd * alpha
    else:
        gamma = choose_gamma(recs)
        alpha = fit_scale(recs, gamma)
        sd_out = sd * alpha * (1 + gamma * activity(z, ~s.mask))
    p = C.to_prediction(s, mu, sd_out)
    return p, gamma, alpha


def samples_from_data(data, manifest, dataset):
    """ch.get_data output -> common.Sample list, normalised exactly as common.load_samples (sorted ids)."""
    out = []
    for sid in sorted(data):
        img = data[sid]["masked"].astype(np.float64)
        mask = data[sid]["mask"].astype(bool)
        v = img[~mask]
        out.append(C.Sample(sid, dataset, manifest[sid]["mask_kind"], img, mask, float(np.median(v)), float(v.std()) or 1.0))
    return out


def _work_path(sid):
    return os.path.join(OUT, "work", f"{sid}.npz")


def _save_work(sid, p, gm, al):
    path = _work_path(sid)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "wb") as fh:
        np.savez_compressed(fh, mean=p["mean"], std=p["std"], gamma=gm, alpha=al)
    os.replace(path + ".tmp", path)


def predict(data, manifest, dataset, cache=True, verbose=True, fraction=1.0):
    """Notebook entry point: final_v3 predictions for every image of one dataset.
    data, manifest: as returned by scoring_client.get_data(dataset). Returns {image_id: {"mean": 2-D, "std": 2-D}}
    in original units (visible pixels keep their values, std 0 there), ready for ch.check(predictions, dataset).
    The hide draws used for self-calibration depend on all images of the dataset, so pass the whole dataset.
    fraction < 1: quick test on every k-th image only (at least one); results are identical to a full run, but
    ch.check / check() need every image of the dataset, so a partial result cannot be scored on the server."""
    S = samples_from_data(data, manifest, dataset)
    hz = hides_by_image(S)                      # always from the whole dataset
    if fraction < 1:
        k = max(1, round(1 / fraction))
        S = S[::k]
    preds, t0 = {}, time.time()
    for j, s in enumerate(S):
        path = _work_path(s.id)
        if cache and os.path.exists(path):
            q = np.load(path)
            preds[s.id] = {"mean": q["mean"], "std": q["std"]}
            continue
        t1 = time.time()
        p, gm, al = process(s, hz[s.id])
        if cache:
            _save_work(s.id, p, gm, al)
        preds[s.id] = p
        if verbose:
            print(f"[{j + 1}/{len(S)}] {s.id} ({s.kind}): gamma {gm:g}, alpha {al:.2f}, {time.time() - t1:.0f}s", flush=True)
    if verbose:
        print(f"{dataset}: {len(preds)} images in {time.time() - t0:.0f}s (device: {DEV})")
    return preds


def check(predictions, dataset, tag="notebook", maps_per_group=1, show_maps=True, out_dir=None):
    """Notebook: score on the server like ch.check (prints the table, shows the error maps) AND save everything:
      <out_dir>/scores_<dataset>_<tag>_<time>.json   overall + per mask type (+ method, tag, time)
      <out_dir>/scores_<dataset>_<tag>_latest.json   same, overwritten on each call
      <out_dir>/error_maps/<dataset>_<tag>_<time>/   the error-map PNGs (maps_per_group rows per mask type)
      outputs/results.csv                             one row per mask type + OVERALL (method final_v3, stage server)
    out_dir defaults to outputs/scores/. Returns the scores dict (as ch.check)."""
    out_dir = out_dir or os.path.join(C.DEFAULT_OUT_DIR, "scores")
    res = C.ch.check(predictions, dataset, show_maps=show_maps, maps_per_group=maps_per_group)
    stamp = time.strftime("%Y%m%d-%H%M%S")
    scores = {k: v for k, v in res.items() if k != "maps"} | {"method": "gp_kalman_fusion_v3_1", "tag": tag, "dataset": dataset,
                                                             "time": stamp}
    os.makedirs(out_dir, exist_ok=True)
    for name in (f"scores_{dataset}_{tag}_{stamp}.json", f"scores_{dataset}_{tag}_latest.json"):
        json.dump(scores, open(os.path.join(out_dir, name), "w"), indent=1, default=float)
    saved = ""
    if res.get("maps"):
        d = C.ch.save_error_maps(res, os.path.join(out_dir, "error_maps", f"{dataset}_{tag}_{stamp}"))
        saved = f", {len(d)} error maps"
    C.record(res, "gp_kalman_fusion_v3_1", tag, dataset, "server")
    print(f"saved -> {os.path.join(out_dir, f'scores_{dataset}_{tag}_{stamp}.json')}{saved}, row in outputs/results.csv")
    return res


def run_all(datasets, budget):
    os.makedirs(os.path.join(OUT, "work"), exist_ok=True)
    t0 = time.time()
    for ds in datasets:
        S = C.load_samples([ds])
        hz = hides_by_image(S)
        for s in S:
            path = os.path.join(OUT, "work", f"{s.id}.npz")
            if os.path.exists(path):
                continue
            if time.time() - t0 > budget:
                print("budget spent; rerun to continue", flush=True)
                return False
            t1 = time.time()
            p, gm, al = process(s, hz[s.id])
            _save_work(s.id, p, gm, al)
            print(f"{s.id}: gamma {gm:g} alpha {al:.3f} ({time.time() - t1:.0f}s)", flush=True)
    print("all done", flush=True)
    return True


def assemble():
    params = {}
    for ds in C.DATASETS:
        preds = {}
        for s in C.load_samples([ds]):
            q = np.load(os.path.join(OUT, "work", f"{s.id}.npz"))
            preds[s.id] = {"mean": q["mean"], "std": q["std"]}
            params[s.id] = {"gamma": float(q["gamma"]), "alpha": float(q["alpha"])}
        C.save_predictions(preds, os.path.join(OUT, f"predictions_{ds}.npz"))
    json.dump(params, open(os.path.join(OUT, "params.json"), "w"), indent=1)


def compare_with_reference(server=False):
    """Standalone vs frozen final_v3.1: per dataset max |diff| of mean and std over the missing pixels (relative to the
    image's visible range / mean std), gamma agreement, alpha ratio; optional server scores."""
    ref_p = json.load(open(os.path.join(C.DEFAULT_OUT_DIR, "final", "final_v3", "final_v3_params.json")))
    ref_p["stem"]["per_image"] = json.load(open(os.path.join(REF, "stem_params.json")))
    lines = ["| dataset | images | max |Δmean| / range | max rel. |Δstd| | median rel. |Δstd| | γ identical | α ratio min–max |",
             "|---|---|---|---|---|---|---|"]
    res = {}
    for ds in C.DATASETS:
        S = {s.id: s for s in C.load_samples([ds])}
        A = C.load_predictions(os.path.join(REF, f"predictions_{ds}.npz"))
        B = C.load_predictions(os.path.join(OUT, f"predictions_{ds}.npz"))
        dm, ds_rel, med, geq, ar = [], [], [], 0, []
        for i, s in S.items():
            m = s.mask
            rng_ = float(np.ptp(s.image[~m]))
            dm.append(np.abs(A[i]["mean"][m] - B[i]["mean"][m]).max() / rng_)
            r = np.abs(A[i]["std"][m] - B[i]["std"][m]) / A[i]["std"][m]
            ds_rel.append(r.max()); med.append(np.median(r))
            rp = ref_p[ds]["per_image"][i]
            new = json.load(open(os.path.join(OUT, "params.json")))[i]
            geq += rp.get("gamma", 0.0) == new["gamma"]
            ar.append(new["alpha"] / rp["alpha"])
        lines.append(f"| {ds} | {len(S)} | {max(dm):.1e} | {max(ds_rel):.1e} | {np.median(med):.1e} | {geq}/{len(S)} | "
                     f"{min(ar):.4f}–{max(ar):.4f} |")
        if server:
            res[ds] = C.server_check(B, ds, maps_per_group=0, method="gp_kalman_fusion_v3_1", tag="standalone")["overall"]
    txt = "\n".join(lines)
    if server:
        keys = ["nrmse", "crps", "pearson", "calib_error", "coverage_90", "unc_err_corr"]
        txt += "\n\nserver (standalone): " + json.dumps({d: {k: round(v[k], 4) for k in keys} for d, v in res.items()})
        txt += "\nmean: " + json.dumps({k: round(float(np.mean([res[d][k] for d in res])), 4) for k in keys})
    print(txt)
    open(os.path.join(OUT, "check.md"), "w").write(txt)


if __name__ == "__main__":
    torch.set_num_threads(int(os.environ.get("OMP_NUM_THREADS", 4)))
    cmd = sys.argv[1]
    if cmd == "run":
        b = float(sys.argv[sys.argv.index("--budget") + 1]) if "--budget" in sys.argv else 1e9
        dss = sys.argv[sys.argv.index("--datasets") + 1].split(",") if "--datasets" in sys.argv else C.DATASETS
        run_all(dss, b)
    elif cmd == "assemble":
        assemble()
    elif cmd == "check":
        compare_with_reference("--server" in sys.argv)
