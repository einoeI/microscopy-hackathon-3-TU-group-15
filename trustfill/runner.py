"""Offline rotations, model lifecycle and restartable per-case evaluation."""

from __future__ import annotations

import json
import re
import shutil
import sys
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import replace
from pathlib import Path
from zipfile import BadZipFile, ZipFile

import numpy as np
from filelock import FileLock

from . import data
from .adapters import Examples, checked_array, checked_prediction, make_input, resolve
from .api import DATASETS, MASKS
from .calibration import Calibrator
from .metrics import evaluate
from .storage import (
    atomic,
    checksum,
    digest,
    encode,
    environment,
    fingerprint,
    load_prediction,
    read_json,
    save_json,
    save_prediction,
)

MODES = ("quick", "standard", "full", "exploratory")


def split(cases, config, fold):
    mode = config["mode"]
    roles = {}
    seen = set()
    for role in ("train", "calibration", "validation"):
        selected = data.select(
            cases, "full" if mode == "exploratory" else mode, fold, role
        )
        subset = [
            c
            for c in selected
            if c.dataset in config["datasets"] and c.mask_kind in config["masks"]
        ]
        groups = {c.group_id for c in subset}
        if groups & seen:
            raise ValueError(f"leaking {role} split in fold {fold}")
        seen |= groups
        roles[role] = subset
    return roles


def model_config(method, train_cases, seed, folder, fold, allowed_train_ids=None):
    config = method.get("params", {}).copy()
    if "checkpoint" in config:
        raise ValueError("use method.checkpoint, not params.checkpoint")
    train_ids = {c.image_id for c in train_cases}
    if allowed_train_ids is None:
        allowed_train_ids = train_ids
    if "checkpoint" in method:
        config["checkpoint"] = method["checkpoint"].format(fold=fold)
        initial = Path(config["checkpoint"])
        # Check actual image membership even if group names changed between runs.
        metadata = initial.with_name("training.json")
        if initial.name == "model.pt" and metadata.exists():
            origin = json.loads(read_json(metadata))
            if (
                origin["sha256"] != checksum(initial)
                or not set(origin["train_images"]) <= allowed_train_ids
            ):
                raise ValueError(
                    "checkpoint hash mismatch or training images outside current Train split"
                )
    if "train" not in method:
        return config, None
    if not train_cases:
        raise ValueError("no training groups for selection")
    checkpoint = folder / "model.pt"
    log = folder / "training.json"
    if not (
        log.exists()
        and checkpoint.exists()
        and json.loads(read_json(log))["sha256"] == checksum(checkpoint)
    ):
        start = time.perf_counter()
        trainer = resolve(method["train"])
        with atomic(checkpoint) as tmp:
            trainer(Examples(train_cases, config, seed), config.copy(), seed, tmp)
            if not tmp.stat().st_size:
                raise ValueError("empty training checkpoint")
        save_json(
            log,
            {
                "seed": seed,
                "train_images": sorted(train_ids),
                "seconds": time.perf_counter() - start,
                "sha256": checksum(checkpoint),
            },
        )
    config["checkpoint"] = str(checkpoint)
    return config, json.loads(read_json(log))


def prepare_model(method, roles, seed, folder, fold, cache, allowed_train_ids):
    """Share a fit across calibration variants and unrelated run-config changes."""
    train = roles["train"]
    if "train" not in method:
        return model_config(method, train, seed, folder, fold, allowed_train_ids)
    # cache already identifies the model, software, manifest, seed and initial checkpoint.
    fit = cache / "training" / digest([fold, seed, [c.case_id for c in train]])
    fit.mkdir(parents=True, exist_ok=True)
    with FileLock(str(fit / "training.lock")):
        # Prefer an already completed run if its shared cache has been pruned.
        saved = folder / "training.json"
        if (
            not (fit / "model.pt").exists()
            and saved.exists()
            and (folder / "model.pt").exists()
        ):
            previous = json.loads(read_json(saved))
            if previous["sha256"] == checksum(folder / "model.pt"):
                with atomic(fit / "model.pt") as tmp:
                    shutil.copyfile(folder / "model.pt", tmp)
                save_json(fit / "training.json", previous)
        params, log = model_config(method, train, seed, fit, fold, allowed_train_ids)
        # Keep each run independently exportable even if the shared cache is removed.
        target = folder / "model.pt"
        if not target.exists() or checksum(target) != log["sha256"]:
            with atomic(target) as tmp:
                shutil.copyfile(params["checkpoint"], tmp)
        save_json(folder / "training.json", log)
    params["checkpoint"] = str(target)
    return params, log


