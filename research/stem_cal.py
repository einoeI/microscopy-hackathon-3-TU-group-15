"""Calibrate only on the next fold. Frozen image-only members; no label sharing."""

import argparse
from pathlib import Path

import numpy as np

from research.stem_raw import (
    LABELS,
    MANIFEST,
    SEED,
    base_sources,
    cases_at,
    loadraw,
    read,
)
from trustfill.adapters import make_input
from trustfill.api import Prediction
from trustfill.calibration import Calibrator
from trustfill.storage import save_json


def calibrate(src, root, cases, load=loadraw, names=LABELS, tag="panel"):
    states = {}
    for fold in range(5):
        cals = {n: Calibrator("distance") for n in names}
        cal = [c for c in cases if c.fold == (fold + 1) % 5]
        assert not {c.group_id for c in cal} & {
            c.group_id for c in cases if c.fold == fold
        }
        for c in cal:
            x = make_input(c, {}, SEED)
            means, _ = load(root, c, x)
            for name in names:
                cals[name].update(
                    x,
                    Prediction(means[name]),
                    c.truth,
                    c.holdout,
                    c.image_id,
                    c.group_id,
                )
        states[fold] = {n: cal.state() for n, cal in cals.items()}
        for name, path in base_sources(src).items():
            if name in {"regionprobe", "regionweight"} and name in names:
                archive = read(path / f"{name}_report" / f"calibration-{name}.json")[
                    "folds"
                ][str(fold)]["states"]["distance"]
                a = states[fold][name]["datasets"]["stem"]
                b = archive["datasets"]["stem"]
                assert all(a[t] == b[t] for t in ("groups", "images"))
                for kind in a["masks"]:
                    s, t = [r["masks"][kind] for r in (a, b)]
                    np.testing.assert_allclose(
                        s["relative_std"], t["relative_std"], rtol=1e-12
                    )
                    for i, j in zip(
                        s["distance_bins"], t["distance_bins"], strict=True
                    ):
                        assert i["groups"] == j["groups"]
                        np.testing.assert_allclose(
                            i["relative_std"] or 0, j["relative_std"] or 0, rtol=1e-12
                        )
                states[fold][name] = archive
        print(tag, fold, len(cal), flush=True)
    save_json(root / (tag + "-states.json"), {"manifest": MANIFEST, "states": states})


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("src", type=Path)
    p.add_argument("root", type=Path)
    a = p.parse_args()
    calibrate(a.src, a.root, cases_at(a.src))
