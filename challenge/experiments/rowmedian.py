"""
Row-median prior: AFM/PFM/KPFM images were levelled with a per-line median, so every row of the
TRUE image has median 0 (original units). After predicting, shift the unknown pixels of each row
by one constant so the full row (visible + predicted) has median 0.

Images whose complete visible rows are not zero-median (not levelled; 3 of 103) are left alone,
as is STEM (not levelled).
"""

import numpy as np


def is_levelled(s, tol=1e-9, min_frac=0.9):
    if s.dataset == "stem":
        return False
    rows = [r for r in range(s.mask.shape[0]) if not s.mask[r].any()]
    if not rows:
        return True        # nothing to check (e.g. dropped pixels): trust the dataset
    return np.mean([abs(np.median(s.image[r])) < tol for r in rows]) >= min_frac


def row_shift(vis_vals, pred_vals, target, iters=50):
    """Constant c with median(concat(vis, pred + c)) == target (bisection; monotone in c)."""
    lo, hi = target - pred_vals.max() - 1, target - pred_vals.min() + 1
    allv = lambda c: np.median(np.concatenate([vis_vals, pred_vals + c]))
    for _ in range(iters):
        mid = 0.5 * (lo + hi)
        if allv(mid) < target:
            lo = mid
        else:
            hi = mid
    return 0.5 * (lo + hi)


class RowMedian:
    """Wrap a predictor; predicts ALL unknown pixels (needed for the row medians), then shifts."""

    def __init__(self, base, only_full_rows=False, min_unknown_frac=0.5, max_shift=3.0):
        self.base, self.only_full, self.min_frac, self.max_shift = base, only_full_rows, min_unknown_frac, max_shift

    def __call__(self, s, z, ctx, tgt):
        if not is_levelled(s):
            return self.base(s, z, ctx, tgt)
        unk = ~ctx
        mu, sd = self.base(s, z, ctx, unk)
        z0 = (0.0 - s.center) / s.scale
        mu = mu.copy()
        for r in np.nonzero((tgt).any(1))[0]:
            u = unk[r]
            if self.only_full and not u.all():
                continue
            if u.mean() <= self.min_frac:      # need > half the row unknown: then the shift is unique
                continue
            c = row_shift(z[r, ~u], mu[r, u], z0)
            if abs(c) <= self.max_shift:
                mu[r, u] += c
        return mu, sd
