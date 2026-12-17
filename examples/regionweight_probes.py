"""Fresh masked predictions or a verified, input-addressed memo of those values."""

import hashlib
import json
from dataclasses import replace
from pathlib import Path
from time import perf_counter

import numpy as np

from examples import equal, finalmix_gmrf, fixedweight, selfweight
from trustfill.storage import checksum, digest, encode

CHECKS = 2


def candidates(paths):
    members = equal.load_candidates(paths)
    if "gmrf_aniso" in members:
        members["gmrf_aniso"] = replace(
            members["gmrf_aniso"], predict=finalmix_gmrf.predict
        )
    return members


def probe_inputs(x):
    """I is drawn from V. Neither the old nor the new gaps enter the child."""
    for inner in selfweight.inner_masks(x, CHECKS):
        mask = x.mask | inner
        yield inner, replace(x, image=np.where(mask, np.nan, x.image), mask=mask)


def run_members(x, members):
    """Remove a failed member only for this input. Never turn OOM into a fallback."""
    predictions, failed, seconds = {}, {}, {}
    for name, member in members.items():
        start = perf_counter()
        try:
            predictions.update(equal.run_candidates({name: member}, x))
        except (
            ValueError,
            RuntimeError,
            ArithmeticError,
            np.linalg.LinAlgError,
        ) as exc:
            failed[name] = type(exc).__name__
        seconds[name] = perf_counter() - start
    if not predictions:
        raise ValueError(f"No usable members: {failed}")
    return predictions, failed, seconds


def identity(x):
    """No ID, fold, role, original gap or label is used for lookup."""
    h = hashlib.sha256(
        encode(
            [x.dataset, x.mask_kind, x.seed, x.image.shape, x.image.dtype.str]
        ).encode()
    )
    h.update(x.mask.tobytes())
    h.update(x.image[~x.mask].tobytes())
    return h.hexdigest()


def probe(x, members):
    """S2 excluded L6. Only the predictions on I are needed for L1 and L3."""
    arrays, checks = {}, []
    for i, (inner, child) in enumerate(probe_inputs(x)):
        pp, failed, times = run_members(child, members)
        for n, p in pp.items():
            arrays[f"{i}_{n}"] = p.mean[inner]
        checks.append(
            {
                "input": identity(child),
                "failed": failed,
                "seconds": times,
                "members": {
                    n: fixedweight.path_metadata(p.metadata) for n, p in pp.items()
                },
            }
        )
    return arrays, checks


def read_probes(folder, x, expected_sha):
    key = identity(x)
    path = folder / f"{key}.npz"
    if checksum(path) != expected_sha:
        raise ValueError("Changed probe cache")
    with np.load(path, allow_pickle=False) as archive:
        if str(archive["key"]) != key:
            raise ValueError("Different visible input")
        checks = json.loads(str(archive["checks"]))
        arrays = {k: archive[k] for k in archive.files if k[0].isdigit()}
    return arrays, checks


def verify(x, arrays, checks, names):
    children = list(probe_inputs(x))
    if len(children) != len(checks):
        raise ValueError("Different probe count")
    failed = {}
    for i, ((inner, child), record) in enumerate(zip(children, checks, strict=True)):
        if record["input"] != identity(child):
            raise ValueError("Probe input mismatch")
        for n in names:
            if n in record["failed"]:
                failed[n] = record["failed"][n]
                continue
            values = arrays[f"{i}_{n}"]
            if (
                n not in record["members"]
                or values.shape != (int(inner.sum()),)
                or values.dtype != np.float32
                or not np.isfinite(values).all()
            ):
                raise ValueError("Invalid probe prediction")
    return children, failed


class Memo:
    """Optional offline memo. The same adapter runs live without any bank."""

    def __init__(self, path, candidates):
        self.path = Path(path)
        index = json.loads(self.path.read_text())
        if index["params"] != digest(candidates):
            raise ValueError("Probe parameters do not match")
        self.hashes = index["files"]

    def __call__(self, x):
        return read_probes(self.path.parent, x, self.hashes[identity(x)])
