"""ar: stable autoregression along the slow scan axis to continue a cut-off scan (issue #33).

Per case, from its own visible pixels only: every column is a series over the rows. After subtracting a
fallback level g ("image_median": the case's visible median; "column_mean": the column's visible mean),
one AR(p) model y_t = a_1 y_{t-1} + ... + a_p y_{t-p} + e_t is fitted jointly over all columns by ridge
least squares on windows of p+1 consecutive visible rows. A stationary AR reverts to g on its own, which
gives the damped long-term behaviour.

Stability: if the companion matrix has a root with modulus >= ``max_root`` (default 0.995), all
coefficients are shrunk geometrically until it is below; ``unstable`` in the metadata records that the
raw fit was not stable. Forecast behind the last measured row t0 of each column starts from the last p
values (interior gaps above t0 are linearly interpolated first); the forecast variance at depth d is
s2 * sum_{j<d} psi_j^2 with the AR impulse response psi. Interior gaps get the interpolation and the
one-step variance s2; columns without any visible pixel copy their neighbours.

Parameters (``x.config``, chosen on Train cases with examples.ar_select): ``p``, ``center``, ``ridge``,
``max_root``; flat or per dataset under ``by_dataset``.
"""

import numpy as np

from trustfill.api import Input, Prediction

DEFAULTS = {"p": 2, "center": "image_median", "ridge": 1e-3, "max_root": 0.995}
CENTERS = ("image_median", "column_mean")


def params_for(config, dataset):
    p = {**DEFAULTS, **{k: v for k, v in config.items() if k in DEFAULTS}}
    p.update(config.get("by_dataset", {}).get(dataset, {}))
    if p["center"] not in CENTERS:
        raise ValueError(f"ar: unknown center {p['center']!r}")
    if int(p["p"]) < 1 or float(p["ridge"]) < 0 or not 0 < float(p["max_root"]) < 1:
        raise ValueError("ar: need p >= 1, ridge >= 0, 0 < max_root < 1")
    return {"p": int(p["p"]), "center": p["center"], "ridge": float(p["ridge"]), "max_root": float(p["max_root"])}


def centred(z, vis, center):
    """-> (deviation image, level per column (W,)). Columns without data get level 0."""
    W = z.shape[1]
    if center == "column_mean":
        n = vis.sum(axis=0)
        g = np.where(n > 0, np.where(vis, z, 0).sum(axis=0) / np.maximum(n, 1), 0.0)
    else:
        g = np.zeros(W)
    return z - g[None, :], g


def fit_ar(y, vis, p, ridge):
    """Pooled ridge LS over windows of p+1 consecutive visible rows -> (coef (p,), residual var, n)."""
    H = y.shape[0]
    if H <= p:
        return np.zeros(p), float(np.var(y[vis])) if vis.any() else 1.0, 0
    ok = np.ones((H - p, y.shape[1]), bool)
    for j in range(p + 1):
        ok &= vis[j:H - p + j]
    if ok.sum() < 4 * p:
        return np.zeros(p), float(np.var(y[vis])) if vis.any() else 1.0, int(ok.sum())
    X = np.stack([y[p - j - 1:H - j - 1][ok] for j in range(p)], 1)   # lag 1 .. p
    t = y[p:][ok]
    A = X.T @ X + ridge * len(t) * np.eye(p)
    coef = np.linalg.solve(A, X.T @ t)
    resid = t - X @ coef
    return coef, float(np.mean(resid ** 2)), int(len(t))


def max_root(coef):
    p = len(coef)
    C = np.zeros((p, p))
    C[0] = coef
    if p > 1:
        C[1:, :-1] = np.eye(p - 1)
    return float(np.max(np.abs(np.linalg.eigvals(C))))


def stabilise(coef, limit):
    """Shrink a_j -> a_j * s^j until the largest root is below limit. Returns (coef, was_unstable)."""
    r = max_root(coef)
    if r < limit:
        return coef, False
    s = limit / r * 0.999
    lags = np.arange(1, len(coef) + 1)
    out = coef * s ** lags
    while max_root(out) >= limit:
        out = out * 0.99 ** lags
    return out, True


def psi_weights(coef, n):
    psi = np.zeros(n)
    psi[0] = 1.0
    for j in range(1, n):
        psi[j] = sum(coef[i] * psi[j - i - 1] for i in range(min(len(coef), j)))
    return psi


def forecast(z, vis, p):
    """-> (mu (H, W), var (H, W), metadata dict) in normalised units."""
    H, W = z.shape
    y, g = centred(z, vis, p["center"])
    coef, s2, n = fit_ar(y, vis, p["p"], p["ridge"])
    coef, unstable = stabilise(coef, p["max_root"])
    psi = psi_weights(coef, H + 1)
    cumvar = s2 * np.cumsum(psi ** 2)          # variance at depth d is cumvar[d - 1]
    mu = np.zeros((H, W))
    var = np.full((H, W), s2)
    t0 = np.full(W, -1)
    for c in range(W):
        rows = np.flatnonzero(vis[:, c])
        if rows.size == 0:
            continue
        t0[c] = rows[-1]
        filled = np.interp(np.arange(t0[c] + 1), rows, y[rows, c])
        mu[: t0[c] + 1, c] = filled
        hist = list(filled[-p["p"]:][::-1])
        hist += [0.0] * (p["p"] - len(hist))
        for t in range(t0[c] + 1, H):
            nxt = float(np.dot(coef, hist[: p["p"]]))
            mu[t, c] = nxt
            var[t, c] = cumvar[t - t0[c] - 1]
            hist = [nxt] + hist[:-1]
    mu = mu + g[None, :]
    empty = np.flatnonzero(t0 < 0)
    if empty.size and (t0 >= 0).any():
        obs = np.flatnonzero(t0 >= 0)
        for c in empty:
            mu[:, c] = np.array([np.interp(c, obs, mu[i, obs]) for i in range(H)])
            var[:, c] = var[:, obs].max(axis=1)
    meta = {"coef": [float(a) for a in coef], "s2": s2, "n_windows": n, "unstable": bool(unstable),
            "max_root": max_root(coef), "empty_columns": int(empty.size)}
    return mu, var, meta


def predict(x: Input) -> Prediction:
    p = params_for(x.config, x.dataset)
    image = np.where(x.mask, np.nan, np.asarray(x.image, dtype=np.float64))
    vis = ~np.asarray(x.mask, dtype=bool)
    center = float(np.median(image[vis]))
    scale = float(image[vis].std()) or 1.0
    z = np.nan_to_num((image - center) / scale)
    mu, var, meta = forecast(z, vis, p)
    mean = np.where(x.mask, mu * scale + center, x.image)
    std = np.where(x.mask, np.sqrt(np.maximum(var, 1e-12)) * scale, 0.0)
    return Prediction(mean, std_raw=std, metadata=dict(p, **meta))
