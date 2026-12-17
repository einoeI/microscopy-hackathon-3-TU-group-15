"""Fixed-step smoothing controls for the patch ablation in issue #18."""

import numpy as np

from examples import patch
from trustfill.api import Input, Prediction
from trustfill.reference import axes


def smooth_on(x: Input, initial: np.ndarray, domain: np.ndarray, steps: int):
    """Update only domain. Excluded gaps keep their initial value and never anchor."""
    if type(steps) is not int or steps < 1:
        raise ValueError("blend_steps must be a positive integer")
    if domain.shape != x.mask.shape or (domain & ~x.mask).any():
        raise ValueError("smoothing domain must be a subset of the input mask")
    mean = initial.astype(float)
    relaxed = patch._blend(x.image, x.mask, mean, np.zeros_like(mean), domain, steps)
    mean[domain] = relaxed[domain]
    return mean


def smooth(x: Input) -> Prediction:
    """No search. Start every gap at axes and use zero binding throughout."""
    steps = x.config.get("blend_steps", 96)
    return Prediction(smooth_on(x, axes(x).mean, x.mask, steps))


def normalized(x: Input):
    """Match the original adapter's normalization, including float32 rounding."""
    observed = x.image[~x.mask].astype(float)
    if not observed.size or not np.isfinite(observed).all():
        raise ValueError("PatchMatch requires finite visible measurements")
    lo = observed.min()
    scale = np.ptp(observed) or 1.0
    values = np.zeros(x.mask.shape, dtype=np.float32)
    values[~x.mask] = (observed - lo) / scale
    return values, lo, scale


def support(x: Input) -> Prediction:
    """Keep the original search domain, discard intensities and binding."""
    params = x.config
    radius = params["radius"]
    values, _, _ = normalized(x)
    field = patch._search(
        values,
        x.mask,
        radius,
        params["stride"],
        params["iterations"],
        np.random.default_rng(x.seed),
    )
    _, _, domain = patch._vote(values, x.mask, field, radius)
    mean = smooth_on(x, axes(x).mean, domain, params["blend_steps"])
    return Prediction(mean, metadata={"domain_pixels": int(domain.sum())})
