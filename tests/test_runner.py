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
    assert stats["rows"] == 5 and not stats["failures"]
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
    assert len(rows) == 150
    assert sum(r["reconstruction_status"] == "complete" for r in rows) == 5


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


def test_training_reused_for_another_calibrator_and_run(tmp_path, monkeypatch):
    from trustfill import runner

    calls = []

    def train(examples, config, seed, destination):
        calls.append(seed)
        destination.write_bytes(bytes([len(calls)]))

    monkeypatch.setattr(runner, "resolve", lambda spec: train)
    method = {"train": "toy:train", "calibration": "constant"}
    cache = tmp_path / "cache"
    for folder, kind in [
        ("first", "constant"),
        ("second", "mask"),
        ("third", "distance"),
    ]:
        _, log = runner.prepare_model(
            dict(method, calibration=kind),
            {"train": [example()]},
            33,
            tmp_path / folder,
            0,
            cache,
            {"i"},
        )
        assert log["train_images"] == ["i"]
        assert (tmp_path / folder / "model.pt").read_bytes() == bytes([1])
    assert calls == [33]
    runner.prepare_model(
        method, {"train": [example()]}, 34, tmp_path / "fourth", 1, cache, {"i"}
    )
    assert calls == [33, 34]


def test_checkpoint_can_cover_other_train_channels(tmp_path):
    from trustfill.runner import model_config
    from trustfill.storage import checksum

    checkpoint = tmp_path / "model.pt"
    checkpoint.write_bytes(b"weights")
    (tmp_path / "training.json").write_text(
        json.dumps({"train_images": ["i", "kpfm_0000"], "sha256": checksum(checkpoint)})
    )
    params, _ = model_config(
        {"checkpoint": str(checkpoint)}, [example()], 1, tmp_path, 0, {"i", "kpfm_0000"}
    )
    assert params["checkpoint"] == str(checkpoint)


def test_failed_channel_cannot_taint_another_or_drop_it(monkeypatch, tmp_path):
    from dataclasses import replace

    from trustfill import runner

    def predict(x):
        if x.dataset == "kpfm" and x.mask_kind == "lakes":
            raise ValueError("unavailable")
        return Prediction(np.zeros_like(x.image), std_raw=np.ones_like(x.image))

    monkeypatch.setattr(runner, "resolve", lambda spec: predict)
    stem = example()
    kpfm = replace(stem, case_id="b", dataset="kpfm", image_id="k")
    roles = {
        "train": [],
        "calibration": [
            replace(kpfm, case_id="early", mask_kind="blobs", truth=kpfm.truth * 100),
            kpfm,
            stem,
        ],
        "validation": [replace(kpfm, case_id="c"), replace(stem, case_id="d")],
    }
    rows = runner.rotation(
        "demo",
        {"predict": "toy:predict", "calibration": "scale"},
        roles,
        tmp_path,
        tmp_path / "cache",
        42,
        0,
        "standard",
    )
    assert rows[0]["status"] == "error" and "unavailable" in rows[0]["error"]
    assert rows[1]["status"] == "ok"
    state = json.loads((tmp_path / "demo/0/calibration.json").read_text())
    assert state["factor"] == 999 and state["cases"] == 1


def test_samples_kept_once_in_raw_cache(tmp_path):
    from trustfill.calibration import Calibrator
    from trustfill.runner import Predictor, score

    case = example()
    predictor = Predictor(
        {"predict": "examples.probabilistic:predict"}, {}, 1, tmp_path / "raw"
    )
    x, p, _ = predictor(case)
    cal = Calibrator("scale")
    cal.update(x, p, case.truth, case.holdout, "one")
    row, _ = score(case, {}, tmp_path / "val", predictor, cal)
    with np.load(row["prediction"]) as result, np.load(row["samples_path"]) as raw:
        assert "samples" not in result
        np.testing.assert_array_equal(raw["samples"], p.samples)
        assert "std_raw" in result and "std" in result


def test_adapter_seed_supports_legacy_numpy():
    rng = np.random.RandomState(make_input(example(), {}, 42).seed)
    assert np.isfinite(rng.rand())
