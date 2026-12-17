"""Issue 42. A visible-only warm start for Philipp's conditional STEM sampler."""

from time import perf_counter

import numpy as np
import torch

from examples import fourier, harmonic
from trustfill.api import Input, Prediction
from trustfill.reference import axes

FILLS = {"fourier": fourier.predict, "axes": axes, "harmonic": harmonic.predict}


@torch.no_grad()
def reverse(network, schedule, condition, mask, noise, fill, start, steps):
    """DDIM with a noised estimate on the missing pixels and v-prediction."""
    times = torch.linspace(start, 0, steps + 1, device=noise.device)
    a, s = schedule(times)
    state = noise if fill is None else a[0] * fill + s[0] * noise
    current = torch.where(mask, state, condition)
    inputs = (condition.expand_as(noise), mask.float().expand_as(noise))
    for k in range(steps):
        v = network(torch.stack((current, *inputs), dim=1), times[k].expand(len(noise)))
        clean = a[k] * current - s[k] * v
        eps = s[k] * current + a[k] * v
        current = torch.where(mask, a[k + 1] * clean + s[k + 1] * eps, condition)
    return current


def build(config):
    """Use the verified dependencies from #115 and #112, never train."""
    from examples import diffusion

    device = torch.device(config["device"])
    network = diffusion.load_networks(config["checkpoint"], device)["stem"].eval()
    return sampler(network, diffusion.schedule, config)


def sampler(network, schedule, config):
    device = torch.device(config["device"])
    count, steps = config["samples"], config["sampling_steps"]
    if count < 2 or steps < 1 or not 0 < config["start_time"] < 1:
        raise ValueError("Invalid DDIM budget or start time")

    def predict(x: Input) -> Prediction:
        if x.dataset != "stem":
            raise ValueError("STEM only")
        method = x.config.get("start", config.get("start", "fourier"))
        start = 1.0 if method == "noise" else config["start_time"]
        begin = perf_counter()
        init = None if method == "noise" else FILLS[method](x)
        init_s = perf_counter() - begin
        visible = x.image[~x.mask].astype(float)
        center, scale = visible.mean(), visible.std() or 1.0
        h, w = x.mask.shape
        pad = ((0, -h % network.multiple), (0, -w % network.multiple))

        def tensor(a):
            return torch.as_tensor(np.pad(a, pad, mode="reflect"), device=device)

        masked = tensor(x.mask)
        condition = tensor(np.where(x.mask, 0.0, (x.image - center) / scale)).float()
        fill = None if init is None else tensor((init.mean - center) / scale).float()
        eps = np.random.default_rng(x.seed).standard_normal((count, *masked.shape))
        noise = torch.as_tensor(eps, device=device, dtype=torch.float32)
        result = reverse(
            network, schedule, condition, masked, noise, fill, start, steps
        )
        samples = result[:, :h, :w].double().cpu().numpy() * scale + center
        samples[:, ~x.mask] = x.image[~x.mask]
        mean = samples.mean(axis=0)
        mean[~x.mask] = x.image[~x.mask]
        metadata = dict(
            start=method,
            start_time=start,
            seed=x.seed,
            steps=steps,
            samples=count,
            init_s=init_s,
            init={} if init is None else init.metadata,
        )
        return Prediction(mean, samples.std(axis=0, ddof=1), samples, metadata)

    return predict
