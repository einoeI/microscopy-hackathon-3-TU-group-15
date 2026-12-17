"""Optional PyTorch template. Small CPU smoke test, no external training data."""

from collections.abc import Iterable
from pathlib import Path

import numpy as np
import torch
from torch import nn

from trustfill.api import Input, Prediction, TrainingExample


def _model(config):
    model = nn.Sequential(
        nn.Conv2d(2, 8, 3, padding=1), nn.ReLU(), nn.Conv2d(8, 1, 3, padding=1)
    )
    if "checkpoint" in config:
        model.load_state_dict(
            torch.load(config["checkpoint"], map_location="cpu", weights_only=True)
        )
    return model.to(config.get("device", "cpu"))


def _features(x, device):
    observed = x.image[~x.mask].astype(float)
    center, scale = observed.mean(), observed.std() or 1.0
    z = np.where(x.mask, 0, (x.image - center) / scale)
    features = np.stack((z, ~x.mask)).astype(np.float32)
    return torch.as_tensor(features, device=device)[None], center, scale


def train(
    examples: Iterable[TrainingExample], config: dict, seed: int, destination: Path
) -> None:
    """Fit on Challenge Train only. An optional initial checkpoint enables fine-tuning."""
    torch.manual_seed(seed)
    model = _model(config).train()
    device = next(model.parameters()).device
    optimizer = torch.optim.Adam(model.parameters(), lr=config.get("lr", 0.001))
    for step, example in enumerate(examples):
        if step >= config.get("steps", 4):
            break
        features, center, scale = _features(example.x, device)
        h = example.holdout
        target = torch.tensor(
            (example.target[h] - center) / scale, dtype=torch.float32, device=device
        )
        output = model(features)[0, 0][torch.as_tensor(h, device=device)]
        optimizer.zero_grad()
        nn.functional.mse_loss(output, target).backward()
        optimizer.step()
    torch.save(model.state_dict(), destination)


def build(config: dict):
    """Called once per rotation on first cache miss. Always return CPU arrays."""
    model = _model(config).eval()
    device = next(model.parameters()).device

    @torch.inference_mode()
    def predict(x: Input) -> Prediction:
        features, center, scale = _features(x, device)
        mu = model(features)[0, 0].cpu().numpy()
        return Prediction(mu * scale + center, metadata={"device": str(device)})

    return predict
