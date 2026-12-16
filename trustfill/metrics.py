"""Local versions of the server's metrics, on held-out pixels only.

Definitions follow challenge/Introduction.md and scoring_client.py. Errors are
divided by the data range of the image; here that is the range of the pixels
visible in the challenge image (the server uses the range of the true image).
Scores are averaged per mask type, then over mask types, as on the server.
SSIM is left out: it needs complete windows of true values, which we don't have.
"""

import numpy as np
from scipy import stats

LEVELS = (0.5, 0.8, 0.9, 0.95)
Z = {p: stats.norm.ppf(0.5 + p / 2) for p in LEVELS}      # 0.9 -> 1.645


def crps_gaussian(err, sigma):
    """CRPS of a Gaussian N(mean, sigma^2) for the observed error = mean - truth."""
    z = err / sigma
    return sigma * (z * (2 * stats.norm.cdf(z) - 1) + 2 * stats.norm.pdf(z) - 1 / np.sqrt(np.pi))


def case_metrics(err, sigma, truth, mean, data_range):
    """All metrics for one image with held-out pixels. Arrays are 1-D, held-out pixels only."""
    sigma = np.maximum(sigma, 1e-12 * data_range)
    a = np.abs(err)
    rmse = np.sqrt(np.mean(err ** 2))
    cov = {p: np.mean(a <= Z[p] * sigma) for p in LEVELS}
    out = dict(
        nrmse=rmse / data_range,
        nmae=np.mean(a) / data_range,
        psnr=20 * np.log10(data_range / max(rmse, 1e-30)),
        pearson=_corr(mean, truth),
        crps=np.mean(crps_gaussian(err, sigma)) / data_range,
        calib_error=np.mean([abs(cov[p] - p) for p in LEVELS]),
        coverage_90=cov[0.9],
        unc_err_corr=_corr(sigma, a),
        spearman=_corr(stats.rankdata(sigma), stats.rankdata(a)),
        width_90=np.mean(2 * Z[0.9] * sigma) / data_range,
    )
    for p in LEVELS:
        out[f"cov_{int(p * 100)}"] = cov[p]
    return out


def _corr(a, b):
    if np.std(a) == 0 or np.std(b) == 0:
        return 0.0
    return float(np.corrcoef(a, b)[0, 1])


LOWER_BETTER = ("nrmse", "nmae", "crps", "calib_error", "width_90")
