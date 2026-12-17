"""Native uncertainty from a biharmonic Gaussian Markov random field (issue #59).

Two adapters, both training-free and deterministic:

``predict`` (method ``gmrf``)
    mean     ``examples.biharmonic.predict`` with the #17 parameters, unchanged.
    std_raw  posterior standard deviation of the GMRF below, conditioned on
             the measured pixels.

``predict_aniso`` (method ``gmrf_aniso``)
    Same GMRF with a direction-aware operator. The mean is the GMRF
    conditional mean with that operator, so it differs from ``biharmonic``.
    Depth limit, region fallbacks and ``clip`` follow #17.

Model
    The image u (standardised by visible mean and std) is an intrinsic GMRF

        p(u) ∝ exp(-‖L u‖² / (2 s²)),   Q = (LᵀL + ε I) / s²,

    with L = w_x G_x + w_y G_y. G_x and G_y are 1-D graph Laplacians along
    the fast scan axis x (within a row, numpy axis 1) and the slow axis y
    (between rows, axis 0), with free (Neumann) ends at the image border.
    For w_x = w_y = 1, L is the 5-point Laplacian and LᵀL its square, the
    13-point biharmonic stencil inside the image. The conditional mean is
    then the biharmonic fill of #17. At the border #17 truncates the
    stencil, this model uses the graph Laplacian, so the two can differ
    there. ``predict`` therefore keeps the #17 mean and only adds σ.

    s² is the variance of the Laplacian increments, estimated per image from
    visible pixels only: the mean of (L u)² over all 5-point stencils whose
    five pixels are measured and inside the image. With fewer than
    ``min_stencils`` such stencils it is the sum of the mean squared 1-D
    second differences w_x²·D_xx² and w_y²·D_yy² (each over its own fully
    measured 3-point stencils). Without those either s = 1, i.e. the visible
    std. The source is recorded as ``s2_source``.

Ridge ε (``ridge``)
    Q_UU = (L_UᵀL_U + ε I)/s² over the missing pixels U. With a free border
    L_UᵀL_U is already positive definite once any pixel is measured, but its
    smallest eigenvalue drops like N⁻⁴ for an N-pixel wide block held on one
    side (cutoff), so the variance there explodes and the factorisation
    loses accuracy. ε = 1e-4 (interior diagonal of LᵀL is 20) bounds σ by
    100·s and leaves σ within the depth limit practically unchanged. In
    ``predict_aniso`` the same ε also pulls the mean slightly towards the
    visible mean (the prior mean 0).

Variance
    Regions are those of #17 (``examples.biharmonic.regions``). Q_UU is
    block diagonal over them. For a region with at most ``n_exact`` pixels
    diag(Q_UU⁻¹) is exact (one pixel: s²/Q̃_ii, else dense Cholesky and
    triangular inverse, LAPACK dpotrf/dtrtri). Larger regions use Monte
    Carlo: x = Q̃_UU⁻¹ (L_Uᵀ z₁ + √ε z₂) with z ~ N(0, I) has covariance
    Q̃_UU⁻¹, so σ² ≈ s²·mean_k x_k². K = ``mc_samples`` draws with the fixed
    seed ``mc_seed`` and one sparse LU for all regions (SuperLU, symmetric
    mode without pivoting since Q̃ is SPD). The relative error of σ is about
    1/√(2K). Counts, K and timings are in the metadata.

σ at #17 fallback pixels (stated rule)
    Pixels deeper than ``max_depth`` (#17 axes or, at cutoff, median value)
    copy σ from the nearest missing pixel within the depth limit, i.e. the
    GMRF σ at capped depth. Everything else, including the pixels of regions
    that fell back to axes (excursion, error, size), keeps its GMRF σ. σ
    does not know which fill was used; ``scale`` calibration then fits one
    global factor on Calibration.

Units
    std_raw is in original units (standardised σ times the visible std),
    zero on measured pixels, finite and > 0 on every missing pixel. The
    anisotropy ratio w_x/w_y = rms(D_yy)/rms(D_xx) (rescaled coordinates in
    which the field is isotropic), clipped to [1/max_ratio, max_ratio], with
    w_x + w_y = 2. Nothing besides ``x`` is read.
"""

