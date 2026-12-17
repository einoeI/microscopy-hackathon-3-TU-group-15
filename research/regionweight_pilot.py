"""#76 parity gate. Only a balanced 30-case subset of Train 0 is touched."""

import argparse
from pathlib import Path

import numpy as np

from examples import equal, regionweight_probes, strongweight
from examples import regionweight as rw
from research import finalmix_generate
from research import lookup_oof as oof
from trustfill.adapters import checked_prediction, make_input
from trustfill.storage import digest, save_json


def parity(cases, reference):
    spec = oof.settings()
    config = oof.read("configs/strongweight.json")
    info = oof.read(reference / "run.json")
    if info["manifest"] != spec["manifest"] or info["config"] != dict(
        config, mode="full"
    ):
        raise ValueError("Unexpected strongweight reference")
    params = config["methods"]["strongweight"]["params"]
    if params != {
        "panel": 3,
        "checks": regionweight_probes.CHECKS,
        "ridge": rw.RIDGE,
        "rule": "mix",
    }:
        raise ValueError("Changed strongweight parameters")
    panels = {
        stem: equal.load_candidates(strongweight.candidates(3, stem))
        for stem in (False, True)
    }
    rows = []
    for c in finalmix_generate.pilot_cases(cases):
        x = make_input(c, {}, spec["seed"])
        p = checked_prediction(x, rw.baseline(x, panels[x.dataset == "stem"]))
        path = reference / "strongweight" / str(c.fold) / f"{c.case_id}.npz"
        with np.load(path, allow_pickle=False) as archive:
            expected = archive["mean"]
        if not np.array_equal(p.mean, expected):
            raise ValueError(f"{c.case_id}: different L1 prediction")
        rows.append(c.case_id)
    return {
        "count": len(rows),
        "ids": digest(rows),
        "manifest": info["manifest"],
        "reference": reference.name,
        "bitwise_float32": True,
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("root", "source", "reference"):
        parser.add_argument("--" + key, type=Path, required=True)
    args = parser.parse_args()
    result = parity(oof.dataset(args.source, args.root), args.reference)
    save_json(args.root / "regionweight/parity.json", result)
    print(result)
