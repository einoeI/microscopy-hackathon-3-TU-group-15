"""Issue #28. Compare only observed measurements, never predict into a gap."""

import argparse
from itertools import combinations, product
from pathlib import Path

import numpy as np
from scipy.cluster.hierarchy import cut_tree, linkage
from scipy.signal import correlate

from examples.fourier import _peaks
from trustfill import data
from trustfill.storage import save_json

V3 = "a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615"


def observed(a):
    mask = np.isfinite(a)
    values = a[mask].astype(float)
    z = np.zeros(a.shape)
    z[mask] = (values - values.mean()) / (values.std() or 1)
    return z, mask


def surface(a, b, minimum):
    """Linear Pearson surface. Recompute both means and variances at each lag."""
    x, u = observed(a)
    y, v = observed(b)
    u, v = u.astype(float), v.astype(float)

    def corr(p, q):
        return correlate(p, q, mode="full", method="fft")

    n = np.rint(corr(u, v))
    sx, sy = corr(x, v), corr(u, y)
    vx = n * corr(x * x, v) - sx**2
    vy = n * corr(u, y * y) - sy**2
    valid = (n >= minimum) & (vx > 1e-8) & (vy > 1e-8)
    result = np.full(n.shape, np.nan)
    result[valid] = (n * corr(x, y) - sx * sy)[valid] / np.sqrt(vx[valid] * vy[valid])
    return np.clip(result, -1, 1)


def paired(a, b, shift):
    """No wraparound. Positive shift moves b towards higher indices."""

    def crop(offset):
        return tuple(slice(max(0, d), n + min(0, d)) for d, n in zip(offset, a.shape, strict=True))

    return a[crop(shift)], b[crop(np.negative(shift))]


def pearson(a, b, minimum):
    both = np.isfinite(a) & np.isfinite(b)
    if both.sum() < minimum or not a[both].std() or not b[both].std():
        return None
    return np.corrcoef(a[both], b[both])[0, 1]


def spm_pair(a, b):
    """Pick a translation on raw contrast. Check its support on finer structure."""
    r = np.abs(surface(a, b, 8192))
    cy, cx = np.subtract(a.shape, 1)

    def window(y, x):
        return r[cy + y - 16 : cy + y + 17, cx + x - 16 : cx + x + 17]

    test = window(0, 0)
    shift = np.array(np.unravel_index(np.nanargmax(test), test.shape)) - 16
    x, y = paired(a, b, shift)

    def quarters(z):
        return [q for half in np.array_split(z, 2) for q in np.array_split(half, 2, axis=1)]

    controls = []
    for dy, dx in [(64, 0), (-64, 0), (0, 64), (0, -64)]:
        control = window(dy, dx)
        if np.isfinite(control).any():
            controls.append(np.nanmax(control))
    return {
        "shift": shift.tolist(),
        "r": pearson(x, y, 8192),
        "controls": controls,
        "dx": pearson(np.diff(x), np.diff(y), 2048),
        "local": [pearson(q, t, 512) for q, t in zip(quarters(x), quarters(y), strict=True)],
    }


def probes(images, pairs, floor):
    rows = [dict(pair=[i, j], **spm_pair(images[i], images[j])) for i, j in pairs]
    null = [x for row in rows for x in row["controls"]]
    q99 = np.quantile(null, 0.99)
    for row in rows:
        r = row["r"]
        row["match"] = (
            abs(r) >= floor
            and abs(r) > max(null)
            and abs(row["dx"] or 0) >= 0.2
            and all(np.sign(r) * (v or 0) >= 0.25 for v in row["local"])
        )
        row["hint"] = abs(r) > q99 and not row["match"]
    return {"count": len(null), "q99": q99, "maximum": max(null), "pairs": rows}


def overlaps(images):
    rows = []
    for i, j in combinations(images, 2):
        a, b = images[i], images[j]
        r = surface(a, b, 2048)
        shift = np.array(np.unravel_index(np.nanargmax(r), r.shape)) - a.shape + 1
        x, y = paired(a, b, shift)
        rows.append(
            {
                "pair": [i, j],
                "shift": shift.tolist(),
                "r": pearson(x, y, 2048),
                "dx": pearson(np.diff(x), np.diff(y), 512),
                "control": np.nanmax(surface(a, np.rot90(b), 2048)),
            }
        )
    maximum = max(row["control"] for row in rows)
    for row in rows:
        row["match"] = row["r"] >= 0.999 and row["r"] > maximum and (row["dx"] or 0) >= 0.99
    return {"maximum": maximum, "pairs": rows}


