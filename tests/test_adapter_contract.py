"""Shared contracts for paired experiments, live adapters and frozen sources."""

import json
from pathlib import Path

import numpy as np
import pytest

from examples import equal, fourier, nearprobe, nearweight, nlm, patch, strongweight
from research import nearprobe_fit, nearweight_fit
from tests.helpers import assert_masked_prediction, bank_case, probe_members
from trustfill.adapters import Examples, checked_prediction, resolve
from trustfill.api import DATASETS, MASKS, Input
from trustfill.reference import axes
from trustfill.runner import validate
from trustfill.storage import save_json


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
    # The template relies on the runner to restore measured values.
    assert_masked_prediction(lambda v: checked_prediction(v, predict(v)), x)


@pytest.mark.parametrize(
    "adapter,fit", [(nearweight, nearweight_fit), (nearprobe, nearprobe_fit)]
)
def test_cached_and_live_experiments_pin_the_same_checkpoint_and_members(
    tmp_path, adapter, fit
):
    save_json(tmp_path / "nearprobe/probes-rest.json", {"parent": "upstream.json"})
    full = fit.experiment(tmp_path, "full")["methods"]
    live = fit.experiment(tmp_path, "standard", cached=False)["methods"]
    assert full.keys() == live.keys() == {"axes", *adapter.VARIANTS}
    for name in adapter.VARIANTS:
        cached, standard = full[name], live[name]
        assert cached["calibration"] == standard["calibration"] == "constant"
        assert standard["params"] == {"variant": name}
        assert cached["checkpoint"] == standard["checkpoint"]
        assert cached["checkpoint"].endswith("full/{fold}/model.pt")
        assert cached["params"]["memo"] in cached["sources"]
        if adapter is nearprobe:
            assert "upstream.json" in cached["sources"]
        common = set(cached["sources"]) & set(standard["sources"])
        for n, cfg in strongweight.candidates(3, True).items():
            assert {cfg, f"examples/{n}.py"} <= common


@pytest.mark.parametrize(
    "adapter,settings,invalid,same",
    [
        (nearweight, {"choice": "g16r"}, nearweight.BASE, False),
        (nearprobe, {"choice": "four_r", "active": ["blobs"]}, "five", False),
        (nearprobe, {"choice": "four_r", "active": []}, "five", True),
    ],
)
def test_probe_adapters_hide_values_and_match_only_inactive_controls(
    tmp_path, monkeypatch, adapter, settings, invalid, same
):
    image = np.random.default_rng(42).normal(size=(64, 80)).astype(np.float32)
    image[25:30, 21:28] = np.nan
    x = Input(image, np.isnan(image), "kpfm", "blobs", {}, 295)
    panel = probe_members(x, nearweight.panel(x), (-1.0, 0.1, 0.8))
    monkeypatch.setattr(equal, "load_candidates", lambda _: panel)
    checkpoint = tmp_path / "model.pt"
    save_json(checkpoint, settings)
    outputs = []
    for name in adapter.VARIANTS:
        predict = adapter.build(dict(checkpoint=checkpoint, variant=name))
        outputs.append(assert_masked_prediction(predict, x, hidden=1e15).mean)
    assert np.array_equal(*outputs) == same
    save_json(checkpoint, dict(settings, choice=invalid))
    with pytest.raises(ValueError, match="frozen"):
        adapter.build(dict(checkpoint=checkpoint, variant=adapter.VARIANTS[0]))
