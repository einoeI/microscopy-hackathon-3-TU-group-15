"""Mean-only path through the pinned anisotropic GMRF (#59, bab9298)."""

import numpy as np

from examples import biharmonic, gmrf
from trustfill.api import Input, Prediction


def predict(x: Input) -> Prediction:
    """The #59 adapter has no variance switch. Use its conditional mean verbatim."""
    cfg = gmrf.DEFAULTS | x.config
    mask, work, center, scale, _ = gmrf._standardise(x)
    wx, wy, direction = gmrf.anisotropy(work, mask, cfg)
    posterior = gmrf.Posterior(
        gmrf.operator(mask.shape, wx, wy), mask, float(cfg["ridge"])
    )
    labels, boxes = biharmonic.regions(mask)
    field, info = gmrf._aniso_mean(
        x, cfg, posterior, labels, boxes, work, mask, gmrf._deep(mask, cfg)
    )
    mean = np.where(mask, field * scale + center, x.image.astype(np.float64))
    return Prediction(mean, metadata={**direction, **info, "w_x": wx, "w_y": wy})
