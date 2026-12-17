"""Issue #86. Add member disagreement to an existing distance sigma.

The two image operations take neither targets nor holdouts. Only the offline
Calibration routines below them know about cases and their origin groups.
"""

from collections import defaultdict
from datetime import UTC, datetime
from itertools import product
from pathlib import Path

import numpy as np

from research import lookup_oof as oof
from research.finalists_calibration import update
from research.fixedweight_fit import case_weights
from research.spreadcal_source import SEED, Archive, arguments
from trustfill import data
from trustfill.adapters import checked_array, make_input
from trustfill.api import Input, Prediction
from trustfill.calibration import Calibrator
from trustfill.metrics import evaluate
from trustfill.storage import checksum, digest, save_json

GRID = tuple(product((0.5, 0.75, 1.0, 1.25, 1.5), (0.0, 0.5, 1.0, 2.0)))
IDENTITY = (1.0, 0.0)
KINDS = ("constant", "mask", "distance")
VARIANTS = ("factor", "A", "B")


def disagreement(x: Input, members, weights=None):
    """Unweighted population SD on the final mask. Optional weights only gate membership."""
    if not np.array_equal(np.isnan(x.image), x.mask):
        raise ValueError("Input must hide all missing pixels")
    if weights is not None:
        active = {n for n, w in weights.items() if w > 0}
        if not active <= members.keys():
            raise ValueError("Missing active member")
    else:
        active = set(members)
    out = np.zeros(x.mask.shape, dtype=np.float64)
    if len(active) >= 2:
        values = [members[n][x.mask] for n in sorted(active)]
        out[x.mask] = np.std(values, axis=0, ddof=0, dtype=np.float64)
    return out


def combine(distance, spread, pair):
    """Apply one frozen pair in measurement units at payload precision."""
    a, b = pair
    if b == 0:
        return distance if a == 1 else (a * distance.astype(float)).astype(np.float32)
    return np.hypot(a * distance.astype(float), b * spread).astype(np.float32)


def std(cal, x, p):
    return checked_array(cal.predict(x, p), x, "std", sigma=True)


def choose(scores):
    """Filter on both absolute gaps before applying the relative CRPS tie rule."""
    if not scores:
        return IDENTITY
    base = scores[IDENTITY]
    admitted = [
        pair
        for pair, row in scores.items()
        if all(
            abs(row[key] - 0.9) <= abs(base[key] - 0.9)
            for key in ("coverage_90", "cutoff_90")
        )
    ]
    limit = 1.001 * min(scores[pair]["crps"] for pair in admitted)
    return min(
        (pair for pair in admitted if scores[pair]["crps"] <= limit),
        key=lambda pair: (pair[1], abs(pair[0] - 1), pair[0]),
    )


def inner_bases(cases, fold, raw):
    """Fit one distance calibrator per channel and excluded origin, streaming cases."""
    groups = defaultdict(set)
    for c in cases:
        if c.fold != (fold + 1) % data.FOLDS:
            raise ValueError("Expected only the outer Calibration fold")
        groups[c.dataset].add(c.group_id)
    # The project calibrates each channel separately. Even an AFM/PFM pair
    # sharing an origin therefore never contributes to its own held-out fit.
    fits = {
        channel: {g: Calibrator("distance") for g in sorted(origins)}
        for channel, origins in groups.items()
        if len(origins) >= 2
    }
    for c in cases:
        if c.dataset not in fits:
            continue
        x, p = make_input(c, {}, SEED), raw(c)
        for excluded, cal in fits[c.dataset].items():
            if c.group_id != excluded:
                cal.update(x, p, c.truth, c.holdout, c.image_id, c.group_id)
    return fits


def point_scores(case, mean, distance, spreads):
    """Use evaluate on H plus the reference extrema. SSIM is irrelevant to the grid."""
    h = case.holdout
    # Preserve evaluation order, Float32 conversion, floor and normalization.
    # A single row avoids computing a new 2D SSIM map at every grid point.
    truth = np.r_[case.truth[h], np.nanmin(case.truth), np.nanmax(case.truth)][None, :]
    selected = np.ones_like(truth, dtype=bool)
    selected[0, -2:] = False
    mu = np.zeros_like(truth, dtype=np.float32)
    mu[selected] = mean[h]
    sigma = np.zeros_like(mu)
    base = distance[h]
    scores = {}
    for variant, spread in spreads.items():
        local = spread[h]
        for pair in GRID:
            if pair[1] == 0 and ("factor", pair) in scores:
                scores[variant, pair] = scores["factor", pair]
                continue
            sigma[selected] = combine(base, local, pair)
            m = evaluate(truth, selected, mu, sigma)
            scores[variant, pair] = (m["crps"], m["coverage_90"])
            if pair[1] == 0:
                scores["factor", pair] = scores[variant, pair]
    return scores


