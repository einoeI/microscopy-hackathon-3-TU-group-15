"""
calib_ext.py - drop-in helpers for the C1-C9 experiments on final_v3.1.

Pure numpy/scipy, no state. Every function works on flat arrays of hidden-pixel
errors e = mu - truth and predicted stds sigma, as produced by the existing
self-calibration step (6 hide draws per image).

Functions by experiment:
  C1  gaussian_crps, coverage_levels, calib_error, fit_alpha_gamma
  C2  distance_ratio, ks_distance, shift_weights, fit_alpha_binned
  C3  loo_residuals, spread_to_missing, fit_hetero
  C4  log_pool_sigma
  C5  mixture_moments
  C6  fuse_k (generalises the two-expert fusion)
  C7  column_reversion_target
  C8  shrink_alpha
  C9  oracle_fusion_bound
"""
from __future__ import annotations

import numpy as np
from scipy import ndimage, optimize, stats
from scipy.linalg import cho_factor, cho_solve

LEVELS = (0.5, 0.8, 0.9, 0.95)
_SQRT_PI = np.sqrt(np.pi)


# ----------------------------------------------------------------------------- C1
def gaussian_crps(e, sigma):
    """Closed-form CRPS of N(mu, sigma^2) at the truth, given e = mu - truth."""
    sigma = np.maximum(np.asarray(sigma, float), 1e-12)
    z = np.asarray(e, float) / sigma
    return sigma * (z * (2 * stats.norm.cdf(z) - 1) + 2 * stats.norm.pdf(z) - 1 / _SQRT_PI)


def coverage_levels(e, sigma, levels=LEVELS, weights=None):
    """Weighted share of |e| inside the central interval at each level."""
    e = np.abs(np.asarray(e, float))
    sigma = np.maximum(np.asarray(sigma, float), 1e-12)
    w = np.ones_like(e) if weights is None else np.asarray(weights, float)
    wsum = w.sum()
    out = []
    for lv in levels:
        q = stats.norm.ppf(0.5 + lv / 2)
        out.append(float(np.sum(w * (e <= q * sigma)) / wsum))
    return np.array(out)


def calib_error(e, sigma, levels=LEVELS, weights=None, level_weights=None):
    """Mean |coverage - nominal| over levels (same levels as trustfill.metrics)."""
    cov = coverage_levels(e, sigma, levels, weights)
    lw = np.ones(len(levels)) if level_weights is None else np.asarray(level_weights, float)
    return float(np.sum(lw * np.abs(cov - np.asarray(levels))) / lw.sum())


def fit_alpha_gamma(e, sigma, activity=None, objective="coverage", lam=1.0,
                    levels=LEVELS, weights=None, level_weights=None,
                    alphas=None, gammas=None):
    """Grid search for sigma' = alpha * sigma * (1 + gamma * activity).

    objective = "coverage": minimise calib_error only.
    objective = "crps_cal": minimise mean CRPS + lam * calib_error   (C1).
    Returns (alpha, gamma, objective_value).
    """
    e = np.asarray(e, float)
    sigma = np.asarray(sigma, float)
    act = np.zeros_like(e) if activity is None else np.asarray(activity, float)
    w = np.ones_like(e) if weights is None else np.asarray(weights, float)
    alphas = np.exp(np.linspace(np.log(0.3), np.log(4.0), 61)) if alphas is None else alphas
    gammas = (np.array([0.0]) if activity is None else np.linspace(0, 2, 21)) if gammas is None else gammas
    best = (1.0, 0.0, np.inf)
    for g in gammas:
        base = sigma * (1 + g * act)
        for a in alphas:
            s = a * base
            ce = calib_error(e, s, levels, w, level_weights)
            if objective == "coverage":
                val = ce
            elif objective == "crps_cal":
                val = float(np.sum(w * gaussian_crps(e, s)) / w.sum()) + lam * ce
            else:
                raise ValueError(objective)
            if val < best[2]:
                best = (float(a), float(g), float(val))
    return best


# ----------------------------------------------------------------------------- C2
def distance_ratio(visible, ell_y, ell_x):
    """z = distance to the nearest visible pixel in correlation-length units (0 on visible pixels)."""
    visible = np.asarray(visible, bool)
    return ndimage.distance_transform_edt(~visible, sampling=(1.0 / ell_y, 1.0 / ell_x))


