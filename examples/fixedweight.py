"""Apply a frozen #39 simplex vector using only the current masked image."""

import json
import math
from pathlib import Path

import numpy as np

from examples import equal, lookup
from trustfill.api import DATASETS, MASKS, Input, Prediction, Reconstructor
from trustfill.storage import digest


def names(dataset, tv):
    """Use one column order throughout. The optional column is always last."""
    base = (*lookup.candidates(dataset), "harmonic", "biharmonic")
    return (*base, "tv") if tv else base


def validate(model):
    if type(model["tv"]) is not bool or model["cells"].keys() != set(DATASETS):
        raise ValueError("Invalid fixedweight model")
    for dataset, cells in model["cells"].items():
        if cells.keys() != set(MASKS):
            raise ValueError(f"Incomplete weights for {dataset}")
        for mask, cell in cells.items():
            w = cell["weights"]
            if (
                cell["route"] not in ("global", "channel", "cell", "fallback_channel")
                or w.keys() != set(names(dataset, model["tv"]))
                or any(
                    type(v) not in (int, float) or not 0 <= v <= 1 for v in w.values()
                )
                or abs(math.fsum(w.values()) - 1) > 1e-12
            ):
                raise ValueError(
                    f"Invalid simplex weights or route for {dataset}/{mask}"
                )


def path_metadata(metadata):
    """Keep fallback counts and bind large bitmaps without duplicating them."""
    result = {}
    for key, value in metadata.items():
        if key in ("fallback_packbits_hex", "fallback_bits"):
            result[key + "_sha256"] = digest(value)
        elif key not in ("solve_s", "solver_seconds", "seconds"):
            result[key] = value
    return result


def build(config: dict) -> Reconstructor:
    model = json.loads(Path(config["checkpoint"]).read_text(encoding="utf-8"))
    validate(model)
    members = equal.load_candidates(config["candidates"])

    def predict(x: Input) -> Prediction:
        cell = model["cells"][x.dataset][x.mask_kind]
        weights = cell["weights"]
        active = {
            n: members[n] for n in names(x.dataset, model["tv"]) if weights[n] > 0
        }
        predictions = equal.run_candidates(active, x)
        mean = np.zeros(x.image.shape, dtype=np.float64)
        for name, p in predictions.items():
            mean += weights[name] * p.mean.astype(np.float64)
        mean[~x.mask] = x.image[~x.mask]
        return Prediction(
            mean,
            metadata={
                "route": cell["route"],
                "weights": weights.copy(),
                "candidates": {
                    n: path_metadata(p.metadata) for n, p in predictions.items()
                },
            },
        )

    return predict