import time
from collections import Counter
from dataclasses import replace

import numpy as np
import scipy.sparse as sp
from scipy import ndimage as ndi
from scipy.linalg import lapack
from scipy.sparse.linalg import splu

from examples import biharmonic
from trustfill.api import Input, Prediction
from trustfill.reference import axes

BIHARMONIC_KEYS = tuple(biharmonic.DEFAULTS)
DEFAULTS = {
    **biharmonic.DEFAULTS,
    # Ridge ε relative to LᵀL (interior diagonal 20); bounds σ by s/√ε.
    "ridge": 1e-4,
    # Regions up to this many pixels get the exact variance.
    "n_exact": 1000,
    # Monte Carlo draws and fixed seed for larger regions.
    "mc_samples": 128,
    "mc_seed": 59,
    # Fully measured stencils needed for the 5-point s² and the anisotropy.
    "min_stencils": 32,
    # Bound for the estimated w_x/w_y (predict_aniso).
    "max_ratio": 10.0,
}


def _laplacian_1d(n: int) -> sp.csr_matrix:
    """Graph Laplacian of a path with n nodes (free ends)."""
    if n == 1:
        return sp.csr_matrix((1, 1))
    diagonal = np.full(n, -2.0)
    diagonal[[0, -1]] = -1.0
    return sp.diags([np.ones(n - 1), diagonal, np.ones(n - 1)], [-1, 0, 1], format="csr")


def operator(shape: tuple[int, int], w_x: float = 1.0, w_y: float = 1.0) -> sp.csr_matrix:
    """L = w_x G_x + w_y G_y on the raveled (row-major) image."""
    rows, cols = shape
    g_x = sp.kron(sp.identity(rows), _laplacian_1d(cols))
    g_y = sp.kron(_laplacian_1d(rows), sp.identity(cols))
    return (w_x * g_x + w_y * g_y).tocsr()


def second_differences(work: np.ndarray, mask: np.ndarray):
    """Interior second differences with all three pixels measured.

    Returns (dxx, ok_x, dyy, ok_y), each on the interior (H-2, W-2) grid,
    plus the 5-point validity ok_x & ok_y.
    """
    seen = ~mask
    centre = (slice(1, -1), slice(1, -1))
    dxx = work[1:-1, :-2] - 2 * work[centre] + work[1:-1, 2:]
    dyy = work[:-2, 1:-1] - 2 * work[centre] + work[2:, 1:-1]
    ok_x = seen[1:-1, :-2] & seen[centre] & seen[1:-1, 2:]
    ok_y = seen[:-2, 1:-1] & seen[centre] & seen[2:, 1:-1]
    return dxx, ok_x, dyy, ok_y


def anisotropy(work: np.ndarray, mask: np.ndarray, cfg: dict) -> tuple[float, float, dict]:
    """w_x, w_y with w_x/w_y = rms(D_yy)/rms(D_xx) and w_x + w_y = 2."""
    dxx, ok_x, dyy, ok_y = second_differences(work, mask)
    n_x, n_y = int(ok_x.sum()), int(ok_y.sum())
    ratio, source = 1.0, "default"
    if min(n_x, n_y) >= cfg["min_stencils"]:
        ms_x = float(np.mean(dxx[ok_x] ** 2))
        ms_y = float(np.mean(dyy[ok_y] ** 2))
        if ms_x > 0 and ms_y > 0:
            ratio, source = float(np.sqrt(ms_y / ms_x)), "visible"
    bound = float(cfg["max_ratio"])
    clipped = float(np.clip(ratio, 1 / bound, bound))
    w_x, w_y = 2 * clipped / (1 + clipped), 2 / (1 + clipped)
    return w_x, w_y, {
        "ratio_raw": ratio,
        "ratio": clipped,
        "ratio_source": source,
        "stencils_x": n_x,
        "stencils_y": n_y,
    }


