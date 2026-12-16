"""Small full-rotation check of calibration, paired paths and rejection of bad runs."""

import json
from pathlib import Path

import numpy as np
import pytest

from examples.selfweight import build
from research.selfweight_report import report
from trustfill import data
from trustfill.adapters import checked_prediction, make_input
from trustfill.runner import run_experiment, split


def test_paired_folds_and_separate_rule_calibration(tmp_path):
    source = tmp_path / "source"
    source.mkdir()
    rng = np.random.default_rng(34)
    for channel in data.DATASETS:
        meta, arrays = [], {}
        for i in range(5):
            name = f"{channel}_{i:04d}"
            truth = rng.normal(size=(24, 25)).astype(np.float32)
            truth[-3:] = np.nan
            arrays[name + "__masked"] = truth
            arrays[name + "__mask"] = np.isnan(truth)
            meta.append({"id": name, "mask_kind": "cutoff"})
        np.savez(source / f"{channel}.npz", **arrays)
        (source / f"{channel}_manifest.json").write_text(json.dumps(meta))
    config = json.loads(Path("configs/selfweight.json").read_text())
    config.update(mode="full", masks=["cutoff"])
    data.prepare(source, tmp_path / "dataset", config["seed"])
    run, stats = run_experiment(config, source, tmp_path)
    assert not stats["failures"]
    result = report(run)
    paths = result["paths"]["overall"]
    assert paths["all"]["cases"] == 25
    assert paths["all"]["pixels"] == sum(
        paths[k]["pixels"] for k in ("nlm", "fallback")
    )
    for rule in ("mix", "hard"):
        assert (
            sum(v["cases"] for k, v in paths.items() if k.startswith(f"{rule}/choice/"))
            == 25
        )
    for fold in range(5):
        assert result["paths"][f"fold_{fold}"]["all"]["cases"] == 5
        assert bool(result["ids"][fold]["selection_overlap"]) == (fold >= 2)

    # Refit both complete rules on the one calibration image, five horizons per fold.
    _, cases = data.load(source, tmp_path / "dataset")
    for method in ("selfweight_hard", "selfweight"):
        params = config["methods"][method]["params"]
        predict = build(params)
        squares = []
        for case in split(cases, config, 0)["calibration"]:
            x = make_input(case, params, config["seed"])
            mean = checked_prediction(x, predict(x)).mean
            error = mean[case.holdout].astype(float) - case.truth[case.holdout]
            squares.append(
                np.mean((error / np.ptp(x.image[~x.mask].astype(float))) ** 2)
            )
        state = json.loads((run / method / "0/calibration.json").read_text())
        assert state["datasets"]["stem"]["relative_std"] == pytest.approx(
            np.sqrt(np.mean(squares))
        )

    file = run / "results.json"
    rows = json.loads(file.read_text())
    for bad in (
        rows[1:],
        rows + rows[:1],
        [{**rows[0], "fold": 1}, *rows[1:]],
        [{**rows[0], "calibration_id": "wrong"}, *rows[1:]],
    ):
        file.write_text(json.dumps(bad))
        with pytest.raises(ValueError, match="Missing validation|Invalid pair"):
            report(run)
