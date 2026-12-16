"""kalman_rts: Rauch-Tung-Striebel backward smoothing on top of the masked forward filter (issue #24).

Reuses examples.kalman unchanged: same per-case maximum-likelihood fit of q_level, q_slope and r, same
forward pass, whose predicted moments (m_{t|t-1}, P_{t|t-1}) and filtered moments (m_{t|t}, P_{t|t}) are
smoothed backwards per column:

    J_t = P_{t|t} F^T P_{t+1|t}^{-1}
    m_{t|T} = m_{t|t} + J_t (m_{t+1|T} - m_{t+1|t})
    P_{t|T} = P_{t|t} + J_t (P_{t+1|T} - P_{t+1|t}) J_t^T

An interior row gap is thus filled from the rows above and below it. Behind the last measured row of a
column (cutoff) there is nothing to smooth with: the smoothed moments equal the forward prediction
exactly, so the method gains nothing there. std_raw is the smoothed level std plus measurement noise r.
Parameters in ``x.config`` as in examples.kalman (phi, grid); ``smooth`` = false gives the forward filter.
"""

import numpy as np

from trustfill.api import Input, Prediction

from . import kalman as KF


def _mat(p):
    """(..., 3) packed p11, p12, p22 -> (..., 2, 2)."""
    return np.stack([np.stack([p[..., 0], p[..., 1]], -1), np.stack([p[..., 1], p[..., 2]], -1)], -2)


def smooth(f, phi=1.0):
    """RTS pass over forward() output with keep=True for one parameter set -> (mean level, var level)."""
    mp, Pp, mf, Pf = (f[k][:, 0] for k in ("mp", "Pp", "mf", "Pf"))   # (H, W, 2) / (H, W, 3)
    H = mp.shape[0]
    F = np.array([[1.0, phi], [0.0, phi]])
    ms, Ps = mf[-1].copy(), _mat(Pf[-1])
    out_m, out_v = np.empty(mp.shape[:2]), np.empty(mp.shape[:2])
    out_m[-1], out_v[-1] = ms[..., 0], Ps[..., 0, 0]
    for t in range(H - 2, -1, -1):
        Pft, Ppn = _mat(Pf[t]), _mat(Pp[t + 1])
        J = Pft @ F.T @ np.linalg.inv(Ppn)
        ms = mf[t] + (J @ (ms - mp[t + 1])[..., None])[..., 0]
        Ps = Pft + J @ (Ps - Ppn) @ np.swapaxes(J, -1, -2)
        out_m[t], out_v[t] = ms[..., 0], Ps[..., 0, 0]
    return out_m, np.maximum(out_v, 0.0)


def predict(x: Input) -> Prediction:
    phi = float(x.config.get("phi", 1.0))
    grid = x.config.get("grid", "coarse")
    do_smooth = bool(x.config.get("smooth", True))
    if grid not in KF.GRIDS:
        raise ValueError(f"kalman_rts: unknown grid {grid!r}")
    if not 0.0 < phi <= 1.0:
        raise ValueError("kalman_rts: phi must lie in (0, 1]")
    z, vis, center, scale = KF.normalise(x)
    ql, qs, r, _ = KF.fit(z, vis, phi, grid)
    f = KF.forward(z, vis, [ql], [qs], [r], phi, keep=True)
    if do_smooth:
        mu, var = smooth(f, phi)
    else:
        mu, var = f["mp"][:, 0, :, 0], f["Pp"][:, 0, :, 0]
    var = var + r
    mu, var, n_empty = KF.fill_empty_columns(mu, var, vis, z)
    mean = np.where(x.mask, mu * scale + center, x.image)
    std = np.where(x.mask, np.sqrt(np.maximum(var, 1e-12)) * scale, 0.0)
    meta = {"q_level": ql, "q_slope": qs, "r": r, "phi": phi, "grid": grid, "smooth": do_smooth,
            "fallback_columns": n_empty}
    return Prediction(mean, std_raw=std, metadata=meta)
