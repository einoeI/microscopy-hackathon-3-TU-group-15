"""Rotation-checked local inference, using the original PR factories. No training."""

import argparse
import json
import time
from pathlib import Path

import numpy as np

from research.phil_archives import EXPECTED, PACKS
from trustfill import data
from trustfill.adapters import checked_prediction, make_input, resolve
from trustfill.storage import atomic, checksum, digest, save_json


def setup(root, name, fold):
    info = json.loads((root / "verified.json").read_text())
    assert info["manifest"] == EXPECTED and info["seed"] == 152026
    packed = info["checkpoints"][name]
    method = PACKS[name]
    assert packed["method"] == method
    sha = packed["folds"][str(fold)]["checkpoint"]
    ckpt = root / "checkpoints" / method / str(fold) / "model.pt"
    cfg = json.loads(Path("configs", method.split("_")[0] + ".json").read_text())[
        "methods"
    ][method]
    params = {**cfg["params"], "checkpoint": str(ckpt)}
    token = digest(
        [
            EXPECTED,
            152026,
            method,
            fold,
            sha,
            cfg["params"],
            checksum(root / "sources.json"),
        ]
    )
    return cfg, params, token, sha


def target(root, name, fold, c):
    return root / "raw" / name / str(fold) / (c.case_id + ".npz")


def forecast(cases, root, name, scope):
    import torch

    start = time.monotonic()
    torch.cuda.reset_peak_memory_stats()
    total = 0
    count = 0
    duration = 0
    for fold in range(1 if scope == "quick" else 5):
        cfg, params, token, sha = setup(root, name, fold)
        jobs = [
            (role, c)
            for role in ("validation", "calibration")
            for c in data.select(
                cases, "quick" if scope == "quick" else "full", fold, role
            )
            if (scope != "stem" or c.dataset == "stem")
            and (scope != "cuts" or (c.dataset == "stem" and c.mask_kind == "cutoff"))
            and (scope != "lakes" or (c.dataset == "stem" and c.mask_kind == "lakes"))
        ]
        predict = None
        for role, c in jobs:
            dest = target(root, name, fold, c)
            total += 1
            if dest.exists():
                with np.load(dest, allow_pickle=False) as z:
                    assert (
                        str(z["token"]) == token
                        and str(z["case_id"]) == c.case_id
                        and str(z["role"]) == role
                    )
                continue
            if predict is None:
                assert checksum(Path(params["checkpoint"])) == sha
                predict = resolve(cfg["factory"])(params)
            x = make_input(c, params, 152026)
            assert np.isnan(x.image[x.mask]).all()
            t = time.monotonic()
            y = checked_prediction(x, predict(x))
            seconds = time.monotonic() - t
            assert np.array_equal(y.mean[~x.mask], x.image[~x.mask])
            raw = {} if y.std_raw is None else dict(std_raw=y.std_raw[x.mask])
            with atomic(dest) as tmp:
                np.savez(
                    tmp,
                    mean=y.mean[x.mask],
                    seconds=seconds,
                    case_id=c.case_id,
                    role=role,
                    seed=x.seed,
                    token=token,
                    **raw,
                )
            count += 1
            duration += seconds
            if (
                count in (1, 5, 20)
                or count % 100 == 0
                or c.case_id == "stem/stem_0012/cutoff/2"
            ):
                print(
                    time.strftime("%T"),
                    name,
                    scope,
                    fold,
                    role,
                    c.case_id,
                    total,
                    count,
                    round(duration / count, 4),
                    round(time.monotonic() - start, 1),
                    round(torch.cuda.max_memory_reserved() / 2**20),
                    "MiB",
                    flush=True,
                )
        del predict
    desc = dict(
        total=total,
        new=count,
        inference_s=duration,
        wall_s=time.monotonic() - start,
        max_reserved_mib=torch.cuda.max_memory_reserved() / 2**20,
        manifest=EXPECTED,
    )
    save_json(root / "logs" / f"{name}-{scope}-{time.time_ns()}.json", desc)
    print(time.strftime("%T"), name, scope, desc, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("src", type=Path)
    p.add_argument("root", type=Path)
    p.add_argument("jobs", nargs="+")
    a = p.parse_args()
    manifest, cases = data.load(
        a.src / "challenge/data", a.src / "runs/issue-93/dataset"
    )
    assert manifest == EXPECTED and len(cases) == 3660
    for job in a.jobs:
        name, scope = job.split(":")
        assert scope in ("quick", "stem", "cuts", "lakes", "full")
        forecast(cases, a.root, name, scope)
