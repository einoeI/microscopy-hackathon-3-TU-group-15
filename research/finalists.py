"""Materialize the #32 comparison and record a local, verifiable run inventory."""

import argparse
from pathlib import Path
from statistics import mean

from research.lookup_fit import id_hash
from research.lookup_oof import identity, member_record, read
from trustfill import data, runner
from trustfill.adapters import resolve
from trustfill.api import DATASETS, MASKS
from trustfill.storage import checksum, digest, fingerprint, save_json

CATALOG = "configs/finalists.json"


def settings():
    spec = read(CATALOG)
    if (
        set(spec["methods"]).intersection(spec["pending"])
        or "axes" not in spec["controls"]
    ):
        raise ValueError("Ambiguous candidates or missing reference")
    if digest(read(spec["ranking"])) != spec["ranking_sha256"]:
        raise ValueError("Changed ranking")
    return spec


def read_choices(path, spec=None):
    spec = spec or settings()
    decisions = read(path)
    if (
        path.stem != "calibration-" + digest(decisions)
        or decisions["manifest"] != spec["manifest"]
        or decisions["catalog_sha256"] != digest(spec)
        or decisions["methods"].keys() != set(spec["methods"]) - set(spec["controls"])
    ):
        raise ValueError("Invalid or changed calibration decisions")
    return decisions["methods"]


def variant(name, kind):
    return name if kind == "constant" else f"{name}_{kind}"


def method(name, entry, root, mode):
    # Some methods (e.g. #69) assemble their members and resources dynamically.
    # Ask their existing generator for the full spec without running training.
    source = (
        resolve(entry["experiment"])(root, mode)
        if "experiment" in entry
        else read(entry["config"])
    )
    base = (
        source["method"]
        if "method" in source
        else source["methods"][entry.get("entry", name)]
    )
    model = dict(base, calibration="constant")
    if "checkpoint" in entry:
        stage = "quick" if mode == "quick" else "full"
        template = entry["checkpoint"].replace("{stage}", stage)
        path = str(root.resolve() / template)
        if model.get("checkpoint", path) != path:
            raise ValueError(f"{name}: checkpoint path differs from the original run")
        model["checkpoint"] = path
    elif "checkpoint" in model:
        raise ValueError(f"{name}: pin the checkpoint and its checksums in the catalog")
    return model


def experiment(root, mode):
    spec = settings()
    methods = {}
    for name, entry in spec["methods"].items():
        model = method(name, entry, root, mode)
        files = [
            *model.get("sources", []),
            entry["config"],
            CATALOG,
            "configs/finalists-requirements.txt",
        ]
        model["sources"] = list(dict.fromkeys(files))
        kinds = ["constant"] if name in spec["controls"] else spec["calibrations"]
        for kind in kinds:
            methods[variant(name, kind)] = dict(model, calibration=kind)
    return {
        "seed": spec["seed"],
        "mode": mode,
        "datasets": list(DATASETS),
        "masks": list(MASKS),
        "methods": methods,
    }


def check_model(model, entry, mode, fold, roles):
    """External framework checkpoints must still carry the original Train log."""
    if "checkpoint" not in entry:
        return None
    stage = "quick" if mode == "quick" else "full"
    path = Path(model["checkpoint"].format(fold=fold))
    log = path.with_name("training.json")
    if not log.is_file():
        raise ValueError(f"Missing training.json in fold {fold}")
    record = read(log)
    spec = settings()
    train = roles["train"]
    if (
        path.name != "model.pt"
        or checksum(path) != entry[stage][fold]
        or record["sha256"] != entry[stage][fold]
        or set(record["train_images"]) != {c.image_id for c in train}
        or record.get("outer_fold", fold) != fold
        or record.get("mode", stage) != stage
        or record.get("manifest", spec["manifest"]) != spec["manifest"]
        or (
            "train_groups" in record
            and set(record["train_groups"]) != {c.group_id for c in train}
        )
        or record.get("train_cases", len(train)) != len(train)
    ):
        raise ValueError(f"Unverified checkpoint or Train membership in fold {fold}")
    return {"model_sha256": record["sha256"], "training_sha256": checksum(log)}


def checked_roles(info, run, cases):
    config = info["config"]
    mode = config["mode"]
    spec = settings()
    folds = list(range(data.FOLDS)) if mode == "full" else [0]
    if (
        info["manifest"] != spec["manifest"]
        or info["folds"] != folds
        or config["seed"] != spec["seed"]
        or config["datasets"] != list(DATASETS)
        or config["masks"] != list(MASKS)
    ):
        raise ValueError(f"{run.name}: incompatible manifest, folds, seed or cells")
    roles = [runner.split(cases, config, k) for k in folds]
    if read(run / "splits.json") != {
        str(k): {
            key: {
                "cases": [c.case_id for c in values],
                "groups": sorted({c.group_id for c in values}),
            }
            for key, values in split.items()
        }
        for k, split in enumerate(roles)
    }:
        raise ValueError(f"{run.name}: changed splits")
    return roles