def ks_distance(z_real, z_hidden):
    """Pre-check D1: Kolmogorov-Smirnov distance between two z samples."""
    return float(stats.ks_2samp(np.ravel(z_real), np.ravel(z_hidden)).statistic)


def shift_weights(z_hidden, z_real, n_bins=8, clip=(0.1, 10.0)):
    """Covariate-shift weights p_real(z) / p_hidden(z) for each hidden pixel."""
    z_hidden = np.ravel(z_hidden)
    z_real = np.ravel(z_real)
    edges = np.unique(np.quantile(np.concatenate([z_real, z_hidden]), np.linspace(0, 1, n_bins + 1)))
    if len(edges) < 3:
        return np.ones_like(z_hidden)
    edges[0], edges[-1] = -np.inf, np.inf
    pr = np.histogram(z_real, edges)[0] / len(z_real)
    ph = np.histogram(z_hidden, edges)[0] / len(z_hidden)
    ratio = np.where(ph > 0, pr / np.maximum(ph, 1e-12), clip[1])
    idx = np.clip(np.searchsorted(edges, z_hidden, side="right") - 1, 0, len(ratio) - 1)
    w = np.clip(ratio[idx], *clip)
    return w / w.mean()


def fit_alpha_binned(e, sigma, z, bins=(1.0, 3.0), kappa=200.0, **kw):
    """C2 variant: alpha per z bin, each shrunk toward the global alpha.

    Returns (alpha_global, edges, alpha_per_bin). Apply with apply_alpha_binned.
    """
    e, sigma, z = map(lambda a: np.asarray(a, float), (e, sigma, z))
    a_glob, _, _ = fit_alpha_gamma(e, sigma, **kw)
    edges = np.concatenate([[-np.inf], np.asarray(bins, float), [np.inf]])
    per = []
    for lo, hi in zip(edges[:-1], edges[1:]):
        m = (z >= lo) & (z < hi)
        n = int(m.sum())
        if n < 20:
            per.append(a_glob)
            continue
        a_b, _, _ = fit_alpha_gamma(e[m], sigma[m], **kw)
        per.append((n * a_b + kappa * a_glob) / (n + kappa))
    return a_glob, edges, np.array(per)


def apply_alpha_binned(sigma, z, edges, alpha_per_bin):
    idx = np.clip(np.searchsorted(edges, np.asarray(z, float), side="right") - 1, 0, len(alpha_per_bin) - 1)
    return np.asarray(sigma, float) * alpha_per_bin[idx]


# ----------------------------------------------------------------------------- C3
def loo_residuals(K, y):
    """Exact GP leave-one-out residuals r_i = y_i - mu_{-i}(x_i) (Rasmussen & Williams 2006, eq. 5.12).

    K must include the noise term on its diagonal; y should be centred.
    """
    c = cho_factor(K, lower=True)
    alpha = cho_solve(c, y)
    Kinv_diag = np.diag(cho_solve(c, np.eye(K.shape[0])))
    return alpha / Kinv_diag


def spread_to_missing(values_img, visible, ell_y, ell_x, radius=2.0):
    """Normalised Gaussian smoothing of |values| at visible pixels onto every pixel."""
    visible = np.asarray(visible, bool)
    v = np.where(visible, np.abs(values_img), 0.0)
    s = (radius * ell_y / 2.0, radius * ell_x / 2.0)
    num = ndimage.gaussian_filter(v, s, mode="nearest")
    den = ndimage.gaussian_filter(visible.astype(float), s, mode="nearest")
    out = num / np.maximum(den, 1e-9)
    out[den < 1e-6] = np.nanmean(v[visible]) if visible.any() else 0.0
    return out


def standardise(F):
    F = np.asarray(F, float)
    mu = F.mean(axis=0)
    sd = F.std(axis=0)
    sd[sd < 1e-12] = 1.0
    return (F - mu) / sd, mu, sd


def fit_hetero(e, sigma, F, tau=0.5, weights=None, m_blocks=50):
    """C3: log sigma' = log alpha + log sigma + F @ beta, fitted by mean CRPS + relative ridge.

    F: (n, k) standardised features of the hidden pixels; apply the same (mu, sd) to the
    real missing pixels. Returns (alpha, beta).
    """
    e = np.asarray(e, float)
    sigma = np.asarray(sigma, float)
    F = np.asarray(F, float)
    w = np.ones_like(e) if weights is None else np.asarray(weights, float)
    w = w / w.sum()

    def obj(p):
        s = np.exp(p[0] + F @ p[1:]) * sigma
        crps = float(np.sum(w * gaussian_crps(e, s)))
        return crps * (1.0 + float(np.sum(p[1:] ** 2)) / (2 * tau ** 2 * m_blocks))

    p0 = np.zeros(1 + F.shape[1])
    res = optimize.minimize(obj, p0, method="L-BFGS-B")
    return float(np.exp(res.x[0])), res.x[1:]


