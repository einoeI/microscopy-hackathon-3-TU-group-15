"""Reference-gated measurements on H only. No method is selected or fitted here."""

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from scipy import ndimage as ndi
from scipy.optimize import linear_sum_assignment
from scipy.signal import find_peaks
from scipy.spatial.distance import cdist

from research.midterm import BANDS


def _rms(x):
    return np.sqrt(np.mean(np.square(x, dtype=float)))


def _mean(values):
    return np.mean(values) if len(values) else None


def _coverage(error, sigma, failed):
    """Pixel intervals at reference anchors, including features with no match."""
    hits = np.abs(error) <= 1.645 * sigma
    return {
        "coverage": hits.mean(),
        "failed_coverage": _mean(hits[failed]),
        "failures": failed.sum(),
        "failed_hits": hits[failed].sum(),
    }


def _inside(h, width):
    return ndi.minimum_filter(h, size=width, mode="constant", cval=0)


def _trough(curve, scale):
    """Return all strong minima with width at half prominence and contrast."""
    peaks, p = find_peaks(-curve, prominence=0.15 * scale, width=(None, None))
    return np.column_stack((peaks - 6, p["widths"], p["prominences"]))


def _normals(z, h):
    # Central gradients over the inner 3x3 use only the verified 5x5 support.
    y, x = np.nonzero(_inside(h, 5))
    valley = (z[y, x] < np.minimum(z[y, x - 1], z[y, x + 1])) | (
        z[y, x] < np.minimum(z[y - 1, x], z[y + 1, x])
    )
    centers = np.column_stack((y[valley], x[valley]))
    offsets = np.indices((3, 3)).reshape(2, 1, -1) - 1
    i, j = centers.T[:, :, None] + offsets
    dy, dx = z[i + 1, j] - z[i - 1, j], z[i, j + 1] - z[i, j - 1]
    yy, xx, xy = (v.sum(axis=1) for v in (dy**2, dx**2, dx * dy))
    coherent = (yy + xx > 0) & (np.hypot(yy - xx, 2 * xy) >= 0.5 * (yy + xx))
    angle = 0.5 * np.arctan2(2 * xy[coherent], xx[coherent] - yy[coherent])
    normal = np.column_stack((np.sin(angle), np.cos(angle)))
    # Exact axes should not require an extra row due to cos(pi/2) roundoff.
    normal[np.abs(normal) < 1e-14] = 0
    return centers[coherent], normal


def _profiles(z, coords):
    return ndi.map_coordinates(z, np.moveaxis(coords, -1, 0), order=1, mode="constant")


def wall_sites(z, h, scale):
    """Locate stable transverse valleys without looking at any reconstruction."""
    centers, normal = _normals(z, h)
    tangent = normal[:, ::-1] * [1, -1]
    coords = (
        centers[:, None, None, :]
        + np.arange(-6, 7)[:, None] * normal[:, None, None, :]
        + np.arange(-1, 2)[:, None, None] * tangent[:, None, None, :]
    )
    # Bilinear interpolation of the indicator is one iff all contributors are in H.
    supported = (_profiles(h.astype(float), coords) >= 1 - 1e-12).all(axis=(1, 2))
    candidates = []
    for k, lines in zip(
        np.flatnonzero(supported), _profiles(z, coords[supported]), strict=True
    ):
        troughs = [_trough(line, scale) for line in lines]
        if any(len(t) != 1 for t in troughs):
            continue
        p = np.vstack(troughs)
        ratio = p[:, 1:] / p[1, 1:]
        if (
            np.max(np.abs(p[:, 0])) <= 1
            and np.max(np.abs(p[:, 0] - p[1, 0])) <= 1
            and p[:, 1].min() >= 1
            and p[:, 1].max() <= 7
            and ratio.min() >= 2 / 3
            and ratio.max() <= 1.5
        ):
            candidates.append((k, p[1]))

    # Greedy suppression in order of reference contrast, ties in row-major order.
    taken = np.zeros_like(h)
    sites = []
    y, x = np.mgrid[-3:4, -3:4]
    dy, dx = np.nonzero(y * y + x * x < 16)
    for k, ref in sorted(candidates, key=lambda a: -a[1][2]):
        i, j = centers[k]
        if not taken[i, j]:
            sites.append((coords[k, 1], ref))
            taken[
                (i + dy - 3).clip(0, len(h) - 1), (j + dx - 3).clip(0, h.shape[1] - 1)
            ] = True
    return sites


