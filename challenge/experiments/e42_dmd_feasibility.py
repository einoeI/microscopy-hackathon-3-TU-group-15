"""
E48 (requested as "E42_dmd_slow"; E42 is taken by the IAAFT test): DMD-driven slow states for cutoff.
Expert B = fast OU x Matern-5/2 state + an r_s-dim slow state u_r with a non-diagonal transition A (noise-debiased
forward-backward DMD, ridge, eigenvalue radii clipped at 0.985, Q_u from one-step residuals with shrinkage, stationary
prior P_u0 from the discrete Lyapunov equation, scaled so the slow pixel variance is ws * sf2).

    python e42_dmd_feasibility.py test                     Phase A: exactness vs brute-force GP + 77-row stability
    python e42_dmd_feasibility.py run <D0|D1|D2|D3> [--budget S]
    python e42_dmd_feasibility.py report

Variants (Expert A = final_v3's tiled GP, cached once and shared; fusion, STEM sqrt, calibration as final_v3):
    D0  final_v3 1-state OU Kalman          D1  E47 diagonal low-rank slow state (Delta ll > 3 gate)
    D2  fbDMD, r_s in {8, 12}               D3  Hankel fbDMD (d = 2, r_s = 8 -> 16 slow dims)
DMD rank and ws are selected out of sample: refit on context rows 0 : T-25, forecast rows T-25 : T, choose by CRPS;
if the best DMD forecast does not beat the 1-state forecast on those rows, the 1-state model is used (used_dmd = 0).
Testbed (non-lockbox, no server): Set 2 = first 3 sorted cutoff images per dataset, ctx rows 0:129, test rows 129:179;
Set 1' (no complete example images exist locally) = first sorted non-lockbox blobs image per dataset, ctx = visible rows
0:179, test = visible pixels of rows 179:256. 2 calibration bands per image (depth = test depth and half of it, ending at
the context edge). gamma by deterministic random 4000-pixel subsample for every variant.
Cache: outputs/feasibility/e42_dmd/<variant>/<id>.npz (mean, std, mean_k, std_k, sec, meta_json); experts/<id>.npz.
"""
import json
import math
import os
import sys
import time

import numpy as np
import scipy.linalg as sl
import torch

import harness as H
import common as C
import bench_next_gen as B
import e41_slow_state as S1

V3, G, DEV = B.V3, B.G, B.DEV
ROOT = os.path.join(C.DEFAULT_OUT_DIR, "feasibility", "e42_dmd")
HIDES = B.HIDES
LY = S1.LY
dt = torch.float64


