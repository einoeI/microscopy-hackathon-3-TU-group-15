"""
Next-gen screen 2 (after E47 / E48), same 30-image stratified benchmark as bench_next_gen (M0-M5), same calibration
(2 hides, gamma by random 4000-pixel subsample), outputs in outputs/feasibility/next_gen/<method>/<id>.npz.

    V31  final_v3.1 reference: M1b (rotated NN-GP + Kalman) on STEM, M0 (tiled GP + Kalman) elsewhere
    E49  locally oriented non-stationary NN-GP (Paciorek-Schervish Matern-5/2) + Kalman, all datasets.
         Sigma(x) = (1 - q kappa) Sigma0 + s kappa lbar^2 e_par e_par^T: Sigma0 = per-image rotated fit (M1b), kappa = local
         structure-tensor coherence, e_par = along-edge direction; (s, q) by exact GP likelihood on visible windows,
         s = q = 0 (= the M1b kernel) is in the grid.
    E50  per-image Yeo-Johnson warp (lambda by warped-GP likelihood incl. the Jacobian) -> final_v3 experts in warped space,
         each expert back-transformed by 7-point Gauss-Hermite, then fused (as v3.1 does with sqrt on STEM).
         Applies to all datasets (STEM: replaces the sqrt; tiled GP, so compare STEM with M0 as well as V31).

    python next_gen2.py run <V31|E49|E50> [--budget S]
    python next_gen2.py report <methods...>
"""
import json
import math
import os
import sys
import time

import numpy as np
import torch
from scipy.ndimage import gaussian_filter

import harness as H
import common as C
import bench_next_gen as B

V3, G, DEV = B.V3, B.G, B.DEV
ROOT = B.ROOT


# ----------------------------------------------------------------------------- E49: non-stationary NN-GP
def sigma0(rp):
    c, s = math.cos(rp["th"]), math.sin(rp["th"])
    u1, u2 = np.array([c, s]), np.array([-s, c])                       # (y, x) directions of l1, l2 (as _rot_dist)
    return rp["l1"] ** 2 * np.outer(u1, u1) + rp["l2"] ** 2 * np.outer(u2, u2)


def structure(z, vis, rho=(4.0, 12.0, 32.0), pre=1.0):
    """local coherence kappa (H, W) and along-edge unit vector e (H, W, 2) from visible pixels only;
    the integration scale grows where the context is sparse (diffuses the orientation into masks)."""
    v = vis.astype(float)
    zs = gaussian_filter(z * v, pre) / np.maximum(gaussian_filter(v, pre), 1e-6)
    gy, gx = np.zeros_like(z), np.zeros_like(z)
    gy[1:-1] = (zs[2:] - zs[:-2]) / 2
    gx[:, 1:-1] = (zs[:, 2:] - zs[:, :-2]) / 2
    w = v.copy()
    w[1:-1] *= v[2:] * v[:-2]
    w[:, 1:-1] *= v[:, 2:] * v[:, :-2]
    w[[0, -1]] = 0
    w[:, [0, -1]] = 0
    J = None
    full = max(float(w.mean()), 1e-9)                                     # weight density of the visible area
    for i, r in enumerate(rho):
        cw = gaussian_filter(w, r)
        Jr = [gaussian_filter(w * a, r) / np.maximum(cw, 1e-12) for a in (gy * gy, gy * gx, gx * gx)]
        ok = (cw > 0.25 * full) if i < len(rho) - 1 else (cw > 1e-9)       # the last scale fills the rest
        if J is None:
            J = [np.where(ok, x, np.nan) for x in Jr]
        else:
            J = [np.where(np.isnan(a) & ok, x, a) for a, x in zip(J, Jr)]
    J = [np.nan_to_num(a) for a in J]
    a, b, d = J
    tr = a + d
    disc = np.sqrt(np.maximum((a - d) ** 2 / 4 + b * b, 0))
    l1, l2 = tr / 2 + disc, tr / 2 - disc
    kappa = ((l1 - l2) / np.maximum(l1 + l2, 1e-12)) ** 2
    # eigenvector of the larger eigenvalue = gradient direction; the edge direction is perpendicular
    gyv, gxv = b, l1 - a
    bad = (np.abs(gyv) + np.abs(gxv)) < 1e-12
    gyv, gxv = np.where(bad, l1 - d, gyv), np.where(bad, b, gxv)
    nrm = np.maximum(np.hypot(gyv, gxv), 1e-12)
    gyv, gxv = gyv / nrm, gxv / nrm
    e = np.stack([-gxv, gyv], -1)                                       # rotate the gradient by 90 degrees
    e = np.where(bad[..., None] & (nrm[..., None] < 1e-11), np.array([0.0, 1.0]), e)
    return kappa, e


