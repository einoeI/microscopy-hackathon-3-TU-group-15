"""Our own masks, copied from the geometry of the organizers' masks.

Measured on the 122 challenge images (see the docstring of each generator).
We hide extra pixels that are *visible* in the challenge image, so their true
value is known: that is our local ground truth.
"""

import numpy as np
from scipy import ndimage as ndi

KINDS = ("scan_lines", "random_lines", "lakes", "blobs", "dropped_pixels", "cutoff")


def scan_lines(shape, rng, rows=None):
    """Exactly half of all rows, chosen at random (runs of up to ~7 rows occur)."""
    rows = np.arange(shape[0]) if rows is None else rows
    m = np.zeros(shape, bool)
    m[rng.choice(rows, size=len(rows) // 2, replace=False)] = True
    return m


def random_lines(shape, rng, frac=0.08):
    """Straight lines until ~8 % of the image is covered: full-length horizontal and
    vertical lines 1-3 px thick (~7-10 vertical ones per image), plus thin diagonal
    segments at random angles that don't span the whole image."""
    from skimage.draw import line
    m = np.zeros(shape, bool)
    while m.mean() < frac:
        u = rng.random()
        t = rng.choice([1, 1, 1, 2, 2, 3])
        if u < 0.35:
            r = rng.integers(0, shape[0] - t + 1)
            m[r:r + t, :] = True
        elif u < 0.7:
            c = rng.integers(0, shape[1] - t + 1)
            m[:, c:c + t] = True
        else:
            y0, x0 = rng.integers(0, shape[0]), rng.integers(0, shape[1])
            ang, length = rng.uniform(0, np.pi), rng.uniform(60, 300)
            y1 = int(np.clip(y0 + length * np.sin(ang), 0, shape[0] - 1))
            x1 = int(np.clip(x0 + length * np.cos(ang), 0, shape[1] - 1))
            rr, cc = line(y0, x0, y1, x1)
            m[rr, cc] = True
    return m


def lakes(shape, rng):
    """3-8 rotated ellipses with rough edges, 2-7 % of the image in total
    (largest single region up to ~2,700 px)."""
    target = rng.uniform(0.02, 0.07)
    yy, xx = np.mgrid[:shape[0], :shape[1]].astype(float)
    rough = ndi.gaussian_filter(rng.normal(size=shape), 2) * 6     # ragged boundary
    n = rng.integers(3, 9)
    sizes = np.sort(rng.pareto(1.2, n) + 1)[::-1]                    # a few big, many small
    m = np.zeros(shape, bool)
    for s in sizes:
        area = target * shape[0] * shape[1] * s / sizes.sum()
        ratio = rng.uniform(1.3, 2.5)
        a = np.sqrt(area * ratio / np.pi); b = a / ratio
        cy, cx = rng.uniform(0.1, 0.9) * shape[0], rng.uniform(0.1, 0.9) * shape[1]
        th = rng.uniform(0, np.pi)
        u = (xx - cx) * np.cos(th) + (yy - cy) * np.sin(th)
        v = -(xx - cx) * np.sin(th) + (yy - cy) * np.cos(th)
        d = np.sqrt((u / a) ** 2 + (v / b) ** 2)
        m |= d + rough / max(a, 4) < 1
    return m


def blobs(shape, rng, n=37):
    """~37 small round holes, radius 1-6 px, ~2 % of the image."""
    m = np.zeros(shape, bool)
    yy, xx = np.ogrid[:shape[0], :shape[1]]
    for _ in range(n):
        r = rng.choice([1, 1, 2, 2, 3, 3, 4, 5, 6])
        cy, cx = rng.integers(0, shape[0]), rng.integers(0, shape[1])
        m |= (yy - cy) ** 2 + (xx - cx) ** 2 <= r * r
    return m


def dropped_pixels(shape, rng, frac=0.30):
    """Independent random pixels, 30 %."""
    return rng.random(shape) < frac


def cutoff(shape, rng, last_row=None):
    """The scan stopped early: the bottom 30 % of the rows that were measured.
    In the challenge images this is always rows 179-255."""
    last = shape[0] - 1 if last_row is None else last_row
    m = np.zeros(shape, bool)
    m[int(round(0.7 * (last + 1))):last + 1] = True
    return m


def holdout(kind, original_mask, rng):
    """Extra pixels to hide, of the given kind, restricted to pixels that are visible.

    The model then sees original_mask | holdout and is scored only on holdout.
    """
    visible = ~original_mask
    shape = original_mask.shape
    rows_with_data = np.flatnonzero(visible.any(1))
    if kind == "scan_lines":
        m = scan_lines(shape, rng, rows=rows_with_data)
    elif kind == "cutoff":
        m = cutoff(shape, rng, last_row=rows_with_data.max())
    else:
        m = {"random_lines": random_lines, "lakes": lakes,
             "blobs": blobs, "dropped_pixels": dropped_pixels}[kind](shape, rng)
    return m & visible