def timing(run):
    records = [read(p) for p in (run / "timing").glob("*.json")]
    return max(
        max(r["self_maxrss_bytes"], r.get("children_maxrss_bytes", 0))
        for r in records
        if r["failures"] == 0
    )


def record(run, cases):
    """Require one matched case per method. RSS is a bound shared by a whole run."""
    info = read(run / "run.json")
    config = info["config"]
    mode = config["mode"]
    spec = settings()
    expected = experiment(run.parent, mode)
    if config != expected or info["models"].keys() != expected["methods"].keys():
        raise ValueError("Unexpected comparison config")
    roles = checked_roles(info, run, cases)
    cases_by_id = {c.case_id: c for split in roles for c in split["validation"]}
    ids = sorted(cases_by_id)
    states, models = {}, {}
    for base, entry in spec["methods"].items():
        for kind in ["constant"] if base in spec["controls"] else spec["calibrations"]:
            name = variant(base, kind)
            model = config["methods"][name]
            if fingerprint(model, info["folds"]) != info["models"][name]:
                raise ValueError(f"Changed sources or weights for {name}")
            checkpoints = {}
            for k, split in enumerate(roles):
                checkpoints[k] = check_model(model, entry, mode, k, split)
                state = read(run / name / str(k) / "calibration.json")
                if (
                    state["kind"] != kind
                    or state["failed_channels"]
                    or state["cases"] != len(split["calibration"])
                ):
                    raise ValueError(f"Invalid calibration for {name}/{k}")
                states[name, k] = digest(state)
            models[name] = {
                "commit": entry["commit"],
                "method": model,
                "checkpoints": checkpoints,
                "files": info["models"][name]["files"],
                "calibration_ids": [states[name, k] for k in info["folds"]],
            }
    measurements = {name: {} for name in models}
    hashes = {name: {} for name in models}
    for row in read(run / "results.json"):
        key, name, fold = row["case_id"], row["method"], row["fold"]
        if (
            key not in cases_by_id
            or name not in models
            or key in measurements[name]
            or row["status"] != "ok"
            or row["mode"] != mode
            or row["calibration"] != models[name]["method"]["calibration"]
            or any(
                row[k] != v for k, v in identity(cases_by_id[key], spec["seed"]).items()
            )
            or row["calibration_id"] != states[name, fold]
            or not (run / name / str(fold) / f"{key}.npz").is_file()
        ):
            raise ValueError(f"Missing, duplicate or unpaired result: {name}/{key}")
        hashes[name][key] = member_record(cases_by_id[key], run, row)["sha256"]
        measurements[name][key] = row["inference_s"]
    for name, values in measurements.items():
        if values.keys() != cases_by_id.keys():
            raise ValueError(f"Incomplete results for {name}")
        models[name]["inference_s_per_image"] = mean(values.values())
        models[name]["means_sha256"] = digest(hashes[name])
    for name in spec["methods"].keys() - set(spec["controls"]):
        for kind in spec["calibrations"]:
            if hashes[variant(name, kind)] != hashes[name]:
                raise ValueError(f"{name}: changing calibration changed the mean")
    return {
        "mode": mode,
        "manifest": info["manifest"],
        "case_ids": ids,
        "case_ids_sha256": id_hash(ids),
        "ranking": read(spec["ranking"]),
        "ranking_sha256": spec["ranking_sha256"],
        "config_sha256": digest(spec),
        "inventory_code_sha256": checksum(Path(__file__)),
        "models": models,
        "environment": info["environment"],
        "run_peak_rss_bytes": timing(run),
        "files": {
            p: checksum(run / p) for p in ("results.json", "run.json", "splits.json")
        },
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    action = parser.add_mutually_exclusive_group(required=True)
    action.add_argument("--config", choices=("quick", "standard", "full"))
    action.add_argument("--record", type=Path)
    args = parser.parse_args()
    manifest, cases = data.load(args.source, args.root / "dataset")
    spec = settings()
    if manifest != spec["manifest"]:
        raise ValueError("Expected the pinned v3 manifest")
    if args.config:
        cfg = experiment(args.root, args.config)
        for k in range(data.FOLDS if args.config == "full" else 1):
            roles = runner.split(cases, cfg, k)
            for name, entry in spec["methods"].items():
                check_model(cfg["methods"][name], entry, args.config, k, roles)
        path = args.root / f"finalists-{args.config}.json"
        save_json(path, cfg)
    else:
        snapshot = record(args.record, cases)
        path = args.root / f"inventory-{args.record.name}.json"
        save_json(path, snapshot)
    print(path)
