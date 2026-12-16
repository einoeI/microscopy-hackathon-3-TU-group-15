"""Index the frozen candidates' Full predictions by held-out group for #37/#35.

Only the evaluator indexes the complete runs. Training reads three partitions
of raw means and paired losses. A different rotation's sigma is never a feature.
"""

import argparse
import hashlib
import json
from pathlib import Path

import numpy as np

from examples.lookup import PREDICT, candidates
from trustfill import data, runner
from trustfill.adapters import make_input, resolve
from trustfill.storage import checksum, digest, fingerprint, save_json


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def settings():
    return read("configs/lookup.json")


def experiments():
    common = read("configs/lookup_candidates.json")
    stem = dict(read("configs/fourier.json"), mode="full")
    return common, stem


def catalog():
    """Only these stateless adapters can reuse means across outer rotations."""
    common, stem = experiments()
    methods = {**common["methods"], "fourier": stem["methods"]["fourier"]}
    spec = settings()
    if (
        list(PREDICT) != spec["candidates"]
        or methods.keys() != PREDICT.keys()
        or common["seed"] != spec["seed"]
        or stem["seed"] != spec["seed"]
        or stem["datasets"] != ["stem"]
        or common["methods"]["axes"] != stem["methods"]["axes"]
    ):
        raise ValueError("Unexpected candidate list, seed or reference")
    for name, method in methods.items():
        if (
            method.keys() - {"predict", "params", "calibration"}
            or "checkpoint" in method.get("params", {})
            or resolve(method["predict"]) is not PREDICT[name]
            or method["calibration"] != "constant"
        ):
            raise ValueError(f"{name}: expected the frozen training-free adapter")
    return {
        name: {
            "commit": spec["commits"][name],
            "method": method,
            "model": fingerprint(method, range(data.FOLDS)),
        }
        for name, method in methods.items()
    }


def dataset(source, root):
    manifest, cases = data.load(source, root / "dataset")
    if manifest != settings()["manifest"]:
        raise ValueError("Expected the pinned v3 manifest")
    return cases


def identity(case, seed):
    return {
        "dataset": case.dataset,
        "image_id": case.image_id,
        "group_id": case.group_id,
        "mask_kind": case.mask_kind,
        "replicate": case.replicate,
        "fold": case.fold,
        "seed": make_input(case, {}, seed).seed,
    }


def checked_run(run, config, cases):
    """Match the entire experiment, including the split and each individual pair."""
    info = read(run / "run.json")
    folds = list(range(data.FOLDS)) if config["mode"] == "full" else [0]
    models = {n: fingerprint(m, folds) for n, m in config["methods"].items()}
    if (
        info["manifest"] != settings()["manifest"]
        or info["config"] != config
        or info["folds"] != folds
        or info["models"] != models
    ):
        raise ValueError(f"{run.name}: incompatible manifest, experiment or adapter")
    splits = read(run / "splits.json")
    expected = {}
    calibration = {}
    for fold in folds:
        roles = runner.split(cases, config, fold)
        for role, subset in roles.items():
            if splits[str(fold)][role] != {
                "groups": sorted({c.group_id for c in subset}),
                "cases": [c.case_id for c in subset],
            }:
                raise ValueError(f"{run.name}: inconsistent {role} in fold {fold}")
        for name in models:
            state = read(run / name / str(fold) / "calibration.json")
            if (
                state["kind"] != "constant"
                or state["cases"] != len(roles["calibration"])
                or state["failed_channels"]
            ):
                raise ValueError(f"{name}: incomplete calibration for fold {fold}")
            calibration[name, fold] = digest(state)
        for case in roles["validation"]:
            expected[case.case_id] = identity(case, config["seed"])
    pairs = {key: {} for key in expected}
    for row in read(run / "results.json"):
        key, name = row["case_id"], row["method"]
        if (
            key not in expected
            or name not in models
            or name in pairs[key]
            or row["status"] != "ok"
            or row["mode"] != config["mode"]
            or row["calibration"] != "constant"
            or any(row[k] != v for k, v in expected[key].items())
            or row["calibration_id"] != calibration[name, row["fold"]]
        ):
            raise ValueError(f"{name}: invalid or duplicate pair for {key}")
        pairs[key][name] = row
    if any(pair.keys() != models.keys() for pair in pairs.values()):
        raise ValueError(f"{run.name}: incomplete paired predictions")
    return info, pairs


def mean_hash(mean):
    """Canonical little-endian Float32, with shape bound to the digest."""
    sha = hashlib.sha256(str(mean.shape).encode("ascii"))
    sha.update(mean.astype("<f4", copy=False).tobytes())
    return sha.hexdigest()


