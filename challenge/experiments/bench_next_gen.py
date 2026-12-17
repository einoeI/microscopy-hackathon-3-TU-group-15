"""
Next-generation feasibility screen (M0-M5) on a stratified 30-image mini benchmark. Local only: 0 server calls,
0 lockbox images; gp_kalman_fusion_v3.py and outputs/final/final_v3/ are only imported / never modified.

Benchmark: per (dataset, mask kind) the first sorted NON-lockbox image -> 30 images. Test hide h_test =
validation_hides(seed=42, n_draws=1) (real-geometry hide of the image's own kind), ctx_bench = visible & ~h_test.
Two calibration hides drawn inside ctx_bench (validation_hides on the image with mask | h_test, seed 0, n_draws 2).
All hyperparameters are fitted on ctx_bench (the test pixels never inform anything).
Calibration (all methods, as final_v3 step 7 but on 2 draws): STEM alpha only; other datasets gamma (activity weight)
chosen by CRPS on a RANDOM 4000-pixel subsample per hide (E44 fix) + alpha. STEM: GP-type experts run on sqrt(x),
each expert back-transformed exactly before fusion (as final_v3).
Scores: the 9 official metrics on h_test (SSIM locally, over the hidden pixels), range = visible range; per kind mean over
datasets, then equal mean over the 6 kinds. Also the median seconds per image (all 3 hides incl. calibration).

    python bench_next_gen.py run <M> [--budget S]     M in M0, M1a, M1b, M2, M3, M4, M5 (M0 first: it caches the experts)
    python bench_next_gen.py report M0,M1a,...
Cache: outputs/feasibility/next_gen/<M>/<id>.npz (mu, sd at h_test, sec), experts/<id>.npz (M0 expert outputs).
"""
import dataclasses
import json
import math
import os
import sys
import time

import numpy as np
import torch

import harness as H
import common as C

sys.path.insert(0, H.CH)
import gp_inpaint as G  # noqa: E402
import gp_kalman_fusion_v3 as V3  # noqa: E402

DS = ["kpfm", "stem", "afm_height", "pfm_amplitude", "topography"]
KINDS = C.KINDS
LOCK = set(json.load(open(os.path.join(H.LOG_DIR, "lockbox.json")))["ids"])
ROOT = os.path.join(C.DEFAULT_OUT_DIR, "feasibility", "next_gen")
DEV = V3.DEV
HIDES = ("test", "cal0", "cal1")
MET = ["nrmse", "nmae", "psnr", "ssim", "pearson", "crps", "calib_error", "coverage_90", "unc_err_corr"]


# ----------------------------------------------------------------------------- benchmark definition
_CASES = None


def cases():
    global _CASES
    if _CASES is None:
        _CASES = []
        for ds in DS:
            S = H.samples(ds)
            pool = C.build_pool(S)
            for kind in KINDS:
                s = sorted([x for x in S if x.kind == kind and x.id not in LOCK], key=lambda x: x.id)[0]
                h_test = C.validation_hides([s], pool, seed=42, n_draws=1)[0][1]
                s2 = dataclasses.replace(s, mask=s.mask | h_test)
                cal = [h for _, h in C.validation_hides([s2], pool, seed=0, n_draws=2)]
                _CASES.append(dict(ds=ds, s=s, h={"test": h_test, "cal0": cal[0], "cal1": cal[1]},
                                   ctx_bench=~s.mask & ~h_test))
    return _CASES


def ctx_of(c, k):
    return c["ctx_bench"] if k == "test" else c["ctx_bench"] & ~c["h"][k]


def working(c):
    """working image (sqrt for STEM) and the per-expert back-transform to original normalised units."""
    s = c["s"]
    if c["ds"] == "stem":
        st = V3.sqrt_sample(s)
        return np.nan_to_num(st.z), (lambda m, sd: V3.back(s, st, m, sd))
    return np.nan_to_num(s.z), (lambda m, sd: (m, sd))


