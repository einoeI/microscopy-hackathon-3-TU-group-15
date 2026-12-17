"""Verify downloaded local fine-tuned models and v3 training partitions."""

import argparse
import hashlib
import json
import os
import tarfile
from pathlib import Path

from trustfill import data
from trustfill.storage import atomic, checksum, save_json

EXPECTED = "a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615"
PACKS = {"lama": "lama_s4000", "unet": "resunet_s1000", "diffusion": "diffusion_s5000"}


def extract(src, root, folder):
    manifest, cases = data.load(src / "challenge/data", src / "runs/issue-93/dataset")
    assert manifest == EXPECTED and len(cases) == 3660
    verified = {}
    for name, method in PACKS.items():
        path = folder / (name + ".tar")
        total = hashlib.sha256()
        with path.open("rb") as f:
            for part in iter(lambda: f.read(2**20), b""):
                total.update(part)
        print(name, total.hexdigest(), flush=True)
        record = {"archive_sha": total.hexdigest(), "method": method, "folds": {}}
        verified[name] = record
        with tarfile.open(path, "r:") as t:
            members = t.getmembers()
            allowed = {
                f"{method}/{i}/{z}"
                for i in range(5)
                for z in ("model.pt", "training.json")
            }
            if (
                len(members) != 10
                or {m.name for m in members} != allowed
                or any(
                    not m.isfile() or m.size <= 0 or m.size > 500_000_000
                    for m in members
                )
            ):
                raise ValueError("Unexpected archive")
            for fold in range(5):
                prefix = f"{method}/{fold}"
                meta = t.extractfile(f"{prefix}/training.json").read()
                info = json.loads(meta)
                roles = {
                    k: data.select(cases, "full", fold, k)
                    for k in ("train", "calibration", "validation")
                }
                groups = {k: {c.group_id for c in v} for k, v in roles.items()}
                assert len(set.union(*groups.values())) == sum(
                    map(len, groups.values())
                )
                ids = sorted({c.image_id for c in roles["train"]})
                if sorted(info["train_images"]) != ids or info["seed"] != 152026 + fold:
                    raise ValueError("The training record differs from v3")
                dest = root / "checkpoints" / prefix
                m = dest / "model.pt"
                if not m.exists():
                    h = hashlib.sha256()
                    with t.extractfile(f"{prefix}/model.pt") as f, atomic(m) as tmp:
                        with tmp.open("wb") as target:
                            for chunk in iter(lambda: f.read(2**20), b""):
                                h.update(chunk)
                                target.write(chunk)
                            target.flush()
                            os.fsync(target.fileno())
                        if h.hexdigest() != info["sha256"]:
                            raise ValueError("Invalid checkpoint")
                if checksum(m) != info["sha256"]:
                    raise ValueError("Invalid extracted checkpoint")
                tr = dest / "training.json"
                if not tr.exists():
                    with tr.open("xb") as f:
                        f.write(meta)
                if tr.read_bytes() != meta:
                    raise ValueError("Training file mismatch")
                record["folds"][fold] = {
                    "checkpoint": info["sha256"],
                    "training": checksum(tr),
                    "train_images": len(ids),
                    "train_groups": len(groups["train"]),
                }
                print(method, fold, len(ids), info["sha256"][:12], flush=True)
        with path.open("rb") as f:
            os.posix_fadvise(f.fileno(), 0, 0, os.POSIX_FADV_DONTNEED)
    save_json(
        root / "verified.json",
        {"manifest": manifest, "checkpoints": verified, "seed": 152026},
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for arg in ("src", "root", "folder"):
        p.add_argument(arg, type=Path)
    a = p.parse_args()
    extract(a.src, a.root, a.folder)
