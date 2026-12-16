"""Rebuild reports entirely from stored case metrics. Plotting is separate."""

import csv
import json
import re
import time
from pathlib import Path

import numpy as np

from . import data
from .report import report
from .storage import checksum, digest, read_json, save_json


def _csv(path, rows):
    fields = list(dict.fromkeys(k for row in rows for k in row))
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


_FRAMEWORK = tuple(
    f"trustfill/{name}.py"
    for name in (
        "api",
        "data",
        "adapters",
        "masks",
        "runner",
        "storage",
        "calibration",
        "metrics",
        "reference",
    )
)
_VOLATILE = {"prediction", "samples_path", "inference_s", "evaluation_s", "source_runs"}


def _case_key(row):
    return row["fold"], row["case_id"]


def _result_values(rows):
    return {
        _case_key(row): {k: v for k, v in row.items() if k not in _VOLATILE}
        for row in rows
    }


def _framework(info):
    if set(info["models"]) != set(info["config"]["methods"]):
        raise ValueError("missing or inconsistent method fingerprints")
    signatures = []
    for name, model in info["models"].items():
        files = model["files"]
        if any(path not in files for path in _FRAMEWORK):
            raise ValueError(f"missing central framework fingerprints for {name}")
        signatures.append({path: files[path] for path in _FRAMEWORK})
    if not signatures or any(value != signatures[0] for value in signatures):
        raise ValueError("inconsistent central framework fingerprints within run")
    return signatures[0]


def _case_metadata(rows):
    metadata = {}
    for row in rows:
        value = {
            key: row.get(key)
            for key in ("dataset", "mask_kind", "image_id", "replicate", "group_id")
        }
        if metadata.setdefault(_case_key(row), value) != value:
            raise ValueError(f"inconsistent case metadata for {_case_key(row)}")
    seeds = {}
    for row in rows:
        if (
            "seed" in row
            and seeds.setdefault(_case_key(row), row["seed"]) != row["seed"]
        ):
            raise ValueError(f"inconsistent case seeds for {_case_key(row)}")
    return metadata, seeds


def _combine(runs, reference):
    """Merge complete method results, never splice different executions of a method."""
    infos, batches, sources = [], [], []
    for run in runs:
        info = json.loads(read_json(run / "run.json"))
        rows = json.loads(read_json(run / "results.json"))
        infos.append(info)
        batches.append(rows)
        sources.append(
            {
                "run": str(run),
                "run_sha256": checksum(run / "run.json"),
                "results_sha256": checksum(run / "results.json"),
                "methods": sorted({row["method"] for row in rows}),
            }
        )
    methods, models, merged, origins = {}, {}, {}, {}
    first = infos[0]
    for run, info, rows in zip(runs, infos, batches, strict=True):
        config = info["config"]
        if len(runs) > 1:
            for field in ("manifest", "folds"):
                if info.get(field) != first.get(field):
                    raise ValueError(f"cannot combine {run}: {field} differs")
            for field in ("mode", "seed"):
                if config.get(field) != first["config"].get(field):
                    raise ValueError(f"cannot combine {run}: {field} differs")
            if config.get("dataset_seed", config["seed"]) != first["config"].get(
                "dataset_seed", first["config"]["seed"]
            ):
                raise ValueError(f"cannot combine {run}: dataset_seed differs")
            if _framework(info) != _framework(first):
                raise ValueError(f"cannot combine {run}: central framework differs")
            if _case_metadata(rows) != _case_metadata(batches[0]):
                raise ValueError(f"cannot combine {run}: case set or metadata differs")
            if reference not in config["methods"] or not any(
                row["method"] == reference for row in rows
            ):
                raise ValueError(f"cannot combine {run}: reference {reference} missing")
        by_method = {}
        for row in rows:
            name = row["method"]
            if row.get("mode", config["mode"]) != config["mode"]:
                raise ValueError(f"inconsistent mode for {name} in {run}")
            if name not in config["methods"]:
                raise ValueError(f"unknown method {name} in {run}")
            calibration = config["methods"][name]["calibration"]
            if not isinstance(calibration, str) or not re.fullmatch(
                r"[a-zA-Z0-9_-]+", calibration
            ):
                raise ValueError(f"invalid calibration for {name} in {run}")
            if row.get("calibration", calibration) != calibration:
                raise ValueError(f"inconsistent calibration for {name} in {run}")
            members = by_method.setdefault(name, {})
            if _case_key(row) in members:
                raise ValueError(
                    f"duplicate result for {name} on case {_case_key(row)}"
                )
            members[_case_key(row)] = row
        for name, members in by_method.items():
            method = config["methods"][name]
            model = info.get("models", {}).get(name)
            if name in merged:
                if methods[name] != method or models[name] != model:
                    raise ValueError(
                        f"cannot combine {run}: method {name} identity differs"
                    )
                if _result_values(merged[name]) != _result_values(members.values()):
                    raise ValueError(
                        f"cannot combine {run}: method {name} results differ"
                    )
            else:
                methods[name], models[name] = method, model
                merged[name] = list(members.values())
                origins[name] = []
            origins[name].append(str(run))
    rows = [
        dict(row, calibration=methods[name]["calibration"], source_runs=origins[name])
        for name, members in merged.items()
        for row in members
    ]
    return infos, rows, methods, sources


