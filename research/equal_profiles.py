"""Look for lost, broadened or split PFM amplitude minima on local holdouts."""

from collections import Counter

import numpy as np
from numpy.lib.stride_tricks import sliding_window_view
from scipy.signal import find_peaks


def _minima(profile, prominence):
    peaks, props = find_peaks(-profile, prominence=prominence, width=(None, None))
    return peaks, props["widths"]


def _classify(profile, prominence, reference_width):
    peaks, widths = _minima(profile, prominence)
    if not len(peaks):
        return "missing"
    if len(peaks) > 1:
        return "multiple"
    return "broad" if widths[0] > 1.5 * reference_width else "single"


def profiles(case, means):
    """Use only fully known reference windows with a single strong minimum on H."""
    radius = 8
    prominence = 0.1 * np.ptp(case.truth[np.isfinite(case.truth)])
    if not prominence:
        return
    for axis in (0, 1):
        window = sliding_window_view(case.truth, 2 * radius + 1, axis=axis)
        held = np.moveaxis(case.holdout, axis, -1)[..., radius:-radius]
        ref = np.moveaxis(window, axis, 1)
        selected = held & np.isfinite(ref).all(-1) & (ref.argmin(-1) == radius)
        for line, start in zip(*np.nonzero(selected)):
            loc, widths = _minima(ref[line, start], prominence)
            if len(loc) != 1 or loc[0] != radius:
                continue
            section = slice(start, start + 2 * radius + 1)
            yield {
                name: _classify(
                    np.moveaxis(mean, axis, -1)[line, section], prominence, widths[0]
                )
                for name, mean in means.items()
            }


def profile_counts(case, means):
    counts = Counter()
    for row in profiles(case, means):
        counts["profiles"] += 1
        for method, kind in row.items():
            counts[f"{method}.{kind}"] += 1
        if row["axes"] in ("single", "broad") and row["nlm"] in ("single", "broad"):
            counts["both_single"] += 1
            if row["equal_axes"] in ("missing", "multiple"):
                counts["new_" + row["equal_axes"]] += 1
        if row["axes"] == row["nlm"] == "single":
            counts["both_narrow"] += 1
            if row["equal_axes"] == "broad":
                counts["new_broad"] += 1
    return counts
