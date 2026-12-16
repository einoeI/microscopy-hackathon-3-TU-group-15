"""Verify paired predictions and re-score each ensemble route against axes."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from examples.fourier import _smooth
from research.equal_profiles import profile_counts
from research.equal_train import case_hash
from research.nlm_paths import _aggregate, _routes
from trustfill import data
from trustfill.adapters import checked_array, make_input
from trustfill.metrics import evaluate
from trustfill.runner import split
from trustfill.storage import digest, fingerprint


def _smooth_control(x):
    """Apply the Fourier fallback to every input, regardless of peak detection."""
    visible = ~x.mask
    obs = x.image[visible].astype(float)
    center, scale = obs.mean(), obs.std()
    values = np.full(x.image.shape, center)
    if scale:
        z = np.zeros(x.image.shape)
        z[visible] = (obs - center) / scale
        values += scale * _smooth(z, visible)
    return checked_array(np.clip(values, obs.min(), obs.max()), x, "mean")


def _paths(case, metadata):
    """Case paths may overlap pixel paths. Only the evaluator can intersect with H."""
    h = case.holdout
    yield "all", h
    routes = dict(_routes(case, metadata["nlm"]))
    patch, fallback = routes["nlm"], routes["fallback"]
    if not fallback.any():
        kind = "patch"
    elif not patch.any():
        kind = "fallback"
    else:
        kind = "mixed"
    yield f"case/{kind}", h
    yield from routes.items()
    # On a stopped scan the reference predicts the visible median everywhere.
    yield "patch/cutoff" if case.mask_kind == "cutoff" else "patch/other", patch
    if "fourier" in metadata:
        reason = metadata["fourier"]["fallback"]
        path = {None: "lattice", "constant": "constant"}.get(reason, "smooth")
        yield f"fourier/{path}", h
        if path == "smooth":
            yield f"reason/{reason}", h
        yield f"{path}/patch", patch
        yield f"{path}/fallback", fallback
    elif case.mask_kind == "cutoff":
        yield "axes/cutoff_median", h
    else:
        visible = np.isfinite(case.truth) & ~h
        row, col = visible.any(1, keepdims=True), visible.any(0, keepdims=True)
        yield "axes/both", h & row & col
        yield "axes/one", h & (row ^ col)
        yield "axes/no_axis_median", h & ~row & ~col


def _predictions(case, rows, seed, ensemble, members):
    x = make_input(case, {}, seed)
    means, stds, metadata = {}, {}, {}
    for name, row in rows.items():
        with np.load(row["prediction"], allow_pickle=False) as archive:
            if json.loads(str(archive["row"])) != row or row["seed"] != x.seed:
                raise ValueError(f"{case.case_id}: unpaired {name}")
            means[name], stds[name] = archive["mean"], archive["std"]
            metadata[name] = json.loads(str(archive["metadata"]))
        if (
            not np.array_equal(
                means[name][~x.mask], x.image[~x.mask].astype(np.float32)
            )
            or not np.isfinite(means[name]).all()
            or not np.isfinite(stds[name]).all()
            or np.any(stds[name][x.mask] <= 0)
            or np.any(stds[name][~x.mask] != 0)
        ):
            raise ValueError(
                f"{case.case_id}: invalid measurements or sigma for {name}"
            )
    # The extra distance-calibrated NLM row is present only in fold 0.
    means.setdefault("nlm", means["nlm_constant"])
    metadata.setdefault("nlm", metadata["nlm_constant"])
    expected = np.mean([means[n] for n in members], axis=0, dtype=np.float64)
    if (
        not np.array_equal(expected.astype(np.float32), means[ensemble])
        or not np.array_equal(means["nlm"], means["nlm_constant"])
        or metadata["nlm"] != metadata["nlm_constant"]
        or metadata[ensemble]["candidates"] != {n: metadata[n] for n in members}
    ):
        raise ValueError(f"{case.case_id}: inconsistent ensemble or member predictions")
    return means, stds, metadata


def _paired_rows(run, info, roles, fold):
    config = info["config"]
    calibration_ids = {}
    for name, method in config["methods"].items():
        if fingerprint(method, [fold]) != info["models"][name]:
            raise ValueError(f"Changed sources for {name}")
        state = json.loads((run / name / str(fold) / "calibration.json").read_text())
        if (
            state["kind"] != method["calibration"]
            or state["cases"] != len(roles["calibration"])
            or state["failed_channels"]
        ):
            raise ValueError(f"Incomplete calibration for {name}")
        calibration_ids[name] = digest(state)
    pairs = {case.case_id: {} for case in roles["validation"]}
    for row in json.loads((run / "results.json").read_text()):
        key, name = row["case_id"], row["method"]
        if (
            row["status"] != "ok"
            or row["fold"] != fold
            or row["mode"] != config["mode"]
            or key not in pairs
            or name not in calibration_ids
            or row["calibration"] != config["methods"][name]["calibration"]
            or name in pairs[key]
            or row["calibration_id"] != calibration_ids[name]
        ):
            raise ValueError(f"Invalid pair for {key}/{name}")
        pairs[key][name] = row
    if any(pair.keys() != calibration_ids.keys() for pair in pairs.values()):
        raise ValueError("Missing validation predictions")
    return pairs


def report(run):
    info = json.loads((run / "run.json").read_text())
    config = info["config"]
    manifest, cases = data.load(Path(info["source"]), run.parent / "dataset")
    if (
        manifest != info["manifest"]
        or len(info["folds"]) != 1
        or info["folds"][0] not in range(5)
        or (config["mode"] == "quick" and info["folds"] != [0])
        or config["mode"] not in ("quick", "standard")
    ):
        raise ValueError("Expected the matching Quick or Standard dataset")
    (fold,) = info["folds"]
    roles = split(cases, config, fold)
    saved = json.loads((run / "splits.json").read_text())[str(fold)]
    for role, subset in roles.items():
        expected = {
            "cases": [c.case_id for c in subset],
            "groups": sorted({c.group_id for c in subset}),
        }
        if saved[role] != expected:
            raise ValueError(f"Changed {role} split")
    pairs = _paired_rows(run, info, roles, fold)
    (ensemble,) = (
        n
        for n, m in config["methods"].items()
        if m.get("factory") == "examples.equal:build"
    )
    members = config["methods"][ensemble]["params"]["candidates"]
    summary = defaultdict(list)
    walls = Counter()
    examples = {}
    smooth = {}
    for case in roles["validation"]:
        rows = pairs[case.case_id]
        means, stds, meta = _predictions(case, rows, config["seed"], ensemble, members)
        if "fourier" in members:
            mean = _smooth_control(make_input(case, {}, config["seed"]))
            reason = meta["fourier"]["fallback"]
            if reason is not None and not np.array_equal(mean, means["fourier"]):
                raise ValueError(
                    f"{case.case_id}: Fourier fallback differs from smoothing"
                )
            h = case.holdout
            residual = (mean[h] - case.truth[h].astype(float)) / rows["fourier"][
                "data_range"
            ]
            smooth[case.case_id] = {
                "nrmse": float(np.sqrt(np.mean(residual**2))),
                "fourier_fallback": reason,
            }
        if case.dataset == "pfm_amplitude":
            counts = profile_counts(
                case, {n: means[n] for n in ("axes", "nlm", ensemble)}
            )
            walls.update(counts)
            for effect in ("new_missing", "new_broad", "new_multiple"):
                if counts[effect]:
                    examples.setdefault(effect, case.case_id)
        scores = {}
        for path, selected in _paths(case, meta):
            if not selected.any():
                continue
            if path == "fallback" and not np.array_equal(
                means["nlm"][selected], means["axes"][selected]
            ):
                raise ValueError(f"{case.case_id}: NLM fallback differs from axes")
            key = selected.tobytes()
            if key not in scores:
                paired = [
                    evaluate(case.truth, selected, means[n], stds[n])
                    for n in (ensemble, "axes")
                ]
                scores[key] = [m[k] for k in ("nrmse", "crps") for m in paired]
            summary[path].append((case, int(selected.sum()), scores[key]))
    paths = {}
    for path, rows in summary.items():
        groups, count, pixels, nrmse, axes_nrmse, crps, axes_crps = _aggregate(rows)
        paths[path] = {
            "groups": groups,
            "cases": count,
            "pixels": pixels,
            "nrmse": nrmse,
            "axes_nrmse": axes_nrmse,
            "crps": crps,
            "axes_crps": axes_crps,
            "case_sha256": case_hash(c for c, _, _ in rows),
        }
    return {
        "manifest": manifest,
        "fold": fold,
        "smooth": smooth,
        "commit": info["environment"]["commit"],
        "ids": {role: case_hash(values) for role, values in roles.items()},
        "inference_s": {
            name: sum(p[name]["inference_s"] for p in pairs.values())
            for name in config["methods"]
        },
        "paths": paths,
        "pfm_profiles": walls,
        "first_pfm_case": examples,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    print(json.dumps(report(parser.parse_args().run), indent=2, allow_nan=False))
