"""Contract checks for the fixed ensemble and the independent member calls."""

import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from examples.equal import Candidate, build, load_candidates, run_candidates
from research.equal_train import report
from trustfill.adapters import checked_prediction, resolve
from trustfill.api import MASKS, Case, Input, Prediction
from trustfill.runner import validate
from trustfill.storage import fingerprint


def _input():
    image = np.random.default_rng(38).normal(size=(27, 31)).astype(np.float32)
    image[4:23, 6:25] = np.nan
    return Input(image, np.isnan(image), "stem", "lakes", {}, 123)


@pytest.mark.parametrize(
    "path,name,members",
    [
        ("configs/equal.json", "equal", {"fourier", "nlm"}),
        ("configs/equal_all.json", "equal_axes", {"axes", "nlm"}),
    ],
)
def test_experiment_matches_standalone_predictions(path, name, members):
    exp = json.loads(Path(path).read_text())
    validate(exp)
    methods = exp["methods"]
    ensemble = methods[name]
    paths = ensemble["params"]["candidates"]
    assert paths.keys() == members
    assert set(exp["masks"]) == set(MASKS)
    assert methods["nlm_constant"] == {**methods["nlm"], "calibration": "constant"}
    assert ensemble["calibration"] == methods["axes"]["calibration"] == "constant"
    x = replace(_input(), config=ensemble["params"])
    predict = resolve(ensemble["factory"])(x.config)
    result = predict(x)
    expected = []
    for key, file in paths.items():
        spec = methods[key]
        original = json.loads(Path(file).read_text())
        assert spec == original["methods"][key]
        assert set(exp["datasets"]) <= set(original["datasets"])
        assert file in ensemble["sources"]
        assert (
            fingerprint(spec, [0])["files"].items()
            <= fingerprint(ensemble, [0])["files"].items()
        )
        child = replace(x, config=spec.get("params", {}))
        p = checked_prediction(child, resolve(spec["predict"])(child))
        assert result.metadata["candidates"][key] == p.metadata
        expected.append(p.mean)
    np.testing.assert_array_equal(
        result.mean, np.mean(expected, axis=0, dtype=np.float64)
    )
    np.testing.assert_array_equal(result.mean[~x.mask], x.image[~x.mask])
    assert result.std_raw is None and result.samples is None
    poisoned = replace(x, image=np.where(x.mask, 1e20, x.image))
    np.testing.assert_array_equal(predict(poisoned).mean, result.mean)


def test_same_seed_fresh_mask_and_isolated_parameters():
    x = _input()
    received = []

    def spy(child):
        assert not child.image.flags.writeable and not child.mask.flags.writeable
        assert np.array_equal(np.isnan(child.image), child.mask)
        assert child.seed == x.seed and child.dataset == x.dataset
        assert child.mask_kind == x.mask_kind
        received.append(child.mask.sum())
        value = child.config["values"].pop()
        return Prediction(np.full(child.mask.shape, value))

    candidates = {
        str(i): Candidate(spy, {"values": [i]}, ("stem",), ("lakes",)) for i in range(3)
    }
    for case in (x, replace(x, mask=x.mask | (x.image < 0)), x):
        results = run_candidates(candidates, case)
        for key, p in results.items():
            assert np.all(p.mean[case.mask] == int(key))
            np.testing.assert_array_equal(p.mean[~case.mask], x.image[~case.mask])
    assert (
        received
        == [x.mask.sum()] * 3
        + [np.count_nonzero(x.mask | (x.image < 0))] * 3
        + [x.mask.sum()] * 3
    )


def test_three_candidates_and_invalid_member_are_never_silently_reweighted():
    paths = dict.fromkeys(("axes", "linear", "median"), "configs/experiment.json")
    x = _input()
    ensemble = build({"candidates": paths})
    p = run_candidates(load_candidates(paths), x)
    expected = sum(pred.mean.astype(float) for pred in p.values()) / 3
    np.testing.assert_array_equal(ensemble(x).mean, expected)
    members = load_candidates(paths)
    members["linear"] = replace(
        members["linear"], predict=lambda child: Prediction(child.image)
    )
    with pytest.raises(ValueError, match="nonfinite"):
        run_candidates(members, x)
    with pytest.raises(ValueError, match="at least two"):
        load_candidates({"axes": paths["axes"]})


@pytest.mark.parametrize("unsupported", [{"dataset": "kpfm"}, {"mask_kind": "other"}])
def test_specialist_cannot_be_applied_outside_coverage(unsupported):
    methods = {"fourier": "configs/fourier.json", "nlm": "configs/nlm.json"}
    with pytest.raises(ValueError, match="fourier does not cover"):
        build({"candidates": methods})(replace(_input(), **unsupported))


@pytest.mark.parametrize(
    "entry",
    [
        {"checkpoint": "model.pt"},
        {"params": {"checkpoint": "model.pt"}},
        {"train": "module:train"},
        {"factory": "module:build"},
    ],
)
def test_reject_checkpoint_or_training_outside_framework(tmp_path, entry):
    method = {"predict": "trustfill.reference:median", **entry}
    path = tmp_path / "unsupported.json"
    path.write_text(json.dumps({"methods": {"bad": method}}))
    with pytest.raises(ValueError, match="training-free"):
        load_candidates({"bad": str(path), "axes": "configs/experiment.json"})


def test_train_correlations_ignore_calibration_and_validation():
    truth = np.arange(25, dtype=float).reshape(5, 5)
    holdout = (truth == 0) | (truth == 12) | (truth == 24)
    case = Case("train", "stem", "i", "g", 2, "lakes", 0, 7, truth, holdout)
    config = json.loads(Path("configs/equal_all.json").read_text())
    rows = report(
        config,
        [case, replace(case, fold=0, truth=None), replace(case, fold=1, truth=None)],
    )
    assert rows["train_cases"] == 1
    assert rows["correlations"]["overall"]["r"] == pytest.approx(1.0)
