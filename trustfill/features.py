"""Per-pixel features that say how hard a missing pixel is, for feature-based sigma.

All in normalised units (image spans ~0..1), computed only from what the model
sees (original mask + held-out mask), so nothing leaks from the held-out pixels.
"""

import numpy as np
from scipy import ndimage as ndi

NAMES = ("log_sigma", "log_dist", "log_rough_near", "log_rough_wide")


def _local_std(y, valid, size):
    v = np.where(valid, y, 0.0)
    n = ndi.uniform_filter(valid.astype(float), size)
    s1 = ndi.uniform_filter(v, size)
    s2 = ndi.uniform_filter(v * v, size)
    with np.errstate(invalid="ignore", divide="ignore"):
        mu = s1 / n
        var = s2 / n - mu * mu
    return np.where(n > 1e-6, np.sqrt(np.maximum(var, 0)), np.nan)


def compute(y, m, sigma):
    """(H, W, F) features. y: normalised image (NaN where m), sigma: the method's raw sigma (normalised)."""
    valid = ~m
    dist = ndi.distance_transform_edt(m)
    glob = np.nanstd(y)
    near = _local_std(y, valid, 9)
    wide = _local_std(y, valid, 33)
    wide = np.where(np.isnan(wide), glob, wide)
    near = np.where(np.isnan(near), wide, near)
    eps = 1e-3
    return np.stack([np.log(np.maximum(sigma, 1e-6)),
                     np.log(np.maximum(dist, 1.0)),
                     np.log(near + eps),
                     np.log(wide + eps)], axis=-1)
