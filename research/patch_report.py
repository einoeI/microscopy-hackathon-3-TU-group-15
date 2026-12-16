"""Paired validation diagnostics for configs/patch.json. Run as a module."""

import argparse
import json
from base64 import b64decode
from collections import defaultdict
from pathlib import Path

import numpy as np

from examples import patch
from trustfill import data
from trustfill.adapters import make_input
from trustfill.metrics import evaluate
from trustfill.storage import encode


def fallback_map(mask, metadata):
    """Expand the missing-pixel bitmap in NumPy boolean indexing order."""
    bits = np.frombuffer(b64decode(metadata["fallback_bits"], validate=True), np.uint8)
    n = int(mask.sum())
    if len(bits) != (n + 7) // 8:
        raise ValueError("Invalid fallback bitmap length")
    fallback = np.zeros_like(mask)
    fallback[mask] = np.unpackbits(bits, count=n)
    if (
        fallback.sum() != metadata["fallback"]
        or n - fallback.sum() != metadata["voted"]
    ):
        raise ValueError("Inconsistent fallback counts")
    return fallback


def _scores(case, selected, predictions):
    scores = []
    for mean, std in predictions:
        metrics = evaluate(case.truth, selected, mean, std)
        scores.extend([metrics["nrmse"], metrics["crps"]])
    return scores


def _summary(rows, methods):
    """Average available repetitions per image, then images per group, then groups."""
    images = defaultdict(list)
    groups = defaultdict(list)
    for case, _, scores in rows:
        images[case.dataset, case.mask_kind, case.image_id].append(scores)
    for (dataset, kind, _), scores in images.items():
        groups[dataset, kind].append(np.mean(scores, axis=0))
    metrics = np.mean([np.mean(g, axis=0) for g in groups.values()], axis=0)
    return {
        "cases": len(rows),
        "groups": len(groups),
        "pixels": sum(n for _, n, _ in rows),
        **dict(zip(methods, metrics.reshape(-1, 2).tolist(), strict=True)),
    }


def _contributions(paths, metric=0, suffix=""):
    """Signed changes under one calibration, with the same group denominator."""
    full = paths["all/all"]
    a, s, d, p = (
        full[m + suffix][metric]
        for m in ("axes", "patch_smooth", "patch_support", "patch")
    )
    result = {"smoothing": a - s, "domain": s - d, "patch_values": d - p}
    for kind in ("cutoff", "stem_cutoff"):
        row = paths[f"{kind}/all"]
        gain = row["axes" + suffix][metric] - row["patch" + suffix][metric]
        result[kind] = gain * row["groups"] / full["groups"]
    return {
        "gain": a - p,
        "components": result,
        "fractions": {k: v / (a - p) if a != p else None for k, v in result.items()},
    }


def _edges(case, voted, predictions, span, controls=()):
    """Excess contrast across visible/holdout seams and within voted holdout."""
    visible = np.isfinite(case.truth) & ~case.holdout
    for axis in (0, 1):
        a = (slice(None),) * axis + (slice(None, -1),)
        b = (slice(None),) * axis + (slice(1, None),)
        v0, v1 = visible[a], visible[b]
        h0, h1 = case.holdout[a], case.holdout[b]
        p0, p1 = voted[a], voted[b]
        seam = (v0 & h1) | (v1 & h0)
        inside = p0 & p1
        truth, candidate, baseline = [
            np.diff(array.astype(float), axis=axis) / span
            for array in (case.truth, predictions[0][0], predictions[1][0])
        ]
        for label, select in (("seam", seam), ("interior", inside)):
            excess = [
                np.maximum(np.abs(pred[select]) - np.abs(truth[select]), 0)
                for pred in (candidate, baseline)
            ]
            if select.any():
                # Count large local regressions even if mean excess improves.
                worse = np.count_nonzero(excess[0] - excess[1] >= 0.05)
                yield label, len(excess[0]), (np.sum(excess, axis=1), worse)
        # Find a spurious edge between two voted pixels with weak true contrast.
        weak = inside & (np.abs(truth) <= 0.01)
        if not weak.any():
            continue
        reference = np.maximum(np.abs(baseline), np.abs(truth))
        references = {"example": reference}
        if controls:
            # A large edge vs axes may already be produced by smoothing alone.
            for mean in controls:
                contrast = np.diff(mean.astype(float), axis=axis) / span
                reference = np.maximum(reference, np.abs(contrast))
            references["vs_controls"] = reference
        for label, ref in references.items():
            gap = np.abs(candidate) - ref
            pos = np.unravel_index(np.where(weak, gap, -np.inf).argmax(), gap.shape)
            if gap[pos] > 0:
                yield label, gap[pos], (pos, axis)