def atomic_savez(path, **arrs):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path + ".tmp", "wb") as fh:
        np.savez_compressed(fh, **arrs)
    os.replace(path + ".tmp", path)


# ----------------------------------------------------------------------------- M0 experts (cached)
def expert_path(sid):
    return os.path.join(ROOT, "experts", f"{sid}.npz")


def experts(c):
    """M0's GP and Kalman outputs (original normalised units) at each hide + hyperparameters; cached per image."""
    p = expert_path(c["s"].id)
    if os.path.exists(p):
        q = np.load(p)
        return {k: q[k] for k in q.files}
    s = c["s"]
    z = np.nan_to_num(s.z)
    zw, back = working(c)
    t0 = time.time()
    hp = G.fit_hyper(zw, c["ctx_bench"], np.random.default_rng(0), DEV)
    out = {"hp": np.array([hp.ly, hp.lx, hp.sf2, hp.sn2, hp.sc2, hp.mean])}
    for k in HIDES:
        h, ctx = c["h"][k], ctx_of(c, k)
        t1 = time.time()
        mg, sg = G.gp_predict(zw, ctx, h, hp, DEV, 24, 12, rng=np.random.default_rng(0))
        tg = time.time() - t1
        mk, sk = V3.kalman_expert(zw, ctx, hp)
        mg, sg = back(mg, sg)
        mk, sk = back(mk, sk)
        out |= {f"{k}_y": z[h], f"{k}_mg": mg[h], f"{k}_sg": np.maximum(sg[h], 1e-9), f"{k}_mk": mk[h],
                f"{k}_sk": np.maximum(sk[h], 1e-9), f"{k}_a": V3.activity(z, ctx)[h], f"{k}_tg": tg,
                f"{k}_tk": time.time() - t1 - tg}
    out["sec"] = time.time() - t0
    atomic_savez(p, **out)
    return out


def hyper(E):
    ly, lx, sf2, sn2, sc2, mean = E["hp"]
    return G.Hyper(ly, lx, sf2, sn2, sc2, mean)


# ----------------------------------------------------------------------------- calibration (step 7, 2 draws)
def choose_gamma_random(recs):
    rng = np.random.default_rng(0)
    idx = [rng.choice(q["y"].size, 4000, replace=False) if q["y"].size > 4000 else slice(None) for q in recs]

    def score(g):
        a = V3.fit_scale(recs, g)
        return np.mean([V3.crps(q["y"][i], q["mu"][i], a * q["sd"][i] * (1 + g * q["a"][i])) for q, i in zip(recs, idx)])
    return min(V3.GAMMAS, key=score)


def calibrate(c, E, pred):
    """pred: {hide: (mu, sd)} at the hide pixels -> calibrated (mu, sd) at h_test, gamma, alpha."""
    stem = c["ds"] == "stem"
    recs = [dict(y=E[f"{k}_y"], mu=pred[k][0], sd=np.maximum(pred[k][1], 1e-9), a=0.0 if stem else E[f"{k}_a"])
            for k in ("cal0", "cal1")]
    g = 0.0 if stem else choose_gamma_random(recs)
    a = V3.fit_scale(recs, g)
    mu, sd = pred["test"]
    return mu, np.maximum(sd, 1e-9) * a * (1 + g * (0.0 if stem else E["test_a"])), g, a


# ----------------------------------------------------------------------------- methods
def m0(c, E):
    return {k: V3.fuse(E[f"{k}_mg"], E[f"{k}_sg"], E[f"{k}_mk"], E[f"{k}_sk"]) for k in HIDES}


# ---- M1: rotated-anisotropy nearest-neighbour (Vecchia-type) GP
def _m52(r):
    s = math.sqrt(5.0) * r
    return (1 + s + s * s / 3) * torch.exp(-s)


def _rot_dist(X1, X2, l1, l2, th):
    dy = X1[..., :, None, 0] - X2[..., None, :, 0]
    dx = X1[..., :, None, 1] - X2[..., None, :, 1]
    c, s = torch.cos(th), torch.sin(th)
    a, b = (dy * c + dx * s) / l1, (-dy * s + dx * c) / l2
    return torch.sqrt((a * a + b * b).clamp_min(1e-12))


