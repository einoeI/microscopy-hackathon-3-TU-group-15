"""Atomic local artifacts. Paths and IDs are relative to the repository root."""

import ast
import hashlib
import json
import os
import platform
import subprocess
import sys
import sysconfig
import tempfile
from contextlib import contextmanager
from importlib.machinery import PathFinder
from importlib.metadata import distributions
from importlib.util import resolve_name
from pathlib import Path

import numpy as np

from .adapters import resolve
from .api import Prediction


def _json_scalar(value):
    if isinstance(value, np.bool_):
        return bool(value)
    if isinstance(value, np.integer):
        return int(value)
    if isinstance(value, np.floating):
        return float(value)
    raise TypeError(f"Object of type {type(value).__name__} is not JSON serializable")


def encode(value):
    return json.dumps(
        value,
        sort_keys=True,
        allow_nan=False,
        ensure_ascii=False,
        default=_json_scalar,
    )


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


def _local_modules(name, roots):
    """Resolve named Python files only; never import lazy dependencies or scan trees."""
    parts = name.split(".")
    search = [str(root) for root in roots]
    for i in range(1, len(parts) + 1):
        module = ".".join(parts[:i])
        spec = PathFinder.find_spec(module, search)
        if spec is None:
            return
        if spec.origin is not None:
            yield module, Path(spec.origin).resolve()
        search = spec.submodule_search_locations
        if search is None:
            return


def _adapter_sources(spec):
    name = spec.split(":")[0]
    resolve(spec)  # Validate the configured attribute, including callable instances.
    path = Path(sys.modules[name].__file__).resolve()
    root = path.parent
    for _ in name.split(".")[:-1]:
        root = root.parent
    if path.name == "__init__.py":
        root = root.parent
    stdlib = Path(sysconfig.get_path("stdlib")).resolve()
    roots = [
        p
        for p in dict.fromkeys([*(Path(p).resolve() for p in sys.path), root])
        if not p.is_relative_to(stdlib)
        and not {"site-packages", "dist-packages"}.intersection(p.parts)
    ]
    pending = [(name, path), *_local_modules(name, roots)]
    files = set()
    while pending:
        module, source = pending.pop()
        if source in files:
            continue
        files.add(source)
        if source.suffix != ".py":
            continue
        package = module if source.name == "__init__.py" else module.rpartition(".")[0]
        imports = set()
        for node in ast.walk(ast.parse(source.read_bytes(), filename=str(source))):
            if isinstance(node, ast.Import):
                imports.update(alias.name for alias in node.names)
            elif isinstance(node, ast.ImportFrom):
                base = node.module or ""
                if node.level:
                    base = resolve_name("." * node.level + base, package)
                if base:
                    imports.add(base)
                    imports.update(
                        f"{base}.{alias.name}"
                        for alias in node.names
                        if alias.name != "*"
                    )
        for dependency in sorted(imports):
            pending.extend(_local_modules(dependency, roots))
    return files


def _param_sources(value):
    """Hash explicit existing file paths, without inspecting directory contents."""
    if isinstance(value, dict):
        for item in value.values():
            yield from _param_sources(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            yield from _param_sources(item)
    elif isinstance(value, (str, os.PathLike)):
        path = Path(value)
        if isinstance(value, os.PathLike) or path.suffix or "/" in value:
            try:
                if path.is_file():
                    yield path.resolve()
            except (OSError, ValueError):
                pass  # An ordinary parameter string need not be a valid path.


def fingerprint(method, folds):
    files = [
        p
        for p in Path("trustfill").glob("*.py")
        if p.stem not in {"report", "outputs", "__main__", "pretraining"}
    ]
    for entry in ("predict", "train", "factory"):
        if entry in method:
            files.extend(_adapter_sources(method[entry]))
    files.extend(Path(s) for s in method.get("sources", []))
    files.extend(_param_sources(method.get("params", {})))
    hashes = {
        name: checksum(name) for name in sorted({os.path.relpath(f) for f in files})
    }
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