# ----------------------------------------------------------------------------- model
@torch.no_grad()
def kalman_rows_dmd(z, vis, sf2, lx, sn2, mean, ly_f, ws, Bm, A, Qu, Pu0, smooth=True):
    """fast diag-OU block + slow block with transition A (r x r), noise Qu, prior Pu0; z = x + Bm u + e.
    Bm, A, Qu, Pu0: numpy. Returns mu, sd (numpy, H x W), ll, and the filtered slow means (for diagnostics)."""
    Hh, W = z.shape
    r = Bm.shape[1]
    n = W + r
    I_W = torch.eye(W, device=DEV, dtype=dt)
    Kf = (1 - ws) * sf2 * V3.matern52_1d(W, lx, DEV) + 1e-9 * I_W
    pf = math.exp(-1.0 / ly_f)
    Bt = torch.tensor(Bm, device=DEV, dtype=dt)
    F = torch.zeros(n, n, device=DEV, dtype=dt)
    F[:W, :W] = pf * I_W
    F[W:, W:] = torch.tensor(A, device=DEV, dtype=dt)
    Q = torch.zeros(n, n, device=DEV, dtype=dt)
    Q[:W, :W] = (1 - pf ** 2) * Kf
    Q[W:, W:] = torch.tensor(Qu, device=DEV, dtype=dt)
    P = torch.zeros(n, n, device=DEV, dtype=dt)
    P[:W, :W] = Kf
    P[W:, W:] = torch.tensor(Pu0, device=DEV, dtype=dt)
    Hf = torch.cat([I_W, Bt], 1)
    Y = torch.tensor(z - mean, device=DEV, dtype=dt)
    V = torch.tensor(vis, device=DEV)
    m = torch.zeros(n, device=DEV, dtype=dt)
    s2 = sn2 + 1e-9
    mf, Pf, mp, Pp, ll = [], [], [], [], 0.0
    for i in range(Hh):
        if i > 0:
            m = F @ m
            P = F @ P @ F.T + Q
            P = 0.5 * (P + P.T)
        mp.append(m); Pp.append(P)
        o = torch.nonzero(V[i]).squeeze(1)
        if o.numel():
            Ho = Hf[o]
            PHt = P @ Ho.T
            Sm = Ho @ PHt + s2 * torch.eye(o.numel(), device=DEV, dtype=dt)
            L = torch.linalg.cholesky(Sm)
            innov = Y[i, o] - Ho @ m
            al = torch.cholesky_solve(innov[:, None], L)[:, 0]
            ll += float(-0.5 * innov @ al - torch.log(torch.diagonal(L)).sum() - 0.5 * o.numel() * math.log(2 * math.pi))
            m = m + PHt @ al
            P = P - PHt @ torch.cholesky_solve(PHt.T, L)
            P = 0.5 * (P + P.T)
        mf.append(m); Pf.append(P)
    slow = torch.stack([x[W:] for x in mf]).cpu().numpy()

    def out(ms, Ps):
        mu = ms[:W] + Bt @ ms[W:]
        var = torch.diagonal(Ps[:W, :W]) + 2 * (Ps[:W, W:] * Bt).sum(1) + ((Bt @ Ps[W:, W:]) * Bt).sum(1)
        return mu, var

    if not smooth:
        rows = [out(a_, b_) for a_, b_ in zip(mf, Pf)]
    else:
        J = torch.zeros(n, n, device=DEV, dtype=dt)
        J[W:, W:] = 1e-7 * torch.eye(r, device=DEV, dtype=dt)
        ms, Ps = mf[-1], Pf[-1]
        rows = [out(ms, Ps)]
        for i in range(Hh - 2, -1, -1):
            Lp, info = torch.linalg.cholesky_ex(Pp[i + 1])                # jitter only if needed (it biases the gain)
            if int(info):
                Lp = torch.linalg.cholesky(Pp[i + 1] + J)
            Gn = torch.cholesky_solve(F @ Pf[i], Lp).T                 # Pf F^T Pp^-1
            ms = mf[i] + Gn @ (ms - mp[i + 1])
            Ps = Pf[i] + Gn @ (Ps - Pp[i + 1]) @ Gn.T
            Ps = 0.5 * (Ps + Ps.T)
            rows.append(out(ms, Ps))
        rows = rows[::-1]
    mu = torch.stack([x[0] for x in rows]).cpu().numpy() + mean
    var = torch.stack([x[1] for x in rows]).clamp_min(0).cpu().numpy() + sn2
    return mu, np.sqrt(var), ll, slow


def stabilise(A, rho=0.985):
    lam, Vv = np.linalg.eig(A)
    lam_c = lam * np.minimum(1.0, rho / np.maximum(np.abs(lam), 1e-12))
    return np.real(Vv @ np.diag(lam_c) @ np.linalg.inv(Vv))


