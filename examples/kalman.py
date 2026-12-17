"""kalman: masked forward Kalman filter with a value-and-slope state along the slow scan axis (issue #13).

Each column is one time series over the rows (scan lines; cutoffs remove the bottom rows). The state is
level and slope (local linear trend):

    x_t = F x_{t-1} + w_t,   F = [[1, phi], [0, phi]],   w_t ~ N(0, diag(q_level, q_slope))
    y_t = level_t + v_t,     v_t ~ N(0, r)

Missing pixels get the one-step-ahead prediction only and no measurement update, so filled values never
feed back. The filter runs forward only (top to bottom): a pixel is predicted from the rows above it.

Per case, only from its own visible pixels:
  * normalisation by the visible median and std,
  * q_level, q_slope and r by maximum likelihood (innovations form, all columns together) on a grid
    of multiples of d2, the mean squared difference between vertically adjacent visible pixels,
  * initialisation: diffuse prior (level 0 = visible median, variance 1, slope 0 with variance d2), so a
    missing first row is handled like any other missing row; the first observation sets the level.
  * columns without any visible pixel: linear interpolation of the neighbouring filtered columns at the
    same row, variance plus a linear horizontal variogram term (counted in metadata as fallback_columns).

std_raw is the predictive std of a new measurement (state variance of the level + r). Parameters in
``x.config``: ``phi`` (slope damping, default 1 = undamped trend) and ``grid`` ("coarse" or "fine").
"""

import numpy as np

from trustfill.api import Input, Prediction

GRIDS = {
    "coarse": ((0.01, 0.1, 0.3, 1.0), (1e-4, 1e-3, 1e-2, 0.1), (0.01, 0.1, 0.3, 1.0)),
    "fine": ((0.003, 0.01, 0.03, 0.1, 0.3, 1.0), (1e-5, 1e-4, 1e-3, 1e-2, 0.1), (0.003, 0.01, 0.03, 0.1, 0.3, 1.0)),
}


def normalise(x: Input):
    image = np.where(x.mask, np.nan, np.asarray(x.image, dtype=np.float64))
    vis = ~np.asarray(x.mask, dtype=bool)
    center = float(np.median(image[vis]))
    scale = float(image[vis].std()) or 1.0
    return np.nan_to_num((image - center) / scale), vis, center, scale


def vertical_d2(z, vis):
    both = vis[1:] & vis[:-1]
    d = (z[1:] - z[:-1])[both]
    return float(np.mean(d * d)) if d.size else 1.0


def forward(z, vis, ql, qs, r, phi=1.0, keep=False, d2=None):
    """Masked forward filter for G parameter sets at once.

    z, vis: (H, W). ql, qs, r: (G,) arrays. Returns dict with loglik (G,) and, if keep, the one-step
    predicted moments (mp, Pp: (H, G, W, 2) and (H, G, W, 3) as p11, p12, p22) and the filtered moments
    (mf, Pf) per row, which a backward (RTS) pass can reuse. d2 sets the slope prior (default: from z).
    """
    H, W = z.shape
    G = len(ql)
    ql, qs, r = (np.asarray(a, float)[:, None] for a in (ql, qs, r))
    d2 = vertical_d2(z, vis) if d2 is None else float(d2)
    m = np.zeros((G, W, 2))
    p11, p12, p22 = np.ones((G, W)), np.zeros((G, W)), np.full((G, W), d2)
    ll = np.zeros(G)
    if keep:
        mp, Pp, mf, Pf = (np.empty((H, G, W, k)) for k in (2, 3, 2, 3))
    for t in range(H):
        if t:  # predict: F P F^T + Q with F = [[1, phi], [0, phi]]
            m = np.stack([m[..., 0] + phi * m[..., 1], phi * m[..., 1]], -1)
            n11 = p11 + 2 * phi * p12 + phi * phi * p22 + ql
            n12 = phi * p12 + phi * phi * p22
            n22 = phi * phi * p22 + qs
            p11, p12, p22 = n11, n12, n22
        if keep:
            mp[t], Pp[t] = m, np.stack([p11, p12, p22], -1)
        obs = vis[t][None, :]
        S = p11 + r
        innov = np.where(obs, z[t][None, :] - m[..., 0], 0.0)
        ll += np.where(obs, -0.5 * (np.log(2 * np.pi * S) + innov * innov / S), 0.0).sum(1)
        k1, k2 = np.where(obs, p11 / S, 0.0), np.where(obs, p12 / S, 0.0)
        m = m + np.stack([k1 * innov, k2 * innov], -1)
        p11, p12, p22 = p11 - k1 * p11, p12 - k1 * p12, p22 - k2 * p12
        if keep:
            mf[t], Pf[t] = m, np.stack([p11, p12, p22], -1)
    out = {"loglik": ll, "d2": d2}
    if keep:
        out.update(mp=mp, Pp=Pp, mf=mf, Pf=Pf)
    return out


