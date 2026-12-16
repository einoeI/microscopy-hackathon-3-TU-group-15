"""Masked PatchMatch with overlapping votes from one scan (issue #18)."""

from base64 import b64encode
from dataclasses import dataclass

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from scipy.ndimage import convolve

from trustfill.api import Input, Prediction
from trustfill.reference import axes

_MIN_SUPPORT = 12
_COST_FLOOR = 1e-6  # squared units of the visible range
_CROSS = np.array([[0, 1, 0], [1, 0, 1], [0, 1, 0]])


@dataclass
class _Matches:
    target: np.ndarray
    source: np.ndarray
    bias: np.ndarray
    cost: np.ndarray


def _windows(array, radius):
    size = 2 * radius + 1
    return sliding_window_view(np.pad(array, radius), (size, size))


def _search(values, mask, radius, stride, iterations, rng):
    """Match a grid of overlapping patches by their joint measurements."""
    patches = _windows(values, radius)
    known = _windows(~mask, radius)
    gaps = _windows(mask, radius)
    # Padding is neither a measurement nor a gap. Keep partial patches at edges.
    counts = known[::stride, ::stride].sum(axis=(2, 3), dtype=np.int32)
    active = (counts >= _MIN_SUPPORT) & gaps[::stride, ::stride].any(axis=(2, 3))
    grid = np.column_stack(np.nonzero(active))
    target = grid * stride
    ty, tx = target.T
    visible = known[ty, tx]
    needed = gaps[ty, tx]
    reference = patches[ty, tx]
    support = counts[active].astype(np.float32)
    best = np.full(len(target), np.inf, dtype=np.float32)
    source = target.copy()
    bias = np.zeros_like(best)

    def try_sources(candidate):
        sy, sx = candidate.T
        donor = known[sy, sx]
        common = visible & donor
        n = common.sum(axis=(1, 2), dtype=np.float32)
        usable = (
            (n >= _MIN_SUPPORT)
            & (n >= 0.25 * support)
            & (donor & needed).any(axis=(1, 2))
        )
        # Estimate a level shift only on the intersection. Penalize both large
        # shifts and comparisons supported by a small fraction of the target.
        diff = (reference - patches[sy, sx]) * common
        denom = np.maximum(n, 1)
        shift = diff.sum(axis=(1, 2)) / denom
        mse = np.einsum("ijk,ijk->i", diff, diff) / denom
        cost = (mse - 0.95 * shift**2) * support / denom
        take = usable & (cost < best)
        best[take] = cost[take]
        source[take] = candidate[take]
        bias[take] = shift[take]

    # Propagate translations in parallel along one axis at a time. An absent
    # neighbor proposes zero shift, rejected by the "donor & needed" condition.
    index = np.full(active.shape, -1, dtype=int)
    index[active] = np.arange(len(target))
    border = np.array(mask.shape) - 1
    for _ in range(2):
        try_sources(rng.integers(mask.shape, size=target.shape))
    for step in range(iterations):
        direction = 1 if step % 2 else -1
        for axis in (0, 1):
            adjacent = grid.copy()
            adjacent[:, axis] += direction
            adjacent = adjacent.clip(0, np.array(active.shape) - 1)
            neighbor = index[tuple(adjacent.T)]
            offset = np.zeros_like(target)
            valid = neighbor >= 0
            other = neighbor[valid]
            offset[valid] = source[other] - target[other]
            try_sources((target + offset).clip(0, border))
        # One local restart, then random search around the best source.
        width = 2 * radius
        try_sources(
            (target + rng.integers(-width, width + 1, target.shape)).clip(0, border)
        )
        while width:
            jitter = rng.integers(-width, width + 1, target.shape)
            try_sources((source + jitter).clip(0, border))
            width //= 2
    found = np.isfinite(best)
    return _Matches(target[found], source[found], bias[found], best[found])


def _vote(values, mask, field, radius):
    """Accumulate overlapping donor measurements and their match confidence."""
    ty, tx = field.target.T
    sy, sx = field.source.T
    y, x = np.mgrid[-radius : radius + 1, -radius : radius + 1]
    taper = np.exp(-(y**2 + x**2) / radius**2)
    cost = field.cost[:, None, None]
    inverse_cost = 1 / (cost + _COST_FLOOR)
    weight = taper * inverse_cost
    weight *= _windows(~mask, radius)[sy, sx]
    donor = _windows(values, radius)[sy, sx] + field.bias[:, None, None]

    h, w = mask.shape
    pitch = w + 2 * radius
    length = (h + 2 * radius) * pitch
    centers = (ty + radius) * pitch + tx + radius
    indices = (centers[:, None, None] + y * pitch + x).ravel()

    def accumulate(array):
        total = np.bincount(indices, array.ravel(), minlength=length)
        return total.astype(float, copy=False).reshape(-1, pitch)[
            radius:-radius, radius:-radius
        ]

    mass = accumulate(weight)
    divisor = np.where(mass > 0, mass, 1)
    votes = accumulate(weight * donor) / divisor
    confidence = accumulate(weight * (_COST_FLOOR * inverse_cost)) / divisor
    return votes, confidence, mask & (mass > 0)


def _blend(values, mask, votes, confidence, filled, steps):
    """Anchor a four-neighbor relaxation to the votes and fixed measurements."""
    # Unsupported pixels have zero value AND zero contribution to the degree.
    # Their eventual fallback never enters the search or the blend.
    degree = convolve((~mask | filled).astype(float), _CROSS, mode="nearest")
    movable = filled & (degree > 0)
    factor = np.divide(1 - confidence, degree, out=np.zeros_like(degree), where=movable)
    result = np.where(filled, votes, np.where(mask, 0.0, values))
    fixed = np.where(movable, confidence * votes, result)
    for _ in range(steps):
        result = fixed + factor * convolve(result, _CROSS, mode="nearest")
    return result


def _reconstruct(x, *, radius=10, stride=4, iterations=3, blend_steps=96):
    """Return the field and the unblended votes for local failure analysis."""
    if not all(
        type(v) is int and v > 0 for v in (radius, stride, iterations, blend_steps)
    ):
        raise ValueError("PatchMatch parameters must be positive integers")
    observed = x.image[~x.mask].astype(np.float64)
    if not len(observed) or not np.isfinite(observed).all():
        raise ValueError("PatchMatch requires finite visible measurements")
    lo = observed.min()
    scale = np.ptp(observed) or 1.0
    values = np.zeros(x.image.shape, dtype=np.float32)
    values[~x.mask] = (observed - lo) / scale
    field = _search(
        values, x.mask, radius, stride, iterations, np.random.default_rng(x.seed)
    )
    votes, confidence, filled = _vote(values, x.mask, field, radius)
    fallback = x.mask & ~filled
    result = axes(x).mean if fallback.any() else x.image.astype(np.float64)
    if filled.any():
        blended = _blend(values, x.mask, votes, confidence, filled, blend_steps)
        result[filled] = lo + scale * blended[filled].clip(0, 1)
    metadata = {
        "matches": len(field.target),
        "voted": int(filled.sum()),
        "fallback": int(fallback.sum()),
        "fallback_bits": b64encode(np.packbits(fallback[x.mask])).decode("ascii"),
    }
    return Prediction(result, metadata=metadata), field, lo + scale * votes


def predict(x: Input) -> Prediction:
    """Use axes exactly where no measured donor covers a missing pixel."""
    prediction, _, _ = _reconstruct(x, **x.config)
    return prediction
