"""Convex pixel gates. No bank, case IDs, targets or fold information at inference."""

import json
from itertools import combinations
from math import log
from pathlib import Path

import numpy as np
import torch
from scipy.ndimage import distance_transform_edt
from torch import nn

from examples import equal
from trustfill.api import DATASETS, Input, Prediction, Reconstructor
from trustfill.storage import checksum, digest

NAMES = ("harmonic", "nlm", "patch", "fourier")
PAIRS = tuple(combinations(range(len(NAMES)), 2))
FEATURES = 18


def settings():
    return json.loads(Path("configs/pixel.json").read_text(encoding="utf-8"))


def names(dataset):
    if dataset not in DATASETS:
        raise ValueError(f"Unknown channel {dataset}")
    return NAMES if dataset == "stem" else NAMES[:-1]


def deterministic_cuda():
    torch.use_deterministic_algorithms(True)
    torch.backends.cudnn.benchmark = False
    torch.backends.cuda.matmul.fp32_precision = "ieee"
    torch.backends.cudnn.conv.fp32_precision = "ieee"


def network(kind):
    if kind == "point":
        layers = [nn.Conv2d(FEATURES, 24, 1), nn.SiLU()]
        width = 24
    elif kind == "cnn":
        layers = []
        width = FEATURES
        for d in (1, 2, 4, 1):
            layers.extend([nn.Conv2d(width, 32, 3, padding=d, dilation=d), nn.SiLU()])
            width = 32
    else:
        raise ValueError(f"Unknown pixel gate {kind}")
    head = nn.Conv2d(width, len(NAMES), 1)
    nn.init.zeros_(head.weight)
    nn.init.zeros_(head.bias)
    with torch.no_grad():
        head.bias[0] = log(6)
    return nn.Sequential(*layers, head)


def planes(image, mask, dataset, means):
    """The seven unexpanded input planes and the visible scale for training."""
    active = names(dataset)
    if set(means) != set(active):
        raise ValueError(f"Expected {active}, got {tuple(means)}")
    observed = image[~mask].astype(float)
    if not observed.size or not np.isfinite(observed).all():
        raise ValueError("Expected finite visible measurements")
    center, scale = observed.mean(), observed.std() or 1.0
    base = np.zeros((7, *image.shape), dtype=np.float32)
    for i, name in enumerate(active):
        mu = means[name]
        if mu.shape != image.shape or not np.isfinite(mu).all():
            raise ValueError(f"Invalid mean for {name}")
        if not np.array_equal(mu[~mask], observed.astype(np.float32)):
            raise ValueError(f"Changed observations for {name}")
        base[i] = (mu.astype(float) - center) / scale
    base[4] = mask
    base[5] = np.log1p(distance_transform_edt(mask)) / log(33)
    rows = np.arange(len(image))
    last = rows[(~mask).any(axis=1)][-1]
    base[6] = np.maximum(rows - last, 0)[:, None] / len(image)
    if not np.isfinite(base).all():
        raise ValueError("Nonfinite standardized means")
    return base, center, scale


def features(base, channels):
    """Expand only the current batch. Input is B×7×H×W, plus B channel indices."""
    z = base[:, :4]
    available = channels[:, None] == torch.arange(len(DATASETS), device=base.device)
    stem = available[:, DATASETS.index("stem")]
    active = torch.ones_like(z[:, :, 0, 0], dtype=torch.bool)
    active[:, -1] = stem
    deltas = []
    for i, j in PAIRS:
        delta = (z[:, i] - z[:, j]).abs().clamp_max(8)
        if j == 3:
            delta = torch.where(stem[:, None, None], delta, 0.0)
        deltas.append(delta)
    indicator = available[:, :, None, None].expand(-1, -1, *z.shape[-2:])
    inputs = torch.cat(
        (z.clamp(-8, 8), torch.stack(deltas, 1), base[:, 4:], indicator), dim=1
    )
    return inputs, active


def probabilities(logits, active):
    return logits.masked_fill(~active[:, :, None, None], -torch.inf).softmax(dim=1)


def weights(model, base, channels):
    inputs, active = features(base, channels)
    logits = model(inputs)
    return probabilities(logits, active), active, logits


def combine(x, means, maps):
    """Sum unbounded means in original units and keep measurements exact."""
    mu = np.stack([means[n] for n in names(x.dataset)])
    w = maps[: len(mu)].astype(float)
    w /= w.sum(axis=0, keepdims=True)
    mean = np.sum(w * mu, axis=0).astype(np.float32)
    mean[~x.mask] = x.image[~x.mask]
    return mean


@torch.inference_mode()
def mix(model, x, means, base=None):
    """Used for both the live adapter and independent replay of frozen means."""
    if base is None:
        base = planes(x.image, x.mask, x.dataset, means)[0]
    device = next(model.parameters()).device
    channels = torch.tensor([DATASETS.index(x.dataset)], device=device)
    batch = torch.as_tensor(base[None], device=device)
    w, active, logits = weights(model, batch, channels)
    valid = torch.isfinite(logits).logical_or(~active[:, :, None, None]).all()
    maps = w[0].cpu().numpy()
    route = "stem" if x.dataset == "stem" else "common"
    if not valid.item() or not np.allclose(maps.sum(axis=0), 1, atol=1e-6, rtol=0):
        maps.fill(0)
        maps[0] = 1
        route = "harmonic_fallback"
    return combine(x, means, maps), maps, route


def load_model(path, device):
    if torch.device(device).type == "cuda":
        deterministic_cuda()
    path = Path(path)
    meta = json.loads(path.with_name("training.json").read_text(encoding="utf-8"))
    if meta["sha256"] != checksum(path) or meta["config_sha256"] != digest(settings()):
        raise ValueError("Incompatible pixel checkpoint or settings")
    state = torch.load(path, map_location="cpu", weights_only=True)
    if state["names"] != NAMES or state["kind"] != meta["architecture"]:
        raise ValueError("Unexpected checkpoint architecture or member order")
    model = network(state["kind"])
    model.load_state_dict(state["state"])
    if any(not torch.isfinite(p).all() for p in model.parameters()):
        raise ValueError("Nonfinite pixel checkpoint")
    return model.eval().to(device)


def build(config: dict) -> Reconstructor:
    model = load_model(config["checkpoint"], config.get("device", "cpu"))
    candidates = equal.load_candidates(settings()["candidates"])

    def predict(x: Input) -> Prediction:
        chosen = {name: candidates[name] for name in names(x.dataset)}
        members = equal.run_candidates(chosen, x)
        means = {n: p.mean for n, p in members.items()}
        mean, maps, route = mix(model, x, means)
        return Prediction(
            mean,
            metadata={
                "route": route,
                "members": list(chosen),
                "mean_weights": maps[:, x.mask].mean(axis=1, dtype=float).tolist()
                if x.mask.any()
                else None,
                "solver_ok": members["harmonic"].metadata["solver_ok"],
                "fourier": members["fourier"].metadata["fallback"] or "lattice"
                if "fourier" in members
                else None,
            },
        )

    return predict
