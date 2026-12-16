"""Published single-method experiments must pair the intended adapter with axes."""

import json
from pathlib import Path

import pytest

from examples import fourier, nlm, patch
from trustfill.adapters import resolve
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