def increment_variance(work, mask, w_x, w_y, cfg) -> tuple[float, dict]:
    """s² = mean (L u)² over fully measured stencils (standardised units)."""
    dxx, ok_x, dyy, ok_y = second_differences(work, mask)
    full = ok_x & ok_y
    if full.sum() >= cfg["min_stencils"]:
        s2 = float(np.mean((w_x * dxx[full] + w_y * dyy[full]) ** 2))
        source, count = "five_point", int(full.sum())
    elif ok_x.any() and ok_y.any():
        s2 = float(
            np.mean((w_x * dxx[ok_x]) ** 2) + np.mean((w_y * dyy[ok_y]) ** 2)
        )
        source, count = "axis_sum", int(ok_x.sum() + ok_y.sum())
    else:
        s2, source, count = 1.0, "visible_std", 0
    if not np.isfinite(s2) or s2 <= 0:
        s2, source = 1e-12, source + "_floor"
    return s2, {"s2_source": source, "s2_stencils": count}


class Posterior:
    """GMRF conditioned on the measured pixels, standardised units."""

    def __init__(self, L: sp.csr_matrix, mask: np.ndarray, ridge: float):
        self.mask = mask
        self.missing = np.flatnonzero(mask.ravel())
        columns = L.tocsc()[:, self.missing]
        used = np.flatnonzero(columns.getnnz(axis=1))
        self.L = L
        self.L_U = columns[used].tocsc()  # rows whose stencil touches U
        self.used_rows = used
        self.ridge = ridge
        n = self.missing.size
        self.Q = (self.L_U.T @ self.L_U + ridge * sp.identity(n)).tocsc()
        self._lu = None

    @property
    def lu(self):
        if self._lu is None:
            # Q̃ is symmetric positive definite: symmetric ordering, no pivoting.
            self._lu = splu(
                self.Q,
                permc_spec="MMD_AT_PLUS_A",
                diag_pivot_thresh=0.0,
                options={"SymmetricMode": True},
            )
        return self._lu

    def mean(self, work: np.ndarray) -> np.ndarray:
        """μ_U = -Q̃_UU⁻¹ L_Uᵀ L_K u_K (prior mean 0 = visible mean)."""
        known = np.where(self.mask, 0.0, work).ravel()
        residual = (self.L @ known)[self.used_rows]
        return self.lu.solve(-(self.L_U.T @ residual))

    def variance(self, labels: np.ndarray, cfg: dict) -> tuple[np.ndarray, dict]:
        """diag(Q̃_UU⁻¹): exact for small regions, Monte Carlo for large ones."""
        tick = time.perf_counter()
        region = labels.ravel()[self.missing]
        sizes = np.bincount(region)
        large = sizes > cfg["n_exact"]
        large[0] = False
        variance = np.empty(self.missing.size)

        # Exact: sort pixels by region, blocks are contiguous.
        exact = ~large[region]
        diagonal = self.Q.diagonal()
        single = exact & (sizes[region] == 1)
        variance[single] = 1.0 / diagonal[single]
        multi = np.flatnonzero(exact & ~single)
        order = multi[np.argsort(region[multi], kind="stable")]
        exact_regions = int(np.sum(sizes[1:][~large[1:]] > 0))
        if order.size:
            block = self.Q[order][:, order].tocsr()
            bounds = np.flatnonzero(np.diff(region[order])) + 1
            starts = np.r_[0, bounds]
            stops = np.r_[bounds, order.size]
            for start, stop in zip(starts, stops):
                # Q = C Cᵀ, diag(Q⁻¹)_j = Σ_i (C⁻¹)_ij²
                dense = block[start:stop, start:stop].toarray()
                factor, info = lapack.dpotrf(dense, lower=1, clean=1)
                if info == 0:
                    factor, info = lapack.dtrtri(factor, lower=1)
                if info != 0:
                    raise np.linalg.LinAlgError(f"Cholesky of a GMRF block failed ({info})")
                variance[order[start:stop]] = np.einsum("ij,ij->j", factor, factor)
        exact_seconds = time.perf_counter() - tick

        tick = time.perf_counter()
        draws = int(cfg["mc_samples"])
        mc_pixels = np.flatnonzero(large[region])
        if mc_pixels.size:
            rng = np.random.default_rng(cfg["mc_seed"])
            z_rows = rng.standard_normal((self.L_U.shape[0], draws))
            z_diag = rng.standard_normal((self.missing.size, draws))
            rhs = self.L_U.T @ z_rows + np.sqrt(self.ridge) * z_diag
            samples = self.lu.solve(np.asfortranarray(rhs))
            variance[mc_pixels] = np.mean(samples[mc_pixels] ** 2, axis=1)
        mc_seconds = time.perf_counter() - tick
        return variance, {
            "regions_exact": exact_regions,
            "regions_mc": int(large.sum()),
            "pixels_exact": int(exact.sum()),
            "pixels_mc": int(mc_pixels.size),
            "mc_samples": draws if mc_pixels.size else 0,
            "exact_seconds": round(exact_seconds, 4),
            "mc_seconds": round(mc_seconds, 4),
        }


