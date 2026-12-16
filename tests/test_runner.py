import csv
import json
from pathlib import Path

import numpy as np
import pytest

from trustfill import data
from trustfill.adapters import Examples, checked_array, checked_prediction, make_input
from trustfill.api import Case, Prediction
from trustfill.outputs import rerank
from trustfill.runner import run_experiment, split
from trustfill.storage import fingerprint


def example():
    return Case(
        "a",
        "stem",
        "i",
        "g",
        0,
        "lakes",
        6,
        245,
        np.array([[1, np.nan], [2, 999]], np.float32),
        np.array([[False, False], [False, True]]),
    )


def test_training_and_prediction_boundary():
    case = example()
    x = make_input(case, {}, 1)
    assert x.image.base is None and np.array_equal(np.isnan(x.image), x.mask)
    assert np.isnan(x.image[1, 1]) and x.mask.sum() == 2
    assert x.seed == make_input(case, {}, 1).seed != make_input(case, {}, 2).seed
    sample = next(iter(Examples([case], {}, 1)))
    np.testing.assert_array_equal(np.isfinite(sample.target), case.holdout)
    assert sample.target[1, 1] == 999
    draws = np.array([np.zeros((2, 2)), np.full((2, 2), 4)])
    p = checked_prediction(x, Prediction(draws.mean(0), samples=draws))
    np.testing.assert_array_equal(p.mean[~x.mask], x.image[~x.mask])
    np.testing.assert_allclose(p.std_raw[x.mask], np.sqrt(8))
    np.testing.assert_array_equal(p.samples[:, ~x.mask], [[1, 2], [1, 2]])
    for bad in (np.ones(2), np.full((2, 2), np.nan), np.full((2, 2), 1e39)):
        with np.errstate(over="ignore"), pytest.raises(ValueError):
            checked_prediction(x, Prediction(bad))
    with pytest.raises(ValueError):
        checked_array(np.zeros((2, 2)), x, "std", sigma=True)


def test_leakage_fails_closed():
    from dataclasses import replace

    cases = [replace(example(), fold=i) for i in range(5)]
    with pytest.raises(ValueError, match="leaking"):
        split(cases, {"mode": "standard", "datasets": ["stem"], "masks": ["lakes"]}, 0)


def test_checkpoint_fingerprint(tmp_path):
    ckpt = tmp_path / "1.pt"
    method = {"checkpoint": str(tmp_path / "{fold}.pt"), "provenance": "external v1"}
    ckpt.write_bytes(b"old")
    old = fingerprint(method, [1])
    ckpt.write_bytes(b"new")
    assert old != fingerprint(method, [1])


def test_offline_resume_and_rerank(tmp_path):
    source = tmp_path / "inputs"
    source.mkdir()
    for channel in data.DATASETS:
        meta, arrays = [], {}
        for i in range(5):
            name = f"{channel}_{i:04d}"
            truth = np.arange(400, dtype=np.float32).reshape(20, 20) + i
            truth[-3:] = np.nan
            arrays[name + "__masked"] = truth
            arrays[name + "__mask"] = np.isnan(truth)
            meta.append({"id": name, "mask_kind": "cutoff"})
        np.savez(source / f"{channel}.npz", **arrays)
        (source / f"{channel}_manifest.json").write_text(json.dumps(meta))
    data.prepare(source, tmp_path / "dataset", 42)
    config = json.loads(Path("configs/experiment.json").read_text())
    config["seed"] = 42
    config.update(datasets=["stem"], masks=["cutoff"])
    run, stats = run_experiment(config, source, tmp_path)
    assert stats["rows"] == 4 and not stats["failures"]
    rows = json.loads((run / "results.json").read_text())
    path = Path(rows[0]["prediction"])
    with np.load(path) as archive:
        assert np.isfinite(archive["mean"]).all()
        assert np.all(archive["std"][-3:] > 0)
    path.unlink()  # interrupt one validation artifact
    resumed, _ = run_experiment(config, source, tmp_path)
    assert resumed == run and path.exists()
    assert json.loads((run / "axes/0/stats.json").read_text())["raw_misses"] == 0
    assert json.loads((run / "linear/0/stats.json").read_text())["resumed"] == 1
    assert (
        json.loads((run / "results.json").read_text())[0]["nrmse"] == rows[0]["nrmse"]
    )
    config["dataset_seed"] = 42
    config["seed"] += 1
    assert run_experiment(config, source, tmp_path)[0] != run
    original = Path("configs/ranking.json")
    first = rerank(run, original)
    modified = json.loads(original.read_text())
    modified["rankings"]["reconstruction"]["weights"] = {"nrmse": 1}
    new = tmp_path / "ranking.json"
    new.write_text(json.dumps(modified))
    path.unlink()  # reranking cannot rely on prediction artifacts
    second = rerank(run, new)
    assert first != second and (first / "overall.csv").exists() and not path.exists()
    with (second / "groups.csv").open() as f:
        rows = list(csv.DictReader(f))
    assert len(rows) == 120
    assert sum(r["reconstruction_status"] == "complete" for r in rows) == 4


def test_reused_training_checkpoint_must_stay_inside_train(tmp_path):
    from dataclasses import replace

    from trustfill.runner import model_config
    from trustfill.storage import checksum

    checkpoint = tmp_path / "model.pt"
    checkpoint.write_bytes(b"weights")
    (tmp_path / "training.json").write_text(
        json.dumps({"train_images": ["other"], "sha256": checksum(checkpoint)})
    )
    method = {"checkpoint": str(checkpoint)}
    with pytest.raises(ValueError, match="outside current Train"):
        model_config(method, [example()], 1, tmp_path, 0)
    config, _ = model_config(
        method, [replace(example(), image_id="other")], 1, tmp_path, 1
    )
    assert config["checkpoint"] == str(checkpoint)


def test_same_group_is_not_two_calibration_supports():
    from trustfill.calibration import Calibrator

    case = example()
    x = make_input(case, {}, 1)
    cal = Calibrator("distance")
    for image_id in ("tile-a", "tile-b"):
        cal.update(
            x,
            Prediction(np.ones_like(x.image)),
            case.truth,
            case.holdout,
            image_id,
            "one-frame",
        )
    dataset = cal.state()["datasets"]["stem"]
    assert dataset["images"] == 2 and dataset["groups"] == 1
    assert dataset["masks"]["lakes"]["groups"] == 1
