"""Compressed-sensing inpainting with a DCT sparsity prior (issue #19).

Model
    The image is assumed sparse in the orthonormal 2D DCT-II basis Phi. Its
    even (mirror) boundary extension avoids the wrap-around edges of an FFT
    basis. The measurement operator is the known mask: only visible pixels
    enter the data term, so masked placeholders are never used as data.

Objective (per continuation stage s)
    minimise_alpha  1/2 * || P_V (Phi^-1 alpha - f) ||^2  +  lam_s * || W alpha ||_1

    P_V keeps the visible pixels, f are the visible measurements and W is one
    for every coefficient except the DC term (weight zero, the mean is not
    shrunk). Because Phi is orthonormal and P_V a projection, the gradient of
    the data term has Lipschitz constant 1, so the step size is exactly 1.
    One gradient step is: synthesise u = Phi^-1 y, reset the visible pixels
    to f, transform back. The proximal step soft-thresholds by lam_s.

Solver and continuation
    FISTA (Beck & Teboulle 2009) with momentum restarted at every stage.
    lam decreases geometrically from lam_start = start_fraction * max|alpha_0|
    (DC excluded) to lam_min over n_stages stages, warm-started. alpha_0 is
    the DCT of the ``trustfill.reference:axes`` fill. A small final lam_min
    approaches the equality-constrained problem (basis pursuit) while
    tolerating measurement noise.

Stopping rule
    Within a stage, FISTA stops when the RMS change of the coefficients
    (equal to the RMS change of the image, Phi is orthonormal) falls below
    ``tol`` in normalised units, or after ``max_inner`` iterations. The run
    counts as converged when the last stage met ``tol``. Without convergence
    the last iterate is returned and metadata reports ``converged: false``;
    the case stays comparable.

Normalisation and output
    Centre and scale use mean and standard deviation of the visible pixels
    only. The visible measurements are written back exactly. Metadata reports
    iterations, per-stage convergence, the fraction of non-zero coefficients
    and the overshoot outside the visible value range.

Parameter choice (Train only, rotation 1, 90 cases, before any Validation run)
    lam_min 0.02 / 50 inner: NRMSE +9.7 % vs axes, 26/90 converged, 4.4 s
    lam_min 0.005 / 150:     +10.2 %, 82/90 converged, 12.7 s
    lam_min 0.08 / 150:      +8.7 %, 81/90 converged, 10.6 s   <- fixed
    More iterations fix convergence but not accuracy: a single global DCT is
    a weak prior for these images.

Parameters (``params`` in the experiment config, all optional)
    lam_min         final threshold, normalised units   default 0.08
    start_fraction  lam_start / max|alpha_0|             default 0.25
    n_stages        continuation stages                  default 8
    max_inner       FISTA iterations per stage           default 150
    tol             RMS change, normalised units         default 1e-4

Only ``x`` is read. The method is deterministic and uses numpy and scipy.
"""

import numpy as np
from scipy.fft import dctn, idctn

from trustfill.api import Input, Prediction
from trustfill.reference import axes

DEFAULTS = {
    "lam_min": 0.08,
    "start_fraction": 0.25,
    "n_stages": 8,
    "max_inner": 150,
    "tol": 1e-4,
}


def _forward(u: np.ndarray) -> np.ndarray:
    return dctn(u, type=2, norm="ortho")


def _inverse(alpha: np.ndarray) -> np.ndarray:
    return idctn(alpha, type=2, norm="ortho")


def _soft(alpha: np.ndarray, lam: float) -> np.ndarray:
    out = np.sign(alpha) * np.maximum(np.abs(alpha) - lam, 0.0)
    out[0, 0] = alpha[0, 0]  # DC is not penalised
    return out


def thresholds(alpha0: np.ndarray, lam_min: float, start_fraction: float, n_stages: int) -> np.ndarray:
    """Geometric continuation from start_fraction * max|alpha0| (no DC) to lam_min."""
    if lam_min <= 0 or start_fraction <= 0 or n_stages < 1:
        raise ValueError("need lam_min > 0, start_fraction > 0 and n_stages >= 1")
    ac = np.abs(alpha0).copy()
    ac[0, 0] = 0.0
    lam_start = max(start_fraction * float(ac.max()), lam_min)
    if n_stages == 1:
        return np.array([lam_min])
    return np.geomspace(lam_start, lam_min, n_stages)


