"""Check the frozen comparisons, score actual paths on H and measure seams (#62)."""

import argparse
from collections import defaultdict
from dataclasses import replace
from pathlib import Path

import numpy as np

from examples.cascade import fallback_pixels, trend
from examples.harmonic import laplace_system
from research.cascade_train import EXPERIMENTS
from research.equal_train import case_hash
from research.lookup_oof import checked_run, dataset, read
from research.lookup_report import pixel_routes, scores
from research.nlm_paths import _aggregate
from research.patch_report import _scores, _summary
from research.selfweight_report import _read
from trustfill.adapters import make_input
from trustfill.outputs import _result_values
from trustfill.reference import axes
from trustfill.storage import encode


def paired(runs, config, cases):
    """Allow separate, read-only runs for the frozen Full controls."""
    pairs, states, software = {}, {}, None
    for run in runs:
        names = read(run / "run.json")["config"]["methods"]
        subset = {n: config["methods"][n] for n in names}
        info, part = checked_run(run, dict(config, methods=subset), cases)
        if software is not None and software != info["software"]:
            raise ValueError("different software for the requested runs")
        software = info["software"]
        for fold in info["folds"]:
            for name in names:
                state = read(run / name / str(fold) / "calibration.json")
                states[fold, name] = (state["kind"], state["datasets"])
        for key, rows in part.items():
            dest = pairs.setdefault(key, {})
            for name, row in rows.items():
                if name in dest and _result_values([dest[name]]) != _result_values(
                    [row]
                ):
                    raise ValueError(f"{key}: different duplicate {name}")
                dest.setdefault(name, row)
    if not pairs or any(p.keys() != config["methods"].keys() for p in pairs.values()):
        raise ValueError("missing comparison method")
    return pairs, states


def seam(case, fallback, means, span):
    """Mean absolute error of the signed jump on horizontal/vertical H–H edges."""
    h = case.holdout
    errors = [m.astype(float) - case.truth for m in means]
    n, total = 0, np.zeros(len(errors))
    for axis in (0, 1):
        a = (slice(None),) * axis + (slice(None, -1),)
        b = (slice(None),) * axis + (slice(1, None),)
        edges = h[a] & h[b] & (fallback[a] != fallback[b])
        n += int(edges.sum())
        for i, err in enumerate(errors):
            total[i] += np.abs(err[b][edges] - err[a][edges]).sum()
    return n, (total / (span * n) if n else None)


def support_paths(case, first, fallback, meta):
    """Count the execution path on M ∪ H separately from the pixels scored on H."""
    h = case.holdout
    part = h & fallback
    category = (
        "mixed"
        if part.any() and (h & ~part).any()
        else ("second" if part.any() else "first")
    )
    yield "case/" + category, h
    yield "pixels/second", part
    for label, pixels in pixel_routes(case, first, meta):
        # Compare with the single-stage analysis on H. In particular,
        # equality with the median does not establish a fallback.
        if label.endswith("/supported"):
            if not np.array_equal(pixels, h & ~fallback):
                raise ValueError(f"{case.case_id}: different support")
            yield "pixels/first", pixels
        else:
            yield "replaced/" + label.split("/")[-1], pixels


def check_pair(case, pred, meta, name, params):
    """Check all missing pixels, including the original unscored gaps."""
    first, last = params["stages"]
    a, b = meta[name]["stages"]
    mask = case.holdout | np.isnan(case.truth)
    n = int(mask.sum())
    mix = "equal_" + first
    expected = np.mean([pred[first][0], pred[last][0]], axis=0, dtype=np.float64)
    if not np.array_equal(expected.astype(np.float32), pred[mix][0]):
        raise ValueError(f"{case.case_id}: different 50:50 control")
    fallback = mask
    reason = meta[first].get("fallback")
    if params["kind"] == "support":
        fallback = fallback_pixels(first, mask, meta[first])
        reason = "unsupported" if fallback.any() else None
        expected = np.where(fallback, pred[last][0], pred[first][0])
        if not np.array_equal(expected, pred[name][0]) or not np.array_equal(
            pred[first][0][fallback], pred["axes"][0][fallback]
        ):
            raise ValueError(f"{case.case_id}: different routed pixels")
        if fallback.any() and b["fallback"] != meta[last]["fallback_reason"]:
            raise ValueError(f"{case.case_id}: different solver path")
    elif first == "lattice" and reason:
        for left, right in ((first, "gaussian"), (name, "cascade_gaussian")):
            if not np.array_equal(pred[left][0], pred[right][0]):
                raise ValueError(f"{case.case_id}: different Gaussian fallback")
    k = int(fallback.sum())
    count = n if params["kind"] == "residual" else n - k
    if (
        meta[name]["kind"] != params["kind"]
        or [a["name"], b["name"]] != [first, last]
        or [a["pixels"], b["pixels"]] != [count, k]
        or [a["fraction"], b["fraction"]] != [count / n, k / n]
        or a["fallback"] != reason
        or min(a["seconds"], b["seconds"]) < 0
        or (not k and (b["seconds"] or b["fallback"]))
    ):
        raise ValueError(f"{case.case_id}: inconsistent stage metadata")
    return fallback