def seams(images):
    """Directed edges, bottom to top (0) or right to left (1), at zero lag."""
    rows, null = [], []
    for axis in (0, 1):
        for i, j in product(images, repeat=2):
            if i == j:
                continue
            a = images[i].take(-1, axis=axis)
            b = images[j].take(0, axis=axis)
            for d in (-128, -96, -64, -32, 32, 64, 96, 128):
                control = pearson(*paired(a, b, (d,)), 96)
                if control is not None:
                    null.append(control)
            r = pearson(a, b, 96)
            if r is not None:
                rows.append({"axis": axis, "pair": [i, j], "r": r})
    maximum = max(null)
    links = {}

    def margin(row, k):
        others = [
            s["r"]
            for s in rows
            if s is not row and s["axis"] == row["axis"] and s["pair"][k] == row["pair"][k]
        ]
        return row["r"] - max(others) if others else 0

    for row in rows:
        row["match"] = (
            row["r"] >= 0.80 and row["r"] > maximum and min(margin(row, 0), margin(row, 1)) >= 0.10
        )
        if row["match"]:
            i, j = row["pair"]
            links[i, row["axis"]] = j
    squares = []
    for i in images:
        down, right = links.get((i, 0)), links.get((i, 1))
        corner = links.get((down, 1))
        if (
            corner is not None
            and corner == links.get((right, 0))
            and len({i, down, right, corner}) == 4
        ):
            squares.append([i, down, right, corner])
    return {"count": len(null), "maximum": maximum, "pairs": rows, "squares": squares}


def texture(images):
    vectors = []
    for a in images.values():
        y, x = np.subtract(a.shape, 1)
        ac = surface(a, a, 512)[y - 16 : y + 17, x - 16 : x + 17]
        vectors.append(ac.ravel())
    # If a scan pattern rules out a lag, omit that lag for every tile.
    v = np.array(vectors)
    labels = cut_tree(
        linkage(v[:, np.isfinite(v).all(axis=0)], method="complete"), n_clusters=2
    ).ravel()
    return sorted(
        sorted(i for i, label in zip(images, labels, strict=True) if label == k) for k in (0, 1)
    )


def signatures(images):
    """Test texture against intensity independently of file order or nominal group sizes."""
    stats = {}
    codes = {}
    for i, a in images.items():
        codes[i] = np.unique(a[np.isfinite(a)])
        frequencies, reason = _peaks(*observed(a), 12)
        peaks = [(1 / np.hypot(y, x), np.degrees(np.arctan2(y, x))) for y, x in frequencies]
        stats[i] = {
            "level": np.nanpercentile(a, [1, 50, 99]).tolist(),
            "codes": len(codes[i]),
            "peaks": peaks,
            "reason": reason,
        }
    values = {}
    for i, j in combinations(images, 2):
        common = np.intersect1d(codes[i], codes[j], assume_unique=True)
        values[i, j] = len(common) / min(len(codes[i]), len(codes[j]))
    order = sorted(images, key=lambda i: stats[i]["level"][1])
    medians = np.array([stats[i]["level"][1] for i in order])
    split = np.argmax(np.diff(medians)) + 1
    low, high = order[:split], order[split:]
    level = max(stats[i]["level"][2] for i in low) < min(
        stats[i]["level"][0] for i in high
    ) and medians[split] - medians[split - 1] > max(
        np.ptp(medians[:split]), np.ptp(medians[split:])
    )
    full = texture(images)
    halves = [texture({i: np.hsplit(a, 2)[side] for i, a in images.items()}) for side in (0, 1)]
    within = min(v for (i, j), v in values.items() if (i in full[0]) == (j in full[0]))
    between = max(v for (i, j), v in values.items() if (i in full[0]) != (j in full[0]))
    consistent = (level and sorted([sorted(low), sorted(high)]) == full) or (
        within >= 0.50 and between <= 0.01
    )
    return {
        "tiles": stats,
        "full": full,
        "halves": halves,
        "within": within,
        "between": between,
        "level": level,
        "low": low,
        "high": high,
        "candidate": consistent and sorted(map(len, full)) == [4, 15] and halves == [full, full],
    }


def role_bounds(folds):
    """Count exposed validation tiles under every possible 15 + 4 split, without scores."""
    totals = np.bincount(folds, minlength=5)
    counts = []
    for four in combinations(folds, 4):
        small = np.bincount(four, minlength=5)
        val = np.array([totals - small, small])
        cal = np.roll(val, -1, axis=1)
        train = val.sum(axis=1, keepdims=True) - val - cal
        counts.append(
            [val[train > 0].sum(), val[cal > 0].sum(), val[(train > 0) & (cal > 0)].sum()]
        )
    return {
        name: [min(values), max(values)]
        for name, values in zip(("train", "calibration", "both"), zip(*counts), strict=True)
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    digest, manifest = data._manifest(args.root / "dataset")
    if digest != V3 or data._sources(args.source) != manifest["sources"]:
        raise ValueError("Expected the original v3 challenge collection")
    by_channel = {}
    for image in data._images(args.source):
        if image.dataset in {"stem", "afm_height", "pfm_amplitude"}:
            by_channel.setdefault(image.dataset, {})[image.image_id] = image.truth.astype(float)
    stem = by_channel["stem"]
    afm, pfm = by_channel["afm_height"], by_channel["pfm_amplitude"]
    result = {
        "manifest": digest,
        "shared_frame": role_bounds(
            [row["fold"] for row in manifest["images"] if row["dataset"] == "stem"]
        ),
        "signatures": signatures(stem),
        "seams": seams(stem),
        "overlap": overlaps(stem),
        "afm": probes(afm, combinations(afm, 2), 0.90),
        "pfm": probes(pfm, combinations(pfm, 2), 0.90),
        "cross": probes(afm | pfm, product(afm, pfm), 0.55),
    }
    save_json(args.root / "provenance.json", result)


if __name__ == "__main__":
    main()