def fit_dmd(Zc, pairs, r_s, hankel=False):
    """Zc: (H, W) centred image; pairs: rows t with t and t+1 usable (t-1 too for Hankel).
    -> B (W x R), A, Qu (unscaled), Pu0 (unscaled), info."""
    rows = sorted(set(pairs) | {t + 1 for t in pairs})
    _, _, Vt = np.linalg.svd(Zc[rows], full_matrices=False)
    Bm = Vt[:r_s].T
    U = Zc @ Bm                                                          # (H, r_s); only usable rows are read
    if hankel:
        pairs = [t for t in pairs if t - 1 in rows or (t - 1 >= 0 and t - 1 in set(pairs))]
        U0 = np.stack([np.concatenate([U[t], U[t - 1]]) for t in pairs], 1)
        U1 = np.stack([np.concatenate([U[t + 1], U[t]]) for t in pairs], 1)
        Bm = np.concatenate([Bm, np.zeros_like(Bm)], 1)
    else:
        U0, U1 = U[pairs].T, U[[t + 1 for t in pairs]].T
    R = U0.shape[0]
    reg = 1e-3 * np.trace(U0 @ U0.T) / R
    Af = U1 @ U0.T @ np.linalg.inv(U0 @ U0.T + reg * np.eye(R))
    Ab = U0 @ U1.T @ np.linalg.inv(U1 @ U1.T + reg * np.eye(R))
    fb = 0
    if np.linalg.cond(Ab) < 1e6:
        Sq = sl.sqrtm(Af @ np.linalg.inv(Ab))
        if np.all(np.isfinite(Sq)) and np.abs(np.imag(Sq)).max() <= 0.05:
            A_raw, fb = np.real(Sq), 1
    if not fb:
        A_raw = Af
    A = stabilise(A_raw)
    E = U1 - A @ U0
    Qu = 0.8 * np.cov(E) + 0.2 * np.diag(E.var(1)) + 1e-6 * np.eye(R)
    Pu0 = sl.solve_discrete_lyapunov(A, Qu)
    Pu0 = 0.5 * (Pu0 + Pu0.T)
    return Bm, A, Qu, Pu0, dict(fbdmd=fb, rho=float(np.abs(np.linalg.eigvals(A)).max()),
                                n_complex=int((np.abs(np.imag(np.linalg.eigvals(A))) > 1e-6).sum()))


def scaled(Bm, Qu, Pu0, ws, sf2, W):
    c = ws * sf2 * W / max(float(np.trace(Bm @ Pu0 @ Bm.T)), 1e-9)
    return c * Qu, c * Pu0


def usable_pairs(ctx, hankel=False):
    full = ctx.all(1)
    P = [t for t in range(len(full) - 1) if full[t] and full[t + 1] and (not hankel or (t > 0 and full[t - 1]))]
    return P


# ----------------------------------------------------------------------------- experts
def one_state(z, ctx, hp, smooth=True):
    sf2, mean = hp.sf2 + hp.sc2, float(z[ctx].mean())
    best = max(LY, key=lambda ly: V3.kalman_rows(z, ctx, math.exp(-1.0 / ly), sf2, hp.lx, hp.sn2, mean, smooth=False)[2])
    mu, sd, _ = V3.kalman_rows(z, ctx, math.exp(-1.0 / best), sf2, hp.lx, hp.sn2, mean)
    return mu, sd, best


def dmd_predict(z, ctx, hp, ly_f, r_s, ws, hankel):
    sf2, mean = hp.sf2 + hp.sc2, float(z[ctx].mean())
    pairs = usable_pairs(ctx, hankel)
    if len(pairs) < 2 * r_s * (2 if hankel else 1) + 5:
        return None
    Bm, A, Qu, Pu0, inf = fit_dmd(np.where(ctx, z - mean, 0.0), pairs, r_s, hankel)
    Qs, Ps = scaled(Bm, Qu, Pu0, ws, sf2, z.shape[1])
    mu, sd, ll, _ = kalman_rows_dmd(z, ctx, sf2, hp.lx, hp.sn2, mean, ly_f, ws, Bm, A, Qs, Ps)
    return mu, sd, inf


