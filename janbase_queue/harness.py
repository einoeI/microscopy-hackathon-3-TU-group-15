#!/usr/bin/env python3
"""janbase queue harness: run one config of the janbase GP-Kalman model on trustfill cases, write the CSV
contract of adaptive_queue.py (one row per image x mask draw, sufficient statistics on the scored pixels).

  python janbase_queue/harness.py --config cfg.json --images ids.txt --out rows.csv
  python janbase_queue/harness.py --precheck d1 --images ids.txt --out d1.json

Cases: trustfill standard cases (manifest a0640ec1...) of the listed images, replicate 0, all six mask kinds.
Each case is predicted exactly as examples/janbase.py does (same input via trustfill.adapters.make_input, same
seed, same hides), but the expensive model parts are cached per case and model-affecting switches, so switches
that only change the uncertainty step reuse them. Metrics follow trustfill.metrics.evaluate: errors and stds in
data-range units, Gaussian CRPS, levels 0.5/0.8/0.9/0.95, scored on the holdout pixels only. The std is the
adapter's std_raw (self-calibrated per image); trustfill's own calibration step is not applied here.

Offline only: no server client is imported, predictions stay under janbase_queue/adaptive_runs/.
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import sys
import time
from pathlib import Path

import numpy as np
from scipy import stats as SS
from scipy.special import erf, ndtri

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(Path(__file__).resolve().parent))

import calib_ext as CE  # noqa: E402
from examples import janbase as J  # noqa: E402
from examples import janbase_core as K  # noqa: E402
from examples import janbase_quilting as QM  # noqa: E402
from trustfill import data as TD  # noqa: E402
from trustfill import metrics as TM  # noqa: E402
from trustfill.adapters import make_input  # noqa: E402

SOURCE = Path(os.environ.get("JANBASE_SOURCE", "/home/jovyan/microscopy-hackathon-3-TU-group-15/challenge/data"))
DATASET_DIR = ROOT / "runs" / "dataset"
PARTS = Path(__file__).resolve().parent / "adaptive_runs" / "parts"
SEED = 152026                     # configs/janbase.json seed -> same derived case seeds as the trustfill run
REPLICATES = (0,)
LEVELS = np.array([0.5, 0.8, 0.9, 0.95])
QUANT = ndtri((1 + LEVELS) / 2)
VERSION = "parts-v1"
UTK_DIR = Path(os.environ.get("JANBASE_UTK_ADAPTER", "/home/jovyan/microscopy-hackathon-3-TU-group-15/challenge/experiments"))
SPLIT = Path(__file__).resolve().parent / "split.json"
ISO_FOLDS = 5
ISO_PIX_PER_IMAGE = 4000


def g(cfg, dotted, default=None):
    cur = cfg
    for p in dotted.split("."):
        if not isinstance(cur, dict) or p not in cur:
            return default
        cur = cur[p]
    return cur


# ----------------------------------------------------------------------------- cases
def load_cases(ids):
    _, cases = TD.load(SOURCE, DATASET_DIR)
    ids = set(ids)
    return [c for c in cases if c.image_id in ids and c.replicate in REPLICATES]


# ----------------------------------------------------------------------------- model parts (cached)
def kalman_column_reversion(zw, ctxs, hp):
    """C7: Kalman expert whose OU process reverts to shrunk per-column targets instead of one mean."""
    import torch
    sf2, W = hp.sf2 + hp.sc2, zw.shape[1]
    means = [float(zw[c].mean()) for c in ctxs]
    blk = K.one_state_blocks(W, sf2, hp.lx, K.LY)
    lls = K.search(zw, ctxs, means, [blk] * len(ctxs), None, hp.sn2, torch.float64)
    lys = [K.LY[int(np.argmax(ll))] for ll in lls]
    targets = [CE.column_reversion_target(zw, c, np.exp(-1.0 / ly)) for c, ly in zip(ctxs, lys)]
    out = []
    for j in range(0, len(ctxs), K.SMOOTH_CHUNK):
        sl = slice(j, j + K.SMOOTH_CHUNK)
        a, Q, P0 = K.one_state_blocks(W, sf2, hp.lx, lys[sl])
        Y, V = K._data(zw, ctxs[sl], targets[sl], [1] * len(ctxs[sl]))
        _, mu, var = K.kalman_batch(Y, V, a, Q, P0, None, hp.sn2, smooth=True, jitter=1e-9)
        out += [(mu[i] + targets[sl][i][None, :], np.sqrt(var[i] + hp.sn2)) for i in range(len(ctxs[sl]))]
    return out


def kalman_independent(zw, ctxs, hp):
    """C12: same Kalman expert, but the within-row covariance sf2*Matern52(lx) is replaced by sf2*I
    (same marginal variance, same OU process across lines, no lateral coupling)."""
    import torch
    sf2, W = hp.sf2 + hp.sc2, zw.shape[1]

    def blocks(lys):
        Kc = (sf2 + 1e-9) * torch.eye(W, device=K.DEV, dtype=torch.float64)
        ph = K._t([np.exp(-1.0 / ly) for ly in lys])
        a = ph[:, None].expand(len(lys), W).contiguous()
        return a, (1 - ph ** 2)[:, None, None] * Kc, Kc.expand(len(lys), W, W).contiguous()

    out = []
    for j in range(0, len(ctxs), K.SMOOTH_CHUNK):
        cs = ctxs[j:j + K.SMOOTH_CHUNK]
        means = [float(zw[c].mean()) for c in cs]
        lls = K.search(zw, cs, means, [blocks(K.LY)] * len(cs), None, hp.sn2, torch.float64)
        lys = [K.LY[int(np.argmax(ll))] for ll in lls]
        a, Q, P0 = blocks(lys)
        Y, V = K._data(zw, cs, means, [1] * len(cs))
        _, mu, var = K.kalman_batch(Y, V, a, Q, P0, None, hp.sn2, smooth=True, jitter=1e-9)
        out += [(mu[i] + means[i], np.sqrt(var[i] + hp.sn2)) for i in range(len(cs))]
    return out


def utk_parts(s, hide_masks):
    """E11r: UTK / Reddy-Kalinin M01 (per-column Kalman + RTS) as adapted in E11: normalised s.z, no sqrt,
    our mask as the quality map (challenge/experiments/utk_adapter.py)."""
    if str(UTK_DIR) not in sys.path:
        sys.path.insert(0, str(UTK_DIR))
    from utk_adapter import utk_predict
    z = np.nan_to_num(s.z)
    hp = K.fit_hyper(z, ~s.mask, np.random.default_rng(0), K.DEV)     # only for ly/lx bookkeeping
    out = []
    for ctx in [~s.mask & ~h for h in hide_masks] + [~s.mask]:
        mu, sd = utk_predict(z, ctx, "M01")
        out.append(dict(mu=mu, sd=sd, muA=mu, muB=mu))
    return z, hp, out


def model_parts(s, opts, hide_masks, cfg):
    """Mirror of examples.janbase.model, keeping both experts (back-transformed) and the fused result."""
    stem = s.dataset == "stem"
    use_sqrt = stem and opts["stem_sqrt"]
    use_rot = stem and opts["stem_rotated"]
    z = np.nan_to_num(s.z)
    st = K.sqrt_sample(s) if use_sqrt else None
    zw = np.nan_to_num(st.z) if use_sqrt else z
    tr = (lambda m, sd: K.back(s, st, m, sd)) if use_sqrt else (lambda m, sd: (m, sd))
    hp = K.fit_hyper(zw, ~s.mask, np.random.default_rng(0), K.DEV)
    rp = K.fit_rotated(zw, ~s.mask, hp, np.random.default_rng(0)) if use_rot else None
    ctxs = [~s.mask & ~h for h in hide_masks] + [~s.mask]
    tgts = list(hide_masks) + [s.mask]
    lateral = g(cfg, "kalman.lateral", "coupled")
    if lateral not in ("coupled", "independent"):
        raise ValueError(f"unknown kalman.lateral {lateral!r}")
    if g(cfg, "kalman.reversion") == "column_shrunk":
        if lateral != "coupled":
            raise NotImplementedError("kalman.lateral independent with column_shrunk reversion")
        kals = kalman_column_reversion(zw, ctxs, hp)
    elif lateral == "independent":
        kals = kalman_independent(zw, ctxs, hp)
    else:
        kals = K.kalman_experts(zw, ctxs, hp)
    only = g(cfg, "experts.only")
    if only not in (None, "kalman"):
        raise ValueError(f"unknown experts.only {only!r}")
    out = []
    for ctx, tgt, kal in zip(ctxs, tgts, kals):
        if only == "kalman":
            mk, sk = tr(*kal)
            out.append(dict(mu=mk, sd=sk, muA=mk, muB=mk))
            continue
        if use_rot:
            mg, sg = K.vecchia_predict(zw, ctx, tgt, rp, hp.sc2, hp.mean)
        else:
            mg, sg = K.gp_predict(zw, ctx, tgt, hp, K.DEV, 24, 12, rng=np.random.default_rng(0))
        mk, sk = kal
        if use_sqrt:
            (mg, sg), (mk, sk) = tr(mg, sg), tr(mk, sk)
        mu, sd = K.fuse(mg, sg, mk, sk)
        out.append(dict(mu=mu, sd=sd, muA=mg, muB=mk))
    return z, hp, out


def top_cutoff_block(s, h):
    """C8 extra pseudo-cutoff block: a band of the same height at the top of the visible region."""
    rows = np.where(h.any(axis=1))[0]
    extra = np.zeros_like(h)
    if rows.size:
        extra[: rows.size] = True
    return extra & ~s.mask


def parts_key(cfg):
    """Cache key of the model parts. Only non-default switches enter, so v3.1 keeps its existing cache."""
    d = {"v": VERSION, "reversion": g(cfg, "kalman.reversion", "mean")}
    if g(cfg, "baseline_model", "janbase") != "janbase":
        d["model"] = g(cfg, "baseline_model")
    if g(cfg, "kalman.lateral", "coupled") != "coupled":
        d["lateral"] = g(cfg, "kalman.lateral")
    if g(cfg, "experts.only"):
        d["only"] = g(cfg, "experts.only")
    return hashlib.sha1(json.dumps(d, sort_keys=True).encode()).hexdigest()[:12]


def parts_cfg(case, cfg):
    """C7 targets the cutoff band: other mask kinds drop kalman.reversion (all other switches stay)."""
    if case.mask_kind == "cutoff" or "reversion" not in (cfg.get("kalman") or {}):
        return cfg
    kal = {k: v for k, v in cfg["kalman"].items() if k != "reversion"}
    return {k: v for k, v in cfg.items() if k != "kalman"} | ({"kalman": kal} if kal else {})


def parts_path(case, cfg):
    return PARTS / parts_key(parts_cfg(case, cfg)) / (case.case_id.replace("/", "__") + ".npz")


def get_parts(case, cfg):
    cfg = parts_cfg(case, cfg)
    path = parts_path(case, cfg)
    if path.exists():
        with np.load(path, allow_pickle=False) as f:
            return {k: f[k] for k in f.files}
    x = make_input(case, J.DEFAULTS | {"selfcal": 6}, SEED)
    opts = J.options(x.config)
    s = J.sample(x)
    t0 = time.time()
    hides = [h for h in J.hides(s, 6, x.seed) if h.sum() >= 20]
    extra = [top_cutoff_block(s, hides[0])] if s.kind == "cutoff" and hides else []
    extra = [e for e in extra if e.sum() >= 20]
    model = g(cfg, "baseline_model", "janbase")
    if model == "utk":
        z, hp, out = utk_parts(s, hides + extra)
    elif model == "janbase":
        z, hp, out = model_parts(s, opts, hides + extra, cfg)
    else:
        raise ValueError(f"unknown baseline_model {model!r}")
    runtime = time.time() - t0
    rec = dict(mask=s.mask, center=s.center, scale=s.scale, ly=hp.ly, lx=hp.lx, runtime=runtime,
               n_hides=len(hides), n_extra=len(extra), z=z.astype(np.float32))
    for j, (h, o) in enumerate(zip(hides + extra, out[:-1])):
        idx = np.flatnonzero(h)
        rec[f"h{j}_idx"] = idx
        for k in ("mu", "sd", "muA", "muB"):
            rec[f"h{j}_{k}"] = o[k].ravel()[idx].astype(np.float64)
    for k in ("mu", "sd", "muA", "muB"):
        rec[f"t_{k}"] = out[-1][k].astype(np.float64)
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp.npz")
    np.savez_compressed(tmp, **rec)
    os.replace(tmp, path)
    return {k: np.asarray(v) for k, v in rec.items()}


# ----------------------------------------------------------------------------- quilting (C9c, C4q), cutoff cases only
QUILT_N = 32
QUILT_VERSION = "quilt-v1"


def _quilt_band(zf, r0, h_end, mu, sd, sn2, ly, seed):
    """Ensemble mean/std (rows r0:h_end) of QUILT_N quilted realisations guided by the v3.1 fused mean/std."""
    Q = QM.quilt(zf, r0, h_end, mu, sd, sn2, n=QUILT_N, seed=seed, device=str(K.DEV), feather=float(ly))
    return Q.mean(0), np.maximum(Q.std(0, ddof=1), 1e-6)


def get_quilt(case, P):
    """Quilted ensemble moments for the target band and the (deterministic) cutoff hide band, cached per case."""
    path = PARTS / QUILT_VERSION / (case.case_id.replace("/", "__") + ".npz")
    if path.exists():
        with np.load(path, allow_pickle=False) as f:
            return {k: f[k] for k in f.files}
    mask = P["mask"].astype(bool)
    z = P["z"].astype(np.float64)
    H, W = mask.shape
    hp = K.fit_hyper(z, ~mask, np.random.default_rng(0), K.DEV)
    zf = np.where(mask, P["t_mu"], z)                       # gaps above the band: v3.1 mean, never truth
    r0 = K.cutoff_row(mask)
    out = dict(r0=r0)
    t_qmu = np.full((H, W), np.nan); t_qsd = np.full((H, W), np.nan)
    if r0 >= 24:
        m, s = _quilt_band(zf, r0, H, P["t_mu"], np.maximum(P["t_sd"], 1e-6), hp.sn2, P["ly"], 0)
        t_qmu[r0:], t_qsd[r0:] = m, s
    out.update(t_qmu=t_qmu, t_qsd=t_qsd)
    for j in range(int(P["n_hides"])):
        idx = P[f"h{j}_idx"]
        rows = np.unique(idx // W)
        hmu = np.full(idx.size, np.nan); hsd = np.full(idx.size, np.nan)
        if rows.size and rows[0] >= 24:                     # band span; rows already missing inside it are fine
            a, b = int(rows[0]), int(rows[-1]) + 1
            mu = P["t_mu"].copy(); sd = np.maximum(P["t_sd"], 1e-6).copy()
            mu.ravel()[idx] = P[f"h{j}_mu"]; sd.ravel()[idx] = np.maximum(P[f"h{j}_sd"], 1e-6)
            zh = zf.copy()
            m, s = _quilt_band(zh, a, b, mu, sd, hp.sn2, P["ly"], 1)
            band = np.full((H, W), np.nan); bands = np.full((H, W), np.nan)
            band[a:b], bands[a:b] = m, s
            hmu, hsd = band.ravel()[idx], bands.ravel()[idx]
        out[f"h{j}_qmu"], out[f"h{j}_qsd"] = hmu, hsd
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp.npz")
    np.savez_compressed(tmp, **out)
    os.replace(tmp, path)
    return out


def apply_quilt(P, case, cfg):
    """C9c (third expert) / C4q (std pooling inputs): returns a copy of P with modified means/stds and the
    quilt moments attached; unchanged P outside cutoff or when no quilt switch is set."""
    third = g(cfg, "experts.third") == "quilt"
    pool = "quilt" in (g(cfg, "heads.std_sources") or [])
    if case.mask_kind != "cutoff" or not (third or pool):
        return P
    Q = get_quilt(case, P)
    P = dict(P)

    if third:
        for key_mu, key_sd, qmu, qsd, kA, kB in (
                [("t_mu", "t_sd", Q["t_qmu"], Q["t_qsd"], "t_muA", "t_muB")] +
                [(f"h{j}_mu", f"h{j}_sd", Q[f"h{j}_qmu"], Q[f"h{j}_qsd"], f"h{j}_muA", f"h{j}_muB")
                 for j in range(int(P["n_hides"]))]):
            mu, sd, mA, mB = P[key_mu], np.maximum(P[key_sd], 1e-9), P[kA], P[kB]
            ok = np.isfinite(qmu)
            if not ok.any():
                continue
            var_ab = np.maximum(sd ** 2 - 0.25 * (mA - mB) ** 2, 1e-12)      # 1 / (1/sa^2 + 1/sb^2)
            prec = 1 / var_ab + 1 / np.where(ok, qsd, np.inf) ** 2
            mu3 = np.where(ok, (mu / var_ab + np.where(ok, qmu, 0) / np.where(ok, qsd, 1) ** 2) / prec, mu)
            spread = np.var(np.stack([mA, mB, np.where(ok, qmu, mu)]), axis=0)
            sd3 = np.where(ok, np.sqrt(1 / prec + spread), sd)
            P[key_mu], P[key_sd] = mu3, sd3
    if pool:
        P["q_t"] = (Q["t_qmu"], Q["t_qsd"])
        P["q_h"] = [(Q[f"h{j}_qmu"], Q[f"h{j}_qsd"]) for j in range(int(P["n_hides"]))]
    return P


# ----------------------------------------------------------------------------- uncertainty step
def hide_records(P, case, include_extra):
    mask = P["mask"].astype(bool)
    z = P["z"].astype(np.float64)
    stem = case.dataset == "stem"
    n = int(P["n_hides"]) + (int(P["n_extra"]) if include_extra else 0)
    recs = []
    for j in range(n):
        idx = P[f"h{j}_idx"]
        h = np.zeros(mask.size, bool)
        h[idx] = True
        h = h.reshape(mask.shape)
        ctx = ~mask & ~h
        recs.append(dict(
            y=z.ravel()[idx], mu=P[f"h{j}_mu"], sd=np.maximum(P[f"h{j}_sd"], 1e-9),
            a=np.zeros(idx.size) if stem else K.activity(z, ctx).ravel()[idx],
            zd=CE.distance_ratio(ctx, float(P["ly"]), float(P["lx"])).ravel()[idx],
            dis=np.abs(P[f"h{j}_muA"] - P[f"h{j}_muB"]) / np.maximum(P[f"h{j}_sd"], 1e-9),
            extra=j >= int(P["n_hides"])))
    return recs


def calibrate(P, case, cfg):
    """-> (sd_out over the full image in normalised units, alpha, gamma, n_blocks, mu_out)."""
    P = apply_quilt(P, case, cfg)
    sd, alpha, gamma, nb = _calibrate(P, case, cfg)
    return sd, alpha, gamma, nb, P["t_mu"]


def _std_pool(P, case, cfg, recs, sd_t, act_t, gammas):
    """C4q: log-pool the v3.1 std with the quilt spread (+ disagreement), w and alpha fitted on the hide band."""
    hd = g(cfg, "heads", {}) or {}
    qmu_t, qsd_t = P["q_t"]
    ok_t = np.isfinite(qmu_t)

    def pooled(sd, mu, qmu, qsd, w):
        ok = np.isfinite(qmu)
        s = sd.copy()
        if hd.get("pool", "log") == "log":
            s = np.where(ok, CE.log_pool_sigma(sd, np.where(ok, qsd, 1.0), w), s)
        if hd.get("disagreement", True):
            s = np.where(ok, np.sqrt(s ** 2 + 0.25 * (mu - np.where(ok, qmu, mu)) ** 2), s)
        return s

    weights = (0.0, 0.25, 0.5, 0.75, 1.0) if hd.get("pool", "log") == "log" else (0.0,)
    best = None
    for w in weights:
        r2 = [dict(q, sd=np.maximum(pooled(q["sd"], q["mu"], qm, qs, w), 1e-9)) for q, (qm, qs) in zip(recs, P["q_h"])]
        a = K.fit_scale(r2, 0.0)
        sc = np.mean([K.crps(q["y"], q["mu"], a * q["sd"]) for q in r2])
        if best is None or sc < best[0]:
            best = (sc, w, a)
    _, w, a = best
    sd_out = pooled(sd_t, P["t_mu"], np.where(ok_t, qmu_t, np.nan), qsd_t, w)
    return a * sd_out, a, 0.0, len(recs)


def _calibrate(P, case, cfg):
    mask = P["mask"].astype(bool)
    z = P["z"].astype(np.float64)
    stem = case.dataset == "stem"
    sc = g(cfg, "selfcal", {}) or {}
    extra = bool(sc.get("extra_cutoff_blocks")) and case.mask_kind == "cutoff"
    recs = hide_records(P, case, extra)
    sd_t = np.maximum(P["t_sd"], 1e-9)
    mode = g(cfg, "calibration.mode", "selfcal")
    if mode == "global_iso":        # C11: one isotonic map fitted on OTHER images' ground-truth errors
        xs, ys = cfg["_iso"][case.image_id]
        return np.maximum(np.interp(sd_t, xs, ys), 1e-9), 1.0, 0.0, 0
    if mode != "selfcal":
        raise ValueError(f"unknown calibration.mode {mode!r}")
    if sc.get("enabled", True) is False:      # E11r: raw std, alpha=1, gamma=0
        return sd_t, 1.0, 0.0, 0
    if not recs:
        return sd_t, 1.0, 0.0, 0
    act_t = np.zeros_like(z) if stem else K.activity(z, ~mask)
    gammas = (0.0,) if stem else K.GAMMAS
    objective = sc.get("objective", "coverage")
    if "q_h" in P:
        recs = recs[:int(P["n_hides"])]
        return _std_pool(P, case, cfg, recs, sd_t, act_t, gammas)

    # 1. alpha, gamma: v3.1 rule (coverage) or the scored objective (C1)
    if objective == "coverage":
        gamma = 0.0 if stem else K.choose_gamma(recs)
        alpha = K.fit_scale(recs, gamma)
    else:
        e = np.concatenate([q["y"] - q["mu"] for q in recs])
        s0 = np.concatenate([q["sd"] for q in recs])
        a0 = np.concatenate([q["a"] for q in recs])
        sel = np.random.default_rng(0).choice(e.size, min(e.size, 8000), replace=False)
        alpha, gamma, _ = CE.fit_alpha_gamma(e[sel], s0[sel], a0[sel], objective="crps_cal", lam=sc.get("lambda", 1.0),
                                             level_weights=sc.get("level_weights"), gammas=np.array(gammas))
    base_t = sd_t * (1 + gamma * act_t)
    e = np.concatenate([q["y"] - q["mu"] for q in recs])
    s1 = np.concatenate([q["sd"] * (1 + gamma * q["a"]) for q in recs])
    zh = np.concatenate([q["zd"] for q in recs])
    z_t = CE.distance_ratio(~mask, float(P["ly"]), float(P["lx"]))
    obj = "crps_cal" if objective != "coverage" else "coverage"
    kw = dict(objective=obj, lam=sc.get("lambda", 1.0), level_weights=sc.get("level_weights"), gammas=np.array([0.0]))

    # 2. distance-matched calibration (C2)
    weighting = sc.get("weighting")
    if weighting and case.mask_kind not in sc.get("exclude_kinds", []):
        if weighting == "distance":
            w = CE.shift_weights(zh, z_t[mask], sc.get("n_bins", 8), tuple(sc.get("clip", (0.1, 10))))
            alpha, _, _ = CE.fit_alpha_gamma(e, s1, weights=w, **kw)
        elif weighting == "distance_bins":
            _, edges, per = CE.fit_alpha_binned(e, s1, zh, bins=sc.get("bins", (1, 3)), kappa=sc.get("bin_kappa", 200), **kw)
            return CE.apply_alpha_binned(base_t, z_t, edges, per), float(np.median(per)), gamma, len(recs)
        else:
            raise ValueError(f"unknown selfcal.weighting {weighting!r}")

    # 3. heteroscedastic std (C3)
    if sc.get("sigma_model") == "hetero":
        feats = sc.get("features", ["activity", "disagree", "z"])
        if "loo" in feats:
            raise NotImplementedError("selfcal.features 'loo' is not implemented in this harness")
        dis_t = np.abs(P["t_muA"] - P["t_muB"]) / sd_t

        def F(a, d, zz):
            cols = {"activity": np.log1p(np.maximum(a, 0)), "disagree": d, "z": zz}
            return np.stack([cols[f] for f in feats if not (stem and f == "activity")], 1)

        Fh = F(np.concatenate([q["a"] for q in recs]), np.concatenate([q["dis"] for q in recs]), zh)
        Fs, m, sdv = CE.standardise(Fh)
        sel = np.random.default_rng(0).choice(e.size, min(e.size, 8000), replace=False)
        sd_h = np.concatenate([q["sd"] for q in recs])
        a_h, beta = CE.fit_hetero(e[sel], sd_h[sel], Fs[sel], tau=sc.get("tau", 0.5), m_blocks=sc.get("m_blocks", 50))
        Ft = (F(act_t.ravel(), dis_t.ravel(), z_t.ravel()) - m) / sdv
        return (a_h * sd_t.ravel() * np.exp(Ft @ beta)).reshape(sd_t.shape), a_h, 0.0, len(recs)

    n_blocks = (1 + int(extra and int(P["n_extra"]) > 0)) if case.mask_kind == "cutoff" else len(recs)
    return alpha * base_t, alpha, gamma, n_blocks


# ----------------------------------------------------------------------------- scoring
def score_row(case, P, sd_z, mu_z=None):
    mask = P["mask"].astype(bool)
    mu_z = P["t_mu"] if mu_z is None else mu_z
    mean = np.where(mask, mu_z * float(P["scale"]) + float(P["center"]), np.nan_to_num(case.truth))
    std = np.where(mask, np.maximum(sd_z, 1e-6) * float(P["scale"]), 1.0)
    ev = TM.evaluate(case.truth, case.holdout, mean, std)
    dr = ev["data_range"]
    h = case.holdout
    pred = mean[h].astype(np.float32).astype(np.float64)
    sig = np.maximum(std[h].astype(np.float32).astype(np.float64), 1e-6 * dr) / dr
    err = np.abs(pred - case.truth[h]) / dr
    zz = err / sig
    crps = err * erf(zz / np.sqrt(2.0)) + sig * (np.sqrt(2 / np.pi) * np.exp(-0.5 * zz ** 2) - 1 / np.sqrt(np.pi))
    row = dict(image_id=case.image_id, dataset=case.dataset, mask_kind=case.mask_kind, n=int(h.sum()),
               sse=float(np.sum(err ** 2)), sum_crps=float(crps.sum()),
               s_sig=float(sig.sum()), s_abs=float(err.sum()), s_sig2=float(np.sum(sig ** 2)),
               s_abs2=float(np.sum(err ** 2)), s_sig_abs=float(np.sum(sig * err)))
    for lv, q in zip(LEVELS, QUANT):
        row[f"in_{int(round(lv * 100))}"] = int(np.sum(zz <= q))
    row.update(nrmse=ev["nrmse"], ssim=ev["ssim"] if ev["ssim"] is not None else "",
               pearson=ev["pearson"] if ev["pearson"] is not None else "", runtime_s=float(P["runtime"]))
    rho = SS.spearmanr(sig, err)[0] if h.sum() > 2 else np.nan
    row["spearman"] = float(rho) if np.isfinite(rho) else ""
    return row


def _parts_worker(args):
    case, cfg = args
    import torch
    torch.set_num_threads(int(os.environ.get("OMP_NUM_THREADS", "4")))
    get_parts(case, cfg)
    return case.case_id


def prefetch_parts(cases, cfg):
    """Compute missing model parts with JANBASE_WORKERS parallel CPU processes (results land in the cache)."""
    n = int(os.environ.get("JANBASE_WORKERS", "1"))
    todo = [c for c in cases if not parts_path(c, cfg).exists()]
    if n <= 1 or len(todo) < 2:
        return
    import multiprocessing as mp
    with mp.get_context("spawn").Pool(n) as pool:
        for i, cid in enumerate(pool.imap_unordered(_parts_worker, [(c, cfg) for c in todo])):
            print(f"  parts {i + 1}/{len(todo)} {cid}", flush=True)


def _cal_worker(args):
    case, cfg = args
    t = time.time()
    return case.case_id, calibrate(get_parts(case, cfg), case, cfg), time.time() - t


def _score_worker(args):
    case, cfg, cal = args
    return case.case_id, score_row(case, get_parts(case, cfg), cal[0], cal[4])


def _pool_map(fn, jobs, label):
    """Run fn over jobs with JANBASE_CAL_WORKERS spawn processes (1 = in-process). Order of results is
    restored by case id by the caller; every step is deterministic, so output equals the sequential run."""
    n = min(int(os.environ.get("JANBASE_CAL_WORKERS", "1")), len(jobs))
    if n <= 1:
        for i, job in enumerate(jobs):
            r = fn(job)
            yield i, r
        return
    import multiprocessing as mp
    threads = os.environ.get("JANBASE_CAL_THREADS", "2")
    saved = {k: os.environ.get(k) for k in ("OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS")}
    os.environ.update({k: threads for k in saved})       # inherited by the spawned workers
    try:
        with mp.get_context("spawn").Pool(n) as pool:
            for i, r in enumerate(pool.imap_unordered(fn, jobs, chunksize=2)):
                yield i, r
    finally:
        for k, v in saved.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v


# ----------------------------------------------------------------------------- C11: global isotonic calibration
def _iso_pool(cfg, sel):
    """Ground-truth pool of the SELECT images: per image at most ISO_PIX_PER_IMAGE holdout pixels (all mask
    kinds), sigma_raw = max(t_sd, 1e-9) (exactly what self-calibration receives) and |e|, both in z-units."""
    path = PARTS / "iso_pool" / (parts_key(cfg) + "_" + hashlib.sha1(json.dumps(sorted(sel)).encode()).hexdigest()[:8] + ".npz")
    if path.exists():
        with np.load(path, allow_pickle=False) as f:
            return {k: f[k] for k in f.files}
    cases = load_cases([i for i, _ in sel])
    prefetch_parts(cases, cfg)
    by_img = {}
    for c in cases:
        P = get_parts(c, cfg)
        h = c.holdout
        y = (np.asarray(c.truth, np.float64)[h] - float(P["center"])) / float(P["scale"])
        e = np.abs(y - P["t_mu"][h])
        sig = np.maximum(P["t_sd"], 1e-9)[h]
        ok = np.isfinite(e) & np.isfinite(sig)
        a = by_img.setdefault(c.image_id, [[], []])
        a[0].append(sig[ok]); a[1].append(e[ok])
    img, sg, ae = [], [], []
    for k in sorted(by_img):
        sig, e = np.concatenate(by_img[k][0]), np.concatenate(by_img[k][1])
        rng = np.random.default_rng(int(hashlib.sha1(k.encode()).hexdigest()[:8], 16))
        sel_px = rng.choice(sig.size, min(sig.size, ISO_PIX_PER_IMAGE), replace=False)
        img += [k] * sel_px.size; sg.append(sig[sel_px]); ae.append(e[sel_px])
    rec = dict(image=np.array(img), sigma=np.concatenate(sg), abs_err=np.concatenate(ae))
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp.npz")
    np.savez_compressed(tmp, **rec)
    os.replace(tmp, path)
    return rec


def iso_folds(sel):
    """5 folds by image, stratified by dataset, deterministic."""
    fold = {}
    for d in sorted({d for _, d in sel}):
        ids = sorted(i for i, dd in sel if dd == d)
        for r, i in enumerate(np.random.default_rng(0).permutation(len(ids))):
            fold[ids[i]] = r % ISO_FOLDS
    return fold


def fit_iso(pool, fit_ids):
    from sklearn.isotonic import IsotonicRegression
    keep = np.isin(pool["image"], sorted(fit_ids))
    imgs = pool["image"][keep]
    _, inv, cnt = np.unique(imgs, return_inverse=True, return_counts=True)
    w = 1.0 / cnt[inv]                                      # every image carries the same total weight
    ir = IsotonicRegression(increasing=True, out_of_bounds="clip")
    ir.fit(pool["sigma"][keep], pool["abs_err"][keep] * np.sqrt(np.pi / 2), sample_weight=w)
    return np.asarray(ir.X_thresholds_, np.float64), np.maximum(np.asarray(ir.y_thresholds_, np.float64), 1e-9)


def iso_maps(cfg, cases):
    """{image_id: (x, y)} map per evaluated image, never fitted on that image (nor its fold / dataset)."""
    scope = g(cfg, "calibration.fit_scope", "cv_images")
    sel = [tuple(x) for x in json.loads(SPLIT.read_text())["select"]]
    dataset = dict(sel)
    pool = _iso_pool({k: v for k, v in cfg.items() if k != "calibration"}, sel)
    fold = iso_folds(sel)
    fits, maps = {}, {}
    for c in cases:
        if scope == "cv_images":
            key = ("fold", fold.get(c.image_id, -1))
            fit_ids = {i for i in dataset if fold[i] != key[1] and i != c.image_id}
        elif scope == "leave_dataset_out":
            key = ("dataset", c.dataset)
            fit_ids = {i for i, d in dataset.items() if d != c.dataset}
        else:
            raise ValueError(f"unknown calibration.fit_scope {scope!r}")
        assert c.image_id not in fit_ids
        if key not in fits:
            fits[key] = fit_iso(pool, fit_ids)
            print(f"  iso map {key}: {len(fit_ids)} images, {fits[key][0].size} knots", flush=True)
        maps[c.image_id] = fits[key]
    return maps


def run(cfg, ids, out):
    cases = load_cases(ids)
    prefetch_parts(cases, cfg)
    if g(cfg, "calibration.mode") == "global_iso":
        cfg = dict(cfg, _iso=iso_maps(cfg, cases))
    sc = g(cfg, "selfcal", {}) or {}
    cals = {}
    for i, (cid, cal, dt_) in _pool_map(_cal_worker, [(c, cfg) for c in cases], "cal"):
        cals[cid] = cal
        print(f"  {i + 1}/{len(cases)} {cid} {dt_:.1f}s", flush=True)
    kappa = sc.get("alpha_shrink")
    if kappa:   # C8: shrink cutoff alphas toward the median of the OTHER images' cutoff alphas (same dataset)
        cut = [c for c in cases if c.mask_kind == "cutoff"]
        for c in cut:
            others = [cals[o.case_id][1] for o in cut if o.image_id != c.image_id]
            if not others:
                continue
            sd, a, gm, nb, mu = cals[c.case_id]
            a2 = CE.shrink_alpha(a, max(nb, 1), float(np.median(others)), float(kappa))
            cals[c.case_id] = (sd * a2 / a, a2, gm, nb, mu)
    scored = dict(r for _, r in _pool_map(_score_worker, [(c, cfg, cals[c.case_id]) for c in cases], "score"))
    rows = [scored[c.case_id] for c in cases]
    out.parent.mkdir(parents=True, exist_ok=True)
    with open(out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def precheck_d1(ids, out):
    """D1: per mask kind, KS distance between z = d / ell of real missing pixels and of hidden pixels."""
    cases = load_cases(ids)
    zr, zh = {}, {}
    for c in cases:
        P = get_parts(c, {})
        mask = P["mask"].astype(bool)
        zr.setdefault(c.mask_kind, []).append(CE.distance_ratio(~mask, float(P["ly"]), float(P["lx"]))[c.holdout])
        zh.setdefault(c.mask_kind, []).extend(q["zd"] for q in hide_records(P, c, False))
    ks = {k: CE.ks_distance(np.concatenate(zr[k]), np.concatenate(zh[k])) for k in zr}
    res = {"ks_by_kind": ks, "ks_max": max(v for k, v in ks.items() if k != "cutoff")}
    Path(out).write_text(json.dumps(res, indent=2))
    print(json.dumps(res, indent=2))


def precheck_quilt_oracle(ids, out):
    """C9c screen: oracle-fusion bound of the quilted ensemble mean against v3.1 on the selection cutoff cases."""
    cases = [c for c in load_cases(ids) if c.mask_kind == "cutoff"]
    mb, mc, tr, per = [], [], [], {}
    for i, c in enumerate(cases):
        P = get_parts(c, {})
        Q = get_quilt(c, P)
        h = c.holdout & np.isfinite(Q["t_qmu"])
        if not h.any():
            continue
        dr = float(np.ptp(c.truth[~np.isnan(c.truth)])) or 1.0
        to = lambda m: (m * float(P["scale"]) + float(P["center"])) / dr  # noqa: E731
        b, q, t = to(P["t_mu"])[h], to(Q["t_qmu"])[h], c.truth[h] / dr
        mb.append(b); mc.append(q); tr.append(t)
        d = per.setdefault(c.dataset, ([], [], []))
        d[0].append(b); d[1].append(q); d[2].append(t)
        print(f"  {i + 1}/{len(cases)} {c.case_id}", flush=True)
    res = CE.oracle_fusion_bound(np.concatenate(mb), np.concatenate(mc), np.concatenate(tr))
    res["per_dataset"] = {k: CE.oracle_fusion_bound(*map(np.concatenate, v)) for k, v in per.items()}
    Path(out).write_text(json.dumps(res, indent=2))
    print(json.dumps(res, indent=2))


QUEUE_HOST = Path(__file__).resolve().parent / "adaptive_runs" / "QUEUE_HOST"


def check_host():
    """Refuse to run unless this machine owns the queue. adaptive_runs/ sits on a shared drive, so a queue
    left running on an earlier server would otherwise race this one on state.json. Change owner: write the
    new hostname into adaptive_runs/QUEUE_HOST (or delete the file to allow any host)."""
    import socket
    if not QUEUE_HOST.exists():
        return
    owner, me = QUEUE_HOST.read_text().strip(), socket.gethostname()
    if owner and owner != me:
        sys.exit(f"harness: queue is owned by host {owner!r}, this is {me!r}; refusing to run "
                 f"(edit {QUEUE_HOST} to move the queue)")


def main():
    check_host()
    ap = argparse.ArgumentParser()
    ap.add_argument("--config")
    ap.add_argument("--images", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--precheck", choices=["d1", "quilt_oracle"])
    a = ap.parse_args()
    ids = [line.strip() for line in open(a.images) if line.strip()]
    if a.precheck == "d1":
        precheck_d1(ids, a.out)
        return
    if a.precheck == "quilt_oracle":
        precheck_quilt_oracle(ids, a.out)
        return
    run(json.loads(Path(a.config).read_text()), ids, Path(a.out))


if __name__ == "__main__":
    main()
