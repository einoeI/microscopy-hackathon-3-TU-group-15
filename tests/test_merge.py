"""Saved-run comparisons must retain method identity and calibration semantics."""

import csv
import json
from copy import deepcopy
from itertools import product
from pathlib import Path

import pytest

from trustfill import outputs
from trustfill.api import DATASETS, MASKS
from trustfill.outputs import rerank
from trustfill.storage import checksum, save_json


@pytest.fixture
def ranking():
    return Path("configs/ranking.json")


def _method(calibration="constant", predict="axes"):
    return {"predict": f"trustfill.reference:{predict}", "calibration": calibration}


def _run(path, methods):
    files = {name: "same-framework" for name in outputs._FRAMEWORK}
    info = {
        "manifest": "same-manifest",
        "folds": [0],
        "config": {
            "mode": "standard",
            "seed": 42,
            "datasets": list(DATASETS),
            "masks": list(MASKS),
            "methods": methods,
        },
        "models": {
            name: {
                "files": dict(files, **{"examples/custom.py": name}),
                "checkpoints": {},
            }
            for name in methods
        },
        "limitations": ["synthetic cases"],
    }
    rows = [
        {
            "method": name,
            "dataset": dataset,
            "mask_kind": mask,
            "image_id": f"{dataset}_one",
            "group_id": f"{dataset}_group",
            "fold": 0,
            "case_id": f"{dataset}/{mask}/0",
            "replicate": 0,
            "mode": "standard",
            "status": "ok",
            "calibration": method["calibration"],
            "seed": 123,
            "calibration_id": f"cal-{name}",
            "n_holdout": 20,
            "ssim_windows": 4,
            "nrmse": 0.4,
            "nmae": 0.3,
            "psnr": 8.0,
            "ssim": 0.5,
            "pearson": 0.5,
            "crps": 0.4,
            "calib_error": 0.1,
            "coverage_90": 0.8,
            "unc_err_corr": 0.1,
            "prediction": str(path / "missing.npz"),
            "inference_s": 1.0,
            "evaluation_s": 2.0,
        }
        for name, method in methods.items()
        for dataset, mask in product(DATASETS, MASKS)
    ]
    save_json(path / "run.json", info)
    save_json(path / "results.json", rows)
    return path


def _change(path, filename, mutate):
    value = json.loads((path / filename).read_text())
    mutate(value)
    save_json(path / filename, value)


def _read(path, name):
    with (path / f"{name}.csv").open(newline="") as stream:
        return list(csv.DictReader(stream))


def test_merge_saved_runs_deduplicates_and_preserves_provenance(
    tmp_path, ranking, monkeypatch
):
    first = _run(
        tmp_path / "first", {"axes": _method(), "linear": _method(predict="linear")}
    )
    second = _run(
        tmp_path / "second", {"axes": _method(), "median": _method(predict="median")}
    )
    _change(
        second,
        "results.json",
        lambda rows: rows[0].update(
            inference_s=99, evaluation_s=8, samples_path="missing-samples.npy"
        ),
    )

    def no_inference(*args, **kwargs):
        pytest.fail("reranking must not load inputs or predictions")

    monkeypatch.setattr(outputs.data, "load", no_inference)
    monkeypatch.setattr(outputs.np, "load", no_inference)
    result = rerank(first, ranking, [second])
    assert {row["method"] for row in _read(result, "overall")} == {
        "axes",
        "linear",
        "median",
    }
    assert len(_read(result, "cases")) == 90
    axes = [row for row in _read(result, "cases") if row["method"] == "axes"]
    assert all(
        str(first) in row["source_runs"] and str(second) in row["source_runs"]
        for row in axes
    )
    metadata = json.loads((result / "report.json").read_text())
    assert len(metadata["sources"]) == 2
    assert metadata["sources"][1]["results_sha256"] == checksum(second / "results.json")
    assert metadata["sources"][0]["run_sha256"] == checksum(first / "run.json")
    assert metadata["comparison_unit"] == "pipeline"
    assert metadata["combined_results_sha256"]
    assert not (result / "calibration").exists()


@pytest.mark.parametrize(
    ("filename", "mutate", "message"),
    [
        ("run.json", lambda info: info.update(manifest="other"), "manifest differs"),
        ("run.json", lambda info: info.update(folds=[1]), "folds differs"),
        ("run.json", lambda info: info["config"].update(mode="quick"), "mode differs"),
        ("run.json", lambda info: info["config"].update(seed=4), "seed differs"),
        (
            "run.json",
            lambda info: info["config"].update(dataset_seed=7),
            "dataset_seed differs",
        ),
        (
            "run.json",
            lambda info: [
                model["files"].update({"trustfill/metrics.py": "other"})
                for model in info["models"].values()
            ],
            "central framework differs",
        ),
        (
            "run.json",
            lambda info: info["models"]["axes"]["files"].pop("trustfill/metrics.py"),
            "missing central framework",
        ),
        ("results.json", lambda rows: rows.pop(), "case set or metadata differs"),
        (
            "results.json",
            lambda rows: rows[0].update(image_id="other"),
            "case set or metadata differs",
        ),
        (
            "results.json",
            lambda rows: rows[0].update(nrmse=0.1),
            "method axes results differ",
        ),
        (
            "results.json",
            lambda rows: rows[0].update(seed=9),
            "case set or metadata differs",
        ),
        (
            "results.json",
            lambda rows: rows[0].update(calibration_id="different"),
            "method axes results differ",
        ),
        (
            "run.json",
            lambda info: info["config"]["methods"]["axes"].update(params={"a": 1}),
            "method axes identity differs",
        ),
        (
            "run.json",
            lambda info: info["models"]["axes"]["checkpoints"].update(
                {"weights.pt": "other"}
            ),
            "method axes identity differs",
        ),
    ],
)
def test_merge_rejects_incompatible_runs(tmp_path, ranking, filename, mutate, message):
    first = _run(tmp_path / "first", {"axes": _method()})
    second = _run(tmp_path / "second", {"axes": _method()})
    _change(second, filename, mutate)
    with pytest.raises(ValueError, match=message):
        rerank(first, ranking, [second])
    assert not (first / "reports").exists()


