"""Inner probes for a predetermined 38-case diagnostic, with held-out neural inputs."""

import argparse
import time
from pathlib import Path

import numpy as np

from examples import nearprobe_masks, nearprobe_memo, regionweight_probes
from research.phil_archives import EXPECTED
from research.phil_panel import selected
from research.phil_run import setup
from trustfill import data
from trustfill.adapters import checked_prediction, make_input, resolve
from trustfill.storage import atomic, checksum, digest


def pathof(root, name, f, c):
    return root / "inner" / name / str(f) / (c.case_id + ".npz")


def checks(x):
    for i, inner in enumerate(nearprobe_masks.random_masks(x, 4)):
        assert not np.any(inner & x.mask)
        child = nearprobe_memo.hide(x, inner)
        assert np.isnan(child.image[x.mask | inner]).all() and np.array_equal(
            child.mask, x.mask | inner
        )
        yield i, inner, child


def trace(x, name, token, role):
    return digest(
        [
            token,
            role,
            name,
            [regionweight_probes.identity(child) for i, inner, child in checks(x)],
            checksum(Path(__file__)),
        ]
    )


def run(src, root, names):
    import torch

    manifest, allcases = data.load(
        src / "challenge/data", src / "runs/issue-93/dataset"
    )
    assert manifest == EXPECTED and len(allcases) == 3660
    torch.cuda.reset_peak_memory_stats()
    for name in names:
        start = time.monotonic()
        done, count = 0, 0
        for f in range(5):
            cfg, params, token, sha = setup(root, name, f)
            assert sha == checksum(params["checkpoint"])
            predict = None
            for role in ("validation", "calibration"):
                for c in selected(allcases, "focus", f, role):
                    if c.replicate != 0:
                        continue
                    dest = pathof(root, name, f, c)
                    x = make_input(c, {}, 152026)
                    key = trace(x, name, token, role)
                    done += 1
                    if dest.exists():
                        with np.load(dest, allow_pickle=False) as z:
                            assert str(z["token"]) == key
                        continue
                    if predict is None:
                        predict = resolve(cfg["factory"])(params)
                    values = {}
                    for i, inner, child in checks(x):
                        pred = checked_prediction(child, predict(child))
                        assert np.array_equal(
                            pred.mean[~child.mask], x.image[~child.mask]
                        )
                        values[f"{i}_{name}"] = pred.mean[inner]
                    assert len(values) == 4
                    with atomic(dest) as tmp:
                        np.savez(tmp, token=key, case_id=c.case_id, role=role, **values)
                    count += 1
                    if count == 1 or count % 8 == 0:
                        print(
                            time.strftime("%T"),
                            name,
                            done,
                            count,
                            c.case_id,
                            round(time.monotonic() - start, 1),
                            torch.cuda.max_memory_reserved() // 2**20,
                            "MiB",
                            flush=True,
                        )
            del predict
        assert done == 76
        print(
            time.strftime("%T"),
            name,
            "verified",
            done,
            count,
            round(time.monotonic() - start, 1),
            flush=True,
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("src", type=Path)
    p.add_argument("root", type=Path)
    p.add_argument("names", nargs="+", choices=["unet", "lama", "diffusion"])
    run(**vars(p.parse_args()))
