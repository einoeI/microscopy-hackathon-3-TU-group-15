"""Use the cutoff parameters of the current Train rotation for a single method."""

import json
from dataclasses import replace
from pathlib import Path

from trustfill.adapters import resolve


def build(config):
    model = json.loads(Path(config["checkpoint"]).read_text())
    selection = model["selection"]
    name = config["method"]
    if (
        name not in ("ar", "damped")
        or name != selection["method"]
        or selection["role"] != "train"
        or selection["mask_kind"] != "cutoff"
        or selection["manifest"] != config["manifest"]
    ):
        raise ValueError("Invalid cutoff parameters")
    predict = resolve(f"examples.{name}:predict")

    def run(x):
        if x.mask_kind != "cutoff" or x.dataset not in selection["by_dataset"]:
            raise ValueError("Missing or incompatible cutoff parameters")
        return predict(replace(x, config={"by_dataset": selection["by_dataset"]}))

    return run