def _depth_capped(sigma: np.ndarray, mask: np.ndarray, deep: np.ndarray) -> int:
    """Copy σ from the nearest missing pixel within the depth limit (in place)."""
    if not deep.any():
        return 0
    shallow = mask & ~deep
    _, (rows, cols) = ndi.distance_transform_edt(~shallow, return_indices=True)
    sigma[deep] = sigma[rows[deep], cols[deep]]
    return int(deep.sum())


def _standardise(x: Input):
    mask = np.asarray(x.mask, dtype=bool)
    visible = x.image[~mask].astype(np.float64)
    center = float(visible.mean())
    scale = float(visible.std()) or 1.0
    work = np.where(mask, 0.0, (x.image.astype(np.float64) - center) / scale)
    return mask, work, center, scale, visible


def _deep(mask: np.ndarray, cfg: dict) -> np.ndarray:
    if cfg["max_depth"] is None:
        return np.zeros_like(mask)
    return mask & (ndi.distance_transform_edt(mask) > cfg["max_depth"])


def _std_raw(posterior, labels, mask, deep, s2, scale, cfg):
    variance, info = posterior.variance(labels, cfg)
    sigma = np.zeros(mask.shape)
    sigma[mask] = np.sqrt(s2 * variance) * scale
    info["depth_capped_pixels"] = _depth_capped(sigma, mask, deep)
    values = sigma[mask]
    if not (np.all(np.isfinite(values)) and np.all(values > 0)):
        raise ValueError("GMRF std_raw must be finite and positive on the mask")
    info["std_raw_min"] = float(values.min())
    info["std_raw_max"] = float(values.max())
    return sigma, info


def predict(x: Input) -> Prediction:
    """#17 biharmonic mean with native GMRF σ (isotropic, w_x = w_y = 1)."""
    return _predict(x, anisotropic=False)


def predict_aniso(x: Input) -> Prediction:
    """GMRF conditional mean and σ with a scan-direction-aware operator."""
    return _predict(x, anisotropic=True)


def _predict(x: Input, anisotropic: bool) -> Prediction:
    start = time.perf_counter()
    cfg = {**DEFAULTS, **x.config}
    mask, work, center, scale, visible = _standardise(x)
    meta: dict = {"variant": "aniso" if anisotropic else "iso"}

    w_x = w_y = 1.0
    if anisotropic:
        w_x, w_y, info = anisotropy(work, mask, cfg)
        meta.update(info)
    meta.update(w_x=w_x, w_y=w_y)
    s2, info = increment_variance(work, mask, w_x, w_y, cfg)
    meta.update(info, s=float(np.sqrt(s2) * scale), ridge=cfg["ridge"])

    tick = time.perf_counter()
    posterior = Posterior(operator(mask.shape, w_x, w_y), mask, float(cfg["ridge"]))
    labels, boxes = biharmonic.regions(mask)
    deep = _deep(mask, cfg)

    if anisotropic:
        mean, info = _aniso_mean(x, cfg, posterior, labels, boxes, work, mask, deep)
        mean = np.where(mask, mean * scale + center, np.asarray(x.image, dtype=np.float64))
        meta.update(info)
    else:
        base = biharmonic.predict(
            replace(x, config={k: cfg[k] for k in BIHARMONIC_KEYS})
        )
        mean = base.mean
        meta["biharmonic"] = base.metadata
    factor_seconds = time.perf_counter() - tick

    std_raw, info = _std_raw(posterior, labels, mask, deep, s2, scale, cfg)
    meta.update(info)
    meta.update(
        regions=int(len(boxes)),
        unknowns=int(posterior.missing.size),
        setup_seconds=round(factor_seconds, 4),
        seconds=round(time.perf_counter() - start, 4),
        params=cfg,
    )
    return Prediction(mean, std_raw=std_raw, metadata=meta)


