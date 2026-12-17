"""Small integration test of calibration, ensemble diagnostics and pair rejection."""

import json
from pathlib import Path

import numpy as np
import pytest

from examples.equal import build
from research.equal_folds import run_standard
from research.equal_report import _smooth_control, report
from research.equal_train import case_hash
from tests.helpers import assert_rejects_bad_pairs, write_cutoff_source
from trustfill import data
from trustfill.adapters import checked_prediction, make_input
from trustfill.api import Input
from trustfill.runner import run_experiment, split


@pytest.fixture
def source(tmp_path):
    source = tmp_path / "source"
    write_cutoff_source(source, noise_seed=38)
    data.prepare(source, tmp_path / "dataset", 152026)
    return source


def test_paired_report_and_calibration(tmp_path, source):
    config = json.loads(Path("configs/equal.json").read_text())
    config["masks"] = ["dropped_pixels"]
    run, stats = run_experiment(config, source, tmp_path)
    assert not stats["failures"]
    result = report(run)
    paths = result["paths"]
    assert paths["all"]["cases"] == 1
    assert paths["nlm"] == paths["patch/other"]
    assert "patch/cutoff" not in paths
    assert (
        paths["nlm"]["pixels"] + paths.get("fallback", {}).get("pixels", 0)
        == paths["all"]["pixels"]
    )

    # One calibration image, one mask. Its relative RMSE must set the rule's sigma.
    _, cases = data.load(source, tmp_path / "dataset")
    roles = split(cases, config, 0)
    (cal,) = roles["calibration"]
    params = config["methods"]["equal"]["params"]
    x = make_input(cal, params, config["seed"])
    mean = checked_prediction(x, build(params)(x)).mean
    err = mean[cal.holdout].astype(float) - cal.truth[cal.holdout]
    relative = np.sqrt(np.mean(err**2)) / np.ptp(x.image[~x.mask].astype(float))
    state = json.loads((run / "equal/0/calibration.json").read_text())
    assert state["datasets"]["stem"]["relative_std"] == pytest.approx(relative)
    assert_rejects_bad_pairs(run, report)


def test_extra_standard_rotation_and_smoothing(tmp_path, source):
    run = run_standard(source, tmp_path, 1)
    result = report(run)
    assert result["fold"] == 1
    assert result["paths"]["all"]["cases"] == 30
    info = json.loads((run / "run.json").read_text())
    config = info["config"]
    assert config["mode"] == "standard"
    assert set(config["methods"]) == {"equal", "axes", "nlm_constant", "fourier"}
    assert all(m["calibration"] == "constant" for m in config["methods"].values())
    _, cases = data.load(source, tmp_path / "dataset")
    roles = split(cases, dict(config, mode="full"), 1)
    assert result["ids"] == {role: case_hash(values) for role, values in roles.items()}
    assert result["ids"]["calibration"] == case_hash(
        split(cases, config, 2)["validation"]
    )
    assert result["smooth"].keys() == {c.case_id for c in roles["validation"]}
    rows = json.loads((run / "results.json").read_text())
    for row in rows:
        if row["method"] == "fourier":
            control = result["smooth"][row["case_id"]]
            if control["fourier_fallback"] is not None:
                assert control["nrmse"] == pytest.approx(row["nrmse"])
    with pytest.raises(FileExistsError):
        run_standard(source, tmp_path, 1)
    saved = run / "splits.json"
    changed = json.loads(saved.read_text())
    changed["1"]["calibration"] = changed["1"]["validation"]
    saved.write_text(json.dumps(changed))
    with pytest.raises(ValueError, match="Changed calibration split"):
        report(run)


def test_smooth_control_ignores_masked_values_and_handles_constant_signal():
    mask = np.array([[False, True, False], [True, True, True]])
    x = Input(np.where(mask, -1000.0, 3.0), mask, "stem", "scan_lines", {}, 152026)
    np.testing.assert_array_equal(_smooth_control(x), 3.0)
