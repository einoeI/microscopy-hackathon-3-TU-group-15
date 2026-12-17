"""Audit GP memo inputs and all independently repeated outer GP evaluations."""

import argparse
from pathlib import Path

import numpy as np

from examples import nearprobe_masks, nearprobe_memo
from examples.regionweight_probes import identity
from research.finalists_calibration import raw_folder
from research.jan_pairs import MANIFEST, SEED, logged, read, validate_info
from trustfill import data, runner
from trustfill.adapters import make_input
from trustfill.storage import checksum, digest, fingerprint, load_prediction, save_json


def review(root, cases):
    run = logged(root, "gpu.quick")
    info = validate_info(run, "quick")
    panels = logged(root, "panel-gpu-quick")
    current = validate_info(panels, "quick")
    params = current["config"]["methods"]["regionprobe_gp"]["params"]
    method = params["method"]
    code = "examples/janregional.py"
    source_hash = current["models"]["regionprobe_gp"]["files"][code]
    if (
        method != info["config"]["methods"]["gp"]
        or info["models"]["gp"] != fingerprint(method, [0])
        or params["manifest"] != MANIFEST
    ):
        raise ValueError("GP method differs")
    if checksum(code) == source_hash:
        from examples.janregional import memo_namespace

        namespace = memo_namespace(MANIFEST, "gp", method)
    elif source_hash == read(root / "versions" / "cpu-trial.json")[code]:
        namespace = digest([MANIFEST, "gp", method, info["models"]["gp"], source_hash])
    else:
        raise ValueError("GP memo version not recognized")
    folder = Path(params["storage"]) / namespace
    raw = raw_folder(run, info, "gp", 0)
    roles = runner.split(cases, info["config"], 0)
    observed = set()
    errors = []
    for c in roles["calibration"] + roles["validation"]:
        x = make_input(c, {}, SEED)
        masks = nearprobe_masks.random_masks(x, 4)
        inputs = [(x, x.mask)] + [(nearprobe_memo.hide(x, m), m) for m in masks]
        for j, (child, target) in enumerate(inputs):
            key = digest(
                [namespace, identity(child), np.packbits(target).tobytes().hex()]
            )
            if (
                key in observed
                or np.any(~child.mask & target)
                or not np.isnan(child.image[child.mask]).all()
            ):
                raise ValueError("Repeated probe or visible target")
            observed.add(key)
            with np.load(folder / f"{key}.npz", allow_pickle=False) as archive:
                a = archive["values"]
                if (
                    str(archive["key"]) != key
                    or str(archive["sha"]) != digest(a.tobytes().hex())
                    or a.shape != (int(target.sum()),)
                    or a.dtype != np.float32
                    or not np.isfinite(a).all()
                ):
                    raise ValueError("Changed GP probe")
            if j == 0:
                gp, _ = load_prediction(raw / f"{c.case_id}.npz")
                errors.append(float(np.max(np.abs(gp.mean[target] - a))))
    if len(observed) != 450 or len(errors) != 90:
        raise ValueError("Incomplete Quick")
    summary = {
        "keys": len(observed),
        "outer": len(errors),
        "exact": sum(d == 0 for d in errors),
        "max_abs": max(errors),
        "run": checksum(run / "run.json"),
        "panel": checksum(panels / "run.json"),
        "namespace": namespace,
        "manifest": MANIFEST,
    }
    save_json(root / "checks" / "gp-inputs.json", summary)
    print(summary["keys"], summary["exact"], summary["max_abs"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("root", type=Path)
    a = p.parse_args()
    manifest, cases = data.load(a.source, a.root / "dataset")
    if manifest != MANIFEST or len(cases) != 3660:
        raise ValueError("Unexpected data")
    review(a.root, cases)
