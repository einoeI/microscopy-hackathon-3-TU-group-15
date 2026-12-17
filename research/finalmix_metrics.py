"""Diagnostic reductions only. No path, score or sensitivity is used for fitting."""

from itertools import product

import numpy as np

from examples import finalmix as mix
from research import finalmix_fit as fit
from research import fixedweight_metrics as diagnostics
from research import lookup_oof as oof
from research import lookup_report
from research.patch_report import _summary
from trustfill import data
from trustfill.api import DATASETS, MASKS

SPECIALISTS = ("fourier", "cs")


def summaries(rows):
    results = diagnostics.summaries(rows)
    # #39 already excludes Fourier from summaries spanning other channels.
    # Treat CS identically even if its admission gate fails in some outer fits.
    for scope, methods in results.items():
        if not (
            "/cell/stem/" in scope or scope.endswith(("/dataset/stem", "/stem_cutoff"))
        ):
            methods.pop("cs", None)
    return results


def extra_routes(name, info):
    if name == "wavelet":
        yield f"wavelet/{info['path']}"
    elif name == "cs":
        yield "cs/" + ("converged" if info["converged"] else "limit")
    elif name == "gmrf_aniso":
        reasons = sorted(info["fallback_reasons"])
        if info["depth_fallback_pixels"]:
            reasons.append("depth")
        yield "gmrf_aniso/" + ("+".join(reasons) or "solved")
        direction = info["ratio_source"]
        if info["ratio"] != info["ratio_raw"]:
            direction += "_clipped"
        yield "direction/" + direction


def path_scores(case, variant, cell, metadata, actual, arrays, rows):
    """Reuse the matched #39 paths for all original members, including bitmaps."""
    count = int(case.holdout.sum())
    pair = lookup_report.scores(rows, (variant, "axes"))
    prev = {
        n: v for n, v in metadata.items() if n not in ("wavelet", "gmrf_aniso", "cs")
    }
    for label, pixels, values in diagnostics.path_scores(
        case,
        cell,
        prev,
        {"fixedweight": arrays[variant], "axes": arrays["axes"]},
        {"fixedweight": rows[variant], "axes": rows["axes"]},
    ):
        if not label.startswith("active/"):
            yield label, pixels, values
    yield f"active/{len(metadata)}", count, pair
    for name in sorted(metadata.keys() - prev.keys()):
        yield "member/" + name, count, pair
        for label in extra_routes(name, metadata[name]):
            yield label, count, pair
    if variant == "finalmix_refine":
        stage = actual["stage"]
        yield "start/" + stage["start"], count, pair
        yield "refine/" + stage["path"], count, pair


def reduce_paths(paths):
    return {name: _summary(rows, ("method", "axes")) for name, rows in paths.items()}


def stability(root):
    """Dispersion across five outer refits and across three inner fits per fold."""
    records = [
        oof.read(fit.folder(root, "full", k) / "parallel.json")
        for k in range(data.FOLDS)
    ]
    rows = {}
    for d, mask in product(DATASETS, MASKS):
        keys = (*mix.names(d, True, True), "wavelet+harmonic", "gmrf_aniso+biharmonic")

        def vector(policy, d=d, mask=mask, keys=keys):
            w = policy["cells"][d][mask]["weights"]
            return [sum(w.get(n, 0) for n in key.split("+")) for key in keys]

        dense = np.asarray([vector(r["policies"]["finalmix"]) for r in records])
        sparse = np.asarray([vector(r["policies"]["finalmix4"]) for r in records])
        inner = np.asarray(
            [[vector(p) for p in r["cv"]["winner_models"]] for r in records]
        )
        for i, key in enumerate(keys):
            rows[f"{d}/{mask}/{key}"] = {
                "sd": float(np.std(dense[:, i])),
                "range": float(np.ptp(dense[:, i])),
                "active_folds": int((dense[:, i] > 0).sum()),
                "inner_sd": np.std(inner[:, :, i], axis=1).tolist(),
                "sparse_sd": float(np.std(sparse[:, i])),
                "sparse_active_folds": int((sparse[:, i] > 0).sum()),
            }
    return rows


def sensitivity(pairs):
    """Positive gains are reductions. Log complete-source-group deletions only."""
    result = {}
    comparisons = [(n, "fixedweight") for n in mix.VARIANTS]
    comparisons.append(("finalmix_refine", "finalmix_start"))
    for name, baseline in comparisons:
        deltas = [
            (
                c,
                int(c.holdout.sum()),
                [r[baseline][k] - r[name][k] for k in ("nrmse", "crps")],
            )
            for c, r in pairs
        ]
        ranges = diagnostics.leave_one_out(deltas)
        # Keep the two folds outside the original Train-0 selection together.
        clean = diagnostics.leave_one_out([r for r in deltas if r[0].fold < 2])
        for key in ("all", "without_stem"):
            if key in clean:
                ranges["folds01_" + key] = clean[key]
        for subset, bounds in ranges.items():
            selected = [
                row
                for row in deltas
                if (not subset.startswith("fold1") or row[0].fold == 1)
                and (not subset.startswith("folds01") or row[0].fold < 2)
                and (not subset.endswith("without_stem") or row[0].dataset != "stem")
            ]
            gain = _summary(selected, ("gain",))["gain"]
            width = np.subtract(bounds["max"], bounds["min"])
            bounds.update(
                gain=gain,
                width=width.tolist(),
                inconclusive=[
                    bool(abs(value) < w or lo <= 0 <= hi)
                    for value, w, lo, hi in zip(
                        gain, width, bounds["min"], bounds["max"], strict=True
                    )
                ],
            )
        result[f"{baseline}-{name}"] = ranges
    return result


def pooled_paths(case, model, records, outputs, arrays, rows):
    for name in mix.VARIANTS:
        cell = mix.cell_for(model, name, case.dataset, case.mask_kind)
        metadata = {k: records[k] for k in mix.active(case.dataset, cell)}
        for path, pixels, values in path_scores(
            case, name, cell, metadata, outputs[name], arrays, rows
        ):
            yield f"{name}/{path}", (case, pixels, values)
    if case.dataset == "stem":
        key = "eligible" if model["cs"] else "excluded"
        for name in ("finalmix", "finalmix4"):
            yield (
                f"{name}/cs_gate/{key}",
                (
                    case,
                    int(case.holdout.sum()),
                    lookup_report.scores(rows, (name, "axes")),
                ),
            )
