"""dmd: Dynamic Mode Decomposition to continue a cut-off scan (issue #25).

Rows are snapshots x_t in R^W (one value per column) along the slow scan axis. Per case, from its own
visible pixels only:
  1. T = last row with at least ``min_row_cover`` of its pixels visible; rows 0..T are completed by
     linear interpolation along each column (so original gaps do not break the snapshot sequence),
  2. a level is subtracted ("image_median" or "column_mean"),
  3. exact DMD of rank r on the pairs (x_t, x_{t+1}), t < T: A_r = U_r^T X' V_r S_r^-1,
  4. stabilisation: eigenvalues with |lambda| > ``max_root`` are pulled back to modulus max_root
     (``unstable_modes`` counts them; ``max_root`` = 1 keeps neutral modes),
  5. forecast x_{T+d} = U_r W Lambda^d W^-1 U_r^T x_T, real part, plus the level.
Pixels after their column's last visible row but within rows <= T, and every pixel above T, take the
interpolated values. If fewer than r + 2 complete rows exist, the forecast falls back to the level
(``fallback`` = true). std_raw comes from an in-image backtest at pseudo-cutoffs inside rows 0..T
(variance linear in depth, as in examples.damped).

No information behind the stop is used. Parameters (``x.config``, chosen on Train with
examples.dmd_select): rank, max_root, center, min_row_cover; flat or per dataset under ``by_dataset``.
"""

import numpy as np
from scipy.optimize import nnls

from trustfill.api import Input, Prediction

DEFAULTS = {"rank": 4, "max_root": 0.99, "center": "image_median", "min_row_cover": 0.5}
CENTERS = ("image_median", "column_mean")


def params_for(config, dataset):
    p = {**DEFAULTS, **{k: v for k, v in config.items() if k in DEFAULTS}}
    p.update(config.get("by_dataset", {}).get(dataset, {}))
    if p["center"] not in CENTERS:
        raise ValueError(f"dmd: unknown center {p['center']!r}")
    if int(p["rank"]) < 1 or not 0 < float(p["max_root"]) <= 1 or not 0 < float(p["min_row_cover"]) <= 1:
        raise ValueError("dmd: need rank >= 1, 0 < max_root <= 1, 0 < min_row_cover <= 1")
    return {"rank": int(p["rank"]), "max_root": float(p["max_root"]), "center": p["center"],
            "min_row_cover": float(p["min_row_cover"])}


def complete_rows(z, vis, min_cover):
    """-> (T, rows 0..T completed by column interpolation (T+1, W), level per column (W,))."""
    H, W = z.shape
    cover = vis.mean(axis=1)
    good = np.flatnonzero(cover >= min_cover)
    T = int(good[-1]) if good.size else int(np.flatnonzero(vis.any(axis=1))[-1]) if vis.any() else -1
    X = np.zeros((max(T + 1, 0), W))
    for c in range(W):
        r = np.flatnonzero(vis[: T + 1, c])
        if r.size:
            X[:, c] = np.interp(np.arange(T + 1), r, z[r, c])
    empty = ~vis[: T + 1].any(axis=0)
    if empty.any() and (~empty).any():
        obs = np.flatnonzero(~empty)
        for t in range(T + 1):
            X[t, empty] = np.interp(np.flatnonzero(empty), obs, X[t, obs])
    return T, X


def dmd_forecast(X, rank, max_root, steps):
    """X: (n, W) centred snapshots. -> (forecast (steps, W), unstable_modes, fallback)."""
    n, W = X.shape
    if n < rank + 2 or steps <= 0:
        return np.zeros((max(steps, 0), W)), 0, True
    X0, X1 = X[:-1].T, X[1:].T
    U, s, Vt = np.linalg.svd(X0, full_matrices=False)
    r = int(min(rank, np.sum(s > s[0] * 1e-10)))
    if r < 1:
        return np.zeros((steps, W)), 0, True
    U, s, Vt = U[:, :r], s[:r], Vt[:r]
    A = U.T @ X1 @ Vt.T / s
    lam, Wv = np.linalg.eig(A)
    big = np.abs(lam) > max_root
    lam = np.where(big, lam / np.abs(lam) * max_root, lam)
    b = np.linalg.solve(Wv, U.T @ X[-1])
    d = np.arange(1, steps + 1)[:, None]
    out = ((lam[None, :] ** d) * b[None, :]) @ Wv.T @ U.T
    return np.real(out), int(big.sum()), False


def forecast(z, vis, p):
    """-> (mu (H, W), depth (H, W), metadata) in normalised units."""
    H, W = z.shape
    T, X = complete_rows(z, vis, p["min_row_cover"])
    if T < 0:
        return np.zeros((H, W)), np.zeros((H, W), int), {"T": T, "unstable_modes": 0, "fallback": True}
    if p["center"] == "column_mean":
        n = vis.sum(axis=0)
        g = np.where(n > 0, np.where(vis, z, 0).sum(axis=0) / np.maximum(n, 1), 0.0)
    else:
        g = np.zeros(W)
    f, unstable, fallback = dmd_forecast(X - g, p["rank"], p["max_root"], H - T - 1)
    mu = np.empty((H, W))
    mu[: T + 1] = X
    mu[T + 1:] = f + g
    depth = np.zeros((H, W), int)
    depth[T + 1:] = np.arange(1, H - T)[:, None]
    return mu, depth, {"T": T, "unstable_modes": unstable, "fallback": fallback}


def backtest_variance(z, vis, p, fractions=(0.5, 0.6, 0.7, 0.8)):
    """Squared forecast error by depth from pseudo-cutoffs inside the measured rows -> (a, c)."""
    measured = np.flatnonzero(vis.any(axis=1))
    if measured.size < 4:
        return 1.0, 0.0
    prefix = measured[-1] + 1
    sse, cnt = {}, {}
    for fr in fractions:
        cut = int(round(prefix * fr))
        if cut < 3 or cut >= prefix:
            continue
        v = vis.copy()
        v[cut:] = False
        mu, depth, _ = forecast(z, v, p)
        sel = vis & ~v & (depth > 0)
        for d, e in zip(depth[sel], (mu[sel] - z[sel]) ** 2):
            sse[d] = sse.get(d, 0.0) + e
            cnt[d] = cnt.get(d, 0) + 1
    if not cnt:
        return 1.0, 0.0
    d = np.array(sorted(cnt))
    v = np.array([sse[i] / cnt[i] for i in d])
    w = np.sqrt(np.array([cnt[i] for i in d], float))
    (a, c), _ = nnls(np.stack([w, w * d], 1), w * v)
    return max(a, 1e-8), c


def predict(x: Input) -> Prediction:
    p = params_for(x.config, x.dataset)
    image = np.where(x.mask, np.nan, np.asarray(x.image, dtype=np.float64))
    vis = ~np.asarray(x.mask, dtype=bool)
    center = float(np.median(image[vis]))
    scale = float(image[vis].std()) or 1.0
    z = np.nan_to_num((image - center) / scale)
    mu, depth, meta = forecast(z, vis, p)
    a, c = backtest_variance(z, vis, p)
    var = np.where(depth > 0, a + c * depth, a + c)
    mean = np.where(x.mask, mu * scale + center, x.image)
    std = np.where(x.mask, np.sqrt(var) * scale, 0.0)
    return Prediction(mean, std_raw=std, metadata=dict(p, **meta, var_a=a, var_c=c))