def test_merge_requires_reference_in_each_run(tmp_path, ranking):
    first = _run(tmp_path / "first", {"axes": _method()})
    second = _run(tmp_path / "second", {"median": _method(predict="median")})
    with pytest.raises(ValueError, match="reference axes missing"):
        rerank(first, ranking, [second])


def test_merge_never_splices_conflicting_results_of_same_method(tmp_path, ranking):
    methods = {"axes": _method(), "linear": _method(predict="linear")}
    first = _run(tmp_path / "first", methods)
    second = _run(tmp_path / "second", methods)
    _change(second, "results.json", lambda rows: rows[-1].update(crps=0.1))
    with pytest.raises(ValueError, match="method linear results differ"):
        rerank(first, ranking, [second])
    _change(first, "results.json", lambda rows: rows.pop())
    _change(second, "results.json", lambda rows: rows.pop(-2))
    with pytest.raises(ValueError, match="method linear results differ"):
        rerank(first, ranking, [second])


def test_merge_rejects_duplicate_rows_and_runs(tmp_path, ranking):
    first = _run(tmp_path / "first", {"axes": _method()})
    with pytest.raises(ValueError, match="duplicate run"):
        rerank(first, ranking, [first])
    _change(first, "results.json", lambda rows: rows.append(deepcopy(rows[0])))
    with pytest.raises(ValueError, match="duplicate result"):
        rerank(first, ranking)


def test_mixed_calibrations_have_method_reports_with_matching_reference(
    tmp_path, ranking
):
    methods = {
        "axes": _method(),
        "median": _method(predict="median"),
        "axes_distance": _method("distance"),
        "median_distance": _method("distance", "median"),
        "axes_mask": _method("mask"),
        "median_mask": _method("mask", "median"),
    }
    run = _run(tmp_path / "run", {name: methods[name] for name in ("axes", "median")})
    other = _run(
        tmp_path / "other",
        {name: method for name, method in methods.items() if name != "median"},
    )
    # The constant reference is deliberately different from each spatial reference.
    _change(
        other,
        "results.json",
        lambda rows: [
            row.update(crps=0.1)
            for row in rows
            if row["method"] in {"axes_distance", "axes_mask"}
        ],
    )
    result = rerank(run, ranking, [other])
    assert len(_read(result, "overall")) == 6
    assert all(
        row["comparison_unit"] == "pipeline" and row["calibration"] == "mixed"
        for row in _read(result, "overall")
    )
    for calibration in ("constant", "distance", "mask"):
        subset = result / "calibration" / calibration
        reference = "axes" if calibration == "constant" else f"axes_{calibration}"
        config = json.loads((subset / "ranking.json").read_text())
        assert config["reference"] == reference
        overall = _read(subset, "overall")
        assert len(overall) == 2
        assert all(
            row["comparison_unit"] == "method" and row["calibration"] == calibration
            for row in overall
        )
        assert all(row["probabilistic_status"] == "complete" for row in overall)
        assert {row["reference"] for row in _read(subset, "paired_differences")} == {
            reference
        }
        if calibration != "constant":
            candidate = next(
                row for row in overall if row["method"].startswith("median")
            )
            assert float(candidate["delta_crps"]) == pytest.approx(0.3)


def test_calibration_report_never_borrows_a_different_reference(tmp_path, ranking):
    methods = {
        "axes": _method(),
        "different_axes": dict(_method("distance"), params={"different": True}),
    }
    run = _run(tmp_path / "run", methods)
    result = rerank(run, ranking)
    subset = result / "calibration" / "distance"
    assert all(row["probabilistic_rank"] == "NA" for row in _read(subset, "overall"))
    group = next(
        row
        for row in _read(subset, "groups")
        if row["dataset"] == "stem" and row["mask_kind"] == "cutoff"
    )
    assert group["probabilistic_status"] == "reference_incomplete"


def test_single_rerank_keeps_older_rows_without_calibration_field(tmp_path, ranking):
    run = _run(tmp_path / "run", {"axes": _method()})
    _change(run, "results.json", lambda rows: [row.pop("calibration") for row in rows])
    result = rerank(run, ranking)
    assert _read(result, "overall")[0]["probabilistic_rank"] == "1"
    assert {row["calibration"] for row in _read(result, "cases")} == {"constant"}