def check_residual(x, raw, saved, solver_fallback, max_residual):
    """Check the equation on the *stored* mean without solving a second time."""
    correction = saved.astype(float) - raw
    correction[~x.mask] = x.image[~x.mask].astype(float) - raw[~x.mask]
    measured = correction[~x.mask]
    if not measured.any():
        raise ValueError("no residual at measurements")
    if solver_fallback:
        child = replace(x, image=np.where(x.mask, np.nan, correction))
        expected = (raw + axes(child).mean).astype(np.float32)
        if not np.array_equal(expected[x.mask], saved[x.mask]):
            raise ValueError("wrong residual fallback")
        return
    matrix, rhs = laplace_system(correction, x.mask)
    defect = np.max(np.abs(matrix @ correction[x.mask] - rhs))
    # A row has absolute sum <= 8. Allow one Float32 ULP per saved value
    # in addition to the upstream solver's standardized residual limit.
    ulp = float(np.spacing(np.abs(saved).max()))
    if defect > 8 * ulp + max_residual * (measured.std() or 1.0):
        raise ValueError("stored correction violates the harmonic equation")


def scopes(case):
    yield "all"
    if case.dataset != "stem":
        yield "without_stem"
    if case.mask_kind == "cutoff":
        yield "cutoff"
        if case.dataset == "stem":
            yield "stem_cutoff"
    else:
        yield "without_cutoff"


def summaries(rows, names, *, edges=False):
    """Repool images, never average fold means. Empty paths have no estimate."""
    parts = defaultdict(list)
    for row in rows:
        case = row[0]
        for fold in ("pooled", str(case.fold)):
            for scope in scopes(case):
                parts[fold, scope].append(row)
    result = {}
    for (fold, scope), subset in parts.items():
        if edges:
            groups, count, n, *values = _aggregate(subset)
            stats = {
                "groups": groups,
                "cases": count,
                "edges": n,
                "jump_mae": dict(zip(names, values, strict=True)),
            }
        else:
            stats = _summary(subset, names)
        result.setdefault(fold, {})[scope] = stats
    return result


def report(runs, cases, experiment):
    config = read(f"configs/{experiment}.json")
    config["mode"] = read(runs[0] / "run.json")["config"]["mode"]
    pairs, states = paired(runs, config, cases)
    methods = config["methods"]
    all_rows, paths, seams, times = (
        [],
        defaultdict(list),
        defaultdict(list),
        defaultdict(list),
    )
    for c in cases:
        if c.case_id not in pairs:
            continue
        rows = pairs[c.case_id]
        pred, meta = _read(c, rows, states, config["seed"])
        h = c.holdout
        n = int(h.sum())
        if any(row["n_holdout"] != n for row in rows.values()):
            raise ValueError(f"{c.case_id}: wrong holdout size")
        all_rows.append((c, n, scores(rows, methods)))
        for name in EXPERIMENTS[experiment]:
            params = methods[name]["params"]
            first, last = params["stages"]
            fallback = check_pair(c, pred, meta, name, params)
            a, b = meta[name]["stages"]
            times[name].append((c.fold, a["seconds"], b["seconds"]))
            routes = {
                "solver/" + (b["fallback"] or ("ok" if b["pixels"] else "skipped")): h
            }
            keys = (name, "axes", last, first, "equal_" + first)
            if params["kind"] == "support":
                routes.update(support_paths(c, first, fallback, meta[first]))
                size, jumps = seam(
                    c, fallback, [pred[k][0] for k in keys], rows[name]["data_range"]
                )
                if size:
                    seams[keys].append((c, size, jumps))
            else:
                routes["trend/" + (a["fallback"] or first)] = h
                if first == "lattice":
                    keys += ("cascade_gaussian", "fourier")
                x = make_input(c, methods[first].get("params", {}), config["seed"])
                raw = trend(x).mean
                if not np.array_equal(
                    raw[x.mask].astype(np.float32), pred[first][0][x.mask]
                ):
                    raise ValueError(f"{c.case_id}: different raw trend")
                check_residual(
                    x,
                    raw,
                    pred[name][0],
                    b["fallback"],
                    methods[last]["params"]["max_residual"],
                )
            # Reuse full-case scores. Only proper subsets need another metric call.
            scored = {h.tobytes(): scores(rows, keys)}
            for path, pixels in routes.items():
                size = int(pixels.sum())
                if not size:
                    continue
                signature = pixels.tobytes()
                if signature not in scored:
                    scored[signature] = _scores(c, pixels, [pred[k] for k in keys])
                paths[keys, path].append((c, size, scored[signature]))
    if len(all_rows) != len(pairs):
        raise ValueError("unmatched validation case")
    overall = summaries(all_rows, methods)
    for fold, part in overall.items():
        subset = [c for c, _, _ in all_rows if fold in ("pooled", str(c.fold))]
        part["case_sha256"] = case_hash(subset)
        part["inference_s"] = {
            name: sum(pairs[c.case_id][name]["inference_s"] for c in subset)
            for name in methods
        }
        part["stage_s"] = {
            name: np.sum(
                [t[1:] for t in values if fold in ("pooled", str(t[0]))], axis=0
            ).tolist()
            for name, values in times.items()
        }
    return {
        "mode": config["mode"],
        "manifest": read(runs[0] / "run.json")["manifest"],
        "overall": overall,
        "paths": {
            keys[0] + "/" + path: summaries(items, keys)
            for (keys, path), items in paths.items()
        },
        "seams": {
            keys[0]: summaries(items, keys, edges=True) for keys, items in seams.items()
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--experiment", required=True, choices=EXPERIMENTS)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("runs", type=Path, nargs="+")
    args = parser.parse_args()
    print(encode(report(args.runs, dataset(args.source, args.root), args.experiment)))