def wall_pixels(coords, reference):
    """Nearest pixels at the original reference minima for both calibrations."""
    centers = coords[np.arange(len(coords)), 6 + reference[:, 0].astype(int)]
    return tuple(np.rint(centers).astype(int).T)


def walls(z, h, scale, estimates, sigma):
    sites = wall_sites(z, h, scale)
    if len(sites) < 3:
        return {"n": len(sites), "excluded": "too_few_walls"}
    coords, truth = (np.stack(t) for t in zip(*sites, strict=True))
    y, x = wall_pixels(coords, truth)
    values = {}
    detail = {"coords": coords.tolist(), "reference": truth.tolist()}
    for name, image in estimates.items():
        troughs = [_trough(line, scale) for line in _profiles(image, coords)]
        counts = np.array([len(t) for t in troughs])
        single = counts == 1
        found = np.array([t[0] for t in troughs if len(t) == 1]).reshape(-1, 3)
        shift, width_error, _ = np.abs(found - truth[single]).T
        width, contrast = (found[:, 1:] / truth[single, 1:]).T
        failed = ~single
        failed[single] = (
            (shift > 1)
            | (width < 2 / 3)
            | (width > 1.5)
            | (contrast < 2 / 3)
            | (contrast > 1.5)
        )
        values[name] = dict(
            loss=failed.mean(),
            missing=(counts == 0).mean(),
            multiple=(counts > 1).mean(),
            matched=single.sum(),
            position=_mean(shift),
            width_error=_mean(width_error),
            width_ratio=_mean(width),
            contrast=_mean(contrast),
            **_coverage(image[y, x] - z[y, x], sigma[name], failed),
        )
        detail[name] = {
            "failed": failed.tolist(),
            "peaks": [t.tolist() for t in troughs],
        }
    return {"n": len(sites), "values": values, "detail": detail}


def match(first, second, radius):
    """Lexicographic assignment: most admissible pairs, then least total distance."""
    distances = cdist(first, second)
    # A single forbidden pair costs more than all admissible distances combined.
    cost = np.where(distances <= radius, distances, (min(distances.shape) + 1) * radius)
    i, j = linear_sum_assignment(cost)
    ok = distances[i, j] <= radius
    return i[ok], j[ok], distances[i[ok], j[ok]]


def _maxima(z, support, height, contrast, blur):
    # Radius 2 plus the 3x3 localisation stencil fits exactly inside 7x7.
    smoothed = ndi.gaussian_filter(z, blur, radius=2)
    surround = np.ones((3, 3), dtype=bool)
    surround[1, 1] = False
    y, x = np.nonzero(
        support
        & (smoothed >= height)
        & (smoothed > ndi.maximum_filter(smoothed, footprint=surround))
    )
    ring = np.maximum(*np.abs(np.mgrid[-3:4, -3:4])) == 3
    border = sliding_window_view(z, (7, 7))[y - 3, x - 3][:, ring]
    background = np.median(border, axis=1)
    keep = smoothed[y, x] - background >= contrast
    y, x = y[keep], x[keep]
    patch = sliding_window_view(smoothed, (3, 3))[y - 1, x - 1]
    weight = np.maximum(patch - background[keep, None, None], 0)
    offset = np.einsum("nij,kij->nk", weight, np.mgrid[-1:2, -1:2])
    return np.column_stack((y, x)) + offset / weight.sum(axis=(1, 2))[:, None]


