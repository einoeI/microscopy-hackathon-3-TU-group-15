"""Use the offline memo for known inputs and the same live model for originals."""

import json
from pathlib import Path

from examples import nearprobe
from examples.regionweight_probes import identity
from trustfill.api import Input, Prediction, Reconstructor


def build(config: dict) -> Reconstructor:
    if "memo" not in config:
        return nearprobe.build(config)
    cached = nearprobe.build(config)
    index = json.loads(Path(config["memo"]).read_text())
    known = set(json.loads(Path(index["parent"]).read_text())["outer"])
    live = None

    def predict(x: Input) -> Prediction:
        nonlocal live
        # A corrupt record for a known input must fail, never silently recompute.
        if identity(x) in known:
            return cached(x)
        if live is None:
            live = nearprobe.build({k: v for k, v in config.items() if k != "memo"})
        return live(x)

    return predict
