"""Paired structure diagnostics on the withheld STEM measurements."""

import numpy as np
from scipy.fft import dct, idct
from scipy.signal import find_peaks

_BLOCK = 32
_MID_BAND = slice(2, 9)  # DCT-II wavelengths of 8 to 32 pixels, inclusive.


def _differences(truth, mean, valid, lag):
    vertical = valid[lag:, :] & valid[:-lag, :]
    horizontal = valid[:, lag:] & valid[:, :-lag]

    def values(image):
        return np.concatenate(
            (
                image[lag:, :][vertical] - image[:-lag, :][vertical],
                image[:, lag:][horizontal] - image[:, :-lag][horizontal],
            )
        )

    return values(truth), values(mean)


def _comparison(target, prediction, *, center):
    """Return relative L2 error, signed similarity and relative L2 amplitude."""
    target_norm = np.linalg.norm(target)
    if target_norm == 0:
        return None, None, None

    error = float(np.linalg.norm(prediction - target) / target_norm)
    ratio = float(np.linalg.norm(prediction) / target_norm)
    if center:
        target = target - target.mean()
        prediction = prediction - prediction.mean()
    target_norm = np.linalg.norm(target)
    prediction_norm = np.linalg.norm(prediction)
    similarity = None
    if target_norm > 0 and prediction_norm > 0:
        dot = np.dot(target / target_norm, prediction / prediction_norm)
        similarity = float(np.clip(dot, -1.0, 1.0))
    return error, similarity, ratio


def _band(truth, mean, valid):
    width = valid.shape[1] // _BLOCK * _BLOCK
    complete = valid[:, :width].reshape(-1, _BLOCK).all(axis=1)

    def coefficients(image):
        blocks = image[:, :width].reshape(-1, _BLOCK)[complete]
        centered = blocks - blocks[:, :1]
        return dct(centered, axis=1, norm="ortho")[:, _MID_BAND]

    return coefficients(truth), coefficients(mean)


def _peaks(target, prediction):
    """Count aligned maxima in the 8–32 px horizontal band."""

    def profiles(band):
        full = np.zeros((band.shape[0], _BLOCK))
        full[:, _MID_BAND] = band
        return idct(full, axis=1, norm="ortho")

    def sites(profile, prominence):
        peaks, _ = find_peaks(profile, prominence=prominence)
        return peaks[(peaks >= 4) & (peaks < _BLOCK - 4)]

    reference = profiles(target)
    reconstructed = profiles(prediction)
    # Use a common threshold so a flattened prediction cannot become easier to detect.
    low, high = np.percentile(reference, [10, 90], axis=1)
    thresholds = 0.25 * (high - low)
    n_target = n_prediction = n_matched = 0
    empty_blocks = empty_false = 0
    for ref, pred, prominence in zip(reference, reconstructed, thresholds, strict=True):
        target_sites = sites(ref, prominence)
        prediction_sites = sites(pred, prominence)
        if not target_sites.size:
            empty_blocks += 1
            empty_false += prediction_sites.size
        n_target += target_sites.size
        n_prediction += prediction_sites.size

        # Both sets are sorted. Match each peak to at most one peak within 1 px.
        i = j = 0
        while i < target_sites.size and j < prediction_sites.size:
            offset = target_sites[i] - prediction_sites[j]
            if abs(offset) <= 1:
                n_matched += 1
                i += 1
                j += 1
            elif offset < 0:
                i += 1
            else:
                j += 1

    return {
        "peak_target": int(n_target),
        "peak_prediction": int(n_prediction),
        "peak_matched": n_matched,
        "peak_empty_blocks": empty_blocks,
        "peak_false_on_empty": int(empty_false),
        "peak_recall": n_matched / n_target if n_target else None,
        "peak_precision": n_matched / n_prediction if n_prediction else None,
    }


def structure(truth, holdout, mean) -> dict[str, int | float | None]:
    """Compare signed H–H differences and horizontal DCT coefficients.

    Counts use jointly finite pairs or blocks with every pixel on H. The
    non-overlapping 32-pixel blocks start at column zero on each row. Values
    with a zero reference norm (or undefined similarity) are represented by None.
    Include blocks without reference peaks in precision and count false maxima
    there separately. Flat reference profiles imply zero prominence threshold.
    """
    truth = np.asarray(truth, dtype=np.float64)
    mean = np.asarray(mean, dtype=np.float64)
    holdout = np.asarray(holdout, dtype=bool)
    if truth.ndim != 2 or truth.shape != holdout.shape or truth.shape != mean.shape:
        raise ValueError("truth, holdout and mean must have the same 2D shape")
    valid = holdout & np.isfinite(truth) & np.isfinite(mean)

    result = {}
    for lag, key in ((1, "grad"), (4, "grad4"), (16, "grad16")):
        target, prediction = _differences(truth, mean, valid, lag)
        error, corr, ratio = _comparison(target, prediction, center=True)
        result.update(
            {
                f"{key}_error": error,
                f"{key}_corr": corr,
                f"{key}_ratio": ratio,
                f"{key}_pairs": int(target.size),
            }
        )

    target, prediction = _band(truth, mean, valid)
    error, cos, ratio = _comparison(target.ravel(), prediction.ravel(), center=False)
    result.update(
        mid_error=error, mid_cos=cos, mid_ratio=ratio, mid_blocks=int(target.shape[0])
    )
    result.update(_peaks(target, prediction))
    return result