def fit_rotated(z, vis, hp0, rng, n_windows=6, win=40, n_pts=350, steps=100, lr=0.05):
    """Rotated anisotropic Matern-5/2 (l1, l2, theta) by ML on random visible windows (as G.fit_hyper),
    initialised at the axis-aligned fit (l1 = ly, l2 = lx, theta = 0)."""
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
        return dict(l1=hp0.ly, l2=hp0.lx, th=0.0)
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
        K = raw[3].exp() * _m52(_rot_dist(X, X, l1, l2, raw[2])) + (raw[4].exp() + 1e-6) * eye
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
    """Nearest-neighbour GP: each target conditioned on 32 nearest + 16 strided farther context pixels (no tiles)."""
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
        K = rp["sf2"] * _m52(_rot_dist(Xn, Xn, rp["l1"], rp["l2"], th)) + sc2 \
            + (rp["sn2"] + 1e-6) * torch.eye(m, device=DEV, dtype=torch.float64)
        k = (rp["sf2"] * _m52(_rot_dist(Xt, Xn, rp["l1"], rp["l2"], th)) + sc2)[:, 0, :]
        L = torch.linalg.cholesky(K)
        a = torch.cholesky_solve(yn[..., None], L)[..., 0]
        v = torch.linalg.solve_triangular(L, k[..., None], upper=False)[..., 0]
        mu.append((k * a).sum(1) + mean)
        var.append((prior - (v * v).sum(1)).clamp_min(rp["sn2"]))
    out_m, out_s = np.zeros(z.shape), np.zeros(z.shape)
    out_m[tr, tc] = torch.cat(mu).cpu().numpy()
    out_s[tr, tc] = torch.cat(var).sqrt().cpu().numpy()
    return out_m, out_s


def vecchia_expert(c, E):
    zw, back = working(c)
    hp = hyper(E)
    rp = fit_rotated(zw, c["ctx_bench"], hp, np.random.default_rng(0))
    out = {}
    for k in HIDES:
        m, s = vecchia_predict(zw, ctx_of(c, k), c["h"][k], rp, hp.sc2, hp.mean)
        m, s = back(m, s)
        out[k] = (m[c["h"][k]], np.maximum(s[c["h"][k]], 1e-9))
    return out, rp


def m1a(c, E):
    return vecchia_expert(c, E)[0]


def m1b(c, E):
    v = vecchia_expert(c, E)[0]
    return {k: V3.fuse(v[k][0], v[k][1], E[f"{k}_mk"], E[f"{k}_sk"]) for k in HIDES}


# ---- M2: anisotropic non-stationary SPDE-GMRF on the whole image
def structure_tensor(z, ctx, sigma=2.0, rho=4.0):
    from scipy.ndimage import gaussian_filter
    w = gaussian_filter(ctx.astype(float), sigma)
    u = gaussian_filter(np.where(ctx, z, 0.0), sigma) / np.maximum(w, 1e-6)
    conf = np.clip(w / 0.5, 0, 1)                        # no orientation where the fill has no support
    gy, gx = np.gradient(u)
    Jxx, Jxy, Jyy = (gaussian_filter(v * conf, rho) for v in (gx * gx, gx * gy, gy * gy))
    tr = Jxx + Jyy
    dif = np.sqrt((Jxx - Jyy) ** 2 + 4 * Jxy ** 2)
    l1, l2 = (tr + dif) / 2, (tr - dif) / 2
    coh = ((l1 - l2) / np.maximum(l1 + l2, 1e-12)) ** 2
    ang = 0.5 * np.arctan2(2 * Jxy, Jxx - Jyy)            # direction of the gradient (normal to edges)
    return np.cos(ang), np.sin(ang), coh * conf


