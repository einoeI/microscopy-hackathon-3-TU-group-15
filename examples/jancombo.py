"""Local #32 live counterpart of the two independently replayed specialists.

No memo or outer case ID is needed. The trusted runner supplies the checkpoint
for this rotation. Run the same five original members on all masks and add at
most one specialist. #93's normal removal of failed members remains in effect.
"""

import json
from pathlib import Path

import numpy as np

from examples import ar, kalman_rts, nearprobe_masks, regionprobe, regionweight
from examples import regionweight_probes as probes
from examples.equal import Candidate
from trustfill.api import DATASETS, Input, Prediction, Reconstructor


def safe_rts(x: Input) -> Prediction:
    # If zero vertical variance produces 0/0, let the existing panel exclude
    # this member. Do not silently generate an arbitrary variance floor.
    with np.errstate(divide="raise", invalid="raise", over="raise"):
        return kalman_rts.predict(x)


def build(config: dict) -> Reconstructor:
    model = json.loads(Path(config["checkpoint"]).read_text())
    regionweight.validate(model)
    if model["choice"] != {"rule": "self", "level": 3, "ridge": 0.02} or any(
        "gmrf_aniso" not in p for p in model["panels"].values()
    ):
        raise ValueError("Expected the frozen self panel")
    selection = model["selection"]
    if (
        selection["method"] != "ar"
        or selection["role"] != "train"
        or selection["mask_kind"] != "cutoff"
        or selection["manifest"] != config["manifest"]
        or set(selection["by_dataset"]) != set(DATASETS)
    ):
        raise ValueError("Missing or incompatible AR Train selection")
    checks = config["checks"]
    if checks not in (2, 4):
        raise ValueError("Expected two or four probes")
    common = probes.candidates(config["candidates"])
    additions = {
        "cutoff": (
            "ar",
            Candidate(
                ar.predict,
                {"by_dataset": selection["by_dataset"]},
                tuple(DATASETS),
                ("cutoff",),
            ),
        ),
        "scan_lines": (
            "kalman_rts",
            Candidate(
                safe_rts,
                {"grid": "coarse", "phi": 1.0, "smooth": True},
                tuple(DATASETS),
                ("scan_lines",),
            ),
        ),
    }

    def predict(x: Input) -> Prediction:
        members = {n: common[n] for n in model["panels"][x.dataset]}
        if x.mask_kind in additions:
            name, member = additions[x.mask_kind]
            members[name] = member
        masks = nearprobe_masks.random_masks(x, checks)
        inputs = regionprobe.live(x, members, masks)
        # Uniform priors are placeholders for the shape of the fixed self rule.
        uniform = [1 / len(members)] * len(members)
        cell = {"cell": uniform, "regions": [uniform] * 3}
        return regionprobe.mix(x, list(members), cell, 3, masks, inputs)

    return predict