def fit(z, vis, phi=1.0, grid="coarse"):
    """Grid maximum likelihood -> (q_level, q_slope, r) in normalised units and the grid's log-likelihoods."""
    d2 = vertical_d2(z, vis)
    gl, gs, gr = (np.asarray(g) * d2 for g in GRIDS[grid])
    QL, QS, R = (a.ravel() for a in np.meshgrid(gl, gs, gr, indexing="ij"))
    ll = forward(z, vis, QL, QS, R, phi)["loglik"]
    i = int(np.argmax(ll))
    return float(QL[i]), float(QS[i]), float(R[i]), ll


def fill_empty_columns(mu, var, vis, z):
    """Columns without any visible pixel: interpolate neighbouring columns, add a horizontal variogram term."""
    observed = vis.any(axis=0)
    empty = np.flatnonzero(~observed)
    if empty.size == 0 or not observed.any():
        return mu, var, int(empty.size)
    cols = np.flatnonzero(observed)
    both = vis[:, 1:] & vis[:, :-1]
    dh = (z[:, 1:] - z[:, :-1])[both]
    h2 = float(np.mean(dh * dh)) if dh.size else 1.0
    for c in empty:
        j = np.searchsorted(cols, c)
        left, right = cols[max(j - 1, 0)], cols[min(j, cols.size - 1)]
        if left == right or left > c or right < c:
            near = left if abs(left - c) <= abs(right - c) else right
            mu[:, c], var[:, c] = mu[:, near], var[:, near] + h2 * abs(c - near)
        else:
            w = (c - left) / (right - left)
            mu[:, c] = (1 - w) * mu[:, left] + w * mu[:, right]
            var[:, c] = (1 - w) * var[:, left] + w * var[:, right] + h2 * min(c - left, right - c)
    return mu, var, int(empty.size)


def predict(x: Input) -> Prediction:
    phi = float(x.config.get("phi", 1.0))
    grid = x.config.get("grid", "coarse")
    if grid not in GRIDS:
        raise ValueError(f"kalman: unknown grid {grid!r}")
    if not 0.0 < phi <= 1.0:
        raise ValueError("kalman: phi must lie in (0, 1]")
    z, vis, center, scale = normalise(x)
    ql, qs, r, _ = fit(z, vis, phi, grid)
    f = forward(z, vis, [ql], [qs], [r], phi, keep=True)
    mu = f["mp"][:, 0, :, 0]
    var = f["Pp"][:, 0, :, 0] + r
    mu, var, n_empty = fill_empty_columns(mu, var, vis, z)
    mean = np.where(x.mask, mu * scale + center, x.image)
    std = np.where(x.mask, np.sqrt(np.maximum(var, 1e-12)) * scale, 0.0)
    meta = {"q_level": ql, "q_slope": qs, "r": r, "d2": f["d2"], "phi": phi, "grid": grid,
            "fallback_columns": n_empty}
    return Prediction(mean, std_raw=std, metadata=meta)
