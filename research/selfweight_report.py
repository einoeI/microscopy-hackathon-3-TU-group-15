"""Audit the two frozen pairs and score their active routes on identical pixels."""

import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from research.equal_report import _paths
from research.equal_train import case_hash
from research.nlm_paths import _aggregate
from trustfill import data
from trustfill.adapters import make_input
from trustfill.metrics import evaluate
from trustfill.runner import split
from trustfill.storage import digest, fingerprint


def _pairs(run, info, roles):
    """Check all expected cases, not just the intersection of successful methods."""
    config = info["config"]
    methods = config["methods"]
    pairs = {(f, c.case_id): {} for f, r in roles.items() for c in r["validation"]}
    states = {}
    for name, spec in methods.items():
        if fingerprint(spec, info["folds"]) != info["models"][name]:
            raise ValueError(f"{name}: changed sources")
        for fold, subset in roles.items():
            state = json.loads(
                (run / name / str(fold) / "calibration.json").read_text()
            )
            if (
                state["kind"] != "constant"
                or spec["calibration"] != "constant"
                or state["cases"] != len(subset["calibration"])
                or state["failed_channels"]
            ):
                raise ValueError(f"{name}/{fold}: incomplete or different calibration")
            states[fold, name] = (digest(state), state["datasets"])
    for row in json.loads((run / "results.json").read_text()):
        key, name = (row["fold"], row["case_id"]), row["method"]
        if (
            key not in pairs
            or name not in methods
            or name in pairs[key]
            or row["status"] != "ok"
            or row["mode"] != config["mode"]
            or row["calibration"] != "constant"
            or row["calibration_id"] != states[key[0], name][0]
        ):
            raise ValueError(f"Invalid pair {key}/{name}")
        pairs[key][name] = row
    if any(p.keys() != methods.keys() for p in pairs.values()):
        raise ValueError("Missing validation predictions")
    return pairs, states


def _read(case, rows, states, seed):
    x = make_input(case, {}, seed)
    visible = x.image[~x.mask].astype(float)
    span = np.ptp(visible) or 1.0
    predictions, meta = {}, {}
    for name, row in rows.items():
        with np.load(row["prediction"], allow_pickle=False) as archive:
            if json.loads(str(archive["row"])) != row or row["seed"] != x.seed:
                raise ValueError(f"{case.case_id}: unpaired {name}")
            mean, std = archive["mean"], archive["std"]
            meta[name] = json.loads(str(archive["metadata"]))
        relative = states[row["fold"], name][1][case.dataset]["relative_std"]
        if (
            not np.isfinite(mean).all()
            or not np.isfinite(std).all()
            or np.any(std[x.mask] <= 0)
            or np.any(std[~x.mask] != 0)
            or not np.all(std[x.mask] == np.float32(relative * span))
            or not np.array_equal(mean[~x.mask], visible.astype(np.float32))
        ):
            raise ValueError(
                f"{case.case_id}: invalid measurements or sigma for {name}"
            )
        predictions[name] = mean, std
    return predictions, meta


def _verify(case, methods, predictions, meta, equal, mix):
    """Independently solve the two-member problem and rebuild saved Float32 means."""
    hard = mix + "_hard"
    cfg = methods[mix]["params"]
    if (
        cfg["candidates"] != methods[equal]["params"]["candidates"]
        or cfg["rule"] != "mix"
        or methods[hard]["params"] != cfg | {"rule": "hard"}
        or meta[hard]["gram"] != meta[mix]["gram"]
        or meta[hard]["checks"] != meta[mix]["checks"]
    ):
        raise ValueError(f"{case.case_id}: different candidates or probes")
    a, b = sorted(cfg["candidates"])
    gram = np.asarray(meta[mix]["gram"])
    penalty = cfg["ridge"] * gram.diagonal().mean()
    denom = gram[0, 0] + gram[1, 1] - 2 * gram[0, 1] + 2 * penalty
    interior = (gram[1, 1] - gram[0, 1] + penalty) / denom if denom else 0.5
    expected = {mix: np.clip(interior, 0, 1), hard: float(gram[0, 0] <= gram[1, 1])}
    members = {a: a, b: "nlm_constant"}
    for method in (equal, hard, mix):
        w = {a: 0.5, b: 0.5} if method == equal else meta[method]["weights"]
        if (
            w.keys() != members.keys()
            or min(w.values()) < 0
            or not np.isclose(sum(w.values()), 1, atol=1e-12, rtol=0)
            or not np.isclose(w[a], expected.get(method, 0.5), atol=1e-5, rtol=0)
        ):
            raise ValueError(f"{case.case_id}: inconsistent weights for {method}")
        active = {n: meta[m] for n, m in members.items() if w[n] > 0}
        mean = sum(w[n] * predictions[m][0].astype(float) for n, m in members.items())
        if active != meta[method]["candidates"] or not np.array_equal(
            mean.astype(np.float32), predictions[method][0]
        ):
            raise ValueError(f"{case.case_id}: inconsistent predictions for {method}")
    if (
        a == "fourier"
        and meta[a]["fallback"]
        and not np.array_equal(predictions[a][0], predictions["smooth"][0])
    ):
        raise ValueError(f"{case.case_id}: Fourier fallback differs from smooth")
    return {n: meta[m] for n, m in members.items()}


