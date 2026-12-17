"""
E30: which kernel along the slow (line-to-line) axis does the data support?
Exact separable GP k_t(row) x Matern52(col), solved by a Kalman filter whose state is the stacked state-space
form of k_t:  nu=1/2 (OU, current), 3/2 (2 states/pixel), 5/2 (3 states/pixel).  Along the line: Matern-5/2
with the GP's lx; sf2, sn2 from gp_v1 (same as the current smoother).  For each image (real mask, visible
pixels) maximise the marginal likelihood over the slow length scale for each nu and compare the maxima
(same number of free parameters -> log-likelihood difference = log Bayes factor under a flat grid prior).
Decision: build the smoother for a smoother kernel only if it wins clearly (Delta ll > 10) on most images.
"""
import json
import math
import os
import sys
from multiprocessing import Pool

import numpy as np
import torch

import harness as H
import common as C
from kalman import matern52_1d, FixedHyper

FH = FixedHyper(os.path.join(H.LOG_DIR, "gp_hyper_v1.json"))
ELLS = (0.5, 1, 2, 4, 8, 16, 32, 64, 128, 256)
NUS = ("1/2", "3/2", "5/2")


def ss(nu, ell):
    """state-space (A = expm(F), Pinf) of a unit-variance Matern-nu kernel, time step 1."""
    if nu == "1/2":
        lam = 1 / ell
        F = np.array([[-lam]]); Pinf = np.eye(1)
    elif nu == "3/2":
        lam = math.sqrt(3) / ell
        F = np.array([[0, 1], [-lam ** 2, -2 * lam]]); Pinf = np.diag([1, lam ** 2])
    else:
        lam = math.sqrt(5) / ell
        F = np.array([[0, 1, 0], [0, 0, 1], [-lam ** 3, -3 * lam ** 2, -3 * lam]])
        q = lam ** 2 / 3
        Pinf = np.array([[1, 0, -q], [0, q, 0], [-q, 0, lam ** 4]])
    from scipy.linalg import expm
    return expm(F), Pinf


def matern_t(nu, d, ell):
    d = np.abs(d)
    if nu == "1/2":
        return np.exp(-d / ell)
    if nu == "3/2":
        s = math.sqrt(3) * d / ell; return (1 + s) * np.exp(-s)
    s = math.sqrt(5) * d / ell; return (1 + s + s * s / 3) * np.exp(-s)


@torch.no_grad()
def loglik(z, vis, nu, ell, sf2, lx, sn2, mean):
    Hh, W = z.shape
    A_t, P_t = ss(nu, ell)
    d = A_t.shape[0]
    Kc = sf2 * matern52_1d(W, lx, "cpu") + 1e-9 * torch.eye(W, dtype=torch.float64)
    A = torch.kron(torch.tensor(A_t), torch.eye(W, dtype=torch.float64))
    Pinf = torch.kron(torch.tensor(P_t), Kc)
    Q = Pinf - A @ Pinf @ A.T
    Q = 0.5 * (Q + Q.T)
    Y = torch.tensor(z - mean)
    m = torch.zeros(d * W, dtype=torch.float64)
    P = Pinf.clone()
    ll = 0.0
    for r in range(Hh):
        if r > 0:
            m = A @ m
            P = A @ P @ A.T + Q
        o = np.nonzero(vis[r])[0]
        if o.size:
            o = torch.tensor(o)
            S = P[o][:, o] + sn2 * torch.eye(len(o), dtype=torch.float64)
            L = torch.linalg.cholesky(S)
            inn = Y[r, o] - m[o]
            a = torch.cholesky_solve(inn[:, None], L)[:, 0]
            ll += float(-0.5 * inn @ a - torch.log(torch.diagonal(L)).sum() - 0.5 * len(o) * math.log(2 * math.pi))
            PH = P[:, o]
            m = m + PH @ a
            P = P - PH @ torch.cholesky_solve(PH.T, L)
            P = 0.5 * (P + P.T)
    return ll


