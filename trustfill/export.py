"""Offline-only export of one explicitly selected, evaluated model and rotation."""

import json
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from challenge.scoring_client import pack_predictions

from . import data
from .adapters import checked_array, checked_prediction, make_input, resolve
from .api import MASKS, Case
from .calibration import Calibrator
from .storage import checksum, digest, fingerprint, read_json, save_json


def export(run: Path, name: str, fold: int) -> Path:
    info = json.loads(read_json(run / "run.json"))
    config = info["config"]
    method = config["methods"][name]
    if fold not in info["folds"] or set(config["masks"]) != set(MASKS):
        raise ValueError("Select an evaluated fold and a run covering all six masks")
    if info["models"][name] != fingerprint(method, info["folds"]):
        raise ValueError("Changed model code, resources or checkpoint")
    source = Path(info["source"])
    manifest, cases = data.load(source, run.parent / "dataset")
    if manifest != info["manifest"]:
        raise ValueError("Changed dataset")
    folder = run / name / str(fold)
    params = method.get("params", {}).copy()
    if "checkpoint" in method:
        params["checkpoint"] = method["checkpoint"].format(fold=fold)
    if "train" in method:
        log = json.loads(read_json(folder / "training.json"))
        checkpoint = folder / "model.pt"
        if checksum(checkpoint) != log["sha256"]:
            raise ValueError("Changed trained checkpoint")
        params["checkpoint"] = str(checkpoint)
        folder /= log["sha256"]
    state = json.loads(read_json(folder / "calibration.json"))
    rows = [
        r
        for r in json.loads(read_json(run / "results.json"))
        if r["method"] == name and r["fold"] == fold
    ]
    expected = {
        c.case_id
        for c in data.select(
            cases,
            config["mode"] if config["mode"] != "exploratory" else "full",
            fold,
            "validation",
        )
        if c.dataset in config["datasets"]
    }
    if (
        {r["case_id"] for r in rows} != expected
        or {r["dataset"] for r in rows} != set(config["datasets"])
        or any(
            r["status"] != "ok" or r["calibration_id"] != digest(state) for r in rows
        )
    ):
        raise ValueError("Incomplete evaluation or inconsistent calibration")
    calibrator = Calibrator.from_state(state)
    predict = (
        resolve(method["factory"])(params)
        if "factory" in method
        else resolve(method["predict"])
    )
    records = {
        "manifest": manifest,
        "method": name,
        "fold": fold,
        "mode": config["mode"],
        "model": info["models"][name],
        "calibration": state,
        "images": {},
        "files": {},
    }
    if "checkpoint" in params:
        records["checkpoint_sha256"] = checksum(params["checkpoint"])
    destination = run / "exports" / name / str(fold)
    destination.parent.mkdir(exist_ok=True, parents=True)
    originals = list(data._images(source))
    with TemporaryDirectory(dir=destination.parent) as tmp:
        staged = Path(tmp) / "originals"
        staged.mkdir()
        for dataset in config["datasets"]:
            inputs, predictions, arrays = {}, {}, {}
            for img in originals:
                if img.dataset != dataset:
                    continue
                sid = img.image_id
                # No synthetic gaps and no sibling image access in the adapter.
                case = Case(
                    f"original/{dataset}/{sid}",
                    dataset,
                    sid,
                    img.group_id,
                    fold,
                    img.original_kind,
                    0,
                    0,
                    img.truth,
                    np.zeros_like(img.original_mask),
                )
                x = make_input(case, params, config["seed"])
                p = checked_prediction(x, predict(x))
                std = checked_array(calibrator.predict(x, p), x, "std", sigma=True)
                inputs[sid] = {"mask": x.mask}
                predictions[sid] = {"mean": p.mean, "std": std}
                arrays[sid + "__mean"] = p.mean
                arrays[sid + "__std"] = std
                records["images"][sid] = {
                    "seed": x.seed,
                    "mask_kind": x.mask_kind,
                    "metadata": p.metadata,
                }
            payload = pack_predictions(predictions, inputs)
            for suffix, values in [("full", arrays), ("payload", payload)]:
                path = staged / f"{dataset}-{suffix}.npz"
                np.savez_compressed(path, **values)
                records["files"][path.name] = checksum(path)
        save_json(staged / "export.json", records)
        destination.mkdir(exist_ok=True)
        target = destination / digest(records)
        if target.exists():
            if any(
                checksum(target / file) != sha for file, sha in records["files"].items()
            ):
                raise ValueError("Damaged previous export")
        else:
            staged.rename(target)
    return target
