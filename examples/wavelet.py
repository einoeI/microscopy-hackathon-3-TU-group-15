"""Stationary wavelet shrinkage with projection onto the measurements (#15)."""

from dataclasses import replace

import numpy as np

from examples import harmonic
from trustfill.api import Input, Prediction
from trustfill.reference import axes

FIRST_THRESHOLD = 0.12
DECAY_STEPS = 8
MAX_STEPS = 12
TOLERANCE = 1e-4


def _pywt():
    try:
        import pywt
    except ModuleNotFoundError as exc:
        if exc.name != "pywt":
            raise
        raise ModuleNotFoundError(
            "Wavelet reconstruction requires PyWavelets. Install it in your "
            "evaluation environment with python -m pip install -r "
            "configs/wavelet-requirements.txt"
        ) from exc
    return pywt


def initial(x: Input, start: str) -> Prediction:
    """The same, unmodified reconstructions also run as standalone controls."""
    if start == "axes":
        return axes(x)
    if start == "harmonic":
        return harmonic.predict(replace(x, config={"max_residual": 1e-6}))
    raise ValueError("start must be axes or harmonic")


def _step(z, wave, level, threshold):
    """Keep the coarse approximation. Mirror beyond the filter support each time."""
    pywt = _pywt()
    stride = 2**level
    halo = (wave.dec_len - 1) * (stride - 1)
    padding = [(halo, halo + (-(n + 2 * halo)) % stride) for n in z.shape]
    padded = np.pad(z, padding, mode="symmetric")
    coeffs = pywt.swt2(padded, wave, level=level, trim_approx=True, norm=False)
    for i in range(1, len(coeffs)):
        coeffs[i] = tuple(pywt.threshold(c, threshold, mode="soft") for c in coeffs[i])
    restored = pywt.iswt2(coeffs, wave, norm=False)
    h, w = z.shape
    return restored[halo : halo + h, halo : halo + w]


def refine(x: Input, seed: Prediction, *, start, wavelet, level, end_threshold):
    """Train sweeps can reuse the same start within one input, never across cases."""
    pywt = _pywt()
    if (wavelet, level) not in (("db2", 1), ("db2", 2), ("sym4", 2)) or type(
        level
    ) is not int:
        raise ValueError("Expected db2 at level 1 or 2, or sym4 at level 2")
    if (
        type(end_threshold) not in (int, float)
        or not 0 < end_threshold < FIRST_THRESHOLD
    ):
        raise ValueError("end_threshold must be positive and below 0.12")

    mask = x.mask
    visible = ~mask
    measured = x.image[visible].astype(np.float64)
    if not measured.size or not np.isfinite(measured).all():
        raise ValueError("wavelet requires finite visible measurements")
    meta = {"start": start, "iterations": 0}
    if not mask.any():
        return Prediction(x.image.copy(), metadata=dict(meta, path="identity"))
    if not np.ptp(measured):
        out = np.full(mask.shape, measured[0])
        return Prediction(out, metadata=dict(meta, path="constant"))
    if seed.metadata.get("solver_ok") is False:
        meta.update(path="solver_axes", reason=seed.metadata["fallback_reason"])
        return Prediction(seed.mean.copy(), metadata=meta)

    centre, scale = measured.mean(), measured.std()
    fixed = (measured - centre) / scale
    z = (seed.mean.astype(np.float64) - centre) / scale
    z[visible] = fixed
    wave = pywt.Wavelet(wavelet)
    schedule = np.geomspace(FIRST_THRESHOLD, end_threshold, DECAY_STEPS)
    for step in range(1, MAX_STEPS + 1):
        threshold = schedule[min(step, DECAY_STEPS) - 1]
        updated = _step(z, wave, level, threshold)
        updated[visible] = fixed
        meta.update(iterations=step, threshold=float(threshold))
        if not np.isfinite(updated).all():
            return Prediction(
                seed.mean.copy(), metadata=dict(meta, path="nonfinite_start")
            )
        change = np.sqrt(np.mean((updated[mask] - z[mask]) ** 2))
        z = updated
        if step >= DECAY_STEPS and change <= TOLERANCE:
            meta["path"] = "tolerance"
            break
    else:
        meta["path"] = "limit"
    meta["change_rms"] = float(change)
    mean = z * scale + centre
    mean[visible] = measured
    return Prediction(mean, metadata=meta)


def predict(x: Input) -> Prediction:
    _pywt()  # Fail explicitly before a potentially expensive harmonic solve.
    return refine(x, initial(x, x.config["start"]), **x.config)
