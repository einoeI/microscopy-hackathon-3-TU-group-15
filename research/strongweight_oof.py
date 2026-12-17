"""Checked references to frozen #61 means. Only inner_rows exposes Train losses."""

import argparse
import hashlib
from pathlib import Path

import numpy as np

from research import lookup_oof as oof
from trustfill import data, runner
from trustfill.storage import checksum, digest, save_json

# digest(oof.catalog() | strongweight_generate.supplement()) binds the exact
# commits, hyperparameters and file hashes. Readers need no optional adapters.
CATALOG_SHA256 = "2d06cb48556bae54098a7a465f62d1e335dcf31db64de2caa78dca25e8357ce2"
FOLDER = Path("strongweight/oof")
SOURCES = Path("strongweight/sources")
RAW = Path("strongweight/raw")
PARTS = {str(f) for f in range(data.FOLDS)}


def _split_id(cases):
    """Check all memberships without touching calibration or validation arrays."""
    return digest(sorted((c.case_id, c.group_id, c.fold) for c in cases))


def _identity(case, seed):
    return dict(
        oof.identity(case, seed),
        holdout_sha256=hashlib.sha256(case.holdout.tobytes()).hexdigest(),
    )


def _check_catalog(index):
    spec = oof.settings()
    if (
        index["manifest"] != spec["manifest"]
        or index["seed"] != spec["seed"]
        or digest(index["catalog"]) != CATALOG_SHA256
    ):
        raise ValueError("Unexpected manifest, seed or frozen candidate catalog")


def read_index(root):
    index = oof.read(Path(root) / FOLDER / "index.json")
    _check_catalog(index)
    if index["parts"].keys() != PARTS:
        raise ValueError("Incomplete partition list")
    return index


def _partition(folder, index, fold):
    file = folder / f"{fold}.json"
    if checksum(file) != index["parts"][str(fold)]:
        raise ValueError(f"Modified partition {fold}")
    return oof.read(file)


def _rows(root, cases, mode, fold, role):
    index = read_index(root)
    # Check group isolation across the whole rotation even in Quick.
    runner.split(cases, oof.experiments()[0], fold)
    if _split_id(cases) != index["split_id"]:
        raise ValueError("Different cases, groups or folds")
    selected = data.select(cases, mode, fold, role)
    for part in sorted({c.fold for c in selected}):
        if role == "train" and part in {fold, (fold + 1) % data.FOLDS}:
            raise ValueError(f"Forbidden Train partition {part}")
        rows = _partition(Path(root) / FOLDER, index, part)
        for case in selected:
            if case.fold != part:
                continue
            row = rows.get(case.case_id, {})
            names = set(index["catalog"])
            if case.dataset != "stem":
                names.remove("fourier")
            if (
                any(row.get(k) != v for k, v in _identity(case, index["seed"]).items())
                or row.get("input_sha256") != data._input_hash(case.truth, case.holdout)
                or row.get("members", {}).keys() != names
            ):
                raise ValueError(f"Unpaired prediction for {case.case_id}")
            members = row["members"]
            if role != "train":
                members = {
                    n: {"path": m["path"], "sha256": m["sha256"]}
                    for n, m in members.items()
                }
            yield case, members


def inner_rows(root, cases, mode, fold):
    """Fit on three Train partitions. No other partition is opened."""
    yield from _rows(root, cases, mode, fold, "train")


def evaluation_rows(root, cases, mode, fold, role):
    """Offline evaluator only. No member losses or calibrated std are returned."""
    if role not in ("calibration", "validation"):
        raise ValueError("Expected calibration or validation")
    yield from _rows(root, cases, mode, fold, role)


def load_mean(root, member):
    """Float32 mean, verified on every access. Never reads an archive's std."""
    path = Path(member["path"])
    if ".." in path.parts or not any(path.is_relative_to(p) for p in (RAW, SOURCES)):
        raise ValueError("Invalid prediction path")
    return oof.load_mean(Path(root), member)


def _raw_member(root, case, name, seed, origin):
    path = RAW / name / f"{case.case_id}.npz"
    with np.load(root / path, allow_pickle=False) as archive:
        if (
            str(archive["origin"]) != origin
            or str(archive["case_id"]) != case.case_id
            or str(archive["candidate"]) != name
            or int(archive["seed"]) != seed
        ):
            raise ValueError(f"{name}: wrong origin for {case.case_id}")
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
    span = np.ptp(case.truth[known].astype(float)) or 1.0
    error = (mean[h].astype(float) - case.truth[h]) / span
    return {
        "path": str(path),
        "sha256": oof.mean_hash(mean),
        "nrmse": float(np.sqrt(np.mean(error**2))),
    }


