"""Read predictions back from local v3 trials. Runs no new model fits."""

import argparse
from collections import Counter
from pathlib import Path

import numpy as np

from research.finalists_calibration import raw_folder
from research.jan_pairs import HISTORY, MANIFEST, SEED, logged, read, validate_info
from research.jan_prove import value_hash
from research.jan_replay import Trial
from trustfill import data, runner
from trustfill.adapters import make_input
from trustfill.metrics import METRICS, evaluate
from trustfill.storage import checksum, load_prediction, save_json


def check_live(root, cases):
    live = logged(root, "panel-live-quick")
    meta = validate_info(live, "quick")
    roles = runner.split(cases, meta["config"], 0)
    counts = Counter()
    for base in HISTORY:
        trial = Trial(root, cases, base, "ar_rts")
        raw = raw_folder(live, meta, trial.name, 0)
        for role in ("calibration", "validation"):
            for c in roles[role]:
                pred, _ = load_prediction(raw / f"{c.case_id}.npz")
                _, ref, _, _ = trial.predict(c, 0, None)
                if (
                    pred.metadata["failed"]
                    or pred.metadata["probe_failures"]
                    or not np.array_equal(pred.mean, ref.mean)
                ):
                    raise ValueError(f"{c.case_id}: live predictions differ")
                counts[trial.name + "_" + role] += 1
    save_json(
        root / "checks" / "quick-combo-live.json",
        {"manifest": MANIFEST, "counts": counts, "run": checksum(live / "run.json")},
    )
    print(counts)


def read_mean(z):
    if "mean" in z:
        mean = z["mean"]
    else:
        with np.load(str(z["mean_path"]), allow_pickle=False) as raw:
            mean = raw["mean"]
    if str(z["mean_sha256"]) != value_hash(mean):
        raise ValueError("Different saved mean")
    return mean


def check_replay(root, cases, name):
    ref = read(root / "checks" / f"{name}-replay.json")
    folder = root / "replay" / ref["folder"]
    for field in ("run", "splits", "results"):
        if checksum(folder / f"{field}.json") != ref[field]:
            raise ValueError("Changed replay")
    spec = read(folder / "run.json")
    if spec["name"] != name or spec["manifest"] != MANIFEST:
        raise ValueError("Wrong method or manifest")
    splits = read(folder / "splits.json")
    folds = [read(folder / str(fold) / "fit.json") for fold in range(5)]
    for fold in range(5):
        sets = {}
        for role in ("train", "calibration", "validation"):
            expected = [
                c
                for c in data.select(cases, "full", fold, role)
                if not (name.endswith("_nostem") and c.dataset == "stem")
            ]
            if [c.case_id for c in expected] != splits[str(fold)][role]["cases"]:
                raise ValueError("Incompatible rotation")
            sets[role] = {c.group_id for c in expected}
        if sum(map(len, sets.values())) != len(set.union(*sets.values())):
            raise ValueError("Overlapping groups")
    lookup = {c.case_id: c for c in cases}
    seen = set()
    counts = Counter()
    for row in read(folder / "results.json"):
        key = (row["method"], row["case_id"])
        c = lookup[key[1]]
        if (
            key in seen
            or c.fold != row["fold"]
            or c.group_id != row["group_id"]
            or (name.endswith("_nostem") and c.dataset == "stem")
            or folds[c.fold]["calibration_id"][row["calibration"]]
            != row["calibration_id"]
        ):
            raise ValueError("Validation mismatch")
        seen.add(key)
        x = make_input(c, {}, SEED)
        with np.load(row["prediction"], allow_pickle=False) as z:
            mean = read_mean(z)
            std = z[row["std_key"]]
        if (
            not np.array_equal(mean[~x.mask], x.image[~x.mask])
            or std[~x.mask].any()
            or not np.isfinite(mean).all()
            or not np.isfinite(std).all()
            or not (std[x.mask] > 0).all()
            or mean.dtype != np.float32
            or std.dtype != np.float32
            or x.seed != row["seed"]
        ):
            raise ValueError("Measurement or uncertainty changed")
        scores = evaluate(c.truth, c.holdout, mean, std)
        if any(row[t] != scores[t] for t in METRICS):
            raise ValueError(f"{key}: score mismatch")
        counts[key[0]] += 1
    n = 3090 if name.endswith("_nostem") else 3660
    if len(counts) != len(spec["calibration"]) or set(counts.values()) != {n}:
        raise ValueError("Incomplete validation")
    save_json(
        root / "checks" / f"verified-{name}.json",
        {
            "manifest": MANIFEST,
            "counts": counts,
            "source": ref,
            "code": checksum(__file__),
        },
    )
    print(counts, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("root", type=Path)
    p.add_argument("names", nargs="+")
    a = p.parse_args()
    manifest, cases = data.load(a.source, a.root / "dataset")
    if manifest != MANIFEST or len(cases) != 3660:
        raise ValueError("Unexpected data")
    for name in a.names:
        if name == "live":
            check_live(a.root, cases)
        else:
            check_replay(a.root, cases, name)