def sigma_map(S0, kappa, e, s, q):
    lbar2 = math.sqrt(np.linalg.det(S0))
    S = (1 - q * kappa)[..., None, None] * S0 + (s * kappa * lbar2)[..., None, None] * (e[..., :, None] * e[..., None, :])
    return S


def _ns_kernel(X1, S1, X2, S2, sf2):
    """Paciorek-Schervish Matern-5/2: X (..., m, 2), S (..., m, 2, 2) -> (..., m1, m2)."""
    Sa = 0.5 * (S1[..., :, None, :, :] + S2[..., None, :, :, :])
    det = Sa[..., 0, 0] * Sa[..., 1, 1] - Sa[..., 0, 1] * Sa[..., 1, 0]
    d = X1[..., :, None, :] - X2[..., None, :, :]
    Qf = (Sa[..., 1, 1] * d[..., 0] ** 2 - 2 * Sa[..., 0, 1] * d[..., 0] * d[..., 1] + Sa[..., 0, 0] * d[..., 1] ** 2) / det
    d1 = S1[..., 0, 0] * S1[..., 1, 1] - S1[..., 0, 1] ** 2
    d2 = S2[..., 0, 0] * S2[..., 1, 1] - S2[..., 0, 1] ** 2
    pref = d1[..., :, None] ** 0.25 * d2[..., None, :] ** 0.25 / torch.sqrt(det)
    return sf2 * pref * B._m52(torch.sqrt(Qf.clamp_min(1e-12)))


def window_sets(z, vis, rng, n_windows=6, win=40, n_pts=350):
    Hh, W = z.shape
    out = []
    for _ in range(200):
        if len(out) >= n_windows:
            break
        y0, x0 = rng.integers(0, Hh - win + 1), rng.integers(0, W - win + 1)
        r, cc = np.nonzero(vis[y0:y0 + win, x0:x0 + win])
        if r.size < n_pts:
            continue
        idx = rng.choice(r.size, n_pts, replace=False)
        out.append((r[idx] + y0, cc[idx] + x0))
    return out


@torch.no_grad()
def window_nll(z, wins, Smap, sf2, sn2):
    X = torch.tensor(np.stack([np.stack([r, c], -1) for r, c in wins]).astype(float), device=DEV)
    S = torch.tensor(np.stack([Smap[r, c] for r, c in wins]), device=DEV)
    Y = torch.tensor(np.stack([z[r, c] - z[r, c].mean() for r, c in wins]), device=DEV)
    n = X.shape[1]
    K = _ns_kernel(X, S, X, S, sf2) + (sn2 + 1e-6) * torch.eye(n, device=DEV, dtype=torch.float64)
    L, info = torch.linalg.cholesky_ex(K)
    if int(info.max()):
        return np.inf
    a = torch.cholesky_solve(Y[..., None], L)
    return float((0.5 * (Y[..., None] * a).sum((-1, -2)) + torch.log(torch.diagonal(L, dim1=-2, dim2=-1)).sum(-1)).mean())


S_GRID = (0.0, 1.0, 3.0, 8.0)
Q_GRID = (0.0, 0.5)


