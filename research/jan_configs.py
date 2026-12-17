"""Produce separate local comparisons. Never write into a source experiment."""

import argparse
import json
from pathlib import Path

from trustfill.storage import save_json

MANIFEST = "a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615"
TYPES = {"cut": ("ar", "damped", "dmd"), "lines": ("kalman_rts",), "gpu": ("gp",)}


def generate(root, parent, mode, kind, add=None):
    if (
        mode == "full"
        and kind == "cut"
        and (not add or not set(add).issubset({"ar", "damped"}))
    ):
        raise ValueError(
            "Full cutoff needs explicit per-fold selections from research.jan_setup"
        )
    original = json.loads((parent / "regionprobe" / f"{mode}.json").read_text())
    old = original["methods"]["regionprobe"]
    own = json.loads(Path(f"configs/jan_{kind}.json").read_text())
    cfg = {**own, "mode": mode, "methods": {"axes": own["methods"]["axes"]}}
    for count, label in ((2, "regionweight"), (4, "regionprobe")):
        for name in (None, *(add or TYPES[kind])):
            params = {**old["params"], "checks": count, "manifest": MANIFEST}
            method = {
                **old,
                "factory": "examples.janregional:build",
                "calibration": "distance",
                "params": params,
            }
            if name:
                member = own["methods"][name]
                method["sources"] = old["sources"] + [
                    f"examples/{name}.py",
                    f"configs/jan_{kind}.json",
                ]
                if name == "gp":
                    method["sources"].append("examples/janbase_core.py")
                if mode == "full" and kind == "cut":
                    method["checkpoint"] = str(
                        root / "selection" / name / "{fold}" / "model.pt"
                    )
                method["provenance"] = (
                    "Local #32 comparison. Frozen #76 self rule, supplementary offline member "
                    + name
                )
                params.update(
                    add=name,
                    method=member,
                    active=own["masks"],
                    storage=str(root / "inner"),
                )
            cfg["methods"][label + ("_" + name if name else "")] = method
    return cfg


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("parent", type=Path)
    p.add_argument(
        "mode", choices=("quick", "standard"), help="For Full use research.jan_setup"
    )
    p.add_argument("kind", choices=TYPES)
    p.add_argument("members", nargs="*")
    a = p.parse_args()
    save_json(
        a.root / f"panel-{a.kind}-{a.mode}.json",
        generate(a.root, a.parent, a.mode, a.kind, a.members),
    )
