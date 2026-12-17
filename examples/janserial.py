"""Local two-stage tests using AR as an anchor or RTS as a measured trend."""

from dataclasses import replace

import numpy as np
from scipy import sparse
from scipy.sparse.linalg import spsolve

from examples import harmonic, jancut, kalman, kalman_rts
from trustfill.api import Input, Prediction, Reconstructor


def clean(x: Input, image=None) -> Input:
    field = np.where(x.mask, np.nan, x.image if image is None else image).astype(float)
    if x.mask.all() or not np.isfinite(field[~x.mask]).all():
        raise ValueError("Expected finite measurements")
    field.flags.writeable = False
    return replace(x, image=field, config={})


def half(x, prior):
    second = harmonic.predict(clean(x))
    mean = np.where(x.mask, 0.5 * (prior + second.mean), x.image)
    return Prediction(
        mean, metadata={"harmonic_fallback": second.metadata["fallback_reason"]}
    )


def anchored(x, prior):
    """Fixed AR neighbour below the last measured row, no synthetic observations."""
    observed = x.image[~x.mask].astype(float)
    center, scale = observed.mean(), observed.std() or 1.0
    z = (x.image.astype(float) - center) / scale
    last = np.flatnonzero((~x.mask).any(axis=1))[-1]
    anchor = (np.nonzero(x.mask)[0] > last).astype(float)
    if not anchor.any():
        return harmonic.predict(clean(x))
    lhs, rhs = harmonic.laplace_system(z, x.mask)
    lhs = lhs + sparse.diags(anchor, format="csr")
    rhs += anchor * ((prior[x.mask] - center) / scale)
    try:
        solution = np.asarray(spsolve(lhs.tocsc(), rhs), dtype=float)
        residual = float(np.max(np.abs(lhs @ solution - rhs)))
        if (
            not np.isfinite(solution).all()
            or not residual <= harmonic.DEFAULTS["max_residual"]
        ):
            raise ArithmeticError("Invalid spatial solution")
    except (RuntimeError, ValueError, ArithmeticError, np.linalg.LinAlgError):
        return Prediction(prior, metadata={"fallback": "ar"})
    mean = x.image.astype(float, copy=True)
    mean[x.mask] = center + scale * solution
    return Prediction(
        mean,
        metadata={"fallback": None, "anchors": int(anchor.sum()), "residual": residual},
    )


def rts_field(x):
    """Return a trend at *all* pixels before the adapter restores measurements."""
    z, visible, center, scale = kalman.normalise(x)
    with np.errstate(divide="raise", invalid="raise", over="raise"):
        ql, qs, noise, _ = kalman.fit(z, visible, 1.0, "coarse")
        state = kalman.forward(z, visible, [ql], [qs], [noise], 1.0, keep=True)
        mu, var = kalman_rts.smooth(state, 1.0)
        mu, _, _ = kalman.fill_empty_columns(mu, var + noise, visible, z)
        field = center + scale * mu
    if not np.isfinite(field).all():
        raise ArithmeticError("Invalid smoothed state")
    return field


def scan(x: Input) -> Prediction:
    if x.mask_kind != "scan_lines" or x.config["mode"] not in ("half", "serial"):
        raise ValueError("Unexpected scan experiment")
    try:
        field = rts_field(clean(x))
    except (ArithmeticError, np.linalg.LinAlgError):
        return Prediction(
            harmonic.predict(clean(x)).mean, metadata={"fallback": "harmonic"}
        )
    if x.config["mode"] == "half":
        return half(x, field)
    residual = clean(x, x.image - field)
    correction = harmonic.predict(residual)
    mean = np.where(x.mask, field + correction.mean, x.image)
    return Prediction(
        mean,
        metadata={
            "fallback": correction.metadata["fallback_reason"],
            "visible_rms": float(np.sqrt(np.mean(residual.image[~x.mask] ** 2))),
        },
    )


def build(config: dict) -> Reconstructor:
    ar = jancut.build(config)
    if config["mode"] not in ("half", "serial"):
        raise ValueError("Unexpected cutoff experiment")
    method = half if config["mode"] == "half" else anchored

    def predict(x):
        prior = ar(x).mean
        return method(x, prior)

    return predict
