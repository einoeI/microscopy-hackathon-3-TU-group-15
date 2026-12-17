"""Total-variation inpainting with the measured pixels held fixed (issue #10).

Objective and constraint
    minimise   TV(u) = sum_ij |grad u|_ij      (isotropic, forward differences,
                                                Neumann boundary: no difference
                                                across the image border)
    subject to u_ij = f_ij  for every visible pixel (x.mask False).

    Only the hidden pixels are free. The problem is convex but its minimiser
    need not be unique (e.g. behind a scan cutoff); the solver returns the one
    it reaches from the initial fill.

Solver
    First-order primal-dual algorithm of Chambolle & Pock (2011), Algorithm 1
    with theta = 1. The primal proximal step is the projection onto the
    constraint set (reset the visible pixels to f), the dual step projects
    every 2-vector onto the unit disc. Convergence needs tau * sigma * 8 <= 1
    (||grad||^2 <= 8); the defaults use tau = sigma = 0.35.

Normalisation and initial fill
    The image is centred and scaled with mean and standard deviation of the
    visible pixels only, then filled with ``trustfill.reference:axes`` (row and
    column interpolation, median at cutoff) as the starting iterate. The result
    is mapped back to original units.

Stopping rule
    Every ``check_every`` iterations the root-mean-square change of the hidden
    pixels over the last iteration is computed in normalised units. The solver
    stops when it falls below ``tol`` (converged) or after ``max_iter``
    iterations. Without convergence the last iterate is returned unchanged;
    metadata then reports ``converged: false`` with the iteration count and the
    last residual. The run does not fail, so the case stays comparable.

Parameters (``params`` in the experiment config, all optional)
    tau, sigma   primal and dual step sizes          default 0.35, 0.35
    tol          residual threshold (normalised RMS)  default 1e-4
    max_iter     iteration limit                      default 2000
    check_every  residual check interval              default 10

Only ``x`` is read; the solver is deterministic and uses numpy only.
"""

import numpy as np

from trustfill.api import Input, Prediction
from trustfill.reference import axes

DEFAULTS = {"tau": 0.35, "sigma": 0.35, "tol": 1e-4, "max_iter": 2000, "check_every": 10}


def _grad(u: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    gy = np.zeros_like(u)
    gx = np.zeros_like(u)
    gy[:-1] = u[1:] - u[:-1]
    gx[:, :-1] = u[:, 1:] - u[:, :-1]
    return gy, gx


def _div(py: np.ndarray, px: np.ndarray) -> np.ndarray:
    """Negative adjoint of _grad."""
    d = np.zeros_like(py)
    d[:-1] += py[:-1]
    d[1:] -= py[:-1]
    d[:, :-1] += px[:, :-1]
    d[:, 1:] -= px[:, :-1]
    return d


def total_variation(u: np.ndarray) -> float:
    gy, gx = _grad(u)
    return float(np.sqrt(gy * gy + gx * gx).sum())


def tv_inpaint(
    f: np.ndarray,
    mask: np.ndarray,
    init: np.ndarray,
    tau: float,
    sigma: float,
    tol: float,
    max_iter: int,
    check_every: int,
) -> tuple[np.ndarray, dict]:
    """Chambolle-Pock for min TV(u) s.t. u = f outside mask. Returns (u, info)."""
    if tau <= 0 or sigma <= 0 or tau * sigma * 8 > 1:
        raise ValueError("need tau, sigma > 0 and tau * sigma * 8 <= 1")
    if max_iter < 0 or check_every < 1:
        raise ValueError("need max_iter >= 0 and check_every >= 1")
    visible = ~mask
    u = np.array(init, dtype=np.float64)
    u[visible] = f[visible]
    u_bar = u.copy()
    py = np.zeros_like(u)
    px = np.zeros_like(u)
    hidden = int(mask.sum())
    residual = float("nan")
    converged = hidden == 0
    iterations = 0
    while not converged and iterations < max_iter:
        gy, gx = _grad(u_bar)
        py += sigma * gy
        px += sigma * gx
        scale = np.maximum(1.0, np.sqrt(py * py + px * px))
        py /= scale
        px /= scale
        u_new = u + tau * _div(py, px)
        u_new[visible] = f[visible]
        iterations += 1
        if iterations % check_every == 0 or iterations == max_iter:
            step = (u_new - u)[mask]
            residual = float(np.sqrt(np.mean(step * step)))
            converged = residual < tol
        np.multiply(u_new, 2.0, out=u_bar)
        u_bar -= u
        u = u_new
    info = {
        "converged": bool(converged),
        "iterations": iterations,
        "residual": residual,
        "tv_normalised": total_variation(u),
    }
    return u, info


def predict(x: Input) -> Prediction:
    params = {**DEFAULTS, **x.config}
    visible = x.image[~x.mask].astype(np.float64)
    if not visible.size:
        raise ValueError("tv requires visible measurements")
    centre = float(visible.mean())
    spread = float(visible.std())
    if not np.isfinite(spread) or spread <= 0:
        spread = 1.0
    f = np.where(x.mask, 0.0, (x.image.astype(np.float64) - centre) / spread)
    start = (axes(x).mean.astype(np.float64) - centre) / spread
    u, info = tv_inpaint(
        f,
        x.mask,
        start,
        tau=float(params["tau"]),
        sigma=float(params["sigma"]),
        tol=float(params["tol"]),
        max_iter=int(params["max_iter"]),
        check_every=int(params["check_every"]),
    )
    mean = u * spread + centre
    mean[~x.mask] = x.image[~x.mask]
    metadata = {**info, "init": "axes", **{k: params[k] for k in DEFAULTS}}
    return Prediction(mean=mean, metadata=metadata)
