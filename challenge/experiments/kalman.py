"""
Whole-line Kalman / RTS smoother along the slow scan axis (rows).

State x_r = the whole row r (W values). Line to line:
    x_{r+1} = phi * x_r + w_r,     w_r ~ N(0, (1 - phi^2) * sf2 * K_col)
    y_r     = x_r[visible] + v_r,  v_r ~ N(0, sn2 I)
K_col = Matern-5/2 across the row (length lx). Stationary variance sf2 * K_col, i.e. a separable
GP: exponential kernel along the slow axis x Matern-5/2 along the fast axis, solved exactly over the
whole image (no tiles). phi = exp(-1/ly_exp) is picked per image by maximum likelihood (grid).
Returns the smoothed mean and the predictive std (state variance + sn2) of every pixel.
"""

import math

import numpy as np
import torch


def matern52_1d(n, l, device):
    x = torch.arange(n, device=device, dtype=torch.float64)
    d = (x[:, None] - x[None, :]).abs() / l
    s = math.sqrt(5.0) * d
    return (1 + s + s * s / 3) * torch.exp(-s)


@torch.no_grad()
def kalman_rows(z, vis, phi, sf2, lx, sn2, mean=0.0, device="cuda", smooth=True):
    """-> mu, sd (H, W) numpy, and the log-likelihood of the visible data."""
    dev = torch.device(device)
    H, W = z.shape
    Kc = sf2 * matern52_1d(W, lx, dev) + 1e-9 * torch.eye(W, device=dev, dtype=torch.float64)
    Q = (1 - phi ** 2) * Kc
    Y = torch.tensor(z - mean, device=dev)
    V = torch.tensor(vis, device=dev)
    m = torch.zeros(W, device=dev, dtype=torch.float64)
    P = Kc.clone()
    mf, Pf, mp, Pp = [], [], [], []
    ll = 0.0
    for r in range(H):
        if r > 0:
            m = phi * m
            P = phi * phi * P + Q
        mp.append(m)
        Pp.append(P)
        o = torch.nonzero(V[r]).squeeze(1)
        if o.numel():
            S = P[o][:, o] + sn2 * torch.eye(o.numel(), device=dev, dtype=torch.float64)
            L = torch.linalg.cholesky(S)
            innov = Y[r, o] - m[o]
            a = torch.cholesky_solve(innov[:, None], L)[:, 0]
            ll += float(-0.5 * innov @ a - torch.log(torch.diagonal(L)).sum() - 0.5 * o.numel() * math.log(2 * math.pi))
            PHt = P[:, o]
            m = m + PHt @ a
            P = P - PHt @ torch.cholesky_solve(PHt.T, L)
            P = 0.5 * (P + P.T)
        mf.append(m)
        Pf.append(P)
    if not smooth:
        return None, None, ll
    ms, Ps = mf[-1], Pf[-1]
    out_m = [ms]
    out_v = [torch.diagonal(Ps).clone()]
    for r in range(H - 2, -1, -1):
        # G = Pf_r phi Pp_{r+1}^{-1}
        Lp = torch.linalg.cholesky(Pp[r + 1] + 1e-9 * torch.eye(W, device=dev, dtype=torch.float64))
        G = torch.cholesky_solve(phi * Pf[r], Lp).T          # (Pp^{-1} phi Pf)^T = phi Pf Pp^{-1}
        ms = mf[r] + G @ (ms - mp[r + 1])
        Ps = Pf[r] + G @ (Ps - Pp[r + 1]) @ G.T
        Ps = 0.5 * (Ps + Ps.T)
        out_m.append(ms)
        out_v.append(torch.diagonal(Ps).clone())
    mu = torch.stack(out_m[::-1]).cpu().numpy() + mean
    var = torch.stack(out_v[::-1]).clamp_min(0).cpu().numpy() + sn2
    return mu, np.sqrt(var), ll


