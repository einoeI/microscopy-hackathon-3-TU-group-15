"""Atomic local artifacts. Paths and IDs are relative to the repository root."""

import hashlib
import inspect
import json
import os
import platform
import subprocess
import sys
import tempfile
from contextlib import contextmanager
from importlib.metadata import distributions
from pathlib import Path

import numpy as np

from .adapters import resolve
from .api import Prediction


def encode(value):
    return json.dumps(value, sort_keys=True, allow_nan=False, ensure_ascii=False)


def digest(value):
    return hashlib.sha256(encode(value).encode()).hexdigest()


def checksum(path):
    with Path(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


@contextmanager
def atomic(path):
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        dir=path.parent, delete=False, suffix=path.suffix
    ) as f:
        tmp = Path(f.name)
    try:
        yield tmp
        tmp.replace(path)
    finally:
        tmp.unlink(missing_ok=True)


def save_json(path, value):
    with atomic(path) as tmp:
        tmp.write_text(encode(value) + "\n", encoding="utf-8")


def read_json(path):
    return Path(path).read_text(encoding="utf-8")


def save_prediction(path, p, seconds, **extra):
    arrays = {k: v for k, v in vars(p).items() if v is not None and k != "metadata"}
    with atomic(path) as tmp:
        np.savez(
            tmp, **arrays, metadata=encode(p.metadata), inference_s=seconds, **extra
        )


def load_prediction(path):
    with np.load(path, allow_pickle=False) as z:
        p = Prediction(
            z["mean"],
            z.get("std_raw"),
            z.get("samples"),
            json.loads(str(z["metadata"])),
        )
        return p, float(z["inference_s"])


def environment():
    def git(*args):
        try:
            return subprocess.check_output(
                ["git", *args], stderr=subprocess.DEVNULL, text=True
            ).strip()
        except (OSError, subprocess.CalledProcessError):
            return "unknown"

    return {
        "python": sys.version,
        "platform": platform.platform(),
        "cpu": platform.processor(),
        "cores": os.cpu_count(),
        "packages": {p.name: p.version for p in distributions() if p.name},
        "commit": git("rev-parse", "HEAD"),
        "dirty": bool(git("status", "--porcelain")),
    }


def fingerprint(method, folds):
    files = [
        p
        for p in Path("trustfill").glob("*.py")
        if p.stem not in {"report", "outputs", "__main__", "pretraining"}
    ]
    for entry in ("predict", "train", "factory"):
        if entry in method:
            files.append(Path(inspect.getfile(resolve(method[entry]))))
    files.extend(Path(s) for s in method.get("sources", []))
    hashes = {os.path.relpath(f): checksum(f) for f in files}
    checkpoints = {}
    if "checkpoint" in method:
        if not method.get("provenance"):
            raise ValueError(
                "Provide checkpoint provenance (source/version and training groups)"
            )
        for fold in folds:
            path = method["checkpoint"].format(fold=fold)
            if path not in checkpoints:
                checkpoints[path] = checksum(path)
    return {"files": hashes, "checkpoints": checkpoints}
