"""
General whole-image scan-line smoother (exact separable GP via Kalman/RTS), generalising kalman.py:

  slow axis (line to line): Matern-nu state-space kernel, nu = 1/2 (OU, 1 state/pixel), 3/2 (2) or 5/2 (3)
  fast axis (along a line):  Matern-5/2 (length lx), as before
  observation noise per line: R = sn2 I + sc2 * rho^|i-j|   (white + correlated fast-scan noise, optional)

  truth at a missing pixel = latent value + white noise (the correlated noise is part of the measurement too, so
  the predictive std includes sn2 + sc2; the mean includes the conditional estimate of the correlated noise).
State x_r = [x_r(component k), k < d] (dW). Prior var Pinf = P_t (x) Kc, A = A_t (x) I, Q = Pinf - A Pinf A^T.
"""
import math

import numpy as np
import torch
from scipy.linalg import expm

from kalman import matern52_1d


def ss_time(nu, ell):
    if nu == "1/2":
        return np.array([[math.exp(-1 / ell)]]), np.eye(1)
    if nu == "3/2":
        lam = math.sqrt(3) / ell
        F = np.array([[0, 1], [-lam ** 2, -2 * lam]])
        return expm(F), np.diag([1.0, lam ** 2])
    lam = math.sqrt(5) / ell
    F = np.array([[0, 1, 0], [0, 0, 1], [-lam ** 3, -3 * lam ** 2, -3 * lam]])
    q = lam ** 2 / 3
    return expm(F), np.array([[1, 0, -q], [0, q, 0], [-q, 0, lam ** 4]])


def matern_t(nu, d, ell):
    d = np.abs(d)
    if nu == "1/2":
        return np.exp(-d / ell)
    if nu == "3/2":
        s = math.sqrt(3) * d / ell
        return (1 + s) * np.exp(-s)
    s = math.sqrt(5) * d / ell
    return (1 + s + s * s / 3) * np.exp(-s)


@torch.no_grad()
def smoother(z, vis, nu, ell, sf2, lx, sn2, mean=0.0, scorr=0.0, rho=0.0, smooth=True, device="cpu"):
    Hh, W = z.shape
    At, Pt = ss_time(nu, ell)
    d = At.shape[0]
    dev = torch.device(device)
    I = torch.eye(W, dtype=torch.float64, device=dev)
    Kc = sf2 * matern52_1d(W, lx, dev) + 1e-9 * I
    A = torch.kron(torch.tensor(At, device=dev), I)
    Pinf = torch.kron(torch.tensor(Pt, device=dev), Kc)
    Q = Pinf - A @ Pinf @ A.T
    Q = 0.5 * (Q + Q.T)
    idx = torch.arange(W, dtype=torch.float64, device=dev)
    Rfull = sn2 * I + (scorr * rho ** (idx[:, None] - idx[None, :]).abs() if scorr > 0 else 0 * I)
    Y = torch.tensor(z - mean, device=dev)
    m = torch.zeros(d * W, dtype=torch.float64, device=dev)
    P = Pinf.clone()
    mf, Pf, mp, Pp, obs = [], [], [], [], []
    ll = 0.0
    for r in range(Hh):
        if r > 0:
            m = A @ m
            P = A @ P @ A.T + Q
        mp.append(m); Pp.append(P)
        o = np.nonzero(vis[r])[0]
        if o.size:
            o = torch.tensor(o, device=dev)
            S = P[o][:, o] + Rfull[o][:, o]
            L = torch.linalg.cholesky(S)
            inn = Y[r, o] - m[o]
            a = torch.cholesky_solve(inn[:, None], L)[:, 0]
            ll += float(-0.5 * inn @ a - torch.log(torch.diagonal(L)).sum() - 0.5 * len(o) * math.log(2 * math.pi))
            PH = P[:, o]
            m = m + PH @ a
            P = P - PH @ torch.cholesky_solve(PH.T, L)
            P = 0.5 * (P + P.T)
            obs.append((o, a, L))
        else:
            obs.append(None)
        mf.append(m); Pf.append(P)
    if not smooth:
        return None, None, ll
    mu = np.zeros((Hh, W))
    var = np.zeros((Hh, W))
    ms, Ps = mf[-1], Pf[-1]
    for r in range(Hh - 1, -1, -1):
        if r < Hh - 1:
            Lp = torch.linalg.cholesky(Pp[r + 1] + 1e-10 * torch.eye(d * W, dtype=torch.float64, device=dev))
            G = torch.cholesky_solve(A @ Pf[r], Lp).T              # Pf A^T Pp^-1
            ms = mf[r] + G @ (ms - mp[r + 1])
            Ps = Pf[r] + G @ (Ps - Pp[r + 1]) @ G.T
            Ps = 0.5 * (Ps + Ps.T)
        mu[r] = ms[:W].cpu().numpy()
        var[r] = torch.diagonal(Ps)[:W].clamp_min(0).cpu().numpy()
    # correlated measurement noise is part of the truth: add its conditional mean on lines with observations.
    # (Exact for the latent part; the correlated-noise conditional uses the filtered innovation of that line,
    #  a close approximation when sc2 is small. With scorr = 0 the smoother is exact.)
    if scorr > 0:
        for r in range(Hh):
            if obs[r] is None:
                continue
            o, a, L = obs[r]
            Rx = scorr * rho ** (idx[:, None] - idx[o][None, :].double()).abs()
            mu[r] += (Rx @ a).cpu().numpy()
            var[r] += scorr - (Rx * torch.cholesky_solve(Rx.T, L).T).sum(1).clamp_max(scorr).cpu().numpy()
        var += 0  # white part added below
    else:
        pass
    var += sn2 + (0 if scorr > 0 else 0)
    return mu + mean, np.sqrt(var), ll