@torch.no_grad()
def ns_vecchia(z, ctx, tgt, Smap, sf2, sn2, sc2, mean, m_near=32, m_far=16, k_pool=160, batch=4096):
    from scipy.spatial import cKDTree
    cr, cc = np.nonzero(ctx)
    tr, tc = np.nonzero(tgt)
    _, idx = cKDTree(np.stack([cr, cc], -1)).query(np.stack([tr, tc], -1), k=k_pool)
    idx = np.concatenate([idx[:, :m_near], idx[:, m_near::(k_pool - m_near) // m_far][:, :m_far]], 1)
    Xc = torch.tensor(np.stack([cr, cc], -1).astype(float), device=DEV)
    Sc = torch.tensor(Smap[cr, cc], device=DEV)
    yc = torch.tensor(z[cr, cc] - mean, device=DEV)
    Xt_all = torch.tensor(np.stack([tr, tc], -1).astype(float), device=DEV)
    St_all = torch.tensor(Smap[tr, tc], device=DEV)
    I_all = torch.tensor(idx, device=DEV)
    prior = sf2 + sc2 + sn2
    mu, var = [], []
    for b in range(0, len(tr), batch):
        I = I_all[b:b + batch]
        Xn, Sn, yn = Xc[I], Sc[I], yc[I]
        Xt, St = Xt_all[b:b + batch][:, None], St_all[b:b + batch][:, None]
        m = I.shape[1]
        K = _ns_kernel(Xn, Sn, Xn, Sn, sf2) + sc2 + (sn2 + 1e-6) * torch.eye(m, device=DEV, dtype=torch.float64)
        k = (_ns_kernel(Xt, St, Xn, Sn, sf2) + sc2)[:, 0, :]
        L = torch.linalg.cholesky(K)
        a = torch.cholesky_solve(yn[..., None], L)[..., 0]
        v = torch.linalg.solve_triangular(L, k[..., None], upper=False)[..., 0]
        mu.append((k * a).sum(1) + mean)
        var.append((prior - (v * v).sum(1)).clamp_min(sn2))
    out_m, out_s = np.zeros(z.shape), np.zeros(z.shape)
    out_m[tr, tc] = torch.cat(mu).cpu().numpy()
    out_s[tr, tc] = torch.cat(var).sqrt().cpu().numpy()
    return out_m, out_s


def e49(c, E):
    zw, back = B.working(c)
    hp = B.hyper(E)
    rp = B.fit_rotated(zw, c["ctx_bench"], hp, np.random.default_rng(0))
    S0 = sigma0(rp)
    kap, e = structure(zw, c["ctx_bench"])
    wins = window_sets(zw, c["ctx_bench"], np.random.default_rng(1))
    nll = {(s, q): window_nll(zw, wins, sigma_map(S0, kap, e, s, q), rp["sf2"], rp["sn2"])
           for s in S_GRID for q in Q_GRID if not (s == 0 and q > 0)}
    s, q = min(nll, key=nll.get)
    out = {}
    for k in B.HIDES:
        ctx, h = B.ctx_of(c, k), c["h"][k]
        kk, ee = structure(zw, ctx) if k != "test" else (kap, e)
        m, sd = ns_vecchia(zw, ctx, h, sigma_map(S0, kk, ee, s, q), rp["sf2"], rp["sn2"], hp.sc2, hp.mean)
        m, sd = back(m, sd)
        out[k] = V3.fuse(m[h], np.maximum(sd[h], 1e-9), E[f"{k}_mk"], E[f"{k}_sk"])
    meta = dict(s=s, q=q, dnll=nll[(0.0, 0.0)] - nll[(s, q)], kappa_mean=float(kap.mean()),
                l1=rp["l1"], l2=rp["l2"], th=rp["th"])
    return out, meta


# ----------------------------------------------------------------------------- E50: Yeo-Johnson warped GP-Kalman
LAMS = (-1.0, -0.5, 0.0, 0.5, 1.0, 1.5, 2.0)
GH_X, GH_W = np.polynomial.hermite.hermgauss(7)


def yj(x, lam):
    x = np.asarray(x, float)
    out = np.empty_like(x)
    p = x >= 0
    out[p] = np.log1p(x[p]) if abs(lam) < 1e-9 else ((1 + x[p]) ** lam - 1) / lam
    out[~p] = -np.log1p(-x[~p]) if abs(lam - 2) < 1e-9 else -((1 - x[~p]) ** (2 - lam) - 1) / (2 - lam)
    return out


def yj_inv(t, lam):
    t = np.asarray(t, float)
    out = np.empty_like(t)
    p = t >= 0
    if abs(lam) < 1e-9:
        out[p] = np.expm1(t[p])
    else:
        out[p] = np.maximum(1 + lam * t[p], 1e-12) ** (1 / lam) - 1
    if abs(lam - 2) < 1e-9:
        out[~p] = -np.expm1(-t[~p])
    else:
        out[~p] = 1 - np.maximum(1 - (2 - lam) * t[~p], 1e-12) ** (1 / (2 - lam))
    return out


def yj_logjac(x, lam):
    return (lam - 1) * np.sign(x) * np.log1p(np.abs(x))


def warp_params(z, vis):
    """centre / scale so the warp acts on O(1) values: u = (z - c) / s."""
    v = z[vis]
    return float(np.median(v)), float(max(v.std(), 1e-9))


def choose_lambda(z, vis, hp, rng):
    c0, s0 = warp_params(z, vis)
    wins = window_sets(z, vis, rng)
    S0 = np.diag([hp.ly ** 2, hp.lx ** 2])
    Smap = np.broadcast_to(S0, z.shape + (2, 2))
    res = {}
    for lam in LAMS:
        u = (z - c0) / s0
        t = yj(u, lam)
        tv = t[vis]
        sc = max(tv.std(), 1e-9)
        tz = t / sc
        # Jacobian of z -> tz on the window pixels: log|g'(u)| - log s0 - log sc
        lj = np.mean([yj_logjac(u[r, cc], lam).sum() - r.size * (math.log(s0) + math.log(sc)) for r, cc in wins])
        res[lam] = window_nll(tz, wins, Smap, hp.sf2, hp.sn2) - lj
    lam = min(res, key=res.get)
    return lam, res, (c0, s0)


def back_gh(m, s, lam, c0, s0, sc, zlim):
    """mean, std of z = c0 + s0 * yj_inv(sc * t), t ~ N(m, s^2), by 7-point Gauss-Hermite. For lambda < 0 the inverse
    warp has a finite asymptote, so quadrature nodes are clipped to the plausible range zlim (visible range +- its width)."""
    T = m[..., None] + math.sqrt(2) * s[..., None] * GH_X
    Z = np.clip(c0 + s0 * yj_inv(sc * T, lam), *zlim)
    w = GH_W / math.sqrt(math.pi)
    mu = (Z * w).sum(-1)
    var = ((Z - mu[..., None]) ** 2 * w).sum(-1)
    return mu, np.sqrt(np.maximum(var, 1e-18))


def e50(c, E):
    s = c["s"]
    z = np.nan_to_num(s.z)
    hp0 = B.hyper(E)
    lam, res, (c0, s0) = choose_lambda(z, c["ctx_bench"], hp0, np.random.default_rng(1))
    meta = dict(lam=lam, dnll=res[1.0] - res[lam])
    if lam == 1.0:                                            # identity warp = final_v3.1 (V31) exactly
        return v31(c, E)[0], meta
    u = (z - c0) / s0
    t = yj(u, lam)
    sc = max(t[c["ctx_bench"]].std(), 1e-9)
    tz = t / sc
    zv = z[c["ctx_bench"]]
    zlim = (zv.min() - (zv.max() - zv.min()), zv.max() + (zv.max() - zv.min()))
    hp = G.fit_hyper(tz, c["ctx_bench"], np.random.default_rng(0), DEV)
    out = {}
    for k in B.HIDES:
        h, ctx = c["h"][k], B.ctx_of(c, k)
        mg, sg = G.gp_predict(tz, ctx, h, hp, DEV, 24, 12, rng=np.random.default_rng(0))
        mk, sk = V3.kalman_expert(tz, ctx, hp)
        mg, sg = back_gh(mg[h], np.maximum(sg[h], 1e-9), lam, c0, s0, sc, zlim)
        mk, sk = back_gh(mk[h], np.maximum(sk[h], 1e-9), lam, c0, s0, sc, zlim)
        out[k] = V3.fuse(mg, sg, mk, sk)
    return out, meta


# ----------------------------------------------------------------------------- E51: TabICL in-context meta-fusion
TABICL_SRC = os.path.expanduser("~/external/tabicl_pkg/src")          # tabicl 2.2.1 wheel (BSD-3), extracted, no deps
_TAB = None


def _tabicl():
    global _TAB
    if _TAB is None:
        sys.path.append(TABICL_SRC)
        from tabicl import TabICLRegressor
        _TAB = TabICLRegressor
    return _TAB


def v31_experts(c, E):
    """final_v3.1's experts at each hide: (mg, sg, mk, sk); STEM expert A = rotated NN-GP."""
    if c["ds"] == "stem":
        v, _ = B.vecchia_expert(c, E)
        return {k: (v[k][0], v[k][1], E[f"{k}_mk"], E[f"{k}_sk"]) for k in B.HIDES}
    return {k: (E[f"{k}_mg"], E[f"{k}_sg"], E[f"{k}_mk"], E[f"{k}_sk"]) for k in B.HIDES}


def features(c, E, k, ex):
    from scipy.ndimage import distance_transform_edt
    h = c["h"][k]
    mg, sg, mk, sk = ex
    mf, sf = V3.fuse(mg, sg, mk, sk)
    dist = distance_transform_edt(~B.ctx_of(c, k))[h]
    r, cc = np.nonzero(h)
    X = np.stack([mf, np.log(sf), mg, np.log(sg), mk, np.log(sk), (mg - mk) / sf, E[f"{k}_a"], np.log1p(dist),
                  r / 255.0, cc / 255.0], 1)
    return X, mf, sf


def e51(c, E, n_ctx=3000, n_est=4):
    ex = v31_experts(c, E)
    F = {k: features(c, E, k, ex[k]) for k in B.HIDES}
    rng = np.random.default_rng(0)

    def fit_predict(train_keys, k):
        Xs = np.concatenate([F[t][0] for t in train_keys])
        ys = np.concatenate([(E[f"{t}_y"] - F[t][1]) / F[t][2] for t in train_keys])      # standardised residual
        if ys.size > n_ctx:
            i = rng.choice(ys.size, n_ctx, replace=False)
            Xs, ys = Xs[i], ys[i]
        reg = _tabicl()(n_estimators=n_est, device=DEV, random_state=0, verbose=False)
        reg.fit(Xs, ys)
        X, mf, sf = F[k]
        mean, var = [], []
        for j in range(0, len(X), 8192):
            o = reg.predict(X[j:j + 8192], output_type=["mean", "variance"])
            mean.append(o["mean"]); var.append(o["variance"])
        mean, var = np.concatenate(mean), np.maximum(np.concatenate(var), 1e-6)
        return mf + sf * mean, sf * np.sqrt(var)

    out = {"test": fit_predict(["cal0", "cal1"], "test"),
           "cal0": fit_predict(["cal1"], "cal0"), "cal1": fit_predict(["cal0"], "cal1")}   # cross-fitted calibration hides
    return out, dict(n_ctx=n_ctx, n_est=n_est)


# ----------------------------------------------------------------------------- reference + runner
def v31(c, E):
    return (B.m1b(c, E) if c["ds"] == "stem" else B.m0(c, E)), {}


METHODS = {"V31": v31, "E49": e49, "E50": e50, "E51": e51}


def run(mid, budget):
    t0 = time.time()
    todo = [c for c in B.cases() if not os.path.exists(os.path.join(ROOT, mid, f"{c['s'].id}.npz"))]
    print(f"{mid}: {30 - len(todo)}/30 done", flush=True)
    for c in todo:
        if time.time() - t0 > budget:
            print("budget spent; rerun to continue", flush=True)
            return
        E = B.experts(c)
        t1 = time.time()
        pred, meta = METHODS[mid](c, E)
        sec = time.time() - t1 + sum(float(E[f"{k}_tk"]) for k in B.HIDES)     # + the reused Kalman expert
        if mid == "E50" and meta["lam"] != 1.0:
            sec -= sum(float(E[f"{k}_tk"]) for k in B.HIDES)                     # recomputed inside
        mu, sd, g, a = B.calibrate(c, E, pred)
        B.atomic_savez(os.path.join(ROOT, mid, f"{c['s'].id}.npz"), mu=mu, sd=sd, sec=sec, gamma=g, alpha=a,
                       meta_json=json.dumps(meta))
        print(f"  {mid} {c['s'].id:20s} {c['s'].kind:15s} {sec:5.1f}s {json.dumps(meta)}", flush=True)
    print("all done", flush=True)


def report(mids):
    S = {m: B.score(m) for m in mids}
    MET = B.MET
    L = [f"# Next-gen screen 2 — {', '.join(mids)} (30-image benchmark, h_test, kind-mean over datasets, then over kinds)\n",
         "| method | " + " | ".join(MET) + " | sec/img |", "|---|" + "---|" * (len(MET) + 1)]
    for m in mids:
        a = B.agg(S[m])
        L.append(f"| {m} | " + " | ".join(f"{a[x]:.4f}" if x != "psnr" else f"{a[x]:.2f}" for x in MET) + f" | {a['sec']:.1f} |")
    ref = "V31"
    rng = np.random.default_rng(0)
    for m in mids:
        if m == ref:
            continue
        L += [f"\n### {m} vs {ref}, per dataset (kind mean) and paired per-image CI\n",
              "| dataset | ΔNRMSE | ΔSSIM | ΔPearson | ΔCRPS | ΔCalErr | Cov90 ref → new | ΔUncErr r |", "|---|---|---|---|---|---|---|---|"]
        for ds in B.DS + [None]:
            a, b = B.agg(S[ref], ds=ds), B.agg(S[m], ds=ds)
            L.append(f"| {ds or 'ALL'} | {100 * (b['nrmse'] / a['nrmse'] - 1):+.1f}% | {b['ssim'] - a['ssim']:+.3f} | "
                     f"{b['pearson'] - a['pearson']:+.3f} | {100 * (b['crps'] / a['crps'] - 1):+.1f}% | "
                     f"{100 * (b['calib_error'] / a['calib_error'] - 1):+.0f}% | {a['coverage_90']:.3f} → {b['coverage_90']:.3f} | "
                     f"{b['unc_err_corr'] - a['unc_err_corr']:+.3f} |")
        i0 = {r["id"]: r for r in S[ref]}
        for x in ("crps", "nrmse"):
            d = np.array([r[x] / i0[r["id"]][x] - 1 for r in S[m] if r["id"] in i0])
            bs = [np.mean(rng.choice(d, d.size)) for _ in range(4000)]
            L.append(f"per image Δ{x}: {100 * d.mean():+.2f} % [{100 * np.percentile(bs, 2.5):+.2f}, {100 * np.percentile(bs, 97.5):+.2f}], "
                     f"better on {(d < 0).sum()}/{d.size}")
        metas = []
        for c in B.cases():
            p = os.path.join(ROOT, m, f"{c['s'].id}.npz")
            if os.path.exists(p):
                q = np.load(p)
                if "meta_json" in q.files:
                    metas.append((c["s"].id, json.loads(str(q["meta_json"]))))
        if metas:
            L.append("\nselected per image: " + "; ".join(f"{i}: " + ", ".join(f"{k}={v:.3g}" if isinstance(v, float) else f"{k}={v}"
                                                                         for k, v in mm.items() if k in ("s", "q", "lam", "dnll"))
                                                    for i, mm in metas))
    txt = "\n".join(L)
    print(txt)
    open(os.path.join(H.LOG_DIR, f"next_gen2_{'_'.join(mids)}.md"), "w").write(txt)


if __name__ == "__main__":
    torch.set_num_threads(int(os.environ.get("OMP_NUM_THREADS", 4)))
    if sys.argv[1] == "run":
        run(sys.argv[2], float(sys.argv[sys.argv.index("--budget") + 1]) if "--budget" in sys.argv else 1e9)
    else:
        report(sys.argv[2:])
