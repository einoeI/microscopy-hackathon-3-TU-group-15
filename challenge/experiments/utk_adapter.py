"""
Adapter: run the UTK spm-reconstruction Kalman/RTS models (github.com/SergeiVKalinin/spm-reconstruction,
cloned to ~/external/spm-reconstruction) on our masked images.

Their models build a per-pixel quality map with an artifact classifier; we have the mask, so the
quality map is 1 at usable pixels and 0 (-> 1e-6, i.e. ignored) at unknown ones. Data are scaled to
[0, 1] with the visible min/max (their defaults and state clipping assume that range).
  'M01'  : (S2, C0, G0, P1)  per-column Kalman + RTS, state [height, drift]
  'M09m' : M01 + their edge-aware GP smoothing of uncertain pixels along the line (GC stage),
           without their crash/tip classifier (the mask replaces it)
Their std is the smoothed state std sqrt(Ps[0,0]) (no measurement noise), as in their code.
"""
import os
import sys

import numpy as np

UTK = os.path.expanduser("~/external/spm-reconstruction")
if UTK not in sys.path:
    sys.path.insert(0, UTK)
from spm_reconstruct import _base as B  # noqa: E402


def utk_predict(z, ctx, variant="M01", params=None):
    p = dict(B.DEFAULTS_S2)
    p.update(B.DEFAULTS_GC)
    p.update(params or {})
    H, W = z.shape
    p["burn_in"] = max(25, int(0.10 * H))
    lo, hi = z[ctx].min(), z[ctx].max()
    sc = max(hi - lo, 1e-9)
    obs = np.where(ctx, (z - lo) / sc, np.nan)
    fill = np.nanmedian(obs)
    obs = np.where(ctx, obs, fill).astype(np.float64)
    quality = ctx.astype(np.float32)
    A, Cm, Q, P0 = B.make_A_s2(), B.make_C(2), B.make_Q_s2(p), B.make_P0_s2()
    R = np.array([[p["sigma_meas"] ** 2]])
    xf, Pf, xp, Pp, mon = B.kalman_forward(obs, quality, A, Cm, Q, R, P0, p["burn_in"], p["alpha_R"])
    if variant == "M09m":
        ell, L = B.estimate_ell(obs, quality, W)
        xf, mon = B.apply_gp(xf, mon, quality, ell, L, p)
    xs, Ps, _ = B.kalman_backward(xf, Pf, xp, Pp, A)
    mu = xs[:, :, 0] * sc + lo
    sd = np.sqrt(np.abs(Ps[:, :, 0, 0])) * sc
    return mu, sd
