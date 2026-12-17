"""Read-only, input-addressed #76 probes, optional #93 extension and #69 means."""

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from examples import nearprobe_masks, nearprobe_memo
from examples import regionweight_probes as probes
from research import strongweight_oof
from trustfill.storage import checksum


@dataclass(frozen=True)
class Samples:
    means: dict
    children: list
    arrays: dict
    failed: dict


def extra_checks(x):
    for inner in nearprobe_masks.random_masks(x, 4)[probes.CHECKS :]:
        yield inner, nearprobe_memo.hide(x, inner)


def assemble(x, names, means, raw, extra=None, failed=None):
    """Regenerate the child masks. Only predictions on still-visible I are read."""
    arrays, checks = raw
    children, missing = probes.verify(x, arrays, checks, names)
    if extra is not None:
        more, records = extra
        arrays = arrays.copy()
        for i, ((inner, child), record) in enumerate(
            zip(extra_checks(x), records, strict=True)
        ):
            if probes.identity(child) != record["input"]:
                raise ValueError("Different #93 probe input")
            for n in names:
                if n in record["failed"]:
                    missing[n] = record["failed"][n]
                    continue
                values = more[f"{i}_{n}"]
                if (
                    n not in record["members"]
                    or values.shape != (int(inner.sum()),)
                    or values.dtype != np.float32
                    or not np.isfinite(values).all()
                ):
                    raise ValueError("Invalid #93 probe prediction")
                arrays[f"{len(children)}_{n}"] = values
            children.append((inner, child))
    missing.update(failed or {})
    common = {n: means[n] for n in names if n not in missing}
    if not common:
        raise ValueError("No common member across checks and input")
    return Samples(common, children, arrays, missing)


def live(x, members, count):
    """No memo is needed on new inputs, including the original images."""
    raw = probes.probe(x, members)
    extra = None
    if count == 4:
        arrays, records = {}, []
        for i, (inner, child) in enumerate(extra_checks(x)):
            pp, failed, _ = probes.run_members(child, members)
            for name, p in pp.items():
                arrays[f"{i}_{name}"] = p.mean[inner]
            records.append(
                {"input": probes.identity(child), "failed": failed, "members": list(pp)}
            )
        extra = arrays, records
    outer, failed, _ = probes.run_members(x, members)
    return assemble(
        x, members, {n: p.mean for n, p in outer.items()}, raw, extra, failed
    )


class Memo:
    """The index only references frozen means and probe predictions, never losses."""

    def __init__(self, path, candidates, count):
        index = json.loads(Path(path).read_text())
        if (
            checksum(index["parent"]) != index["parent_sha256"]
            or count != index["count"]
            or (count == 4) != bool(index["extra"])
            or (count == 4 and checksum(index["extra"]) != index["extra_sha256"])
        ):
            raise ValueError("Incompatible probe sources")
        self.base = probes.Memo(index["parent"], candidates)
        self.extra = probes.Memo(index["extra"], candidates) if count == 4 else None
        self.outer = index["outer"]
        self.bank = Path(index["bank"])
        if self.outer.keys() != self.base.hashes.keys() or (
            self.extra and self.extra.hashes.keys() != self.outer.keys()
        ):
            raise ValueError("Incomplete visible input index")

    def read(self, x, names):
        key = probes.identity(x)
        means = {
            n: strongweight_oof.load_mean(self.bank, self.outer[key][n]) for n in names
        }
        return assemble(
            x, names, means, self.base(x), self.extra(x) if self.extra else None
        )