def _verified_source(root, key, bank, configs, cases, expected):
    """Rebuild the source rows against their runs, then compare to the old index."""
    # A fresh checkout can supply the original two-method harmonic Full run
    # directly. For pre-indexed runs we additionally require exact index equality.
    if key == "harmonic" and (bank / "run.json").is_file():
        index = None
        run_names, bank = [bank.name], bank.parent
    else:
        folder = bank / "lookup/oof"
        index = oof.read(folder / "index.json")
        names = {name for config in configs for name in config["methods"]}
        if (
            index["catalog"] != {n: expected["catalog"][n] for n in names}
            or any(index[k] != expected[k] for k in ("manifest", "seed", "software"))
            or index["parts"].keys() != PARTS
        ):
            raise ValueError(f"{key}: incompatible source index")
        run_names = index["runs"]

    runs = []
    for run_name, config in zip(run_names, configs, strict=True):
        run = bank / run_name
        if run.resolve().parent != bank.resolve():
            raise ValueError(f"{key}: expected a run directly under its bank")
        info, pairs = oof.checked_run(run, config, cases)
        if info["software"] != expected["software"]:
            raise ValueError(f"{key}: software mismatch")
        runs.append((run, pairs))

    prefix = SOURCES / key
    link = root / prefix
    link.parent.mkdir(parents=True, exist_ok=True)
    if not link.is_symlink() and not link.exists():
        link.symlink_to(bank.resolve(), target_is_directory=True)
    if link.resolve() != bank.resolve():
        raise ValueError(f"{key}: source changed")

    for fold in range(data.FOLDS):
        verified = {}
        for case in data.select(cases, "full", fold, "validation"):
            cid = case.case_id
            members = {}
            for run, pairs in runs:
                for name, result in pairs.get(cid, {}).items():
                    record = oof.member_record(case, run, result)
                    if name in members:
                        if members[name]["sha256"] != record["sha256"]:
                            raise ValueError(f"Different {name} on {cid}")
                    else:
                        members[name] = record
            verified[cid] = dict(_identity(case, expected["seed"]), members=members)
        if index is not None and verified != _partition(folder, index, fold):
            raise ValueError(f"{key}: predictions differ from index in fold {fold}")
        for row in verified.values():
            for record in row["members"].values():
                record["path"] = str(prefix / record["path"])
        yield verified


def build(root, cases, lookup, harmonic):
    """Only the index builder needs the fixed dependencies and all five folds."""
    from research import strongweight_generate as gen

    info = gen.provenance()
    if info != oof.read(root / RAW / "provenance.json"):
        raise ValueError("Wrong provenance for new predictions")
    origin = digest(info)
    index = dict(
        info,
        catalog=oof.catalog() | info["catalog"],
        parts={},
        split_id=_split_id(cases),
    )
    _check_catalog(index)
    common = _verified_source(root, "lookup", lookup, oof.experiments(), cases, index)
    extra = _verified_source(
        root, "harmonic", harmonic, [gen.experiment("harmonic")], cases, index
    )
    folder = root / FOLDER
    for fold, (rows, other) in enumerate(zip(common, extra, strict=True)):
        for case in data.select(cases, "full", fold, "validation"):
            row, addition = rows[case.case_id], other[case.case_id]
            row["input_sha256"] = data._input_hash(case.truth, case.holdout)
            members = row["members"]
            if members["axes"]["sha256"] != addition["members"]["axes"]["sha256"]:
                raise ValueError(f"Inconsistent axes on {case.case_id}")
            members["harmonic"] = addition["members"]["harmonic"]
            for name in gen.NEW:
                members[name] = _raw_member(root, case, name, row["seed"], origin)
        target = folder / f"{fold}.json"
        save_json(target, rows)
        index["parts"][str(fold)] = checksum(target)
        print(f"Fold {fold}: {len(rows)} cases", flush=True)
    save_json(folder / "index.json", index)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("root", "source", "lookup", "harmonic"):
        parser.add_argument("--" + arg, type=Path, required=True)
    args = parser.parse_args()
    build(args.root, oof.dataset(args.source, args.root), args.lookup, args.harmonic)
