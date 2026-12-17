"""#93. Keep #76's frozen self-weighting rule and vary only the probe count."""

import json
from pathlib import Path

import numpy as np

from examples import nearprobe_masks, nearprobe_memo
from examples import regionweight as rw
from examples import regionweight_probes as probes
from research.strongweight_oof import load_mean
from trustfill.api import Input, Prediction, Reconstructor
from trustfill.storage import checksum


def live(x, members, masks):
    """Hide each I independently. Only its predictions enter the residuals."""
    arrays, records = {}, []
    for i, inner in enumerate(masks):
        child = nearprobe_memo.hide(x, inner)
        predictions, failed, _ = probes.run_members(child, members)
        for n, p in predictions.items():
            arrays[f"{i}_{n}"] = p.mean[inner]
        records.append({"input": probes.identity(child), "failed": failed})
    values, failed, _ = probes.run_members(x, members)
    return {n: p.mean for n, p in values.items()}, failed, arrays, records


class Memo:
    """Resolve only uncalibrated means from the bank, keyed by visible input."""

    def __init__(self, path, candidates):
        index = json.loads(Path(path).read_text())
        self.bank = Path(index["bank"])
        self.outer = index["outer"]
        if any(checksum(index[k]) != index[k + "_sha256"] for k in ("first", "extra")):
            raise ValueError("Changed probe index")
        self.first = probes.Memo(index["first"], candidates)
        self.extra = probes.Memo(index["extra"], candidates)
        if (
            self.outer.keys() != self.first.hashes.keys()
            or self.outer.keys() != self.extra.hashes.keys()
        ):
            raise ValueError("Incomplete visible input index")

    def inputs(self, x, panel, count):
        members = self.outer[probes.identity(x)]
        means = {n: load_mean(self.bank, members[n]) for n in panel}
        arrays, records = self.first(x)
        if count == 4:
            extra, checks = self.extra(x)
            arrays.update({f"{int(k[0]) + 2}{k[1:]}": v for k, v in extra.items()})
            records.extend(checks)
        return means, {}, arrays, records


def mix(x, panel, cell, level, masks, inputs):
    """Share the exact evidence, simplex, depth and blending operations of #76."""
    outer, failed, arrays, records = inputs
    children, missing = [], {}
    for i, (inner, record) in enumerate(zip(masks, records, strict=True)):
        child = nearprobe_memo.hide(x, inner)
        if record["input"] != probes.identity(child):
            raise ValueError("Different probe geometry or visible input")
        size = int(inner.sum())
        for n in panel:
            if n not in record["failed"]:
                v = arrays[f"{i}_{n}"]
                if (
                    v.dtype != np.float32
                    or v.shape != (size,)
                    or not np.isfinite(v).all()
                ):
                    raise ValueError("Invalid probe prediction")
        children.append((inner, child))
        missing.update(record["failed"])
    names = [n for n in panel if n in outer and n not in missing]
    if not names:
        raise ValueError("No common member across checks and input")
    stats = rw.evidence(x, names, children, arrays)
    policy = {"rule": "self", "level": level, "ridge": rw.RIDGE}
    weights, routes = rw.weights_for(stats, policy, rw.restrict(cell, panel, names))
    pi = rw.membership(x.mask_kind, level, rw.depth(x, x.mask))
    mean, _ = rw.blend(x, outer, names, weights, pi)
    return Prediction(
        mean,
        metadata={
            "names": names,
            "weights": weights.tolist(),
            "routes": routes,
            "mass": pi.sum(axis=1).tolist(),
            "failed": failed,
            "probe_failures": missing,
            "checks": len(children),
            "probe_px": stats.pixels.tolist(),
            "probe_total": stats.total,
            "deepest": float(stats.maximum),
        },
    )


def build(config: dict) -> Reconstructor:
    model = json.loads(Path(config["checkpoint"]).read_text())
    rw.validate(model)
    count, level = config["checks"], config["level"]
    if (
        model["choice"]["rule"] != "self"
        or count not in (2, 4)
        or level not in (1, 3)
        or any("gmrf_aniso" not in p for p in model["panels"].values())
    ):
        raise ValueError("Expected the frozen #76 self panel, 2/4 checks and L1/L3")
    candidates = probes.candidates(config["candidates"])
    memo = Memo(config["memo"], config["candidates"]) if "memo" in config else None

    def predict(x: Input) -> Prediction:
        panel = model["panels"][x.dataset]
        masks = nearprobe_masks.random_masks(x, count)
        if memo is not None and probes.identity(x) in memo.outer:
            inputs = memo.inputs(x, panel, count)
        else:
            inputs = live(x, {n: candidates[n] for n in panel}, masks)
        return mix(
            x, panel, model["cells"][x.dataset][x.mask_kind], level, masks, inputs
        )

    return predict
