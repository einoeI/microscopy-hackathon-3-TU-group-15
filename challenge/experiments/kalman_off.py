"""
Whole-line Kalman/RTS smoother with a per-scan-line offset (AFM line levelling / drift).
y[r, c] = x[r, c] + o_r + e,   o_r ~ N(0, soff2) iid per line,  e ~ N(0, sn2)
x as in kalman.py (OU between lines x Matern-5/2 along the line). Exact: the offset is one extra state with
no dynamics (A = blockdiag(phi I, 0), Q = blockdiag((1-phi^2) Kc, soff2)). The prediction of a missing pixel
is x + o_r (the truth contains its line's offset), so partially visible lines pin their own offset.
"""
import math
import numpy as np
import torch
from kalman import matern52_1d


@torch.no_grad()
def kalman_off(z, vis, phi, sf2, lx, sn2, soff2, mean=0.0, smooth=True):
    Hh, W = z.shape
    n = W + 1
    Kc = sf2 * matern52_1d(W, lx, "cpu") + 1e-9 * torch.eye(W, dtype=torch.float64)
    P0 = torch.zeros(n, n, dtype=torch.float64); P0[:W, :W] = Kc; P0[W, W] = soff2 + 1e-12
    Q = torch.zeros(n, n, dtype=torch.float64); Q[:W, :W] = (1 - phi ** 2) * Kc; Q[W, W] = soff2 + 1e-12
    a = torch.full((n,), phi, dtype=torch.float64); a[W] = 0.0
    Y = torch.tensor(z - mean)
    m = torch.zeros(n, dtype=torch.float64); P = P0.clone()
    mf, Pf, mp, Pp = [], [], [], []
    ll = 0.0
    for r in range(Hh):
        if r > 0:
            m = a * m
            P = a[:, None] * P * a[None, :] + Q
        mp.append(m); Pp.append(P)
        o = np.nonzero(vis[r])[0]
        if o.size:
            o = torch.tensor(o)
            Hm = torch.zeros(len(o), n, dtype=torch.float64)
            Hm[torch.arange(len(o)), o] = 1.0; Hm[:, W] = 1.0
            PH = P @ Hm.T
            S = Hm @ PH + sn2 * torch.eye(len(o), dtype=torch.float64)
            L = torch.linalg.cholesky(S)
            inn = Y[r, o] - Hm @ m
            al = torch.cholesky_solve(inn[:, None], L)[:, 0]
            ll += float(-0.5 * inn @ al - torch.log(torch.diagonal(L)).sum() - 0.5 * len(o) * math.log(2 * math.pi))
            m = m + PH @ al
            P = P - PH @ torch.cholesky_solve(PH.T, L)
            P = 0.5 * (P + P.T)
        mf.append(m); Pf.append(P)
    if not smooth:
        return None, None, ll
    ms, Ps = mf[-1], Pf[-1]
    M, V = [None] * Hh, [None] * Hh

    def emit(r, ms, Ps):
        M[r] = ms[:W] + ms[W]
        V[r] = torch.diagonal(Ps)[:W] + 2 * Ps[:W, W] + Ps[W, W]
    emit(Hh - 1, ms, Ps)
    for r in range(Hh - 2, -1, -1):
        Lp = torch.linalg.cholesky(Pp[r + 1] + 1e-10 * torch.eye(n, dtype=torch.float64))
        G = torch.cholesky_solve(a[:, None] * Pf[r], Lp).T     # (Pp^-1 A Pf)^T = Pf A^T Pp^-1
        ms = mf[r] + G @ (ms - mp[r + 1])
        Ps = Pf[r] + G @ (Ps - Pp[r + 1]) @ G.T
        Ps = 0.5 * (Ps + Ps.T)
        emit(r, ms, Ps)
    mu = torch.stack(M).numpy() + mean
    var = torch.stack(V).clamp_min(0).numpy() + sn2
    return mu, np.sqrt(var), ll


def _selftest():
    rng = np.random.default_rng(0)
    Hh, W = 9, 7
    z = rng.normal(size=(Hh, W)); vis = rng.random((Hh, W)) > 0.3; vis[3] = False; vis[5, :5] = False
    phi, sf2, lx, sn2, so, mean = 0.6, 1.1, 2.0, 0.05, 0.3, 0.2
    Kc = sf2 * matern52_1d(W, lx, "cpu").numpy()
    Pt = phi ** np.abs(np.subtract.outer(np.arange(Hh), np.arange(Hh)))
    K = np.kron(Pt, Kc) + np.kron(np.eye(Hh), so * np.ones((W, W)))    # cov of x + offset (the truth, noise-free)
    o = vis.ravel()
    S = K[np.ix_(o, o)] + sn2 * np.eye(o.sum())
    A = K[:, o] @ np.linalg.inv(S)
    bmu = (A @ (z.ravel()[o] - mean) + mean).reshape(Hh, W)
    bsd = np.sqrt(np.diag(K - A @ K[o]) + sn2).reshape(Hh, W)
    y = z.ravel()[o] - mean
    bll = -0.5 * y @ np.linalg.solve(S, y) - 0.5 * np.linalg.slogdet(S)[1] - 0.5 * o.sum() * math.log(2 * math.pi)
    mu, sd, ll = kalman_off(z, vis, phi, sf2, lx, sn2, so, mean)
    print("diffs", np.abs(mu - bmu).max(), np.abs(sd - bsd).max(), ll - bll)
    assert np.abs(mu - bmu).max() < 1e-6 and np.abs(sd - bsd).max() < 1e-6 and abs(ll - bll) < 1e-5
    print("kalman_off == brute-force GP (mean, std, likelihood)")


if __name__ == "__main__":
    _selftest()
