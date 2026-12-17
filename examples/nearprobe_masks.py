"""Translate visible-only copies of the components of B for issue #78."""

from dataclasses import dataclass

import numpy as np
from scipy import ndimage, signal

from examples import selfweight

RADIUS = 48
GAP = 4  # Three measured pixels between two pixel centres.
SPATIAL = ("blobs", "lakes", "random_lines", "scan_lines")
STEPS = np.arange(-RADIUS, RADIUS + 1) ** 2
LENGTH2 = STEPS[:, None] + STEPS[None, :]


def random_masks(x, count):
    """Use #34's stream directly, including checks 3 and 4 beyond #61's cap."""
    if count not in (2, 4):
        raise ValueError("Expected two or four checks")
    return list(selfweight.inner_masks(x, count))


def labels(mask, *, bands=False):
    if bands:
        return ndimage.label(mask.all(axis=1, keepdims=True))
    return ndimage.label(mask, structure=np.ones((3, 3), dtype=bool))


@dataclass(frozen=True)
class Gap:
    y: int
    x: int
    shape: np.ndarray
    area: int
    edge: bool


def components(mask, bands):
    labelled, _ = labels(mask, bands=bands)
    gaps = []
    for i, (ys, xs) in enumerate(ndimage.find_objects(labelled), 1):
        if bands:
            xs = slice(0, mask.shape[1])
            shape = mask[ys, xs]
        else:
            shape = labelled[ys, xs] == i
        edge = ys.start == 0 or ys.stop == mask.shape[0]
        if not bands:
            edge |= xs.start == 0 or xs.stop == mask.shape[1]
        gaps.append(Gap(ys.start, xs.start, shape, int(shape.sum()), edge))
    return sorted(gaps, key=lambda gap: -gap.area)


def place(gap, free, placed, bands, remaining, used, rng):
    """Count safe points at *all* translations, without wrapping at the border."""
    y, x = gap.y, gap.x
    h, w = gap.shape.shape
    patch = free[y : y + h + 2 * RADIUS, x : x + w + 2 * RADIUS]
    if bands:
        rows = patch[:, RADIUS : RADIUS + w].sum(axis=1)
        counts = np.convolve(rows, np.ones(h, dtype=int), "valid")[:, None]
        length = STEPS[:, None]
    else:
        if gap.area == 1:
            counts = patch.astype(int)
        else:
            counts = np.rint(
                signal.correlate(
                    patch.astype(float), gap.shape.astype(float), "valid", method="fft"
                )
            ).astype(int)
        length = LENGTH2
    valid = (length <= RADIUS**2) & (counts <= remaining)
    for previous in used:
        valid[previous] = False
    # Prefer an exact copy over a closer fragment. No pixel outside the image,
    # within the buffer or already taken by another copy can be retained.
    full = valid & (counts == gap.area)
    valid = full if full.any() else valid & (5 * counts >= 4 * gap.area)
    if not valid.any():
        return None
    nearest = np.flatnonzero(valid & (length == length[valid].min()))
    shift = np.unravel_index(rng.choice(nearest), counts.shape)
    used.add(shift)
    i, j = shift
    if bands:
        j = RADIUS
    window = free[y + i : y + i + h, x + j : x + j + w]
    points = window & gap.shape
    placed[y + i : y + i + h, x + j : x + j + w] |= points
    # Keep neighbouring copies distinct components (including diagonals).
    rows, cols = np.nonzero(points)
    # All selected pixels lie in the unpadded interior, even for an edge gap.
    for dy in (-1, 0, 1):
        for dx in (-1, 0, 1):
            free[y + i + rows + dy, x + j + cols + dx] = False
    return int(points.sum())


def complete(copy, proposal, remaining, bands, rng):
    """Fill unused area from the matched random proposal, preserving the buffer."""
    if not copy.any():
        return proposal
    if not remaining:
        return copy
    extra = proposal & (ndimage.distance_transform_edt(~copy) >= GAP)
    if bands:
        # Keep whole proposed rows, even if that leaves some area unused.
        rows = np.flatnonzero(extra.any(axis=1))
        rng.shuffle(rows)
        take = rows[np.cumsum(extra[rows].sum(axis=1)) <= remaining]
        copy[take] |= extra[take]
    else:
        # Take a contiguous segment in raster order with a seeded starting point.
        indices = np.flatnonzero(extra)
        if len(indices) > remaining:
            indices = np.roll(indices, rng.integers(len(indices)))[:remaining]
        copy.flat[indices] = True
    return copy


def ring_masks(x, proposals):
    """Yield the same prefix for two and four checks. Always start from B."""
    if x.mask_kind not in SPATIAL:
        for proposal in proposals:
            yield proposal, {"path": "unchanged"}
        return
    bands = x.mask_kind == "scan_lines"
    safe = ndimage.distance_transform_edt(~x.mask) >= GAP
    gaps = components(x.mask, bands)
    used = [set() for _ in gaps]
    seen = set()
    for i, proposal in enumerate(proposals):
        rng = np.random.default_rng([78, x.seed, i])
        free = np.pad(safe, RADIUS)
        placed = np.zeros_like(free)
        remaining = limit = int(proposal.sum())
        stats = {
            "components": len(gaps),
            "edge": sum(g.edge for g in gaps),
            "edge_placed": 0,
            "intact": 0,
            "clipped": 0,
            "area_limit": 0,
            "no_space": 0,
            "limit": limit,
        }
        available = int(safe.sum())
        for gap, prior in zip(gaps, used, strict=True):
            if 5 * remaining < 4 * gap.area:
                stats["area_limit"] += 1
                continue
            if 5 * available < 4 * gap.area:
                stats["no_space"] += 1
                continue
            count = place(gap, free, placed, bands, remaining, prior, rng)
            if count is None:
                stats["no_space"] += 1
                continue
            remaining -= count
            available -= count
            stats["intact" if count == gap.area else "clipped"] += 1
            stats["edge_placed"] += int(gap.edge)
        copy = placed[RADIUS:-RADIUS, RADIUS:-RADIUS]
        copied = limit - remaining
        if copied != int(copy.sum()):
            raise ValueError("Inconsistent translated area")
        result = complete(copy, proposal, remaining, bands, rng)
        if result.tobytes() in seen:
            # Distinct shifts of different components can have the same union.
            result = proposal
            stats["duplicate"] = True
            copied = 0
        if (
            result.tobytes() in seen
            or np.any(result & x.mask)
            or not 0 < result.sum() <= limit
        ):
            raise ValueError("Repeated or invalid inner mask")
        seen.add(result.tobytes())
        total = int(result.sum())
        path = "random" if not copied else ("copy" if copied == total else "mixed")
        yield result, dict(stats, path=path, copied=copied, total=total)
