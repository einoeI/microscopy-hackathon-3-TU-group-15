"""Choose sigma on grouped Calibration predictions only, before reading outer scores."""

import argparse
from collections import Counter, defaultdict
from datetime import UTC, datetime
from importlib.metadata import version
from pathlib import Path

import numpy as np

from research import finalists as catalog
from research.fixedweight_fit import case_weights
from research.lookup_oof import dataset, mean_hash, read
from trustfill import data
from trustfill.adapters import checked_array, make_input
from trustfill.calibration import Calibrator
from trustfill.metrics import evaluate
from trustfill.storage import checksum, digest, fingerprint, load_prediction, save_json


def full_inputs(runs, cases, spec=None):
    """Validate metadata and role lists. Never open results or validation archives."""
    spec = spec or catalog.settings()
    sources = {}
    for run in runs:
        info = read(run / "run.json")
        cfg = info["config"]
        if cfg["mode"] != "full":
            raise ValueError(f"{run.name}: expected Full")
        splits = catalog.checked_roles(info, run, cases)
        for name, entry in spec["methods"].items():
            if name not in cfg["methods"]:
                continue
            if name in sources and name != "axes":
                raise ValueError(f"Ambiguous source for {name}")
            model = cfg["methods"][name]
            plain = catalog.method(name, entry, run.parent, "full")
            extended = catalog.experiment(run.parent, "full")["methods"].get(name)
            if (
                model not in (plain, extended)
                or fingerprint(model, info["folds"]) != info["models"][name]
            ):
                raise ValueError(
                    f"{name}: incompatible parameters, sources or checkpoint"
                )
            for package in (
                "numpy",
                "scipy",
                "scikit-image",
                *(["PyWavelets"] if name == "wavelet" else []),
            ):
                if info["software"]["packages"][package] != version(package):
                    raise ValueError(f"{name}: incompatible {package}")
            for k, roles in enumerate(splits):
                catalog.check_model(model, entry, "full", k, roles)
            sources.setdefault(name, (run, info))
    if sources.keys() != spec["methods"].keys():
        raise ValueError("Incomplete Full sources")
    return sources


def raw_folder(run, info, name, fold):
    # Same six fields as runner.run_method. A missing read must not create a
    # cache entry or acquire a write lock in another experiment's directory.
    cfg = info["config"]
    model = cfg["methods"][name]
    key = digest(
        [
            info["manifest"],
            info["software"],
            info["models"][name],
            {k: v for k, v in model.items() if k != "calibration"},
            cfg["seed"],
            model.get("checkpoint", "").format(fold=fold),
        ]
    )
    return run.parent / "cache" / key


def choose(scores, spec):
    kinds = spec["calibrations"]
    if not scores:
        return "constant"
    if set(scores) != set(kinds) or not all(
        np.isfinite(v) and v >= 0 for v in scores.values()
    ):
        raise ValueError("Incomplete inner comparison")
    limit = min(scores.values()) * (1 + spec["relative_crps_tolerance"])
    return next(kind for kind in kinds if scores[kind] <= limit)


def update(calibrators, case, x, p):
    for cal in calibrators.values():
        cal.update(x, p, case.truth, case.holdout, case.image_id, case.group_id)


def inner_scores(channels, kinds):
    """Each sigma estimate is channel-local. Leave the entire origin group out."""
    scores = []
    skipped = []
    for channel, rows in channels.items():
        groups = sorted({c.group_id for c, _, _ in rows})
        if len(groups) < 2:
            skipped.append(channel)
            continue
        for group in groups:
            fit = {kind: Calibrator(kind) for kind in kinds}
            for c, x, p in rows:
                if c.group_id != group:
                    update(fit, c, x, p)
            for c, x, p in rows:
                if c.group_id == group:
                    values = []
                    for cal in fit.values():
                        sigma = checked_array(cal.predict(x, p), x, "std", sigma=True)
                        values.append(
                            evaluate(c.truth, c.holdout, p.mean, sigma)["crps"]
                        )
                    scores.append((c, values))
    if not scores:
        return {}, skipped, 0
    values = case_weights(scores) @ np.array([v for _, v in scores])
    return dict(zip(kinds, values.tolist(), strict=True)), skipped, len(scores)


def rotation(run, info, name, fold, cases, spec, pooled):
    cache = raw_folder(run, info, name, fold)
    calibrators = {kind: Calibrator(kind) for kind in spec["calibrations"]}
    channels, hashes = defaultdict(list), {}
    for c in data.select(cases, "full", fold, "calibration"):
        x = make_input(c, {}, spec["seed"])
        p, _ = load_prediction(cache / f"{c.case_id}.npz")
        if (
            p.mean.dtype != np.float32
            or p.mean.shape != x.image.shape
            or not np.isfinite(p.mean).all()
            or not np.array_equal(p.mean[~x.mask], x.image[~x.mask].astype(np.float32))
        ):
            raise ValueError(f"{name}: invalid raw mean for {c.case_id}")
        hashes[c.case_id] = mean_hash(p.mean)
        channels[c.dataset].append((c, x, p))
        update(calibrators, c, x, p)
        update(pooled, c, x, p)
    states = {
        kind: dict(cal.state(), failed_channels={}) for kind, cal in calibrators.items()
    }
    if states["constant"] != read(run / name / str(fold) / "calibration.json"):
        raise ValueError(
            f"{name}/{fold}: raw cache does not reproduce original calibration"
        )
    scores, skipped, count = inner_scores(channels, spec["calibrations"])
    return {
        "selected": choose(scores, spec),
        "inner_crps": scores,
        "inner_cases": count,
        "skipped": skipped,
        "states": states,
        "calibration_fold": (fold + 1) % data.FOLDS,
        "means_sha256": digest(hashes),
    }


def select(root, source, runs, spec=None):
    spec = spec or catalog.settings()
    cases = dataset(source, root)
    sources = full_inputs(runs, cases, spec)
    selections = {}
    for name in spec["methods"]:
        if name in spec["controls"]:
            continue
        run, info = sources[name]
        pooled = {kind: Calibrator(kind) for kind in spec["calibrations"]}
        folds = {}
        for k in range(data.FOLDS):
            result = rotation(run, info, name, k, cases, spec, pooled)
            print(name, k, result["selected"], result["inner_crps"], flush=True)
            folds[str(k)] = result
        votes = Counter(f["selected"] for f in folds.values())
        selections[name] = {
            "folds": folds,
            "proposed_kind": max(spec["calibrations"], key=lambda kind: votes[kind]),
            "pooled_calibration": {kind: cal.state() for kind, cal in pooled.items()},
            "run_sha256": checksum(run / "run.json"),
        }
    output = {
        "manifest": spec["manifest"],
        "catalog_sha256": digest(spec),
        "methods": selections,
        "utc": datetime.now(UTC).isoformat(),
    }
    path = root / f"calibration-{digest(output)}.json"
    save_json(path, output)
    print(path, flush=True)
    return path


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--runs", nargs="+", type=Path, required=True)
    opts = parser.parse_args()
    select(opts.root, opts.source, opts.runs)