class KalmanRows:
    """Predictor. Column length scale, signal and noise variance from the GP's fitted hyperparameters
    (gp.hyper); phi chosen by marginal likelihood on the context pixels."""

    LY = (1, 2, 4, 8, 16, 32, 64, 128)

    def __init__(self, gp, device="cuda"):
        self.gp, self.dev = gp, device
        self.chosen = {}

    def __call__(self, s, z, ctx, tgt):
        hp = self.gp.hyper(s, z)
        sf2 = hp.sf2 + hp.sc2
        mean = float(z[ctx].mean())
        best = None
        for ly in self.LY:
            phi = math.exp(-1.0 / ly)
            _, _, ll = kalman_rows(z, ctx, phi, sf2, hp.lx, hp.sn2, mean, self.dev, smooth=False)
            if best is None or ll > best[1]:
                best = (phi, ll, ly)
        self.chosen[s.id] = best[2]
        mu, sd, _ = kalman_rows(z, ctx, best[0], sf2, hp.lx, hp.sn2, mean, self.dev)
        return mu, sd


class FixedHyper:
    """Hyperparameters from a saved dict {id: {ly, lx, sf2, sn2, sc2, mean}} (gp_v1 fits) -> CPU-only use."""

    def __init__(self, path):
        import json
        self.hp = json.load(open(path))

    def hyper(self, s, z):
        from types import SimpleNamespace
        return SimpleNamespace(**self.hp[s.id])


@torch.no_grad()
def kalman_sample(z, vis, phi, sf2, lx, sn2, mean=0.0, n=20, device="cpu", seed=0, noise=True):
    """Joint posterior samples of the whole image (forward filter, backward sampling).
    -> (n, H, W) array; with noise=True each sample includes the white measurement noise (sn2),
    i.e. samples of what the instrument would have recorded."""
    dev = torch.device(device)
    g = torch.Generator(device=dev).manual_seed(seed)
    H, W = z.shape
    I = torch.eye(W, device=dev, dtype=torch.float64)
    Kc = sf2 * matern52_1d(W, lx, dev) + 1e-9 * I
    Q = (1 - phi ** 2) * Kc
    Y = torch.tensor(z - mean, device=dev)
    V = torch.tensor(vis, device=dev)
    m = torch.zeros(W, device=dev, dtype=torch.float64)
    P = Kc.clone()
    mf, Pf, mp, Pp = [], [], [], []
    for r in range(H):
        if r > 0:
            m = phi * m
            P = phi * phi * P + Q
        mp.append(m); Pp.append(P)
        o = torch.nonzero(V[r]).squeeze(1)
        if o.numel():
            S = P[o][:, o] + sn2 * torch.eye(o.numel(), device=dev, dtype=torch.float64)
            L = torch.linalg.cholesky(S)
            PHt = P[:, o]
            m = m + PHt @ torch.cholesky_solve((Y[r, o] - m[o])[:, None], L)[:, 0]
            P = P - PHt @ torch.cholesky_solve(PHt.T, L)
            P = 0.5 * (P + P.T)
        mf.append(m); Pf.append(P)

    def draw(mu, C):
        Lc = torch.linalg.cholesky(C + 1e-8 * I)
        return mu[None] + (Lc @ torch.randn(W, n, device=dev, dtype=torch.float64, generator=g)).T

    X = torch.zeros(n, H, W, device=dev, dtype=torch.float64)
    X[:, H - 1] = draw(mf[-1], Pf[-1])
    for r in range(H - 2, -1, -1):
        Lp = torch.linalg.cholesky(Pp[r + 1] + 1e-9 * I)
        G = torch.cholesky_solve(phi * Pf[r], Lp).T
        Cr = Pf[r] - G @ Pp[r + 1] @ G.T
        Cr = 0.5 * (Cr + Cr.T)
        Lc = torch.linalg.cholesky(Cr + 1e-8 * I)
        mu_r = mf[r][None] + (X[:, r + 1] - mp[r + 1][None]) @ G.T
        X[:, r] = mu_r + (Lc @ torch.randn(W, n, device=dev, dtype=torch.float64, generator=g)).T
    if noise:
        X = X + math.sqrt(sn2) * torch.randn(n, H, W, device=dev, dtype=torch.float64, generator=g)
    return X.cpu().numpy() + mean
