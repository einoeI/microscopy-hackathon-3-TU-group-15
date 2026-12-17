"""Paired #15 diagnostics from saved CLI runs. Never called by the adapter or fit."""

import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from examples.fourier import _waves
from research import lookup_oof as oof
from research import wavelet_train as train
from research.equal_train import case_hash
from research.lookup_report import pixel_routes
from research.nlm_paths import _aggregate
from research.patch_train import _nrmse
from trustfill import data
from trustfill.metrics import METRICS, evaluate
from trustfill.report import report
from trustfill.storage import checksum, save_json

WAVES = ("wavelet", "wavelet_swap")
METHODS = (*WAVES, "harmonic", "patch_smooth", "axes")


def _checked_sources(cases, runs, fourier):
    """Support one joint run or disjoint method runs plus verified Full controls."""
    frozen = oof.read("configs/wavelet.json")
    params = frozen["methods"]["wavelet"]["params"]
    if params not in train.GRID or frozen != train.experiment(params):
        raise ValueError("Unexpected wavelet experiment or start ablation")
    mode = oof.read(runs[0] / "run.json")["config"]["mode"]
    if mode not in ("quick", "standard", "full"):
        raise ValueError("Expected Quick, Standard or Full")
    controls, stem = oof.experiments()
    folders, pairs, sources = {}, defaultdict(dict), []
    software = None
    for run in [*runs, fourier]:
        cfg = oof.read(run / "run.json")["config"]
        if run == fourier:
            expected = dict(stem, mode=mode)
            if mode == "standard" and cfg["mode"] == "full":
                expected = stem
        elif mode == "full" and cfg == controls:
            expected = controls
        else:
            methods = {n: frozen["methods"][n] for n in cfg["methods"]}
            expected = dict(frozen, methods=methods, mode=mode)
        # Reuse #37's checks on all splits, model fingerprints, Calibration,
        # case membership, duplicate rows, evaluation status and input seeds.
        info, batch = oof.checked_run(run, expected, cases)
        env = info["software"]
        packages = env["packages"].copy()
        version = packages.pop("PyWavelets", None)
        if set(WAVES).intersection(cfg["methods"]) and version != "1.10.0":
            raise ValueError("Expected the pinned PyWavelets distribution")
        current = dict(env, packages=packages)
        if software is not None and current != software:
            raise ValueError("Incompatible evaluation environments")
        software = current
        sources.append(
            {
                "run": run.name,
                "results_sha256": checksum(run / "results.json"),
                "run_sha256": checksum(run / "run.json"),
            }
        )
        keep = [m for m in (*METHODS, "fourier") if m in cfg["methods"]]
        for name in keep:
            if name in folders and name != "axes":
                raise ValueError(f"Duplicate method {name}")
            folders.setdefault(name, run)
        for key, rows in batch.items():
            if run == fourier and mode == "standard" and rows["axes"]["fold"] != 0:
                continue
            for name in keep:
                row = rows[name]
                old = pairs[key].setdefault(name, row)
                if any(row[k] != old[k] for k in (*METRICS, "seed", "n_holdout")):
                    raise ValueError(f"Unmatched {name} for {key}")
    folds = range(data.FOLDS) if mode == "full" else [0]
    validation = [c for k in folds for c in data.select(cases, mode, k, "validation")]
    if set(pairs) != {c.case_id for c in validation}:
        raise ValueError("Different validation sets")
    for c in validation:
        required = set(METHODS) | ({"fourier"} if c.dataset == "stem" else set())
        if set(pairs[c.case_id]) != required:
            raise ValueError(f"Incomplete controls for {c.case_id}")
    return mode, validation, folders, pairs, sources


