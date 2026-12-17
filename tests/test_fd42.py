"""Sampler contract, with a CPU recording model and synthetic missing pixels."""

import math
from dataclasses import replace

import numpy as np
import pytest

from trustfill.api import Input

torch = pytest.importorskip("torch")

from research import fd42


def schedule(times):
    return torch.cos(times * math.pi / 2), torch.sin(times * math.pi / 2)


class Record:
    multiple = 8

    def __init__(self):
        self.calls = []

    def __call__(self, x, t):
        self.calls.append((x.clone(), t.clone()))
        return torch.zeros_like(x[:, 0])


def config():
    return {"start_time": 0.5, "samples": 4, "sampling_steps": 10, "device": "cpu"}


def image():
    a = np.arange(19 * 25, dtype=np.float32).reshape(19, 25)
    mask = np.zeros_like(a, dtype=bool)
    mask[6:13, 7:21] = True
    return Input(np.where(mask, np.nan, a), mask, "stem", "lakes", {}, 321)


@pytest.mark.parametrize("start", ["axes", "harmonic", "fourier", "noise"])
def test_warm_and_noise_share_random_numbers_and_measurement_condition(start):
    x = replace(image(), config={"start": start})
    net = Record()
    result = fd42.sampler(net, schedule, config())(x)
    visible = ~x.mask
    h, w = x.mask.shape
    center = x.image[visible].astype(float).mean()
    scale = x.image[visible].astype(float).std()
    expected_condition = np.where(x.mask, 0, (x.image - center) / scale)
    assert len(net.calls) == 10
    for inputs, _ in net.calls:
        current, condition, mask = inputs[:, :, :h, :w].numpy().transpose(1, 0, 2, 3)
        np.testing.assert_array_equal(mask, np.broadcast_to(x.mask, mask.shape))
        np.testing.assert_allclose(
            condition, np.broadcast_to(expected_condition, condition.shape), atol=1e-6
        )
        np.testing.assert_array_equal(current[:, visible], condition[:, visible])
    initial, t = net.calls[0]
    noise = np.random.default_rng(x.seed).standard_normal((4, 24, 32))[:, :h, :w]
    if start == "noise":
        assert t[0] == 1
        expected = noise
    else:
        assert t[0] == 0.5
        fill = fd42.FILLS[start](x).mean
        expected = (noise + (fill - center) / scale) / np.sqrt(2)
        assert not np.array_equal(fill[x.mask], result.mean[x.mask])
    np.testing.assert_allclose(
        initial[:, 0, :h, :w].numpy()[:, x.mask], expected[:, x.mask], atol=1e-6
    )
    np.testing.assert_array_equal(
        result.samples[:, visible],
        np.broadcast_to(x.image[visible], (4, visible.sum())),
    )
    np.testing.assert_allclose(result.mean, result.samples.mean(axis=0))
    np.testing.assert_allclose(result.std_raw, result.samples.std(axis=0, ddof=1))
    assert np.isfinite(result.samples).all()


def test_constant_fallback_and_replay():
    x = image()
    x = replace(x, image=np.where(x.mask, np.nan, 11.0))
    predict = fd42.sampler(Record(), schedule, config())
    first = predict(x)
    assert first.metadata["init"]["fallback"] == "constant"
    np.testing.assert_array_equal(first.samples, predict(x).samples)
    assert not np.array_equal(first.samples, predict(replace(x, seed=8)).samples)


@pytest.mark.parametrize(
    "field,value",
    [("start_time", 0), ("start_time", 1), ("samples", 1), ("sampling_steps", 0)],
)
def test_bad_budget(field, value):
    with pytest.raises(ValueError):
        fd42.sampler(Record(), schedule, {**config(), field: value})