def peak_sites(z, support, height, scale):
    a, b = [_maxima(z, support, height, 0.12 * scale, blur) for blur in (0.7, 1.0)]
    i, j, _ = match(a, b, 0.75)
    unstable = np.vstack((np.delete(a, i, axis=0), np.delete(b, j, axis=0)))
    stable = (a[i] + b[j]) / 2
    return stable, unstable, 2 * len(i) / (len(a) + len(b)) if len(a) + len(b) else None


def peaks(z, h, scale, estimates, sigma):
    support = _inside(h, 7)
    if not support.any():
        return {"n": 0, "excluded": "no_7x7"}
    height = np.percentile(z[h], 60)
    ref, unstable, repeatability = peak_sites(z, support, height, scale)
    summary = {"n": len(ref), "unstable": len(unstable), "scale_f1": repeatability}
    if len(ref) < 5 or repeatability < 0.75:
        return dict(
            summary, excluded="too_few_peaks" if len(ref) < 5 else "unstable_peaks"
        )
    values, detail = {}, {"reference": ref.tolist()}
    y, x = np.rint(ref).astype(int).T
    for name, image in estimates.items():
        pred, _, _ = peak_sites(image, support, height, scale)
        i, j, distance = match(ref, pred, 1.5)
        lost = np.ones(len(ref), dtype=bool)
        lost[i] = False
        unmatched = np.delete(pred, j, axis=0)
        unclear = (cdist(unmatched, unstable) <= 1.5).any(axis=1)
        extra = len(unmatched) - int(unclear.sum())
        assessed = len(i) + extra
        values[name] = dict(
            loss=1 - 2 * len(i) / (len(ref) + assessed),
            lost=lost.mean(),
            matched=len(i),
            extra=extra,
            unclear=unclear.sum(),
            invented=extra / assessed if assessed else None,
            position=_mean(distance),
            **_coverage(image[y, x] - z[y, x], sigma[name], lost),
        )
        detail[name] = {
            "matched": pred[j].tolist(),
            "lost": lost.tolist(),
            "extra": unmatched[~unclear].tolist(),
            "unclear": unmatched[unclear].tolist(),
        }
    return dict(summary, values=values, detail=detail)