class Predictor:
    """Lazy factory: a full cache hit needs no model initialization."""

    def __init__(self, method, params, seed, cache):
        self.method, self.params, self.seed, self.cache = method, params, seed, cache
        self.predict = None
        self.hits = self.misses = 0

    def __call__(self, case):
        x = make_input(case, self.params, self.seed)
        path = self.cache / f"{case.case_id}.npz"
        # Serialize cache misses within a channel. Competing calibration
        # variants must use the exact same raw prediction, including samples.
        if path.exists() and (cached := self._read(path)) is not None:
            return x, *cached
        self.cache.mkdir(exist_ok=True, parents=True)
        with FileLock(str(self.cache / f"{case.dataset}.lock")):
            if path.exists() and (cached := self._read(path)) is not None:
                return x, *cached
            return self._infer(x, path)

    def _read(self, path):
        try:
            cached = load_prediction(path)
        except (BadZipFile, ValueError, KeyError, EOFError):
            return None
        self.hits += 1
        return cached

    def _infer(self, x, path):
        start = time.perf_counter()
        if self.predict is None:
            self.predict = (
                resolve(self.method["factory"])(self.params.copy())
                if "factory" in self.method
                else resolve(self.method["predict"])
            )
        p = checked_prediction(x, self.predict(x))
        seconds = time.perf_counter() - start
        save_prediction(path, p, seconds)
        self.misses += 1
        return x, p, seconds


def cutoff_profile(case, p, std, span):
    # First held-out scan line. A skipped row has no target but counts towards depth.
    rows, cols = np.nonzero(case.holdout)
    depth = rows - rows.min() + 1
    error = np.abs(case.truth[rows, cols].astype(float) - p.mean[rows, cols])
    covered = error <= 1.645 * np.maximum(std[rows, cols].astype(float), 1e-6 * span)
    result = []
    for lo, hi in ((1, 4), (5, 8), (9, 16), (17, 32), (33, len(case.truth))):
        take = (depth >= lo) & (depth <= hi)
        if take.any():
            result.append(
                {
                    "first": lo,
                    "last": int(min(hi, depth.max())),
                    "n": int(take.sum()),
                    "nrmse": float(np.sqrt(np.mean(error[take] ** 2)) / span),
                    "coverage_90": float(covered[take].mean()),
                }
            )
    return result


def score(case, row, folder, predictor, calibrator):
    path = folder / f"{case.case_id}.npz"
    if path.exists():
        try:
            with ZipFile(path) as z:
                if z.testzip() is not None:
                    raise BadZipFile("corrupt prediction")
            with np.load(path, allow_pickle=False) as archive:
                saved = json.loads(str(archive["row"]))
                if (
                    (
                        not saved.get("samples_path")
                        or Path(saved["samples_path"]).is_file()
                    )
                    and {"mean", "std"} <= set(archive.files)
                    and all(saved[k] == v for k, v in row.items())
                ):
                    return dict(saved, prediction=str(path)), True
        except (BadZipFile, ValueError, KeyError, EOFError):
            pass
    start = time.perf_counter()
    x, p, seconds = predictor(case)
    std = checked_array(calibrator.predict(x, p), x, "std", sigma=True)
    metrics = evaluate(case.truth, case.holdout, p.mean, std)
    profile = (
        cutoff_profile(case, p, std, metrics["data_range"])
        if case.mask_kind == "cutoff"
        else []
    )
    result = dict(
        row,
        **metrics,
        status="ok",
        prediction=str(path),
        inference_s=seconds,
        evaluation_s=time.perf_counter() - start,
        seed=x.seed,
        cutoff=profile,
    )
    if p.samples is not None:
        result["samples_path"] = str(predictor.cache / f"{case.case_id}.npz")
        p = replace(p, samples=None)
    save_prediction(path, p, seconds, std=std, row=encode(result))
    return result, False


