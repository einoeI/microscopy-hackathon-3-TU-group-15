"""Published single-method experiments must pair the intended adapter with axes."""

import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from examples import fourier, nlm, patch
from tests.helpers import bank_case
from trustfill.adapters import Examples, checked_prediction, resolve
from trustfill.api import DATASETS, MASKS
from trustfill.reference import axes
from trustfill.runner import validate


@pytest.mark.parametrize(
    "name, predict, datasets, calibration",
    [
        ("fourier", fourier.predict, ["stem"], "constant"),
        ("nlm", nlm.predict, DATASETS, "distance"),
        ("patch", patch.predict, DATASETS, "constant"),
    ],
)
def test_adapter_experiment(name, predict, datasets, calibration):
    path = Path(__file__).resolve().parents[1] / "configs" / f"{name}.json"
    config = json.loads(path.read_text())
    validate(config)
    assert sorted(config["datasets"]) == sorted(datasets)
    assert sorted(config["masks"]) == sorted(MASKS)
    reference = config["methods"]["axes"]
    method = config["methods"][name]
    assert reference["predict"] == "trustfill.reference:axes"
    assert resolve(reference["predict"]) is axes
    assert reference["calibration"] == "constant"
    assert method["predict"] == f"examples.{name}:predict"
    assert resolve(method["predict"]) is predict
    assert method["calibration"] == calibration


def test_cpu_template_hides_the_same_pixels_during_training_and_replay(tmp_path):
    torch = pytest.importorskip("torch")
    from examples import neural

    samples = Examples([bank_case(2)], {}, 7)
    checkpoint = tmp_path / "model.pt"
    with torch.random.fork_rng(devices=[]):
        neural.train(samples, {"steps": 1}, 7, checkpoint)
        predict = neural.build({"checkpoint": checkpoint})
    x = next(iter(samples)).x
    alternate = replace(x, image=np.where(x.mask, 1e6, x.image))
    clean = checked_prediction(x, predict(x))
    changed = checked_prediction(alternate, predict(alternate))
    np.testing.assert_array_equal(clean.mean, changed.mean)
    np.testing.assert_array_equal(clean.mean[~x.mask], x.image[~x.mask])