def _write_report(rows, config, directory, metadata, *, calibration=None):
    sha = digest(config)
    comparison_unit = "pipeline" if calibration is None else "method"
    kinds = {row["calibration"] for row in rows}
    label = calibration or (next(iter(kinds)) if len(kinds) == 1 else "mixed")
    report(
        rows,
        config,
        directory,
        comparison_unit=comparison_unit,
        calibration=label,
    )
    save_json(directory / "ranking.json", config)
    save_json(
        directory / "report.json",
        dict(
            metadata,
            ranking_sha256=sha,
            combined_results_sha256=digest(rows),
            version=config["version"],
            comparison_unit=comparison_unit,
            calibration=label,
        ),
    )
    _csv(
        directory / "cases.csv",
        [{k: v for k, v in row.items() if k != "cutoff"} for row in rows],
    )
    _csv(
        directory / "cutoff_depth.csv",
        [
            dict(
                method=row["method"],
                calibration=row["calibration"],
                case_id=row["case_id"],
                **bin_,
            )
            for row in rows
            for bin_ in row.get("cutoff", [])
        ],
    )


def rerank(run: Path, ranking: Path, others: list[Path] | None = None) -> Path:
    """Rank compatible stored runs without loading predictions or running inference."""
    runs = [run, *(others or [])]
    if len({path.resolve() for path in runs}) != len(runs):
        raise ValueError("duplicate run in combined ranking")
    ranking_config = json.loads(read_json(ranking))
    infos, rows, methods, sources = _combine(runs, ranking_config["reference"])
    sha = digest(ranking_config)
    directory = run / "reports" / f"{time.time_ns()}-{sha[:12]}"
    metadata = {
        "results_sha256": sources[0]["results_sha256"],
        "sources": sources,
        "outputs_code_sha256": checksum(Path(__file__)),
        "report_code_sha256": checksum(Path(__file__).with_name("report.py")),
        "manifest": infos[0]["manifest"],
        "limitations": list(
            dict.fromkeys(
                limitation for info in infos for limitation in info["limitations"]
            )
        ),
    }
    _write_report(rows, ranking_config, directory, metadata)
    calibrations = {row["calibration"] for row in rows}
    if len(calibrations) > 1:
        reference = methods.get(ranking_config["reference"])
        for calibration in sorted(calibrations):
            subset = [row for row in rows if row["calibration"] == calibration]
            config = dict(ranking_config)
            # Match the entire reconstruction entry, changing only calibration.
            candidates = [
                name
                for name, method in methods.items()
                if reference is not None
                and method == dict(reference, calibration=calibration)
            ]
            if candidates:
                config["reference"] = (
                    ranking_config["reference"]
                    if ranking_config["reference"] in candidates
                    else min(candidates)
                )
            _write_report(
                subset,
                config,
                directory / "calibration" / calibration,
                metadata,
                calibration=calibration,
            )
    print("Report", directory, flush=True)
    return directory


