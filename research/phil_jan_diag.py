"""Janbase #116 is a provenance-flagged diagnostic. Never fit a blend with it."""

import argparse
import json
import time
from pathlib import Path

import numpy as np

from research.phil_archives import EXPECTED
from trustfill import data
from trustfill.adapters import checked_prediction, make_input, resolve
from trustfill.storage import atomic, checksum, digest


def run(src, root, scope):
    import torch

    manifest, allcases = data.load(
        src / "challenge/data", src / "runs/issue-93/dataset"
    )
    assert manifest == EXPECTED and len(allcases) == 3660
    cases = [
        c
        for c in allcases
        if c.dataset == "stem" and c.mask_kind in ("cutoff", "lakes")
    ]
    quick = {
        c.case_id
        for role in ("validation", "calibration")
        for c in data.select(cases, "quick", 0, role)
    }
    cases.sort(
        key=lambda c: (c.case_id not in quick, c.replicate, c.image_id, c.mask_kind)
    )
    spec = json.loads(Path("configs/janbase.json").read_text())["methods"][
        "janbase_v31"
    ]
    tag = digest(
        [
            EXPECTED,
            spec,
            checksum("examples/janbase.py"),
            checksum("examples/janbase_core.py"),
            152026,
        ]
    )
    predict = resolve(spec["predict"])
    torch.cuda.reset_peak_memory_stats()
    for i, c in enumerate(cases, 1):
        if (
            scope == "first"
            and i > 1
            or scope == "quick"
            and c.case_id not in quick
            or scope == "pilot"
            and c.replicate != 0
        ):
            continue
        dest = root / "diagnostic/116" / (c.case_id + ".npz")
        if dest.exists():
            with np.load(dest, allow_pickle=False) as z:
                assert str(z["token"]) == tag and str(z["case_id"]) == c.case_id
            continue
        x = make_input(c, spec["params"], 152026)
        start = time.monotonic()
        y = checked_prediction(x, predict(x))
        seconds = time.monotonic() - start
        assert np.array_equal(y.mean[~x.mask], x.image[~x.mask])
        with atomic(dest) as tmp:
            np.savez(
                tmp,
                mean=y.mean[x.mask],
                std_raw=y.std_raw[x.mask],
                case_id=c.case_id,
                token=tag,
                seed=x.seed,
                seconds=seconds,
                source="116-diagnostic-only",
            )
        print(
            time.strftime("%T"),
            i,
            c.case_id,
            round(seconds, 2),
            torch.cuda.max_memory_reserved() // 2**20,
            "MiB",
            flush=True,
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("src", type=Path)
    p.add_argument("root", type=Path)
    p.add_argument("scope", choices=["first", "quick", "pilot", "focus"])
    run(**vars(p.parse_args()))