# ----------------------------------------------------------------------------- C4
def log_pool_sigma(sigma_a, sigma_b, w):
    """C4: geometric pooling of two std maps, w in [0, 1] is the weight of b."""
    return np.exp((1 - w) * np.log(np.maximum(sigma_a, 1e-12)) + w * np.log(np.maximum(sigma_b, 1e-12)))


# ----------------------------------------------------------------------------- C5
def mixture_moments(mus, sigmas):
    """C5: moments of an equal-weight mixture of Gaussians, stacked on axis 0."""
    mus = np.asarray(mus, float)
    sigmas = np.asarray(sigmas, float)
    mu = mus.mean(axis=0)
    var = (sigmas ** 2).mean(axis=0) + mus.var(axis=0)
    return mu, np.sqrt(var)


# ----------------------------------------------------------------------------- C6
def fuse_k(mus, sigmas):
    """Precision-weighted fusion of K experts plus the unweighted spread of their means.

    For K = 2 the spread term equals (mu_A - mu_B)^2 / 4, i.e. the v3.1 rule.
    """
    mus = np.asarray(mus, float)
    prec = 1.0 / np.maximum(np.asarray(sigmas, float) ** 2, 1e-24)
    var_f = 1.0 / prec.sum(axis=0)
    mu = var_f * (prec * mus).sum(axis=0)
    spread = mus.var(axis=0)
    return mu, np.sqrt(var_f + spread)


# ----------------------------------------------------------------------------- C7
def column_reversion_target(img, visible, phi):
    """C7: per-column OU reversion target shrunk toward the global mean.

    phi: fitted AR(1) coefficient between rows (exp(-1/ell_y) for the OU model).
    Returns m (one value per column).
    """
    img = np.asarray(img, float)
    visible = np.asarray(visible, bool)
    g = img[visible].mean()
    n_vis = visible.sum(axis=0).astype(float)
    with np.errstate(invalid="ignore", divide="ignore"):
        col_mean = np.where(n_vis > 0, np.sum(np.where(visible, img, 0), axis=0) / np.maximum(n_vis, 1), g)
        col_var = np.array([img[visible[:, c], c].var() if n_vis[c] > 1 else np.nan for c in range(img.shape[1])])
    n_eff = np.maximum(n_vis * (1 - phi) / (1 + phi), 1.0)
    samp_var = np.where(np.isfinite(col_var), col_var / n_eff, np.inf)
    between = max(np.nanvar(col_mean) - np.nanmean(np.where(np.isfinite(samp_var), samp_var, np.nan)), 1e-12)
    lam = np.clip(1 - samp_var / between, 0.0, 1.0)
    return g + lam * (col_mean - g)


# ----------------------------------------------------------------------------- C8
def shrink_alpha(alpha_i, n_i, alpha_pool, kappa):
    """C8: empirical-Bayes shrinkage of a per-image alpha toward the dataset value."""
    return (n_i * alpha_i + kappa * alpha_pool) / (n_i + kappa)


# ----------------------------------------------------------------------------- C9
def oracle_fusion_bound(mu_base, mu_cand, truth):
    """C9 screen: best fixed weight for (1-w) mu_base + w mu_cand and the NRMSE gain."""
    eb = np.asarray(mu_base, float) - truth
    ec = np.asarray(mu_cand, float) - truth
    d = ec - eb
    denom = float(np.dot(d, d))
    w = 0.0 if denom == 0 else float(np.clip(-np.dot(eb, d) / denom, 0.0, 1.0))
    e_star = eb + w * d
    rmse_b = np.sqrt(np.mean(eb ** 2))
    rmse_s = np.sqrt(np.mean(e_star ** 2))
    corr = float(np.corrcoef(eb, ec)[0, 1]) if eb.std() > 0 and ec.std() > 0 else 1.0
    return {"w_star": w, "rel_gain": float(1 - rmse_s / rmse_b) if rmse_b > 0 else 0.0, "err_corr": corr}
