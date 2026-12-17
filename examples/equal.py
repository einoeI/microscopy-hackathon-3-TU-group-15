"""Equal-weight control and reusable execution of training-free candidates."""

import json
from copy import deepcopy
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

from trustfill.adapters import checked_prediction, resolve
from trustfill.api import Input, Prediction, Reconstructor


@dataclass(frozen=True)
class Candidate:
    predict: Reconstructor
    params: dict
    datasets: tuple[str, ...]
    masks: tuple[str, ...]


def load_candidates(paths: dict[str, str]) -> dict[str, Candidate]:
    """Resolve named methods from their trusted local experiment configs once."""
    if not isinstance(paths, dict) or len(paths) < 2:
        raise ValueError("specify at least two named candidates")
    candidates = {}
    for name, path in paths.items():
        experiment = json.loads(Path(path).read_text(encoding="utf-8"))
        method = experiment["methods"][name]
        params = method.get("params", {})
        # Never route around the runner's fold-specific checkpoint checks.
        if (
            "predict" not in method
            or {"factory", "train", "checkpoint"} & method.keys()
            or "checkpoint" in params
        ):
            raise ValueError(f"{name}: expected a training-free predict adapter")
        candidates[name] = Candidate(
            resolve(method["predict"]),
            params,
            tuple(experiment["datasets"]),
            tuple(experiment["masks"]),
        )
    return candidates


def run_candidates(candidates: dict[str, Candidate], x: Input) -> dict[str, Prediction]:
    """Evaluate every member afresh on this mask, in the standalone API's units."""
    mask = x.mask.copy()
    image = np.where(mask, np.nan, x.image)
    image.flags.writeable = mask.flags.writeable = False
    predictions = {}
    for name, member in candidates.items():
        if x.dataset not in member.datasets or x.mask_kind not in member.masks:
            raise ValueError(f"{name} does not cover {x.dataset}/{x.mask_kind}")
        child = replace(x, image=image, mask=mask, config=deepcopy(member.params))
        predictions[name] = checked_prediction(child, member.predict(child))
    return predictions


def build(config: dict) -> Reconstructor:
    candidates = load_candidates(config["candidates"])

    def predict(x: Input) -> Prediction:
        predictions = run_candidates(candidates, x)
        # Match the saved Float32 member means. Calibrate only the resulting mean.
        mean = np.mean([p.mean for p in predictions.values()], axis=0, dtype=np.float64)
        return Prediction(
            mean,
            metadata={"candidates": {n: p.metadata for n, p in predictions.items()}},
        )

    return predict
