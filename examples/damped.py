"""damped: damped trend extrapolation from the last measured rows, for scan cutoffs (issue #20).

Per column, a straight line is fitted to the last ``k`` visible values (rows = slow scan axis). Behind
the last measured row t0 of the column, at depth d = t - t0,

    trend(d)    = b * (phi + phi^2 + ... + phi^d)              (phi = 0: no trend, phi = 1: linear)
    forecast(d) = g + rho^d * (L + trend(d) - g)

L, b: level at t0 and slope of the fit; g: fallback level ("image_median": visible median of the case,
"column_mean": mean of the column's visible values); rho <= 1 pulls the forecast towards g with depth.
phi = 0, rho = 1 repeats the last measured row (up to the k-row level fit; k = 1 repeats it exactly).

Missing pixels above t0 (interior gaps) are linearly interpolated along the column. Columns without any
visible pixel take their neighbours' values (linear across columns). std_raw comes from an in-image
backtest: the same forecast from pseudo-cutoffs at 50-80 % of the measured prefix, squared errors pooled
by depth, var(d) = a + c*d fitted with a, c >= 0, plus the depth-1 variance for interior gaps.

All parameters are fixed in the config (chosen on Train cases with examples.damped_select). Either flat
(``k``, ``phi``, ``rho``, ``fallback``) or per dataset under ``by_dataset``.
"""

import numpy as np
from scipy.optimize import nnls

from trustfill.api import Input, Prediction

DEFAULTS = {"k": 8, "phi": 0.9, "rho": 1.0, "fallback": "image_median"}
FALLBACKS = ("image_median", "column_mean")


def params_for(config, dataset):
    p = {**DEFAULTS, **{k: v for k, v in config.items() if k in DEFAULTS}}
    p.update(config.get("by_dataset", {}).get(dataset, {}))
    if p["fallback"] not in FALLBACKS:
        raise ValueError(f"damped: unknown fallback {p['fallback']!r}")
    if not (0.0 <= float(p["phi"]) <= 1.0 and 0.0 < float(p["rho"]) <= 1.0 and int(p["k"]) >= 1):
        raise ValueError("damped: need 0 <= phi <= 1, 0 < rho <= 1, k >= 1")
    return {"k": int(p["k"]), "phi": float(p["phi"]), "rho": float(p["rho"]), "fallback": p["fallback"]}


def column_state(z, vis, k):
    """-> t0 (W,) last visible row (-1: none), level L (W,), slope b (W,), column mean (W,)."""
    H, W = z.shape
    t0 = np.full(W, -1)
    L, b, cm = np.zeros(W), np.zeros(W), np.zeros(W)
    for c in range(W):
        rows = np.flatnonzero(vis[:, c])
        if rows.size == 0:
            continue
        t0[c] = rows[-1]
        cm[c] = z[rows, c].mean()
        r = rows[-k:]
        y = z[r, c]
        if r.size >= 2 and np.ptp(r) > 0:
            slope, icpt = np.polyfit(r - r[-1], y, 1)
            L[c], b[c] = icpt, slope
        else:
            L[c] = y[-1]
    return t0, L, b, cm


def trend_factor(d, phi):
    d = np.asarray(d, float)
    if phi == 0.0:
        return np.zeros_like(d)
    if phi == 1.0:
        return d
    return phi * (1 - phi ** d) / (1 - phi)


def forecast(z, vis, p):
    """Mean forecast behind t0 and interior interpolation -> (mu (H, W), depth (H, W), empty columns)."""
    H, W = z.shape
    t0, L, b, cm = column_state(z, vis, p["k"])
    g = cm if p["fallback"] == "column_mean" else np.zeros(W)
    t = np.arange(H)[:, None]
    depth = np.where(t > t0[None, :], t - t0[None, :], 0)
    ext = g + p["rho"] ** depth * (L + b * trend_factor(depth, p["phi"]) - g)
    mu = np.array(ext)
    for c in np.flatnonzero(t0 >= 0):
        r = np.flatnonzero(vis[:, c])
        above = np.arange(t0[c] + 1)
        mu[above, c] = np.interp(above, r, z[r, c])
    empty = np.flatnonzero(t0 < 0)
    if empty.size and (t0 >= 0).any():
        obs = np.flatnonzero(t0 >= 0)
        for c in empty:
            mu[:, c] = np.array([np.interp(c, obs, mu[i, obs]) for i in range(H)])
    return mu, depth, empty


def backtest_variance(z, vis, p, fractions=(0.5, 0.6, 0.7, 0.8)):
    """In-image squared forecast error by depth from pseudo-cutoffs -> (a, c) of var(d) = a + c d."""
    measured = np.flatnonzero(vis.any(axis=1))
    if measured.size < 4:
        return 1.0, 0.0
    prefix = measured[-1] + 1
    sse, cnt = {}, {}
    for f in fractions:
        cut = int(round(prefix * f))
        if cut < 2 or cut >= prefix:
            continue
        v = vis.copy()
        v[cut:] = False
        mu, depth, _ = forecast(z, v, p)
        sel = vis & ~v & (depth > 0)
        e2 = (mu[sel] - z[sel]) ** 2
        for d, e in zip(depth[sel], e2):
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
    mu, depth, empty = forecast(z, vis, p)
    a, c = backtest_variance(z, vis, p)
    var = np.where(depth > 0, a + c * depth, a + c)
    if empty.size:
        var[:, empty] = var.max()
    mean = np.where(x.mask, mu * scale + center, x.image)
    std = np.where(x.mask, np.sqrt(var) * scale, 0.0)
    meta = dict(p, var_a=a, var_c=c, empty_columns=int(empty.size), max_depth=int(depth.max()))
    return Prediction(mean, std_raw=std, metadata=meta)