def dmd_expert(z, ctx, hp, hankel):
    """causal selection of (r_s, ws) on the last 25 intact context rows, then refit on the full context."""
    mu0, sd0, ly0 = one_state(z, ctx, hp)
    full = np.where(ctx.all(1))[0]
    T = full.max() + 1 if full.size else 0
    meta = dict(ly_f=ly0, used_dmd=0, r_s=0, ws=0.0)
    if T < 60:
        return mu0, sd0, meta
    cv = ctx.copy()
    cv[T - 25:] = False
    val = np.zeros_like(ctx)
    val[T - 25:T] = ctx[T - 25:T]
    crps = lambda m, s: float(V3.crps(z[val], m[val], s[val]))
    m1, s1, _ = one_state(z, cv, hp)
    base = crps(m1, s1)
    grid = [(8, w) for w in S1.WS] if hankel else [(r, w) for r in (8, 12) for w in S1.WS]
    res = []
    for r_s, w in grid:
        p = dmd_predict(z, cv, hp, ly0, r_s, w, hankel)
        if p is not None:
            res.append((crps(p[0], p[1]), r_s, w))
    meta |= dict(cv_one_state=base, cv_best=min(res)[0] if res else np.inf)
    if not res or min(res)[0] >= base:
        return mu0, sd0, meta
    _, r_s, w = min(res)
    p = dmd_predict(z, ctx, hp, ly0, r_s, w, hankel)
    if p is None:
        return mu0, sd0, meta
    return p[0], p[1], meta | dict(used_dmd=1, r_s=r_s, ws=w, **p[2])


# ----------------------------------------------------------------------------- Phase A
def test():
    rng = np.random.default_rng(1)
    Hh = W = 16
    r = 4
    z = rng.standard_normal((Hh, W))
    vis = rng.random((Hh, W)) > 0.3
    vis[-5:] = False
    sf2, lx, sn2, mean, lyf, ws = 1.3, 2.5, 0.05, 0.1, 3, 0.35
    Bm = np.linalg.qr(rng.standard_normal((W, r)))[0]
    th = (0.4, 1.1)                                                      # two complex pairs, radius 0.95 and 0.8
    Rb = lambda a, t: a * np.array([[np.cos(t), -np.sin(t)], [np.sin(t), np.cos(t)]])
    T_ = rng.standard_normal((r, r)) + 2 * np.eye(r)
    A = T_ @ sl.block_diag(Rb(0.95, th[0]), Rb(0.8, th[1])) @ np.linalg.inv(T_)  # non-symmetric
    Qu = 0.3 * np.eye(r) + 0.05 * np.ones((r, r))
    Pu0 = sl.solve_discrete_lyapunov(A, Qu)
    Qs, Ps = scaled(Bm, Qu, Pu0, ws, sf2, W)
    t0 = time.time()
    mu, sd, ll, _ = kalman_rows_dmd(z, vis, sf2, lx, sn2, mean, lyf, ws, Bm, A, Qs, Ps)
    ou = np.exp(-np.abs(np.subtract.outer(np.arange(Hh), np.arange(Hh))) / lyf)
    Kf = ((1 - ws) * sf2 * V3.matern52_1d(W, lx, DEV)).cpu().numpy() + 1e-9 * np.eye(W)
    K = np.kron(ou, Kf)
    for y in range(Hh):
        for y2 in range(Hh):
            k = y2 - y
            Cu = np.linalg.matrix_power(A, k) @ Ps if k >= 0 else (np.linalg.matrix_power(A, -k) @ Ps).T
            K[y2 * W:(y2 + 1) * W, y * W:(y + 1) * W] += Bm @ Cu @ Bm.T
    assert np.abs(K - K.T).max() < 1e-10
    v = vis.ravel()
    yv = (z - mean).ravel()[v]
    Lc = np.linalg.cholesky(K[np.ix_(v, v)] + (sn2 + 1e-9) * np.eye(v.sum()))
    al = np.linalg.solve(Lc.T, np.linalg.solve(Lc, yv))
    Ks = K[:, v]
    mu_b = (Ks @ al).reshape(Hh, W) + mean
    Vb = np.linalg.solve(Lc, Ks.T)
    sd_b = np.sqrt(np.diag(K) - (Vb * Vb).sum(0) + sn2).reshape(Hh, W)
    ll_b = -0.5 * yv @ al - np.log(np.diag(Lc)).sum() - 0.5 * v.sum() * math.log(2 * math.pi)
    dm, dsd, dll = np.abs(mu - mu_b).max(), np.abs(sd - sd_b).max(), abs(ll - ll_b)
    print(f"Phase A exactness ({time.time() - t0:.1f}s): max|Δmu| {dm:.2e}  max|Δsd| {dsd:.2e}  |Δll| {dll:.2e}")
    assert dm < 1e-6 and dsd < 1e-6 and dll < 1e-5, "EXACTNESS TEST FAILED"
    # stability: real image, DMD fit on the top 179 rows, 77-row open-loop forecast
    s = sorted([x for x in H.samples("afm_height") if x.kind == "cutoff" and x.id not in B.LOCK], key=lambda x: x.id)[0]
    zz = np.nan_to_num(s.z)
    ctx = ~s.mask
    hp = G.fit_hyper(zz, ctx, np.random.default_rng(0), DEV)
    for hk, r_s in ((False, 12), (True, 8)):
        sf2 = hp.sf2 + hp.sc2
        mean = float(zz[ctx].mean())
        pairs = usable_pairs(ctx, hk)
        Bm, A, Qu, Pu0, inf = fit_dmd(np.where(ctx, zz - mean, 0.0), pairs, r_s, hk)
        Qs, Ps = scaled(Bm, Qu, Pu0, 0.35, sf2, 256)
        mu, sd, _, slow = kalman_rows_dmd(zz, ctx, sf2, hp.lx, hp.sn2, mean, 8, 0.35, Bm, A, Qs, Ps)
        c = max(pairs) + 2
        nrm = np.linalg.norm(slow[c - 1:], axis=1)
        P = Ps.copy()
        for _ in range(77):
            P = A @ P @ A.T + Qs
            np.linalg.cholesky(P)
        ok = np.all(np.isfinite(mu)) and np.all(np.isfinite(sd)) and nrm.max() <= 10 * max(nrm[0], 1e-9) and nrm[-1] <= nrm[0] + 1e-9
        print(f"stability {'Hankel' if hk else 'fbDMD'} r_s {r_s}: {inf}; ||m_slow|| {nrm[0]:.3g} -> max {nrm.max():.3g} "
              f"-> {nrm[-1]:.3g} over {len(nrm) - 1} open-loop rows; P_u SPD all 77 steps; finite {ok}")
        assert ok, "STABILITY TEST FAILED"
    print("PASS")