def _load(run, c, row):
    path = run / row["method"] / str(c.fold) / f"{c.case_id}.npz"
    with np.load(path, allow_pickle=False) as archive:
        if json.loads(str(archive["row"])) != row:
            raise ValueError(f"Unpaired prediction for {c.case_id}")
        mean, std = archive["mean"], archive["std"]
        meta = json.loads(str(archive["metadata"]))
    h = c.holdout
    visible = np.isfinite(c.truth) & ~h
    if (
        mean.dtype != np.float32
        or std.dtype != np.float32
        or mean.shape != h.shape
        or std.shape != h.shape
        or not np.isfinite(mean).all()
        or not np.isfinite(std).all()
        or np.any(std[~visible] <= 0)
        or np.any(std[visible] != 0)
        or not np.array_equal(mean[visible], c.truth[visible].astype(np.float32))
        or row["n_holdout"] != h.sum()
        or _nrmse(mean[h].astype(float) - c.truth[h], row["data_range"]) != row["nrmse"]
    ):
        raise ValueError(f"Invalid arrays for {c.case_id} in {run.name}")
    return mean, std, meta


def edge_indices(truth, h):
    """Top decile of known horizontal/vertical forward differences incident on H."""
    index = np.arange(h.size).reshape(h.shape)
    a = np.concatenate((index[:, :-1].ravel(), index[:-1].ravel()))
    b = np.concatenate((index[:, 1:].ravel(), index[1:].ravel()))
    known, held = np.isfinite(truth).ravel(), h.ravel()
    take = known[a] & known[b] & (held[a] | held[b])
    a, b = a[take], b[take]
    flat = truth.astype(float).ravel()
    contrast = np.abs(flat[b] - flat[a])
    top = np.argsort(-contrast, kind="stable")[: (len(a) + 9) // 10]
    a, b = a[top], b[top]
    pixels = np.unique(np.concatenate((a[held[a]], b[held[b]])))
    return a, b, pixels


def edges(c, arrays, span):
    a, b, pixels = edge_indices(c.truth, c.holdout)
    truth = c.truth.astype(float).ravel()
    scores = {}
    if pixels.size:
        for name, (mean, _, _) in arrays.items():
            error = mean.astype(float).ravel() - truth
            scores[name] = (
                _nrmse(error[b] - error[a], span),
                _nrmse(error[pixels], span),
            )
    return len(a), len(pixels), scores


def grid_amplitude(error, y, x):
    """Largest non-DC Fourier coefficient for periods 2/4, using only H."""
    phase = (y % 4) * 4 + x % 4
    sums = np.bincount(phase, weights=error - error.mean(), minlength=16)
    return np.abs(np.fft.fft2(sums.reshape(4, 4)).ravel()[1:]).max() / error.size


def periodic(c, arrays, span):
    h = c.holdout
    y, x = np.nonzero(h)
    meta = arrays["fourier"][2]
    carrier = None
    if not meta["fallback"]:
        carrier = _waves(h.shape, meta["frequency_yx"][:1])[..., 0][h]
    grid, lattice = {}, {}
    for name, (mean, _, _) in arrays.items():
        error = (mean[h].astype(float) - c.truth[h]) / span
        grid[name] = grid_amplitude(error, y, x)
        if carrier is not None:
            lattice[name] = abs(np.mean((error - error.mean()) * carrier.conj()))
    return grid, lattice


def summary(records):
    """The same hierarchy for paired metrics, edge errors and spectral amplitudes."""
    names = [name for name in records[0][2] if name != "fourier"]
    if all(c.dataset == "stem" for c, _, _ in records) and "fourier" in records[0][2]:
        names.append("fourier")
    rows = [(c, n, [values[m] for m in names]) for c, n, values in records]
    groups, cases, count, *stats = _aggregate(rows)
    return {
        "cases": cases,
        "groups": groups,
        "count": count,
        **dict(zip(names, np.asarray(stats).tolist(), strict=True)),
    }


def _scopes(c):
    yield "all"
    if c.dataset != "stem":
        yield "without_stem"
    else:
        yield "stem"
        if c.mask_kind == "cutoff":
            yield "stem_cutoff"
        else:
            yield "stem_without_cutoff"
    if c.mask_kind != "cutoff":
        yield "without_cutoff"
    else:
        yield "cutoff"


def _metrics(row):
    return row["nrmse"], row["crps"]


def _paths(c, arrays, scores, tables):
    n = int(c.holdout.sum())
    record = (c, n, scores)
    for name in WAVES:
        meta = arrays[name][2]
        path = meta["path"]
        if path == "solver_axes":
            path += "/" + meta["reason"]
        tables[f"{name}/{path}"].append(record)
    if c.dataset == "stem":
        reason = arrays["fourier"][2]["fallback"] or "lattice"
        tables["fourier/" + reason].append(record)
    # Separate the axes initializer's per-pixel paths, even though shrinkage
    # subsequently updates *all* missing pixels, including unsupported ones.
    name = next(w for w in WAVES if arrays[w][2]["start"] == "axes")
    for route, pixels in pixel_routes(c, "axes", {}):
        count = int(pixels.sum())
        if count:
            values = {
                m: scores[m]
                if count == n
                else _metrics(evaluate(c.truth, pixels, *arrays[m][:2]))
                for m in (name, "axes")
            }
            tables["initial/" + route].append((c, count, values))


def run(root, source, runs, fourier, standard=None):
    cases = oof.dataset(source, root)
    mode, validation, folders, pairs, sources = _checked_sources(cases, runs, fourier)
    overlap = {}
    if standard:
        if mode != "full":
            raise ValueError("Standard overlap is only meaningful for Full")
        config = dict(oof.read("configs/wavelet.json"), mode="standard")
        _, overlap = oof.checked_run(standard, config, cases)

    metrics, edges_by_scope, spectra, paths = (defaultdict(list) for _ in range(4))
    time = defaultdict(float)
    edge_pixels = 0
    for c in validation:
        rows = pairs[c.case_id]
        arrays = {m: _load(folders[m], c, r) for m, r in rows.items()}
        for name, row in rows.items():
            time[name] += row["inference_s"]
        if standard and c.fold == 0:
            for m, r in overlap.pop(c.case_id).items():
                a = _load(standard, c, r)
                if any(r[k] != rows[m][k] for k in METRICS) or any(
                    not np.array_equal(a[i], arrays[m][i]) for i in (0, 1)
                ):
                    raise ValueError(f"Different Standard and Full {m} on {c.case_id}")
        scores = {name: _metrics(r) for name, r in rows.items()}
        span = rows["axes"]["data_range"]
        n = rows["axes"]["n_holdout"]
        record = (c, n, scores)
        _paths(c, arrays, scores, paths)
        metrics["mask/" + c.mask_kind].append(record)
        metrics[f"cell/{c.dataset}/{c.mask_kind}"].append(record)
        n_edges, n_pixels, edge_scores = edges(c, arrays, span)
        edge_pixels += n_pixels
        for scope in _scopes(c):
            for prefix in ("", f"fold{c.fold}/"):
                metrics[prefix + scope].append(record)
                if n_edges:
                    edges_by_scope[prefix + scope].append((c, n_edges, edge_scores))
        if c.dataset == "stem":
            grid, lattice = periodic(c, arrays, span)
            for prefix in ("", f"fold{c.fold}/"):
                spectra[prefix + "grid"].append((c, n, grid))
                if lattice:
                    spectra[prefix + "lattice"].append((c, n, lattice))
    if overlap:
        raise ValueError("Unpaired cases in Standard")
    output = root / "wavelet_report" / mode
    # Reuse the framework's ranking on all nine saved metrics.
    report(
        [rows[m] for rows in pairs.values() for m in METHODS],
        oof.read("configs/ranking.json"),
        output,
    )
    result = {
        "manifest": train.MANIFEST,
        "case_sha256": case_hash(validation),
        "sources": sources,
        "inference_s": time,
        "standard_checked": bool(standard),
        "edge_pixels": edge_pixels,
        "metrics": {k: summary(v) for k, v in metrics.items()},
        "edges": {k: summary(v) for k, v in edges_by_scope.items()},
        "spectra": {k: summary(v) for k, v in spectra.items()},
        "paths": {k: summary(v) for k, v in paths.items()},
    }
    save_json(output / "comparison.json", result)
    print(output, result["metrics"]["all"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--runs", nargs="+", type=Path, required=True)
    parser.add_argument("--fourier", type=Path, required=True)
    parser.add_argument("--standard", type=Path)
    run(**vars(parser.parse_args()))
