"""Resumable, paired STEM pilot for #42. No training or official evaluation."""

import argparse
import json
import time
from pathlib import Path

import numpy as np
import torch

import examples
from research import fd42
from trustfill import data
from trustfill.adapters import checked_prediction, make_input
from trustfill.storage import atomic, checksum, digest, encode, save_json

CFG = json.loads(Path(__file__).with_name("fd42.json").read_text())


def verified_checkpoint(root, cases, fold):
    record = json.loads((root / "verified.json").read_text())
    spec = record["checkpoints"]["diffusion"]
    if (
        record["manifest"] != CFG["manifest"]
        or record["seed"] != CFG["seed"]
        or spec["method"] != "diffusion_s5000"
    ):
        raise ValueError("Wrong diffusion experiment")
    hashes = spec["folds"][str(fold)]
    directory = root / "checkpoints" / spec["method"] / str(fold)
    checkpoint, log = directory / "model.pt", directory / "training.json"
    if (
        checksum(checkpoint) != hashes["checkpoint"]
        or checksum(log) != hashes["training"]
    ):
        raise ValueError("Unexpected checkpoint or training record")
    info = json.loads(log.read_text())
    train = data.select(cases, "full", fold, "train")
    groups = [
        {c.group_id for c in data.select(cases, "full", fold, role)}
        for role in ("train", "calibration", "validation")
    ]
    if (
        len(set.union(*groups)) != sum(map(len, groups))
        or len(groups[0]) != hashes["train_groups"]
        or sorted(info["train_images"]) != sorted({c.image_id for c in train})
        or info["sha256"] != hashes["checkpoint"]
        or info["seed"] != CFG["seed"] + fold
    ):
        raise ValueError("Training split mismatch")
    return checkpoint, hashes


def jobs(cases, mode, fold, role):
    scope = mode if mode in ("quick", "standard") else "full"
    return [
        c
        for c in data.select(cases, scope, fold, role)
        if c.dataset == "stem"
        and c.mask_kind in CFG["masks"]
        and (mode != "pilot" or c.replicate == 0)
    ]


def read_cases(base):
    manifest, cases = data.load(base / "challenge/data", base / "runs/issue-93/dataset")
    if manifest != CFG["manifest"] or len(cases) != 3660:
        raise ValueError("Expected offline v3")
    return cases


def raw_path(root, fold, c):
    return root / "raw" / str(fold) / (c.case_id + ".npz")


def key(fold, hashes):
    return digest(
        [
            CFG,
            fold,
            hashes,
            checksum(fd42.__file__),
            checksum("examples/fourier.py"),
            checksum("examples/harmonic.py"),
            checksum("trustfill/reference.py"),
        ]
    )


def forecast(args):
    begin = time.monotonic()
    for name, sha in CFG["sources"].items():
        if checksum(args.dependencies / name) != sha:
            raise ValueError(f"Unverified dependency {name}")
    # Resolve the checked files first even once the upstream PR has landed.
    examples.__path__.insert(0, str(args.dependencies.resolve()))
    cases = read_cases(args.base)
    count = 0
    durations = []
    for fold in rotations(args.mode):
        checkpoint, hashes = verified_checkpoint(args.weights, cases, fold)
        token = key(fold, hashes)
        predict = None
        for role in ("calibration", "validation"):
            for c in jobs(cases, args.mode, fold, role):
                target = raw_path(args.out, fold, c)
                x = make_input(c, {}, CFG["seed"])
                identity = {
                    "case_id": c.case_id,
                    "role": role,
                    "seed": x.seed,
                    "token": token,
                }
                count += 1
                if target.exists():
                    with np.load(target, allow_pickle=False) as z:
                        if json.loads(str(z["identity"])) != identity:
                            raise ValueError("Stale results")
                    continue
                if predict is None:
                    predict = fd42.build(
                        dict(CFG["params"], checkpoint=str(checkpoint))
                    )
                tic = time.monotonic()
                payload, metadata = {}, {}
                # Rotate order to distribute startup and thermal effects.
                starts = CFG["starts"]
                i = x.seed % len(starts)
                for name in starts[i:] + starts[:i]:
                    inp = make_input(c, {"start": name}, CFG["seed"])
                    started = time.monotonic()
                    pred = predict(inp)
                    seconds = time.monotonic() - started
                    checked = checked_prediction(inp, pred)
                    metadata[name] = dict(pred.metadata, seconds=seconds)
                    payload[name] = checked.mean[x.mask]
                    if role == "validation":
                        payload[name + "_samples"] = checked.samples[:, x.mask]
                with atomic(target) as tmp:
                    np.savez(
                        tmp,
                        identity=encode(identity),
                        metadata=encode(metadata),
                        **payload,
                    )
                durations.append(time.monotonic() - tic)
                if len(durations) in (1, 5) or len(durations) % 10 == 0:
                    print(
                        time.strftime("%T"),
                        fold,
                        role,
                        c.case_id,
                        count,
                        round(np.mean(durations), 3),
                        "s/case",
                        round(torch.cuda.max_memory_reserved() / 2**20),
                        "MiB",
                        flush=True,
                    )
        del predict
    rec = {
        "cases": count,
        "new": len(durations),
        "wall": time.monotonic() - begin,
        "peak_mib": torch.cuda.max_memory_reserved() / 2**20,
        "config": CFG,
    }
    save_json(args.out / f"{args.mode}-{time.time_ns()}.json", rec)
    print(rec, flush=True)


def rotations(mode):
    return range(1 if mode in ("quick", "standard") else 5)


def parser():
    p = argparse.ArgumentParser()
    p.add_argument("base", type=Path)
    p.add_argument("weights", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("mode", choices=("quick", "standard", "pilot", "target"))
    return p


if __name__ == "__main__":
    p = parser()
    p.add_argument("dependencies", type=Path)
    forecast(p.parse_args())
