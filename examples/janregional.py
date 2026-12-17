"""Local #32 trial. Append one offline method to the self-weighted #76/#93 panel.

Frozen means for the original panel come from the verified #93 bank. A new
member must be refitted from scratch on each masked input. Its optional memo
contains only predictions for the requested pixels, keyed by input and code.
"""

import json
import platform
from dataclasses import replace
from importlib.metadata import version
from pathlib import Path

import numpy as np
from filelock import FileLock

from examples import nearprobe_masks, nearprobe_memo, regionprobe, regionweight
from examples.regionweight_probes import identity
from trustfill.adapters import checked_prediction, resolve
from trustfill.storage import atomic, checksum, digest, fingerprint


def member_values(x, target, method, predict, namespace, cache):
    """Use only the current visible input. Target is either I or the outer mask."""
    if np.any(target & ~x.mask) or not np.any(target):
        raise ValueError("Invalid prediction subset")
    key = digest([namespace, identity(x), np.packbits(target).tobytes().hex()])

    def compute():
        child = replace(x, config=method.get("params", {}).copy())
        child.image.flags.writeable = child.mask.flags.writeable = False
        return checked_prediction(child, predict(child)).mean[target]

    if cache is None:
        return compute()
    path = Path(cache) / namespace / f"{key}.npz"
    path.parent.mkdir(parents=True, exist_ok=True)
    with FileLock(str(path) + ".lock"):
        if not path.exists():
            values = compute()
            with atomic(path) as tmp:
                np.savez(
                    tmp, values=values, key=key, sha=digest(values.tobytes().hex())
                )
            return values
        with np.load(path, allow_pickle=False) as archive:
            values = archive["values"]
            if (
                str(archive["key"]) != key
                or values.dtype != np.float32
                or values.shape != (int(target.sum()),)
                or not np.isfinite(values).all()
                or str(archive["sha"]) != digest(values.tobytes().hex())
            ):
                raise ValueError("Changed member memo")
            return values


def append_member(x, masks, original, name, values):
    outer, failed, arrays, records = original
    if failed or any(record["failed"] for record in records) or name in outer:
        raise ValueError("Expected five intact, distinct original members")
    extra = {}
    for i, mask in enumerate(masks):
        child = nearprobe_memo.hide(x, mask)
        extra[f"{i}_{name}"] = values(child, mask)
    mean = x.image.astype(np.float32, copy=True)
    mean[x.mask] = values(x, x.mask)
    return {**outer, name: mean}, failed, {**arrays, **extra}, records


def memo_namespace(manifest, name, method):
    """Keep inner means isolated across numerical environments and GPU backends."""
    runtime = [platform.python_version(), np.__version__, version("scipy")]
    if name == "gp":
        import torch

        from examples.janbase_core import DEV

        runtime.extend([torch.__version__, torch.version.cuda, str(DEV)])
        if DEV.type == "cuda":
            runtime.extend(
                [torch.cuda.get_device_name(DEV), torch.cuda.get_device_capability(DEV)]
            )
    return digest(
        [manifest, name, method, fingerprint(method, [0]), checksum(__file__), runtime]
    )


def build(config):
    model = json.loads(Path(config["checkpoint"]).read_text())
    regionweight.validate(model)
    if model["choice"] != {"rule": "self", "level": 3, "ridge": 0.02}:
        raise ValueError("Expected #76 self rule")
    count = config["checks"]
    if count not in (2, 4):
        raise ValueError("Need two or four masks")
    memo = regionprobe.Memo(config["memo"], config["candidates"])
    name = config.get("add")
    if name:
        method = config["method"]
        if "selection" in model:
            if (
                model["selection"]["method"] != name.removesuffix("_serial")
                or model["selection"]["role"] != "train"
                or model["selection"]["mask_kind"] != "cutoff"
                or model["selection"]["manifest"] != config["manifest"]
            ):
                raise ValueError("Parameter set belongs to a different method")
            method = dict(
                method, params={"by_dataset": model["selection"]["by_dataset"]}
            )
        predict = resolve(method["predict"])
        namespace = memo_namespace(config["manifest"], name, method)

        def values(child, target):
            return member_values(
                child, target, method, predict, namespace, config.get("storage")
            )

    def run(x):
        panel = model["panels"][x.dataset]
        masks = nearprobe_masks.random_masks(x, count)
        inputs = memo.inputs(x, panel, count)
        if name and x.mask_kind in config["active"]:
            inputs = append_member(x, masks, inputs, name, values)
            panel = panel + [name]
        # With the fixed self rule only the dimension of this prior is used.
        cell = {"cell": [1.0 / len(panel)] * len(panel)}
        return regionprobe.mix(x, panel, cell, 3, masks, inputs)

    return run
