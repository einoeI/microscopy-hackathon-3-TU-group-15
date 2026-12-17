"""Configs for the paired serial trials. Keep the two stages in one method."""

import argparse
from pathlib import Path

from research.jan_setup import read
from trustfill.storage import save_json


def generate(root, kind, mode):
    base = read(root / f"panel-{kind}-full.json")
    key = "ar" if kind == "cut" else "kalman_rts"
    methods = {n: base["methods"][n] for n in ("axes", "harmonic", key)}
    for variant in ("half", "serial"):
        if kind == "cut":
            m = {
                **methods["ar"],
                "factory": "examples.janserial:build",
                "params": {**methods["ar"]["params"], "mode": variant},
            }
        else:
            m = {
                "predict": "examples.janserial:scan",
                "params": {"mode": variant},
                "calibration": "distance",
            }
        methods[key + "_" + variant] = m
    return {**base, "methods": methods, "mode": mode}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    p = parser.parse_args()
    for stage in ("quick", "standard", "full"):
        for family in ("cut", "lines"):
            save_json(
                p.root / f"serial-{family}-{stage}.json",
                generate(p.root, family, stage),
            )
