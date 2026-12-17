"""Test each serial method as the sixth regional candidate on its own mask."""

import argparse
from copy import deepcopy
from pathlib import Path

from research.jan_setup import read
from trustfill.storage import save_json


def generate(root, kind, mode):
    config = read(root / f"panel-{kind}-{mode}.json")
    methods = config["methods"]
    target = {"axes": methods["axes"]}
    name = "ar" if kind == "cut" else "kalman_rts"
    for label in ("regionweight", "regionprobe"):
        item = deepcopy(methods[label + "_" + name])
        params = item["params"]
        params["add"] = name + "_serial"
        member = params["method"]
        if kind == "cut":
            member["predict"] = "examples.janserial_member:predict"
            item["sources"].append("examples/janserial_member.py")
        else:
            params["method"] = {
                "predict": "examples.janserial:scan",
                "params": {"mode": "serial"},
            }
        item["sources"].append("examples/janserial.py")
        item["provenance"] = (
            "Local #32 trial. Six members including the serial variant of " + name
        )
        target[label + "_" + params["add"]] = item
    return {**config, "methods": target}


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    a = p.parse_args()
    for k in ("cut", "lines"):
        for m in ("quick", "standard", "full"):
            save_json(a.root / f"joint-{k}-{m}.json", generate(a.root, k, m))