def _routes(case, members, meta, mix):
    """Distinguish a member's path from a path with positive ensemble weight."""
    h = case.holdout
    paths = dict(_paths(case, members))
    yield from paths.items()
    yield f"mask/{case.mask_kind}", h
    if case.mask_kind != "cutoff":
        yield "without_cutoff", h
    checks = meta[mix]["checks"]
    yield f"checks/{len(checks)}", h
    if "fourier" in members:
        fits = sum(d["fourier_fallback"] is None for d in checks)
        final = "fit" if members["fourier"]["fallback"] is None else "smooth"
        yield f"inner_fits/{fits}/final_{final}", h
    if meta[mix]["gram"][0][0] == meta[mix]["gram"][1][1]:
        yield "tie", h
    for label, method in (("mix", mix), ("hard", mix + "_hard")):
        active = meta[method]["candidates"]
        yield f"{label}/choice/{'+'.join(sorted(active))}", h
        for path, pixels in paths.items():
            if path.startswith(("fourier/", "reason/")):
                used = "fourier" in active
            elif path.startswith("axes/"):
                used = "axes" in active
            elif path.startswith(("lattice/", "smooth/", "constant/")):
                used = len(active) == 2
            else:
                used = "nlm" in active and path != "all"
            if used:
                yield f"{label}/{path}", pixels


def _scores(case, rows, predictions, members, meta, mix):
    cached = {case.holdout.tobytes(): rows}
    for path, selected in _routes(case, members, meta, mix):
        count = int(selected.sum())
        if not count:
            continue
        if path == "fallback" and not np.array_equal(
            predictions["nlm_constant"][0][selected], predictions["axes"][0][selected]
        ):
            raise ValueError(f"{case.case_id}: NLM fallback differs from axes")
        key = selected.tobytes()
        if key not in cached:
            cached[key] = {
                n: evaluate(case.truth, selected, *p) for n, p in predictions.items()
            }
        values = [[cached[key][n][k] for k in ("nrmse", "crps")] for n in rows]
        yield path, (case, count, values)


def _summarize(items, methods):
    groups, cases, pixels, *means = _aggregate(items)
    return {
        "groups": groups,
        "cases": cases,
        "pixels": pixels,
        "case_sha256": case_hash(c for c, _, _ in items),
        "nrmse_crps": dict(zip(methods, np.asarray(means).tolist(), strict=True)),
    }


def report(run):
    info = json.loads((run / "run.json").read_text())
    config = info["config"]
    methods = config["methods"]
    mix = "selfweight" if "fourier" in methods else "selfweight_axes"
    equal = "equal" if "fourier" in methods else "equal_axes"
    manifest, cases = data.load(Path(info["source"]), run.parent / "dataset")
    folds = list(range(5)) if config["mode"] == "full" else [0]
    if manifest != info["manifest"] or info["folds"] != folds:
        raise ValueError("Dataset or rotations differ")
    roles = {f: split(cases, config, f) for f in folds}
    saved = json.loads((run / "splits.json").read_text())
    train_images = {c.image_id for c in data.select(cases, "standard", 0, "train")}
    ids = {}
    for f, subset in roles.items():
        ids[f] = {key: case_hash(values) for key, values in subset.items()}
        for key, values in subset.items():
            expected = {
                "cases": [c.case_id for c in values],
                "groups": sorted({c.group_id for c in values}),
            }
            if saved[str(f)][key] != expected:
                raise ValueError(f"Changed {key} split in fold {f}")
        images = {c.image_id for c in subset["validation"]}
        ids[f]["selection_overlap"] = sorted(images & train_images)
    pairs, states = _pairs(run, info, roles)
    paths = defaultdict(lambda: defaultdict(list))
    times = defaultdict(lambda: defaultdict(float))
    for f, subset in roles.items():
        for case in subset["validation"]:
            rows = {n: pairs[f, case.case_id][n] for n in methods}
            predictions, meta = _read(case, rows, states, config["seed"])
            members = _verify(case, methods, predictions, meta, equal, mix)
            scopes = ("overall", f"fold_{f}") if len(folds) > 1 else ("overall",)
            for path, item in _scores(case, rows, predictions, members, meta, mix):
                for scope in scopes:
                    paths[scope][path].append(item)
            for scope in scopes:
                for n, row in rows.items():
                    times[scope][n] += row["inference_s"]
    return {
        "manifest": manifest,
        "commit": info["environment"]["commit"],
        "ids": ids,
        "inference_s": times,
        "paths": {
            s: {k: _summarize(v, methods) for k, v in p.items()}
            for s, p in paths.items()
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    print(json.dumps(report(parser.parse_args().run), indent=2, allow_nan=False))