def cs_inpaint(
    f: np.ndarray,
    mask: np.ndarray,
    init: np.ndarray,
    lam_min: float,
    start_fraction: float,
    n_stages: int,
    max_inner: int,
    tol: float,
) -> tuple[np.ndarray, dict]:
    """Solve the continuation sequence. f, init normalised; returns (u, info)."""
    if max_inner < 1 or tol <= 0:
        raise ValueError("need max_inner >= 1 and tol > 0")
    visible = ~mask
    start = np.array(init, dtype=np.float64)
    start[visible] = f[visible]
    alpha = _forward(start)
    lams = thresholds(alpha, lam_min, start_fraction, n_stages)
    scale = 1.0 / np.sqrt(alpha.size)
    iterations = 0
    stage_converged = []
    change = float("nan")
    if not mask.any():
        return start, {
            "converged": True,
            "iterations": 0,
            "stages_converged": 0,
            "last_change": 0.0,
            "lam_start": float(lams[0]),
            "nonzero_fraction": float(np.mean(alpha != 0)),
        }
    for lam in lams:
        y = alpha.copy()
        t = 1.0
        converged = False
        for _ in range(max_inner):
            u = _inverse(y)
            u[visible] = f[visible]
            alpha_new = _soft(_forward(u), float(lam))
            iterations += 1
            # Plain numpy reduction: np.linalg.norm calls multithreaded BLAS
            # every iteration, which dominated the runtime and made the stop
            # decision depend on the thread count.
            step = alpha_new - alpha
            change = float(np.sqrt(np.sum(step * step)) * scale)
            t_new = 0.5 * (1.0 + np.sqrt(1.0 + 4.0 * t * t))
            y = alpha_new + ((t - 1.0) / t_new) * (alpha_new - alpha)
            alpha, t = alpha_new, t_new
            if change < tol:
                converged = True
                break
        stage_converged.append(converged)
    u = _inverse(alpha)
    u[visible] = f[visible]
    info = {
        "converged": bool(stage_converged[-1]),
        "iterations": iterations,
        "stages_converged": int(sum(stage_converged)),
        "last_change": change,
        "lam_start": float(lams[0]),
        "nonzero_fraction": float(np.mean(alpha != 0)),
    }
    return u, info


def predict(x: Input) -> Prediction:
    params = {**DEFAULTS, **x.config}
    visible = x.image[~x.mask].astype(np.float64)
    if not visible.size:
        raise ValueError("cs requires visible measurements")
    centre = float(visible.mean())
    spread = float(visible.std())
    if not np.isfinite(spread) or spread <= 0:
        spread = 1.0
    f = np.where(x.mask, 0.0, (x.image.astype(np.float64) - centre) / spread)
    start = (axes(x).mean.astype(np.float64) - centre) / spread
    u, info = cs_inpaint(
        f,
        x.mask,
        start,
        lam_min=float(params["lam_min"]),
        start_fraction=float(params["start_fraction"]),
        n_stages=int(params["n_stages"]),
        max_inner=int(params["max_inner"]),
        tol=float(params["tol"]),
    )
    mean = u * spread + centre
    mean[~x.mask] = x.image[~x.mask]

    lo, hi = float(visible.min()), float(visible.max())
    span = (hi - lo) or 1.0
    filled = mean[x.mask]
    excursion = np.maximum(filled - hi, lo - filled)
    metadata = {
        **info,
        "init": "axes",
        "basis": "dct2-ortho",
        "overshoot_pixels": int(np.sum(excursion > 0)),
        "overshoot_max": float(max(excursion.max(initial=0.0), 0.0) / span),
        **{k: params[k] for k in DEFAULTS},
    }
    return Prediction(mean=mean, metadata=metadata)
