"""Image-wise selector. Inference uses only the masked input and a JSON model."""

import json
from dataclasses import replace
from pathlib import Path

import numpy as np
from scipy.ndimage import distance_transform_edt

from examples import fourier
from examples.lookup import PREDICT, candidates
from trustfill.api import DATASETS, MASKS, Input, Prediction, Reconstructor

FEATURES = (
    *MASKS,
    "visible",
    "empty_rows",
    "empty_columns",
    "log_mean_depth",
    "log_max_depth",
    "std_over_range",
    "iqr_over_range",
    "mean_minus_median_z",
    "dx1",
    "dx4",
    "noise_x",
    "dy1",
    "dy4",
    "noise_y",
    "peaks",
    "amplitude",
)


def _texture(z, visible):
    """Horizontal roughness and a robust noise proxy from complete triplets."""

    def rms(lag):
        valid = visible[:, lag:] & visible[:, :-lag]
        delta = z[:, lag:] - z[:, :-lag]
        return np.sqrt(np.mean(delta[valid] ** 2)) if valid.any() else 0.0

    valid = visible[:, :-2] & visible[:, 1:-1] & visible[:, 2:]
    noise = 0.0
    if valid.any():
        second = np.diff(z, n=2, axis=1)[valid]
        noise = np.median(np.abs(second - np.median(second))) / (0.67449 * np.sqrt(6))
    return rms(1), rms(4), noise


def _lattice(z, visible):
    """Use exactly the frozen Fourier detector, without reconstructing the gaps."""
    freq, reason = fourier._peaks(z, visible, 12)
    if reason:
        return 0, 0.0
    waves = fourier._waves(z.shape, freq)
    projections = np.einsum("ij,ijk->k", z, waves)
    return len(freq), 2 * np.max(np.abs(projections)) / visible.sum()


def features(x: Input) -> np.ndarray:
    if x.dataset not in DATASETS or x.mask_kind not in MASKS:
        raise ValueError("Unknown selector channel or mask")
    visible = ~x.mask
    observed = x.image[visible].astype(float)
    if not observed.size or not np.isfinite(observed).all():
        raise ValueError("Expected finite visible measurements")
    center, scale = observed.mean(), observed.std()
    span = np.ptp(observed) or 1.0
    q1, median, q3 = np.percentile(observed, [25, 50, 75])
    z = np.zeros(x.image.shape)
    z[visible] = (observed - center) / (scale or 1.0)
    depth = distance_transform_edt(x.mask)[x.mask]
    peaks = _lattice(z, visible) if x.dataset == "stem" and scale else (0, 0.0)
    return np.array(
        [
            *(x.mask_kind == mask for mask in MASKS),
            visible.mean(),
            x.mask.all(axis=1).mean(),
            x.mask.all(axis=0).mean(),
            np.log1p(depth.mean()) if depth.size else 0.0,
            np.log1p(depth.max(initial=0)),
            scale / span,
            (q3 - q1) / span,
            (center - median) / (scale or 1.0),
            *_texture(z, visible),
            *_texture(z.T, visible.T),
            *peaks,
        ]
    )


def estimate(regressor, values):
    """Evaluate the exported scikit-learn coefficients or bounded-depth trees."""
    if regressor["kind"] == "ridge":
        standardized = (values - regressor["mean"]) / regressor["scale"]
        return np.dot(regressor["coef"], standardized) + regressor["intercept"]
    if regressor["kind"] != "trees":
        raise ValueError("Unknown regressor")
    # sklearn rounds input to float32 before comparing with float64 cut points.
    x = values.astype(np.float32).tolist()
    leaves = []
    for node in regressor["trees"]:
        while isinstance(node, dict):
            node = node["left" if x[node["feature"]] <= node["threshold"] else "right"]
        leaves.append(node)
    return np.mean(leaves, axis=0)


def choose(model, dataset, mask, values):
    """Preserve #37 order on ties. The fallback is fitted on this split only."""
    if dataset not in DATASETS or mask not in MASKS:
        raise ValueError("Unknown selector channel or mask")
    channel = model["channels"][dataset]
    if mask in channel["fallback"]:
        result = channel["fallback"][mask]
        return {"route": result["route"], "selected": result["selected"]}
    raw = estimate(channel["regressor"], values)
    if not np.isfinite(raw).all():
        raise ValueError("Non-finite selector prediction")
    losses = dict(zip(candidates(dataset), np.maximum(raw, 0), strict=True))
    return {
        "route": channel["regressor"]["kind"],
        "selected": min(losses, key=losses.get),
        "estimates": losses,
        "clipped": bool((raw < 0).any()),
    }


def build(config: dict) -> Reconstructor:
    model = json.loads(Path(config["checkpoint"]).read_text(encoding="utf-8"))
    if model["features"] != list(FEATURES) or model["candidates"] != list(PREDICT):
        raise ValueError("Incompatible selector checkpoint")

    def predict(x: Input) -> Prediction:
        decision = choose(model, x.dataset, x.mask_kind, features(x))
        name = decision["selected"]
        if name not in candidates(x.dataset):
            raise ValueError(f"{name} cannot predict {x.dataset}")
        member = PREDICT[name](replace(x, config=model["params"][name].copy()))
        return Prediction(member.mean, metadata={**decision, "member": member.metadata})

    return predict
