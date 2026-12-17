"""Only fill the probes of LaMa for the remaining four STEM repetitions."""

import argparse
import time
from pathlib import Path

import numpy as np

from research.phil_archives import EXPECTED
from research.phil_inner import checks, pathof, trace
from research.phil_panel import selected
from research.phil_run import setup
from trustfill import data
from trustfill.adapters import checked_prediction, make_input, resolve
from trustfill.storage import atomic, checksum


def run(src, root):
    import torch

    manifest, allcases = data.load(
        src / "challenge/data", src / "runs/issue-93/dataset"
    )
    assert manifest == EXPECTED and len(allcases) == 3660
    torch.cuda.reset_peak_memory_stats()
    name = "lama"
    done, calculated = 0, 0
    start = time.monotonic()
    for f in range(5):
        cfg, params, token, sha = setup(root, name, f)
        assert checksum(params["checkpoint"]) == sha
        predict = None
        for role in ("validation", "calibration"):
            for c in selected(allcases, "focus", f, role):
                dest = pathof(root, name, f, c)
                x = make_input(c, {}, 152026)
                key = trace(x, name, token, role)
                done += 1
                if dest.exists():
                    with np.load(dest, allow_pickle=False) as z:
                        assert (
                            str(z["token"]) == key
                            and str(z["case_id"]) == c.case_id
                            and str(z["role"]) == role
                        )
                    continue
                assert c.replicate in range(1, 5)
                if predict is None:
                    predict = resolve(cfg["factory"])(params)
                values = {}
                for i, inner, child in checks(x):
                    pred = checked_prediction(child, predict(child))
                    assert np.array_equal(pred.mean[~child.mask], x.image[~child.mask])
                    values[f"{i}_{name}"] = pred.mean[inner]
                assert len(values) == 4
                with atomic(dest) as tmp:
                    np.savez(tmp, token=key, case_id=c.case_id, role=role, **values)
                calculated += 1
                if calculated % 20 == 0:
                    print(
                        f,
                        done,
                        calculated,
                        round(time.monotonic() - start, 1),
                        torch.cuda.max_memory_reserved() // 2**20,
                        "MiB",
                        flush=True,
                    )
        del predict
    assert done == 380
    print(
        "verified",
        done,
        "new",
        calculated,
        round(time.monotonic() - start, 1),
        flush=True,
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("src", type=Path)
    p.add_argument("root", type=Path)
    run(**vars(p.parse_args()))