def inner_summary(rows):
    if not rows or not any(c.mask_kind == "cutoff" for c, _ in rows):
        return {key: {} for key in VARIANTS}
    cutoff = [r for r in rows if r[0].mask_kind == "cutoff"]
    all_weights, cut_weights = case_weights(rows), case_weights(cutoff)
    result = {key: {} for key in VARIANTS}
    for key in rows[0][1]:
        crps, coverage = all_weights @ np.array([s[key] for _, s in rows])
        cut = cut_weights @ np.array([s[key][1] for _, s in cutoff])
        variant, pair = key
        result[variant][pair] = {
            "crps": crps,
            "coverage_90": coverage,
            "cutoff_90": cut,
        }
    return result


def refit(rows):
    """After selection refit on the whole Calibration fold, including KPFM."""
    calibrators = {kind: Calibrator(kind) for kind in KINDS}
    controls = defaultdict(lambda: Calibrator("constant"))
    hashes, metadata = {}, {}
    for c, x, p, members, extra in rows:
        hashes[c.case_id] = oof.mean_hash(p.mean)
        metadata[c.case_id] = digest(p.metadata)
        update(calibrators, c, x, p)
        for name, mean in (members | extra).items():
            controls[name].update(
                x, Prediction(mean), c.truth, c.holdout, c.image_id, c.group_id
            )
    states = {k: cal.state() for k, cal in (calibrators | controls).items()}
    return states, {
        "cases": len(hashes),
        "means": digest(hashes),
        "metadata": digest(metadata),
    }


def select_fold(archive, mode, fold, proof):
    cases = data.select(archive.cases, mode, fold, "calibration")
    fits = inner_bases(cases, fold, archive.raw)
    rows = []
    for c, x, p, members, _ in archive.rows(mode, fold, "calibration", controls=False):
        if c.dataset not in fits:
            continue
        base = std(fits[c.dataset][c.group_id], x, p)
        spreads = {
            "A": disagreement(x, members),
            "B": disagreement(x, members, p.metadata["weights"]),
        }
        rows.append((c, point_scores(c, p.mean, base, spreads)))
    scores = inner_summary(rows)
    pairs = {key: choose(values) for key, values in scores.items()}
    cells = len({(c.dataset, c.mask_kind) for c, _ in rows})
    skipped = sorted({c.dataset for c in cases} - fits.keys())
    if mode == "full" and cells and (cells != 24 or skipped != ["kpfm"]):
        raise ValueError("Unexpected inner support")
    states, hashes = refit(archive.rows(mode, fold, "calibration"))
    if mode == "full" and hashes != proof["calibration"][str(fold)]:
        raise ValueError("Changed raw predictions or metadata")
    archive.check_refit(mode, fold, states)
    return {
        "calibration_fold": (fold + 1) % data.FOLDS,
        "input": hashes,
        "inner_cases": len(rows),
        "inner_cells": cells,
        "skipped": skipped,
        "pairs": pairs,
        "states": states,
        "grid": {
            name: [dict(pair=pair, **metrics) for pair, metrics in values.items()]
            for name, values in scores.items()
        },
    }


def selection_code():
    return {
        name: checksum(Path(__file__).with_name(name))
        for name in ("spreadcal.py", "spreadcal_source.py")
    }


def select(archive, root):
    proof = archive.checked(root)
    choices = {}
    for key in ["quick", *map(str, range(data.FOLDS))]:
        mode, k = ("quick", 0) if key == "quick" else ("full", int(key))
        record = select_fold(archive, mode, k, proof)
        choices[key] = record
        print(
            key,
            record["inner_cases"],
            record["inner_cells"],
            record["pairs"],
            flush=True,
        )
    result = {
        "proof": digest(proof),
        "choices": choices,
        "utc": datetime.now(UTC).isoformat(),
        "code": selection_code(),
    }
    path = root / f"choices-{digest(result)}.json"
    save_json(path, result)
    print(path.name, flush=True)


def locked(path, proof):
    record = oof.read(path)
    if (
        path.stem != "choices-" + digest(record)
        or record["proof"] != digest(proof)
        or record["code"] != selection_code()
        or set(record["choices"]) != {"quick", *map(str, range(data.FOLDS))}
    ):
        raise ValueError("Changed or incomplete Calibration decisions")
    return record["choices"]


if __name__ == "__main__":
    args = arguments(__doc__).parse_args()
    if any(args.root.glob("choices-*.json")) or (args.root / "comparison").exists():
        raise FileExistsError("Keep the original Calibration decisions")
    select(Archive(args.source, args.root, args.bank), args.root)
