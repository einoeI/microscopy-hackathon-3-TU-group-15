"""One frozen scalar per channel and mask, on top of the unchanged #61 adapter."""

import json
from dataclasses import replace
from hashlib import sha256
from pathlib import Path

import numpy as np

from examples import finalmix_gmrf, strongweight
from trustfill.adapters import checked_prediction
from trustfill.api import DATASETS, MASKS, Input, Prediction, Reconstructor
from trustfill.storage import checksum

SW, G = "strongweight", "gmrf_aniso"
FIT = "gmrfpair"
PARTNERS = {FIT: G, "pair_h": "harmonic", "pair_w": "wavelet", "pair_b": "biharmonic"}
FIXED = {"half": 0.5, "only_g": 1.0}
SW_PARAMS = {"rule": "mix", "panel": 3, "checks": 2, "ridge": 0.02}


def eligible(channel, mask):
    if channel not in DATASETS or mask not in MASKS:
        raise ValueError(f"Unknown cell {channel}/{mask}")
    return channel != "stem" and mask != "cutoff"


def validate(model):
    if model.keys() != PARTNERS.keys():
        raise ValueError("Missing or unexpected paired model")
    for cells in model.values():
        if cells.keys() != set(DATASETS):
            raise ValueError("Expected five channels")
        for d, row in cells.items():
            if row.keys() != set(MASKS):
                raise ValueError(f"Missing masks for {d}")
            for mask, t in row.items():
                if type(t) not in (int, float) or not 0 <= t <= 1:
                    raise ValueError("Invalid convex weight")
                if not eligible(d, mask) and t != 0:
                    raise ValueError("Weight outside the eligible cells")


def contribution(model, variant, channel, mask):
    if not eligible(channel, mask):
        return 0.0
    if variant in FIXED:
        return FIXED[variant]
    return model[variant][channel][mask]


def route(channel, mask, t):
    if not eligible(channel, mask):
        return "stem" if channel == "stem" else "cutoff"
    return "zero" if t == 0 else "one" if t == 1 else "interior"


def combine(t, get, partner=G):
    """Call only contributing members. Preserve the Float32 payload at each end."""
    if not 0 <= t <= 1:
        raise ValueError("Invalid mixing weight")
    if t == 0:
        return get(SW)
    if t == 1:
        return get(partner)
    total = (1 - t) * get(SW).astype(np.float64) + t * get(partner).astype(np.float64)
    return total.astype(np.float32)


def build(config: dict) -> Reconstructor:
    """Load a checked table once. The live path never opens the prediction bank."""
    path = Path(config["checkpoint"])
    log = json.loads(path.with_name("training.json").read_text())
    if path.name != "model.pt" or checksum(path) != log["sha256"]:
        raise ValueError("Changed gmrfpair checkpoint")
    model = json.loads(path.read_text())
    validate(model)
    settings = json.loads(Path("configs/gmrf.json").read_text())
    params = {SW: SW_PARAMS, G: settings["methods"][G]["params"]}
    adapters = {SW: strongweight.build(SW_PARAMS), G: finalmix_gmrf.predict}

    def predict(x: Input) -> Prediction:
        t = contribution(model, FIT, x.dataset, x.mask_kind)
        members = {}

        def fetch(name):
            child = replace(x, config=dict(params[name]))
            p = checked_prediction(child, adapters[name](child))
            members[name] = sha256(p.mean.tobytes()).hexdigest()
            return p.mean

        mean = combine(t, fetch)
        return Prediction(
            mean,
            metadata={
                "t": t,
                "route": route(x.dataset, x.mask_kind, t),
                "members": members,
            },
        )

    return predict
