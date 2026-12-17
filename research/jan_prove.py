"""Reproduce the two frozen self panels without learned weights or outer labels.

Require bitwise equality to each old Validation prediction as well as both raw
copies (one Calibration, one Validation). The resulting index has no scores.
"""

import argparse
import hashlib
import time
from pathlib import Path

import numpy as np

from examples import nearprobe_masks, regionprobe, regionweight
from examples.regionweight_probes import identity
from research.finalists_calibration import raw_folder
from research.jan_pairs import HISTORY, MANIFEST, SEED, parent, read, validate_info
from trustfill import data
from trustfill.adapters import checked_prediction, make_input
from trustfill.storage import checksum, save_json


def value_hash(mean):
    return hashlib.sha256(mean.tobytes()).hexdigest()


def fixed_members(dataset):
    return sorted(
        [
            "harmonic",
            "gmrf_aniso",
            "nlm",
            "wavelet",
            "fourier" if dataset == "stem" else "patch",
        ]
    )


def prove(root, cases):
    start = time.perf_counter()
    dirs, caches, sources = {}, {}, {}
    for name in HISTORY:
        path = parent(root, name, "full")
        info = validate_info(path, "full")
        sources[name] = checksum(path / "run.json")
        dirs[name] = path / name
        caches[name] = [raw_folder(path, info, name, f) for f in range(5)]
        spec = info["config"]["methods"][name]
        for fold in range(5):
            model = Path(spec["checkpoint"].format(fold=fold))
            p = read(model)
            regionweight.validate(p)
            if (
                checksum(model) != info["models"][name]["checkpoints"][str(model)]
                or p["choice"] != {"rule": "self", "level": 3, "ridge": 0.02}
                or any(v != fixed_members(d) for d, v in p["panels"].items())
            ):
                raise ValueError(f"{name} {fold}: fold-dependent membership or policy")
        if name == "regionprobe":
            params = spec["params"]
            memo = regionprobe.Memo(params["memo"], params["candidates"])
    verified = {}
    for i, c in enumerate(cases, 1):
        x = make_input(c, {}, SEED)
        key = identity(x)
        if key in verified:
            raise ValueError("Repeated input")
        panel = fixed_members(x.dataset)
        inputs = memo.inputs(x, panel, 4)
        masks = nearprobe_masks.random_masks(x, 4)
        entry = {}
        for count, name in [(2, "regionweight"), (4, "regionprobe")]:
            subset = (*inputs[:3], inputs[3][:count])
            pred = regionprobe.mix(
                x, panel, {"cell": [0.2] * 5}, 3, masks[:count], subset
            )
            if pred.metadata["names"] != panel or pred.metadata["checks"] != count:
                raise ValueError("Missing or unexpected member")
            out = checked_prediction(x, pred).mean
            for folder in (
                dirs[name] / str(c.fold),
                caches[name][c.fold],
                caches[name][(c.fold - 1) % 5],
            ):
                with np.load(
                    folder / f"{c.case_id}.npz", allow_pickle=False
                ) as archive:
                    original = archive["mean"]
                if original.dtype != np.float32 or not np.array_equal(original, out):
                    raise ValueError(f"Different mean in {folder} for {c.case_id}")
            entry[name] = value_hash(out)
        verified[key] = entry
        if not i % 300 or i == len(cases):
            print(i, "verified", round(time.perf_counter() - start, 1), flush=True)
    save_json(
        root / "checks" / "fixed-means.json",
        {
            "sources": sources,
            "manifest": MANIFEST,
            "means": verified,
            "seconds": time.perf_counter() - start,
            "code": checksum(__file__),
        },
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("root", type=Path)
    a = p.parse_args()
    manifest, cases = data.load(a.source, a.root / "dataset")
    if manifest != MANIFEST or len(cases) != 3660:
        raise ValueError("Unexpected data")
    prove(a.root, cases)