def height_variation(z, h, scale, estimates, *, remove_plane=False):
    """RMS height variation on H. Plane removal is a post-hoc check only."""
    y, x = np.nonzero(h)
    odd = ((y // 4 + x // 4) % 2).astype(bool)
    if min(odd.sum(), (~odd).sum()) < 64:
        return {"n": len(y), "excluded": "too_small"}
    observed = z[h].astype(float, copy=False)
    predicted = {
        name: image[h].astype(float, copy=False) for name, image in estimates.items()
    }
    if remove_plane:
        # Same pixels, independent least-squares coefficients for each surface.
        design = np.column_stack((np.ones(len(x)), x, y))
        heights = np.column_stack([observed, *predicted.values()])
        coeff, _, rank, _ = np.linalg.lstsq(design, heights, rcond=None)
        if rank < 3:
            return {"n": len(y), "excluded": "degenerate_plane"}
        residuals = (heights - design @ coeff).T
        observed = residuals[0]
        predicted = dict(zip(predicted, residuals[1:], strict=True))
    ref = observed.std()
    delta = abs(observed[odd].std() - observed[~odd].std())
    if ref < 0.005 * scale or delta > 0.2 * ref:
        return {"n": len(y), "excluded": "unstable_rms"}
    ratios = {name: values.std() / ref for name, values in predicted.items()}
    return {
        "n": len(y),
        "reference": ref,
        "values": {
            name: {"ratio": r, "loss": abs(r - 1)} for name, r in ratios.items()
        },
    }


def _spectrum(image, y, x):
    blocks = sliding_window_view(image, (16, 16))[y, x]
    window = np.outer(np.hanning(16), np.hanning(16))
    centered = blocks - blocks.mean(axis=(1, 2), keepdims=True)
    power = np.abs(np.fft.fft2(centered * window)) ** 2 / (window**2).sum()
    f = np.fft.fftfreq(16) * 16
    radius = np.hypot(f[:, None], f[None, :])
    bands = (
        (radius >= 1) & (radius < 2),
        (radius >= 2) & (radius < 4),
        (radius >= 4) & (radius <= 8),
    )
    return np.array([power[:, band].mean(axis=1) for band in bands])


SPECTRA = ("low", "mid", "high")


def spectra(z, h, scale, estimates):
    # No zero-filled holes or edge fragments enter the FFT.
    if min(h.shape) < 16:
        return {key: {"n": 0, "excluded": "too_few_windows"} for key in SPECTRA}
    valid = sliding_window_view(h, (16, 16))[::8, ::8].all(axis=(-1, -2))
    y, x = np.nonzero(valid)
    if len(y) < 4:
        return {key: {"n": len(y), "excluded": "too_few_windows"} for key in SPECTRA}
    power = _spectrum(z, 8 * y, 8 * x)
    ref = power.mean(axis=1)
    delta = np.abs(power[:, ::2].mean(axis=1) - power[:, 1::2].mean(axis=1))
    stable = (ref > 1e-12 * scale**2) & (delta <= 0.5 * ref)
    levels = {m: _spectrum(a, 8 * y, 8 * x).mean(axis=1) for m, a in estimates.items()}
    results = {}
    for j, key in enumerate(SPECTRA):
        if not stable[j]:
            results[key] = {"n": len(y), "excluded": "unstable_power"}
            continue
        ratios = {m: v[j] / ref[j] for m, v in levels.items()}
        results[key] = {
            "n": len(y),
            "reference": ref[j],
            "values": {
                name: {"ratio": r, "loss": abs(r - 1)} for name, r in ratios.items()
            },
        }
    return results


def depth(z, h, scale, estimates):
    """Compare horizontal first differences only if all five bands are measurable."""
    first = np.flatnonzero(h.any(axis=1))[0]
    pairs = h[:, :-1] & h[:, 1:]
    y, x = np.nonzero(pairs)
    gradients = {m: np.diff(img, axis=1)[pairs] for m, img in estimates.items()}
    target = np.diff(z, axis=1)[pairs]
    values = {m: {} for m in estimates}
    count = 0
    for lo, hi in zip(BANDS, (*BANDS[1:], len(h) + 1), strict=True):
        select = (y - first + 1 >= lo) & (y - first + 1 < hi)
        count += int(select.sum())
        a, b = [target[select & (x % 2 == i)] for i in range(2)]
        if min(len(a), len(b)) < 32:
            return {"excluded": "too_few_pairs", "band": lo}
        ref = _rms(target[select])
        if ref < 0.001 * scale or abs(_rms(a) - _rms(b)) > 0.3 * ref:
            return {"excluded": "unstable_gradient", "band": lo}
        for name, g in gradients.items():
            error = _rms(g[select] - target[select]) / ref
            values[name][f"ratio_{lo}"] = _rms(g[select]) / ref
            values[name][f"error_{lo}"] = error
            if lo == BANDS[-1]:
                values[name]["loss"] = error
    return {"n": count, "values": values}


def measurements(case, means, sigma):
    """Only evaluated measurement values and reconstructed values *on H* enter here."""
    h = case.holdout
    z = np.where(h, case.truth, 0.0).astype(float)
    estimates = {
        name: np.where(h, image, 0.0).astype(float) for name, image in means.items()
    }
    scale = np.ptp(np.percentile(z[h], [5, 95]))
    result = {}
    if case.dataset == "pfm_amplitude":
        result["wall"] = walls(z, h, scale, estimates, sigma) if scale > 0 else None
    elif case.dataset == "stem":
        result["peak"] = peaks(z, h, scale, estimates, sigma) if scale > 0 else None
    elif case.dataset in ("afm_height", "topography"):
        result["rms"] = height_variation(z, h, scale, estimates) if scale > 0 else None
        result.update(
            spectra(z, h, scale, estimates) if scale > 0 else dict.fromkeys(SPECTRA)
        )
    if case.mask_kind == "cutoff":
        result["depth"] = depth(z, h, scale, estimates) if scale > 0 else None
    return {k: v if v is not None else {"excluded": "flat"} for k, v in result.items()}
