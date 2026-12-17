"""Frozen #69 mixtures and one optional projection-preserving wavelet stage."""

import hashlib
import json
import math
from dataclasses import replace
from pathlib import Path

import numpy as np

from examples import equal, finalmix_gmrf, fixedweight, wavelet
from trustfill.adapters import checked_prediction
from trustfill.api import DATASETS, MASKS, Input, Prediction, Reconstructor

STARTS = ("half", "fixedweight", "finalmix")
VARIANTS = ("finalmix", "finalmix4", "finalmix_refine")


def names(dataset, tv, cs):
    base = (*fixedweight.names(dataset, False), "wavelet", "gmrf_aniso")
    if cs and dataset == "stem":
        base += ("cs",)
    return (*base, "tv") if tv else base


def validate(model):
    """Check all cells before allowing even one prediction from a checkpoint."""
    if type(model["cs"]) is not bool or model["start"] not in STARTS:
        raise ValueError("Invalid eligibility or refine start")
    fixedweight.validate(model["fixedweight"])
    for key in ("finalmix", "finalmix4"):
        policy = model[key]
        if (
            policy["cells"].keys() != set(DATASETS)
            or type(policy["tv"]) is not bool
            or policy["tv"] != model["finalmix"]["tv"]
        ):
            raise ValueError(f"Invalid {key} model")
        for d, cells in policy["cells"].items():
            if cells.keys() != set(MASKS):
                raise ValueError(f"Missing masks for {d}")
            expected = set(names(d, policy["tv"], model["cs"]))
            if key == "finalmix4":
                subset = set(cells[MASKS[0]]["weights"])
                if not subset <= expected or not 1 <= len(subset) <= 4:
                    raise ValueError("Invalid sparse channel membership")
                expected = subset
            for mask, cell in cells.items():
                w = cell["weights"]
                if (
                    cell["route"]
                    not in ("global", "channel", "cell", "fallback_channel")
                    or w.keys() != expected
                    or any(
                        type(v) not in (int, float) or not 0 <= v <= 1
                        for v in w.values()
                    )
                    or abs(math.fsum(w.values()) - 1) > 1e-12
                ):
                    raise ValueError(f"Invalid simplex or route for {key}/{d}/{mask}")


def cell_for(model, variant, dataset, mask):
    if variant == "finalmix_refine":
        variant = model["start"]
    if variant == "half":
        partner = "fourier" if dataset == "stem" else "nlm"
        return {"route": "half", "weights": {"harmonic": 0.5, partner: 0.5}}
    return model[variant]["cells"][dataset][mask]


def active(dataset, cell):
    """Same order in training, evaluation and live prediction, including #39."""
    w = cell["weights"]
    return tuple(n for n in names(dataset, "tv" in w, "cs" in w) if w.get(n, 0) > 0)


def mix(means, dataset, cell):
    """Float32 member payloads, Float64 accumulation, Float32 stage boundary."""
    weights = cell["weights"]
    keys = active(dataset, cell)
    total = np.zeros_like(means[keys[0]], dtype=np.float64)
    for name in keys:
        total += weights[name] * means[name].astype(np.float64)
    return total.astype(np.float32)


def refine(x, mean, start, params):
    """Reuse #15's frozen rule, changing only the seed image and its label."""
    return checked_prediction(
        x, wavelet.refine(x, Prediction(mean), **dict(params, start=start))
    )


def build(config: dict) -> Reconstructor:
    model = json.loads(Path(config["checkpoint"]).read_text(encoding="utf-8"))
    validate(model)
    variant = config["variant"]
    if variant not in VARIANTS:
        raise ValueError("Unknown finalmix variant")
    members = equal.load_candidates(config["candidates"])
    members["gmrf_aniso"] = replace(
        members["gmrf_aniso"], predict=finalmix_gmrf.predict
    )

    def predict(x: Input) -> Prediction:
        cell = cell_for(model, variant, x.dataset, x.mask_kind)
        chosen = {n: members[n] for n in active(x.dataset, cell)}
        predictions = equal.run_candidates(chosen, x)
        mean = mix({n: p.mean for n, p in predictions.items()}, x.dataset, cell)
        mean[~x.mask] = x.image[~x.mask]
        meta = {
            "route": cell["route"],
            "candidates": {
                n: fixedweight.path_metadata(p.metadata) for n, p in predictions.items()
            },
        }
        if variant == "finalmix_refine":
            meta["start_sha256"] = hashlib.sha256(mean.tobytes()).hexdigest()
            p = refine(x, mean, model["start"], members["wavelet"].params)
            return Prediction(
                p.mean, metadata=dict(meta, kind="refine", stage=p.metadata)
            )
        return Prediction(mean, metadata=meta)

    return predict
