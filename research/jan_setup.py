"""Bind Jan's selection per rotation to a new local copy of each panel.

The input selectors are the original *_select.py programs with --fold 0..4.
The original regional checkpoints and runner code stay unchanged.
"""

import argparse
import json
from collections import Counter
from pathlib import Path

from examples import regionweight
from research.jan_configs import MANIFEST, generate
from trustfill import data
from trustfill.storage import checksum, digest, save_json


def read(path):
    return json.loads(path.read_text())


def bind(root, parent, cases, name, fold):
    selection = root / "selection" / f"{name}-{fold}.json"
    s = read(selection)
    train = data.select(cases, "full", fold, "train")
    subset = [c for c in train if c.mask_kind == "cutoff"]
    images = sorted({c.image_id for c in train})
    groups = sorted({c.group_id for c in train})
    counts = Counter(c.dataset for c in subset)
    if (
        s["manifest"] != MANIFEST
        or s["fold"] != fold
        or s["role"] != "train"
        or s["mask_kind"] != "cutoff"
        or set(s["by_dataset"]) != set(counts)
        or counts != {k: v["n_cases"] for k, v in s["summary"].items()}
    ):
        raise ValueError("Selection incompatible with Train fold")
    if fold == 0:
        original = read(Path(f"configs/{name}_selection.json"))
        if original["by_dataset"] != s["by_dataset"] or original["grid"] != s["grid"]:
            raise ValueError("Train 0 did not reproduce the original choices")
    original_model = parent / "regionweight" / "full" / str(fold) / "model.pt"
    meta = read(original_model.with_name("training.json"))
    model = read(original_model)
    regionweight.validate(model)
    if (
        meta["sha256"] != checksum(original_model)
        or meta["manifest"] != MANIFEST
        or meta["outer_fold"] != fold
        or sorted(meta["train_images"]) != images
        or sorted(meta["train_groups"]) != groups
        or model["choice"] != {"rule": "self", "level": 3, "ridge": 0.02}
    ):
        raise ValueError("Unexpected panel or training scope")
    model["selection"] = dict(
        method=name,
        **{k: s[k] for k in ("manifest", "fold", "role", "mask_kind", "by_dataset")},
    )
    path = root / "selection" / name / str(fold) / "model.pt"
    save_json(path, model)
    save_json(
        path.with_name("training.json"),
        {
            "outer_fold": fold,
            "train_images": images,
            "train_groups": groups,
            "train_cases": len(subset),
            "train_ids_sha256": digest(sorted(c.case_id for c in subset)),
            "manifest": MANIFEST,
            "sha256": checksum(path),
            "parent_sha256": meta["sha256"],
            "selection_sha256": checksum(selection),
            "selector_sha256": checksum(f"examples/{name}_select.py"),
            "train_folds": sorted({c.fold for c in train}),
            "method": name,
        },
    )
    print(name, fold, len(subset), len(images), checksum(path)[:12])


def config(root, parent, kind, members):
    cfg = generate(root, parent, "full", kind, members)
    methods = cfg["methods"]
    own = read(Path(f"configs/jan_{kind}.json"))["methods"]
    # Original control means are available for both roles in their frozen runs.
    # Own regional controls are retained for direct parity checks.
    methods["harmonic"] = own["harmonic"]
    for name in members:
        if kind == "cut":
            for label in ("regionweight", "regionprobe"):
                params = methods[f"{label}_{name}"]["params"]
                # No hard-coded fold 0 parameters in the Full configuration.
                params["method"] = {"predict": own[name]["predict"]}
            methods[name] = {
                "factory": "examples.jancut:build",
                "calibration": "distance",
                "params": {"method": name, "manifest": MANIFEST},
                "checkpoint": str(root / "selection" / name / "{fold}" / "model.pt"),
                "provenance": "Per rotation, Jan grid on v3 cutoff Train only",
                "sources": [f"examples/{name}.py", f"examples/{name}_select.py"],
            }
        else:
            methods[name] = own[name + "_distance"]
    return cfg


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("root", type=Path)
    p.add_argument("parent", type=Path)
    p.add_argument("kind", choices=("cut", "lines"))
    args = p.parse_args()
    manifest, cases = data.load(args.source, args.root / "dataset")
    if manifest != MANIFEST or len(cases) != 3660:
        raise ValueError("Unexpected data")
    members = ("ar", "damped") if args.kind == "cut" else ("kalman_rts",)
    if args.kind == "cut":
        for name in members:
            for fold in range(5):
                bind(args.root, args.parent, cases, name, fold)
    result = config(args.root, args.parent, args.kind, members)
    save_json(args.root / f"panel-{args.kind}-full.json", result)