def rotation(name, method, roles, run, cache, seed, fold, mode, allowed_train_ids=None):
    start = time.perf_counter()
    folder = run / name / str(fold)
    rows = []
    resumed = 0
    validation = roles["validation"]

    if not validation:
        return []

    calibration_id = None

    def base(c):
        return {
            "method": name,
            "group_id": c.group_id,
            "calibration_id": calibration_id,
            "calibration": method["calibration"],
            "case_id": c.case_id,
            "dataset": c.dataset,
            "image_id": c.image_id,
            "mask_kind": c.mask_kind,
            "replicate": c.replicate,
            "fold": fold,
            "mode": mode,
        }

    calibration_channels = {c.dataset for c in roles["calibration"]}
    calibration_errors = {}
    stage = "training"
    try:
        params, training = prepare_model(
            method, roles, seed + fold, folder, fold, cache, allowed_train_ids
        )
        if training:
            cache = cache / training["sha256"]
            folder = folder / training["sha256"]
        predictor = Predictor(method, params, seed, cache)
        calibrator = Calibrator(method["calibration"])
        for c in roles["calibration"]:
            stage = f"calibration {c.case_id}"
            if c.dataset in calibration_errors:
                continue
            try:
                x, p, _ = predictor(c)
                calibrator.update(x, p, c.truth, c.holdout, c.image_id, c.group_id)
            except Exception as exc:  # noqa: BLE001 - isolate adapter failures by channel
                calibration_errors[c.dataset] = f"{stage}: {type(exc).__name__}: {exc}"
                calibrator.discard(c.dataset)
        state = calibrator.state()
        state["failed_channels"] = calibration_errors
        calibration_id = digest(state)
        save_json(folder / "calibration.json", state)
    except Exception as exc:  # noqa: BLE001 - record adapter failures without discarding other results
        error = f"{stage}: {type(exc).__name__}: {exc}"
        print(name, fold, error, file=sys.stderr)
        return [dict(base(c), status="error", error=error) for c in validation]

    for c in validation:
        try:
            if c.dataset in calibration_errors:
                raise ValueError(calibration_errors[c.dataset])
            if c.dataset not in calibration_channels:
                raise ValueError(
                    f"{c.dataset} has no calibration groups for this rotation"
                )
            row, cached = score(c, base(c), folder, predictor, calibrator)
            resumed += cached
        except Exception as exc:  # noqa: BLE001 - record adapter failures without discarding other results
            row = dict(base(c), status="error", error=f"{type(exc).__name__}: {exc}")
            if not any(r["status"] == "error" for r in rows):
                print(name, c.case_id, row["error"], file=sys.stderr)
        rows.append(row)
    stats = {
        "elapsed_s": time.perf_counter() - start,
        "resumed": resumed,
        "raw_hits": predictor.hits,
        "raw_misses": predictor.misses,
        "failures": sum(r["status"] != "ok" for r in rows),
    }
    save_json(folder / "stats.json", stats)
    print(name, fold, stats, flush=True)
    return rows


def run_method(job):
    name, run, root, source, identity, cases = job
    config = identity["config"]
    method = config["methods"][name]
    seed, mode = config["seed"], config["mode"]
    if cases is None:
        manifest, cases = data.load(source, root / "dataset")
        if manifest != identity["manifest"]:
            raise ValueError("dataset changed during run")
    rows = []
    for fold in identity["folds"]:
        roles = split(cases, config, fold)
        key = digest(
            [
                identity["manifest"],
                identity["software"],
                identity["models"][name],
                {k: v for k, v in method.items() if k != "calibration"},
                seed,
                method.get("checkpoint", "").format(fold=fold),
            ]
        )
        rows.extend(
            rotation(
                name,
                method,
                roles,
                run,
                root / "cache" / key,
                seed,
                fold,
                mode,
                {c.image_id for c in data.select(cases, "full", fold, "train")},
            )
        )
    return rows


