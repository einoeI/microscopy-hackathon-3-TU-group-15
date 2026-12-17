"""
M3, M4, M5 for bench_next_gen.py (registered there into METHODS). Each returns {hide: (mu, sd)} at the hide pixels in
original normalised units; calibration and scoring are the bench's.
  M3  non-local Bayesian patch predictor (7x7 patches, top-32 fully visible matches, softmax weights) fused with the
      cached Kalman expert; pixels whose patch has < 4 visible pixels are left to the Kalman (sd = 1e6)
  M4  TabPFN regressor trained in context on the image's own 2 calibration hides (10 features from the cached experts),
      predicting the test hide (mean + 5/95 % quantiles -> sd)
  M5  Bayesian AR(2)-regularised low-rank factorisation Z ~ U V^T (rank 16; AR(2) prior on the row factors, smoothness
      prior on the column factors; empirical Bayes; Laplace block-diagonal variances) fused with the cached GP expert
"""
import math
import time

import numpy as np
import torch
import torch.nn.functional as F

import bench_next_gen as B

DEV = B.DEV


# ----------------------------------------------------------------------------- M3: NL-Bayes patches
@torch.no_grad()
def nl_predict(z, ctx, tgt, sn2, r=3, K=32, max_cand=16000, chunk=2048, seed=0):
    Hh, W = z.shape
    P = 2 * r + 1
    Z = torch.tensor(np.where(ctx, z, 0.0), device=DEV)[None, None]
    M = torch.tensor(ctx.astype(float), device=DEV)[None, None]
    Zp, Mp = F.pad(Z, (r, r, r, r)), F.pad(M, (r, r, r, r))
    patches = F.unfold(Zp, P)[0].T            # (H*W, P*P)
    masks = F.unfold(Mp, P)[0].T
    full = (masks.sum(1) == P * P).cpu().numpy()
    cand = np.nonzero(full)[0]
    rng = np.random.default_rng(seed)
    if cand.size > max_cand:
        cand = np.sort(rng.choice(cand, max_cand, replace=False))
    tr, tc = np.nonzero(tgt)
    mu = np.zeros(z.shape); sd = np.full(z.shape, 1e6)
    if cand.size < K:
        return mu, sd, np.zeros(z.shape, bool)
    Pc = patches[torch.tensor(cand, device=DEV)]
    Pc2 = (Pc ** 2).T
    centre = Pc[:, (P * P) // 2]
    tidx = torch.tensor(tr * W + tc, device=DEV)
    ok_all = np.zeros(z.shape, bool)
    for b in range(0, len(tidx), chunk):
        ti = tidx[b:b + chunk]
        Pt, Mt = patches[ti], masks[ti]
        nv = Mt.sum(1)
        d2 = ((Mt * Pt * Pt).sum(1, keepdim=True) - 2 * (Mt * Pt) @ Pc.T + Mt @ Pc2) / nv.clamp_min(1)[:, None]
        d2 = d2.clamp_min(0)
        top, idx = torch.topk(d2, K, dim=1, largest=False)
        tau2 = top.median(1, keepdim=True).values.clamp_min(1e-12)
        w = torch.softmax(-top / (2 * tau2), 1)
        c = centre[idx]
        m = (w * c).sum(1)
        v = (w * (c - m[:, None]) ** 2).sum(1) + sn2
        ok = (nv >= 4).cpu().numpy()
        rr, cc = tr[b:b + chunk], tc[b:b + chunk]
        mu[rr[ok], cc[ok]] = m.cpu().numpy()[ok]
        sd[rr[ok], cc[ok]] = v.sqrt().cpu().numpy()[ok]
        ok_all[rr[ok], cc[ok]] = True
    return mu, sd, ok_all


def m3(c, E):
    zw, back = B.working(c)
    hp = B.hyper(E)
    out = {}
    for k in B.HIDES:
        h = c["h"][k]
        m, s, ok = nl_predict(zw, B.ctx_of(c, k), h, hp.sn2)
        mb, sb = back(m, np.where(ok, s, 1.0))
        mk, sk = E[f"{k}_mk"], E[f"{k}_sk"]
        okh = ok[h]
        mn = np.where(okh, mb[h], mk)
        sn = np.where(okh, np.maximum(sb[h], 1e-9), 1e6)
        out[k] = B.V3.fuse(mn, sn, mk, sk)
    return out


# ----------------------------------------------------------------------------- M5: Bayesian AR-regularised MF
def _dist_feature(ctx):
    from scipy.ndimage import distance_transform_edt
    return distance_transform_edt(~ctx)


@torch.no_grad()
def trmf_predict(z, ctx, sn2_floor, rank=16, iters=15, seed=0):
    Hh, W = z.shape
    dt = torch.float64
    O = torch.tensor(ctx.astype(float), device=DEV, dtype=dt)
    m0 = float(z[ctx].mean())
    Z = torch.tensor(np.where(ctx, z - m0, 0.0), device=DEV, dtype=dt)
    # init from the SVD of the zero-filled, coverage-rescaled matrix
    Uf, S, Vh = torch.linalg.svd(Z / max(float(O.mean()), 1e-3), full_matrices=False)
    U = Uf[:, :rank] * S[:rank].sqrt()
    V = Vh[:rank].T * S[:rank].sqrt()
    Ir = torch.eye(rank, device=DEV, dtype=dt)
    a1, a2, s_ar2, s_v2 = 1.0, 0.0, 1.0, 1.0
    sn2 = max(float(((Z - U @ V.T) ** 2 * O).sum() / O.sum()), sn2_floor)

    def lap(n):
        Lm = torch.zeros(n, n, device=DEV, dtype=dt)
        i = torch.arange(n - 1, device=DEV)
        Lm[i, i] += 1; Lm[i + 1, i + 1] += 1; Lm[i, i + 1] -= 1; Lm[i + 1, i] -= 1
        return Lm

    LapW = lap(W)

    def ar_prec(n, a1, a2):
        Mm = torch.zeros(n, n, device=DEV, dtype=dt)
        t = torch.arange(2, n, device=DEV)
        Mm[t, t] = 1; Mm[t, t - 1] = -a1; Mm[t, t - 2] = -a2
        Mm[0, 0] = 0.1; Mm[1, 1] = 0.1; Mm[1, 0] = -0.1 * a1      # weak prior on the first two rows
        return Mm.T @ Mm

    def solve_block(Fac, Zm, Om, prior):
        """unknowns X (n x r): data blocks sum_obs f f^T / sn2 + prior (kron) -> mean, block-diagonal covariances."""
        n = Zm.shape[0]
        Bd = torch.einsum("ij,ja,jb->iab", Om, Fac, Fac) / sn2           # (n, r, r)
        rhs = (Om * Zm) @ Fac / sn2                                         # (n, r)
        Pm = torch.kron(prior, Ir)
        idx = torch.arange(n, device=DEV)
        Pm.view(n, rank, n, rank)[idx, :, idx, :] += Bd
        Pm += 1e-6 * torch.eye(n * rank, device=DEV, dtype=dt)
        L = torch.linalg.cholesky(Pm)
        X = torch.cholesky_solve(rhs.reshape(-1, 1), L).reshape(n, rank)
        return X, L

    for it in range(iters):
        V, _ = solve_block(U, Z.T, O.T, LapW / s_v2 + 1e-3 * torch.eye(W, device=DEV, dtype=dt))
        U, _ = solve_block(V, Z, O, ar_prec(Hh, a1, a2) / s_ar2)
        # empirical Bayes updates
        Xp = torch.stack([U[1:-1], U[:-2]], -1).reshape(-1, 2)
        yv = U[2:].reshape(-1)
        coef = torch.linalg.lstsq(Xp, yv[:, None]).solution[:, 0]
        a1, a2 = float(coef[0]), float(coef[1])
        if abs(a2) >= 1 or a1 + a2 >= 1 or a2 - a1 >= 1:                     # keep AR(2) stationary
            a1, a2 = min(max(a1, -0.99), 0.99), 0.0
        s_ar2 = max(float(((U[2:] - a1 * U[1:-1] - a2 * U[:-2]) ** 2).mean()), 1e-8)
        s_v2 = max(float(((V[1:] - V[:-1]) ** 2).mean()), 1e-8)
        sn2 = max(float(((Z - U @ V.T) ** 2 * O).sum() / O.sum()), sn2_floor)
    # Laplace block-diagonal posterior covariances at the final factors
    V, LV = solve_block(U, Z.T, O.T, LapW / s_v2 + 1e-3 * torch.eye(W, device=DEV, dtype=dt))
    U, LU = solve_block(V, Z, O, ar_prec(Hh, a1, a2) / s_ar2)

    def blocks(L, n):
        Inv = torch.cholesky_inverse(L)
        idx = torch.arange(n, device=DEV)
        return Inv.view(n, rank, n, rank)[idx, :, idx, :]                   # (n, r, r)

    SU, SV = blocks(LU, Hh), blocks(LV, W)
    mu = U @ V.T + m0
    var = torch.einsum("ja,iab,jb->ij", V, SU, V) + torch.einsum("ia,jab,ib->ij", U, SV, U) + sn2
    return mu.cpu().numpy(), var.sqrt().cpu().numpy()


def m5(c, E):
    zw, back = B.working(c)
    hp = B.hyper(E)
    out = {}
    for k in B.HIDES:
        h = c["h"][k]
        m, s = trmf_predict(zw, B.ctx_of(c, k), hp.sn2)
        m, s = back(m, s)
        out[k] = B.V3.fuse(m[h], np.maximum(s[h], 1e-9), E[f"{k}_mg"], E[f"{k}_sg"])
    return out


# ----------------------------------------------------------------------------- M4: TabPFN in-context regression
def m4(c, E):
    from tabpfn import TabPFNRegressor
    s = c["s"]
    Hh, W = s.mask.shape
    feats = {}
    for k in B.HIDES:
        h = c["h"][k]
        r_, c_ = np.nonzero(h)
        dist = _dist_feature(B.ctx_of(c, k))[h]
        mg, sg, mk, sk = E[f"{k}_mg"], E[f"{k}_sg"], E[f"{k}_mk"], E[f"{k}_sk"]
        feats[k] = np.stack([r_ / Hh, c_ / W, mg, sg, mk, sk, mg - mk, np.abs(mg - mk), dist, E[f"{k}_a"]], 1)
    Xtr = np.concatenate([feats["cal0"], feats["cal1"]])
    ytr = np.concatenate([E["cal0_y"], E["cal1_y"]])
    rng = np.random.default_rng(0)
    sel = rng.choice(len(ytr), min(3000, len(ytr)), replace=False)
    model = TabPFNRegressor(device="cuda" if torch.cuda.is_available() else "cpu", random_state=0)
    model.fit(Xtr[sel], ytr[sel])
    out = {}
    for k in B.HIDES:
        if k == "test":
            Xk = feats[k]
        else:   # calibration hides are the training data: predict them out-of-fold (other hide) for an honest alpha
            other = "cal1" if k == "cal0" else "cal0"
            m2 = TabPFNRegressor(device="cuda" if torch.cuda.is_available() else "cpu", random_state=0)
            yo = E[f"{other}_y"]
            so = rng.choice(len(yo), min(3000, len(yo)), replace=False)
            m2.fit(feats[other][so], yo[so])
            q = m2.predict(feats[k], output_type="full", quantiles=[0.05, 0.5, 0.95])
            out[k] = (np.asarray(q["mean"]), np.maximum((np.asarray(q["quantiles"][2]) - np.asarray(q["quantiles"][0])) / (2 * 1.644854), 1e-9))
            continue
        q = model.predict(Xk, output_type="full", quantiles=[0.05, 0.5, 0.95])
        out[k] = (np.asarray(q["mean"]), np.maximum((np.asarray(q["quantiles"][2]) - np.asarray(q["quantiles"][0])) / (2 * 1.644854), 1e-9))
    return out


METHODS = {"M3": m3, "M4": m4, "M5": m5}