def gmrf_predict(z, ctx, hp, n_samples=64, aniso=0.9, seed=0):
    import scipy.sparse as sp
    from scipy.sparse.linalg import splu
    Hh, W = z.shape
    N = Hh * W
    nx, ny, coh = structure_tensor(z, ctx)
    # D = S (I - aniso*coh n n^T) S with S = diag(lx, ly): Matern(nu = 1) lengths lx, ly, shortened across edges
    a_ = aniso * coh
    Dxx = hp.lx ** 2 * (1 - a_ * nx * nx)
    Dyy = hp.ly ** 2 * (1 - a_ * ny * ny)
    Dxy = -hp.lx * hp.ly * a_ * nx * ny
    ex = sp.diags([-np.ones(W), np.ones(W - 1)], [0, 1], shape=(W, W)).tolil(); ex[W - 1, W - 1] = 0
    ey = sp.diags([-np.ones(Hh), np.ones(Hh - 1)], [0, 1], shape=(Hh, Hh)).tolil(); ey[Hh - 1, Hh - 1] = 0
    Gx = sp.kron(sp.eye(Hh), ex.tocsr()).tocsr()        # Neumann: no difference across the border
    Gy = sp.kron(ey.tocsr(), sp.eye(W)).tocsr()
    Gm = sp.vstack([Gx, Gy]).tocsr()
    Wd = sp.bmat([[sp.diags(Dxx.ravel()), sp.diags(Dxy.ravel())], [sp.diags(Dxy.ravel()), sp.diags(Dyy.ravel())]])
    Lop = (Gm.T @ Wd @ Gm).tocsr()
    kap2 = 8.0                                            # nu = 1 in 2-D: correlation length sqrt(8 nu)/kappa = 1 x S
    A = (kap2 * sp.eye(N) + Lop).tocsr()
    s2 = hp.sf2 + hp.sc2
    tau = 1.0 / (4 * math.pi * kap2 * hp.lx * hp.ly * s2)
    v = ctx.ravel().astype(float)
    sn2 = max(hp.sn2, 1e-4)
    P = (tau * (A.T @ A) + sp.diags(v / sn2)).tocsc()
    m0 = float(z[ctx].mean())
    lu = splu(P)
    mu = lu.solve(v * (z.ravel() - m0) / sn2)
    rng = np.random.default_rng(seed)
    E1 = rng.standard_normal((N, n_samples))
    E2 = rng.standard_normal((N, n_samples))
    Xs = lu.solve(math.sqrt(tau) * (A.T @ E1) + (v / math.sqrt(sn2))[:, None] * E2)   # x ~ N(0, P^-1) exactly
    var = (Xs ** 2).mean(1) + hp.sn2
    return (mu + m0).reshape(Hh, W), np.sqrt(var).reshape(Hh, W)


def m2(c, E):
    zw, back = working(c)
    hp = hyper(E)
    out = {}
    for k in HIDES:
        m, s = gmrf_predict(zw, ctx_of(c, k), hp)
        m, s = back(m, s)
        out[k] = (m[c["h"][k]], np.maximum(s[c["h"][k]], 1e-9))
    return out


METHODS = {"M0": m0, "M1a": m1a, "M1b": m1b, "M2": m2}


# ----------------------------------------------------------------------------- runner
def run(mid, budget):
    if mid not in METHODS:                                    # M3-M5 live in next_gen_methods.py
        import next_gen_methods as N
        METHODS.update(N.METHODS)
    t0 = time.time()
    todo = [c for c in cases() if not os.path.exists(os.path.join(ROOT, mid, f"{c['s'].id}.npz"))]
    print(f"{mid}: {30 - len(todo)}/30 done", flush=True)
    for c in todo:
        if time.time() - t0 > budget:
            print("budget spent; rerun to continue", flush=True)
            return False
        E = experts(c)
        t1 = time.time()
        pred = METHODS[mid](c, E)
        sec = time.time() - t1
        if mid == "M0":
            sec = float(E["sec"])                              # expert computation is M0's cost
        elif mid in ("M1b", "M3", "M5"):
            sec += sum(float(E[f"{k}_tk" if mid != "M5" else f"{k}_tg"]) for k in HIDES)   # + the reused expert
        mu, sd, g, a = calibrate(c, E, pred)
        atomic_savez(os.path.join(ROOT, mid, f"{c['s'].id}.npz"), mu=mu, sd=sd, sec=sec, gamma=g, alpha=a)
        print(f"  {mid} {c['s'].id:20s} {c['s'].kind:15s} {sec:5.1f}s gamma {g:g} alpha {a:.2f}", flush=True)
    print("all done", flush=True)
    return True


