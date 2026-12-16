"""Fill methods. Each returns (mean, raw_sigma) for a whole image.

Inputs are in normalised units (see data.robust_scale): `y` has NaN where
`m` is True. Missing values are never read.
"""

import numpy as np
from scipy import ndimage as ndi


def fill_constant(y, m):
    """Reference only: every hole gets the mean of the visible pixels,
    sigma is their standard deviation (what the starter notebook does)."""
    v = y[~m]
    return np.where(m, v.mean(), y), np.full(y.shape, v.std())


def fill_biharmonic(y, m):
    """Smoothest surface through the visible pixels; raw sigma grows with the
    square root of the distance to the nearest visible pixel."""
    from skimage.restoration import inpaint_biharmonic
    mean = inpaint_biharmonic(np.where(m, 0.0, y), m)
    dist = ndi.distance_transform_edt(m)
    return mean, np.sqrt(np.maximum(dist, 1.0))


# --------------------------------------------------------------------------
# Kalman filter + Rauch-Tung-Striebel smoother along the slow-scan axis
# --------------------------------------------------------------------------
# Known-mask version of the S2 model in Reddy & Kalinin (arXiv:2609.10638),
# primary model M07 without its line-quality detector: we know the mask, so a
# missing pixel simply gets no measurement update (their q -> 0 limit).
# Default noise levels are the paper's DEFAULTS_S2, in units where the image
# spans roughly 0..1.

def kalman_rts(y, m, rate=True, q_level=0.02, q_rate=0.01, r=0.05, p0=10.0):
    """Run down the rows (scan lines), every column independently.

    State per column: [height] (rate=False, random walk) or [height, rate of
    change per line] (rate=True, the paper's S2). Returns the smoothed height
    and the predictive sigma of a measurement, sqrt(P_height + r^2): even a
    perfect estimate of the surface cannot predict the measurement noise.
    """
    Ny, Nx = y.shape
    if rate:
        A = np.array([[1.0, 1.0], [0.0, 1.0]])
        Q = np.diag([q_level ** 2, q_rate ** 2])
    else:
        A = np.array([[1.0]])
        Q = np.array([[q_level ** 2]])
    n = A.shape[0]
    R = r ** 2

    xp = np.zeros((Ny, Nx, n)); Pp = np.zeros((Ny, Nx, n, n))   # predicted
    xf = np.zeros((Ny, Nx, n)); Pf = np.zeros((Ny, Nx, n, n))   # filtered

    x = np.zeros((Nx, n)); x[:, 0] = np.nanmean(y)
    P = np.broadcast_to(p0 * np.eye(n), (Nx, n, n)).copy()
    for k in range(Ny):
        if k > 0:                                    # predict
            x = x @ A.T
            P = A @ P @ A.T + Q
        xp[k], Pp[k] = x, P
        obs = ~m[k]                                  # update where measured
        S = P[:, 0, 0] + R
        K = P[:, :, 0] / S[:, None]
        K[~obs] = 0.0
        innov = np.where(obs, y[k] - x[:, 0], 0.0)
        x = x + K * innov[:, None]
        P = P - K[:, :, None] * P[:, None, 0, :]
        xf[k], Pf[k] = x, P

    xs = xf.copy(); Ps = Pf.copy()                   # RTS backward pass
    for k in range(Ny - 2, -1, -1):
        G = Pf[k] @ A.T @ np.linalg.inv(Pp[k + 1])
        xs[k] = xf[k] + np.einsum("cij,cj->ci", G, xs[k + 1] - xp[k + 1])
        Ps[k] = Pf[k] + G @ (Ps[k + 1] - Pp[k + 1]) @ np.transpose(G, (0, 2, 1))

    return xs[:, :, 0], np.sqrt(np.maximum(Ps[:, :, 0, 0], 0.0) + R)


def fill_kalman(y, m):
    """Paper's S2 state (height + rate), slow-scan axis only."""
    return kalman_rts(y, m, rate=True)


def fill_kalman_level(y, m):
    """Height only (random walk): no trend extrapolation into gaps."""
    return kalman_rts(y, m, rate=False)


def fill_kalman_2d(y, m):
    """Kalman+RTS down the rows and along the columns, fused in information form.

    Our extension, not the paper's P2 (which fuses trace and retrace scans).
    It fixes vertical lines, where a column has no data at all. Both passes use
    the same pixels, so the fused sigma is overconfident; calibration rescales it.
    """
    m1, s1 = kalman_rts(y, m, rate=True)
    m2, s2 = kalman_rts(y.T, m.T, rate=True)
    m2, s2 = m2.T, s2.T
    w1, w2 = 1 / s1 ** 2, 1 / s2 ** 2
    return (w1 * m1 + w2 * m2) / (w1 + w2), np.sqrt(1 / (w1 + w2))


def fill_analog(y, m):
    """Biharmonic, plus skill-blended analog forecasting for stopped scans (see analog.py)."""
    from .analog import fill_analog as f
    return f(y, m)


def fill_analog_raw(y, m):
    """Analog forecasting without blending toward the image mean (for comparison)."""
    from .analog import fill_analog as f
    return f(y, m, blend=False)


METHODS = {
    "constant": fill_constant,
    "biharmonic": fill_biharmonic,
    "kalman": fill_kalman,
    "kalman_level": fill_kalman_level,
    "kalman_2d": fill_kalman_2d,
    "analog": fill_analog,
    "analog_raw": fill_analog_raw,
}


def predict(method, img, mask, with_features=False):
    """Run a method in normalised units and return mean and sigma in data units.

    with_features=True also returns the per-pixel features (features.py) and the
    image's normalisation scale, for feature-based calibration.
    """
    from .data import robust_scale
    lo, scale = robust_scale(img, ~mask)
    y = np.where(mask, np.nan, (img - lo) / scale)
    mean, sigma = METHODS[method](y, mask)
    out_mean = np.where(mask, mean * scale + lo, img)
    if not with_features:
        return out_mean, sigma * scale
    from . import features
    return out_mean, sigma * scale, features.compute(y, mask, sigma), scale