def _aniso_mean(x, cfg, posterior, labels, boxes, work, mask, deep):
    """GMRF mean with #17 fallbacks: size, error, nonfinite, excursion, depth."""
    if cfg["clip"] not in (False, None, "visible"):
        raise ValueError(f"clip must be false or 'visible', got {cfg['clip']!r}")
    visible = work[~mask]
    low, high = float(visible.min()), float(visible.max())
    span = (high - low) or 1.0
    limit = cfg["max_excursion"]
    region = labels.ravel()[posterior.missing]
    sizes = np.bincount(region, minlength=len(boxes) + 1)
    ids = np.arange(sizes.size)
    present = (sizes > 0) & (ids > 0)
    try:
        values = posterior.mean(work)
    except Exception:  # singular matrix, memory: every region falls back
        values = None

    failed = np.zeros(sizes.size, dtype=bool)
    reasons = Counter()
    too_big = present & (sizes > cfg["max_region_pixels"])
    reasons["size"] = int(too_big.sum())
    failed |= too_big
    if values is None:
        reasons["error"] = int((present & ~failed).sum())
        failed |= present
    else:
        bad = np.bincount(region, weights=~np.isfinite(values), minlength=sizes.size) > 0
        nonfinite = present & ~failed & bad
        reasons["nonfinite"] = int(nonfinite.sum())
        failed |= nonfinite
        if limit is not None:
            safe = np.where(np.isfinite(values), values, 0.0)
            lowest = np.full(sizes.size, np.inf)
            highest = np.full(sizes.size, -np.inf)
            np.minimum.at(lowest, region, safe)
            np.maximum.at(highest, region, safe)
            excursion = (
                present
                & ~failed
                & ((lowest < low - limit * span) | (highest > high + limit * span))
            )
            reasons["excursion"] = int(excursion.sum())
            failed |= excursion

    filled = work.copy()
    solved = np.zeros(mask.size, dtype=bool)
    if values is not None:
        keep = ~failed[region]
        filled.ravel()[posterior.missing[keep]] = values[keep]
        solved[posterior.missing[keep]] = True
    solved = solved.reshape(mask.shape)

    fallback = mask & (~solved | deep)
    if fallback.any():
        raw_visible = x.image[~mask].astype(np.float64)
        center, scale = float(raw_visible.mean()), float(raw_visible.std()) or 1.0
        reference = axes(x).mean.astype(np.float64)
        filled[fallback] = (reference[fallback] - center) / scale

    raw = filled[mask]
    outside = (raw < low) | (raw > high)
    clipped = 0
    if cfg["clip"] == "visible":
        clipped = int(outside.sum())
        filled[mask] = np.clip(raw, low, high)
    return filled, {
        "fallback_regions": int(sum(reasons.values())),
        "fallback_pixels": int(fallback.sum()),
        "depth_fallback_pixels": int((deep & solved).sum()),
        "fallback_reasons": {k: v for k, v in sorted(reasons.items()) if v},
        "overshoot_pixels": int(outside.sum()),
        "clipped_pixels": clipped,
        "largest_region": int(sizes[1:].max(initial=0)),
    }