def _selftest():
    rng = np.random.default_rng(0)
    Hh, W = 8, 7
    z = rng.normal(size=(Hh, W)); vis = rng.random((Hh, W)) > 0.3; vis[3] = False
    sf2, lx, sn2, mean = 1.1, 2.0, 0.05, 0.2
    Kc = sf2 * matern52_1d(W, lx, "cpu").numpy()
    for nu in ("1/2", "3/2", "5/2"):
        Kt = matern_t(nu, np.subtract.outer(np.arange(Hh), np.arange(Hh)).astype(float), 2.5)
        K = np.kron(Kt, Kc)
        o = vis.ravel()
        S = K[np.ix_(o, o)] + sn2 * np.eye(o.sum())
        Ak = K[:, o] @ np.linalg.inv(S)
        bmu = (Ak @ (z.ravel()[o] - mean) + mean).reshape(Hh, W)
        bsd = np.sqrt(np.diag(K - Ak @ K[o]) + sn2).reshape(Hh, W)
        y = z.ravel()[o] - mean
        bll = -0.5 * y @ np.linalg.solve(S, y) - 0.5 * np.linalg.slogdet(S)[1] - 0.5 * o.sum() * math.log(2 * math.pi)
        mu, sd, ll = smoother(z, vis, nu, 2.5, sf2, lx, sn2, mean)
        err = (np.abs(mu - bmu).max(), np.abs(sd - bsd).max(), abs(ll - bll))
        assert max(err) < 1e-6, (nu, err)
    # likelihood with correlated noise (exact in the filter)
    sc, rho = 0.2, 0.7
    Kt = matern_t("1/2", np.subtract.outer(np.arange(Hh), np.arange(Hh)).astype(float), 2.5)
    Rn = np.kron(np.eye(Hh), sn2 * np.eye(W) + sc * rho ** np.abs(np.subtract.outer(np.arange(W), np.arange(W))))
    K = np.kron(Kt, Kc)
    o = vis.ravel()
    S = K[np.ix_(o, o)] + Rn[np.ix_(o, o)]
    y = z.ravel()[o] - mean
    bll = -0.5 * y @ np.linalg.solve(S, y) - 0.5 * np.linalg.slogdet(S)[1] - 0.5 * o.sum() * math.log(2 * math.pi)
    assert abs(smoother(z, vis, "1/2", 2.5, sf2, lx, sn2, mean, sc, rho, smooth=False)[2] - bll) < 1e-6
    print("kalman_ss == brute-force GP (OU and Matern-3/2 slow axis: mean, std, likelihood; correlated-noise likelihood)")


if __name__ == "__main__":
    _selftest()