def _trace(case, config, position, axis, predictions, span):
    """Replay only the selected failure to check the raw vote and a real donor."""
    params = config["methods"]["patch"]["params"]
    x = make_input(case, params, config["seed"])
    p, field, raw = patch._reconstruct(x, **params)
    np.testing.assert_array_equal(p.mean.astype(np.float32), predictions[0][0])
    start = np.array(position)
    end = start.copy()
    end[axis] += 1

    def contrast(array):
        return (float(array[tuple(end)]) - float(array[tuple(start)])) / span

    estimate = contrast(predictions[0][0])
    if estimate * contrast(raw) <= 0 or abs(contrast(raw)) < abs(estimate):
        return None
    r = params["radius"]
    within = (np.abs(field.target - start) <= r) & (np.abs(field.target - end) <= r)
    candidates = np.flatnonzero(within.all(axis=1))
    for j in sorted(candidates, key=lambda idx: field.cost[idx]):
        shift = field.source[j] - field.target[j]
        source = np.stack((start, end)) + shift
        if (
            (source < 0).any()
            or (source >= x.mask.shape).any()
            or x.mask[tuple(source.T)].any()
        ):
            continue
        donor = np.diff(x.image[tuple(source.T)].astype(float))[0] / span
        if donor * estimate > 0 and abs(donor) >= abs(estimate):
            return {
                "case": case.case_id,
                "start": start.tolist(),
                "end": end.tolist(),
                "shift": shift.tolist(),
                "donor": donor,
                "raw": contrast(raw),
                "patch": estimate,
                "axes": contrast(predictions[1][0]),
                "truth": contrast(case.truth),
            }
    return None


def _load_pair(rows, case, methods=("patch", "axes")):
    predictions = []
    for method in methods:
        row = rows[method, case.case_id]
        with np.load(row["prediction"], allow_pickle=False) as archive:
            saved = json.loads(str(archive["row"]))
            if (
                saved["case_id"] != case.case_id
                or saved["method"] != method
                or saved["seed"] != row["seed"]
                or saved["seed"] != rows["patch", case.case_id]["seed"]
            ):
                raise ValueError("Mismatched prediction")
            predictions.append((archive["mean"], archive["std"]))
            if method == "patch":
                metadata = json.loads(str(archive["metadata"]))
            if method == "patch_support":
                count = json.loads(str(archive["metadata"]))["domain_pixels"]
                if count != metadata["voted"]:
                    raise ValueError(f"{case.case_id}: different smoothing domain")
    return predictions, metadata