# ----------------------------------------------------------------------------- scoring
def score(mid):
    from skimage.metrics import structural_similarity
    rows = []
    for c in cases():
        p = os.path.join(ROOT, mid, f"{c['s'].id}.npz")
        if not os.path.exists(p):
            continue
        q = np.load(p)
        s, h = c["s"], c["h"]["test"]
        z = np.nan_to_num(s.z)
        R = s.vis_range_z
        m = C.image_metrics(z[h], q["mu"], q["sd"], R)
        base = np.where(c["ctx_bench"], z, 0.0)
        T, P = base.copy(), base.copy()
        T[h], P[h] = z[h], q["mu"]
        _, smap = structural_similarity(T, P, data_range=R, gaussian_weights=True, sigma=1.5,
                                        use_sample_covariance=False, full=True)
        rows.append(dict(ds=c["ds"], kind=s.kind, id=s.id, sec=float(q["sec"]), ssim=float(smap[h].mean()), **m))
    return rows


def agg(rows, ds=None, kind=None):
    R = [r for r in rows if (ds is None or r["ds"] == ds) and (kind is None or r["kind"] == kind)]
    kinds = sorted({r["kind"] for r in R})
    out = {m: float(np.mean([np.mean([r[m] for r in R if r["kind"] == k]) for k in kinds])) for m in MET}
    out["sec"] = float(np.median([r["sec"] for r in R]))
    out["n"] = len(R)
    return out


def report(mids):
    S = {m: score(m) for m in mids}
    L = ["### Master table (30-image benchmark, h_test pixels; mean over datasets per kind, then over the 6 kinds)\n",
         "| method | n | " + " | ".join(MET) + " | sec/img (median) |", "|---|---|" + "---|" * (len(MET) + 1)]
    for m in mids:
        a = agg(S[m])
        L.append(f"| {m} | {a['n']} | " + " | ".join(f"{a[x]:.4f}" if x != "psnr" else f"{a[x]:.2f}" for x in MET)
                 + f" | {a['sec']:.1f} |")

    def delta_table(title, groups, key):
        T = [f"\n### {title} (vs M0)\n", "| method | " + " | ".join(groups) + " |", "|---|" + "---|" * len(groups)]
        for m in mids[1:]:
            cells = []
            for g in groups:
                a, b = agg(S["M0"], **{key: g}), agg(S[m], **{key: g})
                cells.append(f"NRMSE {100 * (b['nrmse'] / a['nrmse'] - 1):+.1f}% · CRPS {100 * (b['crps'] / a['crps'] - 1):+.1f}% · "
                             f"SSIM {b['ssim'] - a['ssim']:+.3f} · CalErr {100 * (b['calib_error'] / a['calib_error'] - 1):+.0f}% · "
                             f"UncR {b['unc_err_corr'] - a['unc_err_corr']:+.3f}")
            T.append(f"| {m} | " + " | ".join(cells) + " |")
        return T
    L += delta_table("Per-dataset deltas", DS, "ds")
    L += delta_table("Per-mask-kind deltas", KINDS, "kind")
    txt = "\n".join(L)
    print(txt)
    open(os.path.join(ROOT, "report_" + "_".join(mids) + ".md"), "w").write(txt)
    return txt


if __name__ == "__main__":
    torch.set_num_threads(int(os.environ.get("OMP_NUM_THREADS", 4)))
    if sys.argv[1] == "run":
        run(sys.argv[2], float(sys.argv[sys.argv.index("--budget") + 1]) if "--budget" in sys.argv else 1e9)
    else:
        report(sys.argv[2].split(","))
