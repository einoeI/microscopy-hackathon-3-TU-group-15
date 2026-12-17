"""Generate a local STEM panel using the verified uncalibrated GP cache."""

import argparse
from pathlib import Path

import numpy as np

from examples.regionweight_probes import identity
from research.finalists_calibration import raw_folder
from research.jan_pairs import MANIFEST, SEED, logged, read, validate_info
from research.jan_prove import value_hash
from trustfill import data, runner
from trustfill.adapters import make_input
from trustfill.storage import checksum, fingerprint, save_json


def prepare(root, cases, mode):
    source = logged(root, "gpu." + mode)
    info = validate_info(source, mode)
    dest = root / f"gp-stem-{mode}.json"
    gp_config = read(Path("configs/jan_gpu.json"))
    method = gp_config["methods"]["gp"]
    if (
        method != info["config"]["methods"]["gp"]
        or fingerprint(method, info["folds"]) != info["models"]["gp"]
    ):
        raise ValueError("Changed GP source")
    cfg = {**gp_config, "mode": mode, "datasets": ["stem"]}
    index = {}
    for fold in info["folds"]:
        cache = raw_folder(source, info, "gp", fold)
        roles = runner.split(cases, cfg, fold)
        for c in roles["calibration"] + roles["validation"]:
            x = make_input(c, {}, SEED)
            path = cache / f"{c.case_id}.npz"
            with np.load(path, allow_pickle=False) as archive:
                a = archive["mean"]
            if (
                not np.array_equal(a[~x.mask], x.image[~x.mask])
                or not np.isfinite(a).all()
            ):
                raise ValueError(c.case_id)
            key = identity(x)
            row = {"path": str(path), "sha256": value_hash(a)}
            if key in index and row != index[key]:
                raise ValueError("Fold-dependent GP source")
            index[key] = row
    save_json(
        dest,
        {"manifest": MANIFEST, "inputs": index, "run": checksum(source / "run.json")},
    )
    controls = read(Path("configs/cascade_stem.json"))["methods"]
    for name in ("lattice", "fourier"):
        cfg["methods"][name] = {**controls[name], "calibration": "distance"}
    fourier = controls["fourier"]["params"]
    cfg["methods"]["fourier_gp_half"] = {
        "factory": "examples.janlattice:half",
        "params": {"fourier": fourier, "memo": str(dest), "manifest": MANIFEST},
        "calibration": "distance",
    }
    for kind in ("distance", "scale"):
        cfg["methods"]["fourier_gp_" + kind] = {
            "predict": "examples.janlattice:residual",
            "params": {"fourier": fourier, "gp": method["params"]},
            "calibration": kind,
            "sources": ["examples/gp.py", "examples/janbase_core.py"],
        }
    save_json(root / f"lattice-{mode}.json", cfg)
    print(mode, "independent original GP inputs", len(index))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("root", type=Path)
    p.add_argument("mode", choices=("quick", "standard", "full"))
    a = p.parse_args()
    manifest, cases = data.load(a.source, a.root / "dataset")
    if manifest != MANIFEST or len(cases) != 3660:
        raise ValueError("Unexpected data")
    prepare(a.root, cases, a.mode)