def plot(run: Path, case_id=None):
    """Render common scales across methods. Error is defined only on H."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    info = json.loads(read_json(run / "run.json"))
    rows = json.loads(read_json(run / "results.json"))
    manifest, cases = data.load(Path(info["source"]), run.parent / "dataset")
    if manifest != info["manifest"]:
        raise ValueError("plot requires the original dataset manifest")
    by_id = {c.case_id: c for c in cases}
    ok = [r for r in rows if r["status"] == "ok"]
    if case_id is None:
        # Fixed selection by identity only, independent of method scores.
        ids = {}
        for r in sorted(
            ok, key=lambda r: (r["dataset"] != "pfm_amplitude", r["case_id"])
        ):
            ids.setdefault(r["mask_kind"], r["case_id"])
        chosen = [ids[k] for k in ("scan_lines", "cutoff") if k in ids] or list(
            ids.values()
        )[:1]
    else:
        chosen = [case_id]
    for key in chosen:
        matches = [r for r in ok if r["case_id"] == key]
        if not matches:
            raise ValueError(f"no successful prediction for {key}")
        case = by_id[key]
        h = case.holdout
        truth = case.truth
        masked = np.where(h, np.nan, truth)
        lo, hi = np.nanpercentile(truth, [1, 99])
        maps = []
        for row in matches:
            with np.load(row["prediction"], allow_pickle=False) as archive:
                mu = archive["mean"]
                maps.append(
                    (
                        masked,
                        truth,
                        mu,
                        np.where(h, np.abs(mu - truth), np.nan),
                        np.where(np.isnan(masked), archive["std"], np.nan),
                    )
                )
        max_error = max(
            float(np.nanpercentile(m, 99)) for images in maps for m in images[3:]
        )
        fig, axes = plt.subplots(
            len(matches),
            5,
            figsize=(13, 2.4 * len(matches) + 1.2),
            squeeze=False,
            layout="constrained",
        )
        fig.suptitle(
            f"{key}   ·   local {info['config']['mode']}   ·   fold {case.fold + 1}",
            fontsize=15,
        )
        for i, (r, images) in enumerate(zip(matches, maps, strict=True)):
            for j, (ax, image) in enumerate(zip(axes[i], images, strict=True)):
                ax.set_facecolor("#d9dee4")
                ax.set_xticks([])
                ax.set_yticks([])
                if i == 0:
                    ax.set_title(
                        (
                            "Masked input",
                            "Known reference",
                            "Reconstruction",
                            "|Error| on H",
                            "σ on all gaps",
                        )[j]
                    )
                if j == 0:
                    ax.set_ylabel(r["method"])
                im = ax.imshow(
                    image,
                    cmap="viridis" if j < 3 else "inferno",
                    interpolation="nearest",
                    vmin=lo if j < 3 else 0,
                    vmax=hi if j < 3 else max_error,
                )
                if i == len(matches) - 1 and j in (2, 4):
                    fig.colorbar(
                        im,
                        ax=axes[:, 0:3] if j == 2 else axes[:, 3:],
                        orientation="horizontal",
                        shrink=0.78,
                        aspect=40,
                        extend="both" if j == 2 else "max",
                        label="Signal (original units)"
                        if j == 2
                        else "Absolute error / σ (original units)",
                    )
        path = run / "figures" / (key.replace("/", "_") + ".png")
        path.parent.mkdir(exist_ok=True)
        fig.savefig(path, dpi=160)
        plt.close(fig)
        print(path)