def member_record(case, run, row):
    """Verify alignment and derive the sole training target from mean on H."""
    name = row["method"]
    path = Path(name) / str(case.fold) / f"{case.case_id}.npz"
    with np.load(run / path, allow_pickle=False) as archive:
        if json.loads(str(archive["row"])) != row:
            raise ValueError(f"{name}: prediction row mismatch for {case.case_id}")
        mean = archive["mean"]
    h = case.holdout
    known = np.isfinite(case.truth)
    visible = known & ~h
    if (
        mean.dtype != np.float32
        or mean.shape != h.shape
        or not np.isfinite(mean).all()
        or not np.array_equal(mean[visible], case.truth[visible].astype(np.float32))
    ):
        raise ValueError(f"{name}: invalid prediction for {case.case_id}")
    span = float(np.ptp(case.truth[known].astype(float))) or 1.0
    error = (mean[h].astype(float) - case.truth[h]) / span
    nrmse = float(np.sqrt(np.mean(error**2)))
    if nrmse != row["nrmse"] or row["n_holdout"] != int(h.sum()):
        raise ValueError(f"{name}: mismatched training target for {case.case_id}")
    return {
        "path": str(Path(run.name) / path),
        "sha256": mean_hash(mean),
        "nrmse": nrmse,
    }


def build_bank(root, cases, common, stem):
    """Save relative file references. Never duplicate arrays or store sigma here."""
    common_cfg, stem_cfg = experiments()
    info, base = checked_run(common, common_cfg, cases)
    extra, fourier = checked_run(stem, stem_cfg, cases)
    if info["software"] != extra["software"]:
        raise ValueError("Candidate software mismatch")
    folder = root / "lookup" / "oof"
    parts = {}
    spec = settings()
    for fold in range(data.FOLDS):
        rows = {}
        for case in data.select(cases, "full", fold, "validation"):
            key = case.case_id
            members = {
                name: member_record(case, common, row)
                for name, row in base[key].items()
            }
            if case.dataset == "stem":
                axes = member_record(case, stem, fourier[key]["axes"])
                if axes["sha256"] != members["axes"]["sha256"]:
                    raise ValueError(f"Inconsistent axes reference on {key}")
                members["fourier"] = member_record(case, stem, fourier[key]["fourier"])
            if members.keys() != set(candidates(case.dataset)):
                raise ValueError(f"Incomplete candidate set on {key}")
            rows[key] = dict(
                identity(case, spec["seed"]),
                holdout_sha256=hashlib.sha256(case.holdout.tobytes()).hexdigest(),
                members=members,
            )
        target = folder / f"{fold}.json"
        save_json(target, rows)
        parts[str(fold)] = checksum(target)
        print(
            f"Fold {fold}: {len(rows)} cases, {sum(len(r['members']) for r in rows.values())} predictions"
        )
    save_json(
        folder / "index.json",
        {
            "manifest": spec["manifest"],
            "seed": spec["seed"],
            "catalog": catalog(),
            "runs": [common.name, stem.name],
            "software": info["software"],
            "parts": parts,
        },
    )


def inner_rows(root, cases, mode, fold):
    """Yield only Train labels and raw mean references for one outer rotation."""
    folder = root / "lookup" / "oof"
    index, spec = read(folder / "index.json"), settings()
    if (index["manifest"], index["seed"], index["catalog"]) != (
        spec["manifest"],
        spec["seed"],
        catalog(),
    ):
        raise ValueError("Mismatched OOF index")
    # Check group disjointness for the entire manifest. Quick selects its
    # validation images via reference-window counts, which fit never needs.
    common, _ = experiments()
    runner.split(cases, common, fold)
    train = data.select(cases, mode, fold, "train")
    for part in sorted({c.fold for c in train}):
        file = folder / f"{part}.json"
        if (
            part in {fold, (fold + 1) % data.FOLDS}
            or checksum(file) != index["parts"][str(part)]
        ):
            raise ValueError(f"Forbidden or modified OOF partition {part}")
        rows = read(file)
        for case in train:
            if case.fold != part:
                continue
            row = rows.get(case.case_id, {})
            if (
                any(row.get(k) != v for k, v in identity(case, index["seed"]).items())
                or row["holdout_sha256"]
                != hashlib.sha256(case.holdout.tobytes()).hexdigest()
                or row["members"].keys() != set(candidates(case.dataset))
            ):
                raise ValueError(f"Mismatched OOF row for {case.case_id}")
            yield case, row["members"]


def load_mean(root, member):
    """Read a verified uncalibrated prediction for one member of inner_rows."""
    with np.load(root / member["path"], allow_pickle=False) as archive:
        mean = archive["mean"]
    if mean.dtype != np.float32 or mean_hash(mean) != member["sha256"]:
        raise ValueError("Changed OOF prediction")
    return mean


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--common", type=Path, required=True)
    parser.add_argument("--fourier", type=Path, required=True)
    args = parser.parse_args()
    for path in (args.common, args.fourier):
        if path.resolve().parent != args.root.resolve():
            parser.error("Use Full runs in the specified root")
    build_bank(args.root, dataset(args.source, args.root), args.common, args.fourier)
