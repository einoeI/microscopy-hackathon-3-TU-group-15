"""Analog forecasting for scans that stopped early (`cutoff`).

Idea (Lorenz's "method of analogues" from weather prediction): to forecast what
comes after the last measured rows, find places in the measured part of the
same image that look like those last rows, and look at what came after them.

1. Holes above the cutoff are filled first (biharmonic), so the measured part
   is complete.
2. Template: the last L measured rows. Candidates: every earlier block of L
   rows, shifted sideways by up to S px (lattices are rarely aligned with the
   columns). Each block is compared after removing its mean level, so slow
   drift between blocks doesn't matter.
3. For each candidate block (best shift only, so the ensemble isn't padded
   with near-copies of one match), the rows that followed it are a forecast.
4. For a row h lines past the cutoff, use the K best candidates that actually
   have a row h lines after them. Mean of their forecasts = fill,
   spread = raw sigma (plus a measurement-noise floor estimated from the image).

Close to the cutoff the analogs agree, so sigma is small; further away they
decorrelate, so sigma grows and the mean drifts toward the image average by
itself. A periodic lattice has near-perfect analogs, so atoms continue.
If fewer than k_min analogs reach a row, that row falls back to the image
mean and standard deviation ("climatology").
"""

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view

from .methods import fill_biharmonic

MIN_TRAILING_ROWS = 10      # shorter runs of missing last rows are left to biharmonic


def trailing_start(m):
    """Index of the first row of the block of fully missing rows at the bottom."""
    full = m.all(1)
    c = len(full)
    while c > 0 and full[c - 1]:
        c -= 1
    return c


def noise_floor(X):
    """Measurement noise from differences of neighbouring pixels within a row (robust)."""
    d = np.diff(X, axis=1).ravel()
    return 1.4826 * np.median(np.abs(d - np.median(d))) / np.sqrt(2)


def analog_forecast(X, H, L=8, K=20, S=24, k_min=5):
    """Forecast H rows after the complete block X (rows x columns).

    Returns mean, spread, and the number of analogs used per forecast row.
    """
    c, W = X.shape
    S = min(S, (W - 1) // 4)
    Wc = W - 2 * S
    T = X[c - L:c, S:S + Wc]
    T = T - T.mean()
    t_level = X[c - L:c].mean()

    # all blocks of L rows; block i covers rows i .. i+L-1 and is followed by row i+L
    blocks = sliding_window_view(X, (L, W))[:, 0]           # (c-L+1, L, W)
    blocks = blocks[:-1]                                    # the last one is the template itself
    n = len(blocks)
    best_d = np.full(n, np.inf)
    best_s = np.zeros(n, int)
    for s in range(-S, S + 1):
        B = blocks[:, :, S + s:S + s + Wc]
        B = B - B.mean(axis=(1, 2), keepdims=True)
        d = np.mean((B - T) ** 2, axis=(1, 2))
        better = d < best_d
        best_d[better], best_s[better] = d[better], s
    end = np.arange(n) + L                                  # first row after each block
    levels = blocks.mean(axis=(1, 2))

    mean = np.empty((H, W)); spread = np.empty((H, W)); used = np.zeros(H, int)
    cols = np.arange(W)
    for h in range(H):
        ok = np.flatnonzero(end + h < c)                    # analogs with a measured row h lines later
        if len(ok) < k_min:
            mean[h], spread[h] = X.mean(), X.std()
            continue
        pick = ok[np.argsort(best_d[ok])[:K]]
        rows = np.stack([X[end[i] + h, np.clip(cols + best_s[i], 0, W - 1)] - levels[i] + t_level
                         for i in pick])
        mean[h], spread[h] = rows.mean(0), rows.std(0)
        used[h] = len(pick)
    return mean, spread, used


def skill_weights(X, H, n_pseudo=4, min_rows=40, **kw):
    """How much to trust the analogs h rows past the cutoff, measured on the image itself.

    Pretend the scan stopped earlier (at a few rows inside X), forecast past that
    point and compare with what was really measured. For each horizon h, the
    weight w(h) in [0, 1] is the least-squares blend between analog forecast and
    climatology (the image mean). Forecasters call this skill-weighted blending.
    """
    clim = X.mean()
    c = X.shape[0]
    starts = np.unique(np.linspace(max(min_rows, c - H), c - 5, n_pseudo).astype(int))
    num = np.zeros(H); den = np.zeros(H)
    for c0 in starts:
        h_max = min(H, c - c0)
        f, _, used = analog_forecast(X[:c0], h_max, **kw)
        a = f - clim
        t = X[c0:c0 + h_max] - clim
        ok = used > 0
        num[:h_max][ok] += np.sum(a * t, axis=1)[ok]
        den[:h_max][ok] += np.sum(a * a, axis=1)[ok]
    w = np.where(den > 0, num / np.maximum(den, 1e-30), 0.0)
    w = np.clip(w, 0, 1)
    seen = np.flatnonzero(den > 0)
    if len(seen):                                   # horizons never tested: keep the last tested weight
        w[seen.max() + 1:] = w[seen.max()]
    # Skill never grows with distance. (Tried instead: pooling +-5 neighbouring
    # horizons. Same NRMSE 0.127, slightly worse calibration, so kept this.)
    return np.minimum.accumulate(w)


def fill_analog(y, m, blend=True, **kw):
    """Biharmonic for ordinary holes; analog forecast for the rows after a stopped scan."""
    c = trailing_start(m)
    N = m.shape[0]
    if N - c < MIN_TRAILING_ROWS or c < 40:
        return fill_biharmonic(y, m)
    top_mean, top_sigma = (fill_biharmonic(y[:c], m[:c]) if m[:c].any()
                           else (y[:c].copy(), np.ones_like(y[:c])))
    H = N - c
    fc_mean, fc_spread, _ = analog_forecast(top_mean, H, **kw)
    floor = noise_floor(top_mean)
    if blend:
        w = skill_weights(top_mean, H, **kw)[:, None]
        clim_mean, clim_var = top_mean.mean(), top_mean.var()
        fc_mean = w * fc_mean + (1 - w) * clim_mean
        fc_var = w ** 2 * fc_spread ** 2 + (1 - w ** 2) * clim_var
    else:
        fc_var = fc_spread ** 2
    mean = np.vstack([top_mean, fc_mean])
    sigma = np.vstack([top_sigma, np.sqrt(fc_var + floor ** 2)])
    return mean, sigma