def report(run):
    meta = json.loads((run / "run.json").read_text())
    config = meta["config"]
    manifest, cases = data.load(Path(meta["source"]), run.parent / "dataset")
    if manifest != meta["manifest"] or meta["folds"] != [0]:
        raise ValueError("Expected the matching Quick or Standard dataset")
    cases = data.select(cases, config["mode"], 0, "validation")
    results = json.loads((run / "results.json").read_text())
    rows = {(r["method"], r["case_id"]): r for r in results if r["status"] == "ok"}
    # Keep the first two positions fixed for the patch/axes edge diagnostics.
    methods = ["patch", "axes", *sorted(set(config["methods"]) - {"patch", "axes"})]
    expected = {(method, c.case_id) for method in methods for c in cases}
    if set(rows) != expected or len(rows) != len(results):
        raise ValueError("Expected complete, unique pairs for all validation cases")

    paths = defaultdict(list)
    edges = defaultdict(list)
    examples = defaultdict(list)
    for c in cases:
        predictions, metadata = _load_pair(rows, c, methods)
        missing = np.isnan(c.truth) | c.holdout
        fallback = fallback_map(missing, metadata)
        means = {m: p[0] for m, p in zip(methods, predictions, strict=True)}
        for method, (mean, std) in zip(methods, predictions, strict=True):
            np.testing.assert_array_equal(mean[~missing], c.truth[~missing])
            if method.endswith("_distance"):
                np.testing.assert_array_equal(
                    mean, means[method.removesuffix("_distance")]
                )
            if method in ("patch", "patch_support"):
                np.testing.assert_array_equal(mean[fallback], means["axes"][fallback])
            if not np.isfinite(std[missing]).all() or not (std[missing] > 0).all():
                raise ValueError(f"{c.case_id}: invalid uncertainty")
        voted = c.holdout & ~fallback
        back = c.holdout & fallback
        span = rows["patch", c.case_id]["data_range"]
        route = (
            "only_patch"
            if not back.any()
            else ("mixed" if voted.any() else "only_axes")
        )
        full = (c, int(c.holdout.sum()), _scores(c, c.holdout, predictions))
        paths["all", route].append(full)
        if c.mask_kind != "cutoff":
            paths["non_cutoff", "all"].append(full)
        elif c.dataset == "stem":
            paths["stem_cutoff", "all"].append(full)
        for path, selected in (
            ("all", c.holdout),
            ("voted", voted),
            ("fallback", back),
        ):
            if not selected.any():
                continue
            record = full
            if not np.array_equal(selected, c.holdout):
                record = (c, int(selected.sum()), _scores(c, selected, predictions))
            paths["all", path].append(record)
            paths[c.mask_kind, path].append(record)
            if path == "fallback" and c.mask_kind != "cutoff":
                paths["non_cutoff", path].append(record)
        if c.mask_kind in ("lakes", "blobs"):
            controls = [
                means[m] for m in ("patch_smooth", "patch_support") if m in means
            ]
            for name, count, value in _edges(c, voted, predictions, span, controls):
                if name in ("example", "vs_controls"):
                    examples[name, c.mask_kind].append((count, c, value, span))
                else:
                    sums, worse = value
                    edges[c.mask_kind, name].append((count, sums, worse))

    traces = defaultdict(dict)
    for (name, kind), choices in examples.items():
        for _, case, (pos, axis), span in sorted(choices, key=lambda e: -e[0]):
            predictions, _ = _load_pair(rows, case, methods)
            trace = _trace(case, config, pos, axis, predictions, span)
            if trace:
                for method, (mean, _) in zip(methods, predictions, strict=True):
                    if method in ("patch_smooth", "patch_support"):
                        end = float(mean[tuple(trace["end"])])
                        trace[method] = (end - float(mean[tuple(pos)])) / span
                traces[name][kind] = trace
                break

    summaries = {
        f"{kind}/{path}": _summary(values, methods)
        for (kind, path), values in sorted(paths.items())
    }
    changes = {}
    if "patch_support" in methods:
        changes["nrmse"] = _contributions(summaries)
        changes["crps"] = _contributions(summaries, 1)
        changes["crps_distance"] = _contributions(summaries, 1, "_distance")
    return {
        "manifest": manifest,
        "inference_s": {
            m: sum(r["inference_s"] for r in results if r["method"] == m)
            for m in methods
        },
        "metrics": ["nrmse", "crps"],
        "paths": summaries,
        **changes,
        "edges": {
            f"{kind}/{name}": {
                "count": sum(n for n, _, _ in values),
                "worse_by_5pp": sum(worse for _, _, worse in values),
                "mean_excess_patch_axes": (
                    np.sum([v for _, v, _ in values], axis=0)
                    / sum(n for n, _, _ in values)
                ).tolist(),
            }
            for (kind, name), values in edges.items()
        },
        "examples": traces["example"],
        "examples_vs_controls": traces["vs_controls"],
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    print(encode(report(parser.parse_args().run)))