def validate(config):
    if (
        config["mode"] not in MODES
        or type(config["seed"]) is not int
        or config["seed"] < 0
    ):
        raise ValueError("invalid mode or seed")
    for key, choices in (("datasets", DATASETS), ("masks", MASKS)):
        if not config[key] or not set(config[key]) <= set(choices):
            raise ValueError(f"invalid {key}, expected subset of {choices}")
    if not config["methods"]:
        raise ValueError("no methods")
    for name, m in config["methods"].items():
        if not re.fullmatch(r"[a-zA-Z0-9][a-zA-Z0-9_-]*", name):
            raise ValueError(f"invalid method name: {name}")
        if ("predict" in m) == ("factory" in m):
            raise ValueError(f"{name}: specify predict or factory")
        if config["mode"] == "exploratory" and ("train" in m or "checkpoint" in m):
            raise ValueError("exploratory requires training-free methods")
        Calibrator(m["calibration"])


def run_experiment(config, source: Path, root: Path, workers=1):
    start = time.perf_counter()
    validate(config)
    manifest, cases = data.load(source, root / "dataset")
    dataset = json.loads(read_json(root / "dataset" / "manifest.json"))
    for message in dataset["limitations"]:
        print(message, flush=True)
    folds = list(range(5)) if config["mode"] in ("full", "exploratory") else [0]
    if dataset["seed"] != config.get("dataset_seed", config["seed"]):
        raise ValueError(
            "dataset seed differs from config, specify dataset_seed or prepare a separate --root"
        )
    env = environment()
    models = {n: fingerprint(m, folds) for n, m in config["methods"].items()}
    software = {k: env[k] for k in ("python", "packages", "platform")}
    identity = {
        "manifest": manifest,
        "config": config,
        "models": models,
        "software": software,
        "folds": folds,
    }
    run = root / f"{config['mode']}-{digest(identity)[:16]}"
    save_json(
        run / "run.json",
        dict(
            identity,
            environment=env,
            source=str(source),
            workers=workers,
            limitations=dataset["limitations"],
            group_mapping=dataset["group_mapping"],
            grouping_assumption=dataset["grouping_assumption"],
        ),
    )
    splits = {}
    for fold in folds:
        roles = split(cases, config, fold)
        splits[fold] = {
            role: {
                "groups": sorted({c.group_id for c in values}),
                "cases": [c.case_id for c in values],
            }
            for role, values in roles.items()
        }
    if not any(r["validation"]["cases"] for r in splits.values()):
        raise ValueError(
            "no validation groups for selection, inspect manifest rotations"
        )
    save_json(run / "splits.json", splits)
    print(run, manifest, flush=True)
    jobs = [
        (n, run, root, source, identity, cases if workers == 1 else None)
        for n in models
    ]
    if workers == 1:
        batches = list(map(run_method, jobs))
    else:
        with ProcessPoolExecutor(max_workers=workers) as pool:
            batches = list(pool.map(run_method, jobs))
    rows = [r for batch in batches for r in batch]
    save_json(run / "results.json", rows)
    summary = {
        "seconds": time.perf_counter() - start,
        "failures": sum(r["status"] != "ok" for r in rows),
        "rows": len(rows),
        "workers": workers,
    }
    try:
        import resource

        for label, scope in [
            ("self", resource.RUSAGE_SELF),
            ("children", resource.RUSAGE_CHILDREN),
        ]:
            summary[label + "_maxrss_bytes"] = resource.getrusage(scope).ru_maxrss * (
                1 if sys.platform == "darwin" else 1024
            )
    except ImportError:
        pass
    save_json(run / "timing" / f"{time.time_ns()}.json", summary)
    print(summary, flush=True)
    return run, summary