# ----------------------------------------------------------------------------- Phase B
_CASES = None


def band(ctx_rows_end, depth):
    m = np.zeros((256, 256), bool)
    m[ctx_rows_end - depth:ctx_rows_end] = True
    return m


def cases():
    global _CASES
    if _CASES is not None:
        return _CASES
    _CASES = []
    for ds in B.DS:
        Ss = H.samples(ds)
        cut = sorted([x for x in Ss if x.kind == "cutoff" and x.id not in B.LOCK], key=lambda x: x.id)[:3]
        blob = sorted([x for x in Ss if x.kind == "blobs" and x.id not in B.LOCK], key=lambda x: x.id)[:1]
        for s, (e, d) in [(x, (179, 50)) for x in cut] + [(x, (256, 77)) for x in blob]:
            vis = ~s.mask
            rows = np.arange(256)[:, None] < e - d
            h = {"test": band(e, d) & vis, "cal0": band(e - d, d) & vis, "cal1": band(e - d, d // 2) & vis}
            ctx = {"test": vis & rows}
            for k in ("cal0", "cal1"):
                ctx[k] = ctx["test"] & ~h[k]
            _CASES.append(dict(ds=ds, s=s, set="S2" if s.kind == "cutoff" else "S1'", h=h, ctx=ctx))
    return _CASES


def experts(c):
    p = os.path.join(ROOT, "experts", f"{c['s'].id}.npz")
    if os.path.exists(p):
        q = np.load(p)
        return {k: q[k] for k in q.files}
    s = c["s"]
    z = np.nan_to_num(s.z)
    zw, back = B.working(c)
    t0 = time.time()
    hp = G.fit_hyper(zw, c["ctx"]["test"], np.random.default_rng(0), DEV)
    out = {"hp": np.array([hp.ly, hp.lx, hp.sf2, hp.sn2, hp.sc2, hp.mean])}
    for k in HIDES:
        h, ctx = c["h"][k], c["ctx"][k]
        mg, sg = back(*G.gp_predict(zw, ctx, h, hp, DEV, 24, 12, rng=np.random.default_rng(0)))
        out |= {f"{k}_y": z[h], f"{k}_mg": mg[h], f"{k}_sg": np.maximum(sg[h], 1e-9), f"{k}_a": V3.activity(z, ctx)[h]}
    out["sec"] = time.time() - t0
    B.atomic_savez(p, **out)
    return out


def kalman_variant(v, zw, ctx, hp):
    if v == "D0":
        mu, sd, ly = one_state(zw, ctx, hp)
        return mu, sd, dict(ly_f=ly)
    if v == "D1":
        return S1.slow_expert(zw, ctx, hp)
    return dmd_expert(zw, ctx, hp, hankel=(v == "D3"))


def run(v, budget):
    t0 = time.time()
    cs = cases()
    todo = [c for c in cs if not os.path.exists(os.path.join(ROOT, v, f"{c['s'].id}.npz"))]
    print(f"{v}: {len(cs) - len(todo)}/{len(cs)} done", flush=True)
    for c in todo:
        if time.time() - t0 > budget:
            print("budget spent; rerun to continue", flush=True)
            return
        E = experts(c)
        hp = B.hyper(E)
        zw, back = B.working(c)
        t1 = time.time()
        pred, meta = {}, None
        for k in HIDES:
            h = c["h"][k]
            mk, sk, inf = kalman_variant(v, zw, c["ctx"][k], hp)
            mk, sk = back(mk, sk)
            mk, sk = mk[h], np.maximum(sk[h], 1e-9)
            pred[k] = V3.fuse(E[f"{k}_mg"], E[f"{k}_sg"], mk, sk)
            if k == "test":
                meta, kk = inf, (mk, sk)
        mu, sd, g, a = B.calibrate(c, E, pred)
        sec = time.time() - t1 + float(E["sec"])
        meta = {k: (float(x) if np.ndim(x) == 0 else x) for k, x in meta.items()} | dict(gamma=float(g), alpha=float(a))
        B.atomic_savez(os.path.join(ROOT, v, f"{c['s'].id}.npz"), mean=mu, std=sd, mean_k=kk[0], std_k=kk[1], sec=sec,
                       meta_json=json.dumps(meta))
        print(f"  {v} {c['s'].id:20s} {c['set']:3s} {sec:5.1f}s {json.dumps(meta)}", flush=True)
    print("all done", flush=True)


def score(v):
    from skimage.metrics import structural_similarity
    rows = []
    for c in cases():
        p = os.path.join(ROOT, v, f"{c['s'].id}.npz")
        if not os.path.exists(p):
            continue
        q = np.load(p)
        s, h = c["s"], c["h"]["test"]
        z = np.nan_to_num(s.z)
        R = s.vis_range_z
        ssim = []
        for mu in (q["mean"], q["mean_k"]):
            T, P = np.where(c["ctx"]["test"], z, 0.0), np.where(c["ctx"]["test"], z, 0.0)
            T[h], P[h] = z[h], mu
            ssim.append(float(structural_similarity(T, P, data_range=R, gaussian_weights=True, sigma=1.5,
                                                    use_sample_covariance=False, full=True)[1][h].mean()))
        mk = C.image_metrics(z[h], q["mean_k"], q["std_k"], R)
        rows.append(dict(ds=c["ds"], kind=c["set"], id=s.id, sec=float(q["sec"]), ssim=ssim[0], meta=json.loads(str(q["meta_json"])),
                         k_crps=mk["crps"], k_nrmse=mk["nrmse"], k_ssim=ssim[1], **C.image_metrics(z[h], q["mean"], q["std"], R)))
    return rows


def report():
    vs = [v for v in ("D0", "D1", "D2", "D3") if os.path.isdir(os.path.join(ROOT, v))]
    Sc = {v: score(v) for v in vs}
    MET = B.MET
    mean = lambda rows, m: float(np.mean([r[m] for r in rows]))
    L = ["# E48 — DMD-driven slow states for cutoff (local, 15 images)\n",
         "### 1. Master table (fused + calibrated; plain mean over the 15 test bands)\n",
         "| variant | n | " + " | ".join(MET) + " | Kalman-only CRPS | Kalman-only NRMSE | sec/img |", "|---|---|" + "---|" * (len(MET) + 3)]
    for v in vs:
        R = Sc[v]
        L.append(f"| {v} | {len(R)} | " + " | ".join(f"{mean(R, x):.4f}" if x != "psnr" else f"{mean(R, x):.2f}" for x in MET)
                 + f" | {mean(R, 'k_crps'):.4f} | {mean(R, 'k_nrmse'):.4f} | {np.median([r['sec'] for r in R]):.1f} |")
    L += ["\n### 2. Per dataset (fused CRPS / NRMSE / CalErr / Cov90)\n",
          "| dataset | " + " | ".join(vs) + " |", "|---|" + "---|" * len(vs)]
    for ds in B.DS:
        cells = []
        for v in vs:
            R = [r for r in Sc[v] if r["ds"] == ds]
            cells.append(f"{mean(R, 'crps'):.4f} / {mean(R, 'nrmse'):.4f} / {mean(R, 'calib_error'):.3f} / {mean(R, 'coverage_90'):.2f}")
        L.append(f"| {ds} | " + " | ".join(cells) + " |")
    L += ["\n### 3. Paired per-image ΔCRPS and ΔNRMSE vs D0 and vs D1 (mean %, 95% bootstrap CI, wins)\n",
          "| variant | vs | ΔCRPS | wins | ΔNRMSE | wins |", "|---|---|---|---|---|---|"]
    rng = np.random.default_rng(0)
    for v in vs:
        for ref in ("D0", "D1"):
            if v == ref or ref not in Sc or v in ("D0",) or (v == "D1" and ref == "D1"):
                continue
            i0 = {r["id"]: r for r in Sc[ref]}
            cells = []
            for x in ("crps", "nrmse"):
                d = np.array([r[x] / i0[r["id"]][x] - 1 for r in Sc[v] if r["id"] in i0])
                bs = [np.mean(rng.choice(d, d.size)) for _ in range(4000)]
                cells += [f"{100 * d.mean():+.1f}% [{100 * np.percentile(bs, 2.5):+.1f}, {100 * np.percentile(bs, 97.5):+.1f}]",
                          f"{(d < 0).sum()}/{d.size}"]
            L.append(f"| {v} | {ref} | " + " | ".join(cells) + " |")
    for v in ("D2", "D3"):
        if v in Sc:
            u = [r for r in Sc[v] if r["meta"].get("used_dmd")]
            L.append(f"\n{v}: DMD used on {len(u)}/{len(Sc[v])} test bands; r_s {[r['meta']['r_s'] for r in u]}, "
                     f"ws {[r['meta']['ws'] for r in u]}, complex eigenvalues {[r['meta'].get('n_complex') for r in u]}, "
                     f"fbDMD (not forward fallback) {sum(r['meta'].get('fbdmd', 0) for r in u)}/{len(u)}")
    txt = "\n".join(L)
    print(txt)
    os.makedirs(ROOT, exist_ok=True)
    open(os.path.join(ROOT, "report.md"), "w").write(txt)
    open(os.path.join(H.LOG_DIR, "e48_dmd.md"), "w").write(txt)


if __name__ == "__main__":
    torch.set_num_threads(int(os.environ.get("OMP_NUM_THREADS", 4)))
    cmd = sys.argv[1]
    if cmd == "test":
        test()
    elif cmd == "run":
        run(sys.argv[2], float(sys.argv[sys.argv.index("--budget") + 1]) if "--budget" in sys.argv else 1e9)
    else:
        report()
