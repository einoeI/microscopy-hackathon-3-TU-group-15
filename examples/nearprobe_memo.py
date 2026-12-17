"""Issue #78. Reuse the two #77 checks and memoize only new visible inputs."""

import json
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

from examples import fixedweight, nearweight
from examples import regionweight_probes as probes
from examples.nearweight_memo import Memo as Parent
from trustfill.storage import checksum


def hide(x, inner):
    if (inner & x.mask).any() or not inner.any() or (x.mask | inner).all():
        raise ValueError("A probe must be a strict subset of the measurements")
    missing = x.mask | inner
    return replace(x, image=np.where(missing, np.nan, x.image), mask=missing)


@dataclass(frozen=True)
class Probe:
    inner: np.ndarray
    values: np.ndarray
    record: dict


def fresh(child, inner, members):
    """Run each stateless member once, recording only its values on I."""
    predictions, failed, times = probes.run_members(child, members)
    if failed:
        raise ValueError(f"Incomplete #61 panel: {failed}")
    names = nearweight.panel(child)
    return Probe(
        inner,
        np.stack([predictions[n].mean[inner] for n in names]),
        {
            "input": probes.identity(child),
            "seconds": times,
            "members": {
                n: fixedweight.path_metadata(predictions[n].metadata) for n in names
            },
        },
    )


def original(x, raw):
    arrays, records = raw
    names = nearweight.panel(x)
    children, failed = probes.verify(x, arrays, records, names)
    if failed or len(children) != 2:
        raise ValueError("Expected the complete first two #61 probes")
    return [
        Probe(inner, np.stack([arrays[f"{i}_{n}"] for n in names]), records[i])
        for i, (inner, _) in enumerate(children)
    ]


def verified(child, inner, arrays, records):
    names = nearweight.panel(child)
    values = arrays["0_values"]
    if (
        len(records) != 1
        or records[0]["input"] != probes.identity(child)
        or set(records[0]["members"]) != set(names)
        or records[0]["names"] != list(names)
        or values.shape != (len(names), int(inner.sum()))
        or values.dtype != np.float32
        or not np.isfinite(values).all()
    ):
        raise ValueError("Invalid probe evidence")
    return Probe(inner, values, records[0])


class Memo:
    """All lookups use visible content, geometry and seed. No roles or scores."""

    def __init__(self, path):
        index = json.loads(Path(path).read_text())
        if checksum(index["parent"]) != index["parent_sha256"]:
            raise ValueError("Changed #77 index")
        self.parent = Parent(index["parent"])
        self.hashes = index["files"]
        self.folder = Path(path).parent / "checks"

    def extra(self, child, inner):
        sha = self.hashes[probes.identity(child)]
        return verified(child, inner, *probes.read_probes(self.folder, child, sha))

    def inputs(self, x):
        raw, means = self.parent(x)
        return original(x, raw), means
