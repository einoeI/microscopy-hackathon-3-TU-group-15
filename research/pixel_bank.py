"""Read the frozen #61 prediction index without giving the gates any scores."""

import importlib.util
import json
import shutil
from pathlib import Path

import numpy as np

from examples import equal, harmonic, pixel
from research import lookup_oof as oof
from trustfill import data
from trustfill.adapters import resolve
from trustfill.storage import atomic, checksum, fingerprint


def catalog():
    """Bind the untrained means to the local, pinned inference functions."""
    catalog = oof.catalog()
    settings = pixel.settings()
    method = oof.read("configs/harmonic.json")["methods"]["harmonic_constant"]
    catalog["harmonic"] = {
        "commit": settings["harmonic_commit"],
        "method": method,
        "model": fingerprint(method, range(data.FOLDS)),
    }
    adapters = equal.load_candidates(settings["candidates"])
    if (
        set(adapters) != set(pixel.NAMES)
        or adapters["harmonic"].predict is not harmonic.predict
        or method
        != {
            "predict": "examples.harmonic:predict",
            "params": {"max_residual": 1e-6},
            "calibration": "constant",
        }
        or any(
            member.predict is not resolve(catalog[name]["method"]["predict"])
            or member.params != catalog[name]["method"].get("params", {})
            for name, member in adapters.items()
        )
    ):
        raise ValueError("Incompatible frozen candidate definitions")
    return catalog


def checked_mean(path, expected, with_metadata=False):
    """The training branch never deserializes row, std or metadata."""
    if not with_metadata:
        return oof.load_mean(path.parent, {"path": path.name, "sha256": expected})
    with np.load(path, allow_pickle=False) as archive:
        mean = archive["mean"]
        if mean.dtype != np.float32 or oof.mean_hash(mean) != expected:
            raise ValueError(f"{path.name}: changed OOF mean")
        return mean, json.loads(str(archive["metadata"])), float(archive["inference_s"])


def reader(root):
    """Use #61's exact reader from the run directory, without merging its branch."""
    path = root / "pixel" / "strongweight_oof.py"
    if checksum(path) != pixel.settings()["reader_sha256"]:
        raise ValueError("Unexpected #61 reader. Extract the pinned revision.")
    spec = importlib.util.spec_from_file_location("strongweight_oof", path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def member_path(root, case, name, member):
    """Limit this experiment to the already verified live adapter runs."""
    key = "harmonic" if name == "harmonic" else "lookup"
    path = Path(member["path"])
    prefix = Path("strongweight/sources") / key
    suffix = Path(name) / str(case.fold) / f"{case.case_id}.npz"
    if (
        ".." in path.parts
        or not path.is_relative_to(prefix)
        or path.relative_to(prefix).parts[1:] != suffix.parts
        or not path.relative_to(prefix).parts[0].startswith("full-")
    ):
        raise ValueError(f"{name} belongs to another case or run")
    return root / path


class Partition:
    """No off-role cases or candidate scores survive this projection."""

    def __init__(self, base, rows, role):
        self.role = role
        self.files = {}
        for case, members in rows:
            names = pixel.names(case.dataset)
            if role != "train":
                names = (*names, "axes", "patch_smooth")
            self.files[case.case_id] = {
                n: (member_path(base, case, n, members[n]), members[n]["sha256"])
                for n in names
            }

    def means(self, case):
        if self.role != "train":
            raise ValueError("Expected Train partition")
        return {
            n: checked_mean(path, sha)
            for n, (path, sha) in self.files[case.case_id].items()
        }

    def read(self, case):
        if self.role == "train":
            raise ValueError("Expected evaluation partition")
        means, metadata, seconds = {}, {}, {}
        for n, (path, sha) in self.files[case.case_id].items():
            means[n], metadata[n], seconds[n] = checked_mean(path, sha, True)
        return means, metadata, seconds


class Bank:
    def __init__(self, root, index, cases):
        self.reader = reader(root)
        self.index = index
        self.base = index.parents[2]
        self.cases = cases
        if (
            index != self.base / self.reader.FOLDER / "index.json"
            or root.resolve().is_relative_to(self.base.resolve())
        ):
            raise ValueError("Expected a separate, read-only #61 index")
        state = self.reader.read_index(self.base)
        if any(state["catalog"][n] != item for n, item in catalog().items()):
            raise ValueError("Unmatched frozen candidate")
        self.sha256 = checksum(index)
        snapshot = root / "pixel" / "index.json"
        if not snapshot.exists():
            with atomic(snapshot) as tmp:
                shutil.copyfile(index, tmp)
        if checksum(snapshot) != self.sha256:
            raise ValueError("Changed #61 index")

    def partition(self, mode, fold, role):
        if checksum(self.index) != self.sha256:
            raise ValueError("Changed #61 index")
        args = self.base, self.cases, mode, fold
        rows = (
            self.reader.inner_rows(*args)
            if role == "train"
            else self.reader.evaluation_rows(*args, role)
        )
        result = Partition(self.base, rows, role)
        expected = data.select(self.cases, mode, fold, role)
        if set(result.files) != {c.case_id for c in expected}:
            raise ValueError(f"Incomplete {role} partition")
        return result