def selftest():
    rng = np.random.default_rng(0)
    Hh, W = 10, 6
    z = rng.normal(size=(Hh, W)); vis = rng.random((Hh, W)) > 0.3
    sf2, lx, sn2, mean = 1.2, 2.0, 0.1, 0.3
    Kc = sf2 * matern52_1d(W, lx, "cpu").numpy()
    for nu in NUS:
        Kt = matern_t(nu, np.subtract.outer(np.arange(Hh), np.arange(Hh)).astype(float), 3.0)
        K = np.kron(Kt, Kc); o = vis.ravel()
        S = K[np.ix_(o, o)] + sn2 * np.eye(o.sum()); y = z.ravel()[o] - mean
        sign, logdet = np.linalg.slogdet(S)
        ref = -0.5 * y @ np.linalg.solve(S, y) - 0.5 * logdet - 0.5 * o.sum() * math.log(2 * math.pi)
        got = loglik(z, vis, nu, 3.0, sf2, lx, sn2, mean)
        assert abs(got - ref) < 1e-6, (nu, got, ref)
    print("self-test: state-space likelihood == brute-force GP likelihood for nu = 1/2, 3/2, 5/2")


ALL = [(ds, i) for ds in C.DATASETS for i in range(len(H.samples(ds)))]


def work(j):
    torch.set_num_threads(1)
    ds, i = ALL[j]
    s = H.samples(ds)[i]
    z = np.nan_to_num(s.z); vis = ~s.mask
    hp = FH.hyper(s, z)
    sf2, mean = hp.sf2 + hp.sc2, float(z[vis].mean())
    out = {"id": s.id, "ds": ds, "kind": s.kind, "n_vis": int(vis.sum())}
    for nu in NUS:
        lls = {e: loglik(z, vis, nu, e, sf2, hp.lx, hp.sn2, mean) for e in ELLS}
        e = max(lls, key=lls.get)
        out[f"ll_{nu}"], out[f"ell_{nu}"] = lls[e], e
    return out


if __name__ == "__main__":
    selftest()
    if "--selftest" in sys.argv:
        sys.exit()
    with Pool(36) as p:
        rows = p.map(work, range(len(ALL)), chunksize=1)
    import pandas as pd
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(H.LOG_DIR, "e30_slow_kernel_ll.csv"), index=False)
    df["best"] = df[[f"ll_{n}" for n in NUS]].idxmax(axis=1).str[3:]
    df["d32"] = df["ll_3/2"] - df["ll_1/2"]
    df["d52"] = df["ll_5/2"] - df["ll_1/2"]
    df["d_best_vs_ou"] = df[["d32", "d52"]].max(axis=1)
    lines = ["| dataset | n | best kernel 1/2 / 3/2 / 5/2 | median Δll 3/2−OU | median Δll 5/2−OU | smoother wins by >10 | per-pixel Δll (median, ×1e3) |",
             "|---|---|---|---|---|---|---|"]
    for ds, g in list(df.groupby("ds")) + [("ALL", df)]:
        c = g.best.value_counts()
        lines.append(f"| {ds} | {len(g)} | {c.get('1/2', 0)} / {c.get('3/2', 0)} / {c.get('5/2', 0)} | {g.d32.median():+.1f} | "
                     f"{g.d52.median():+.1f} | {(g.d_best_vs_ou > 10).mean():.0%} | {1e3 * (g.d_best_vs_ou / g.n_vis).median():+.2f} |")
    lines.append("\nfitted slow length (median) per kernel: " + ", ".join(f"{n}: {df[f'ell_{n}'].median():g}" for n in NUS))
    lines.append("images where the best ell sits on the grid edge: " + ", ".join(
        f"{n}: {int(df[f'ell_{n}'].isin([ELLS[0], ELLS[-1]]).sum())}" for n in NUS))
    txt = "\n".join(lines)
    print(txt)
    open(os.path.join(H.LOG_DIR, "e30_slow_kernel_ll.md"), "w").write(txt)
