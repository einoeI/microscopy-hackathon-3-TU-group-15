import csv
import json
from itertools import product
from pathlib import Path

import pytest

from trustfill.api import DATASETS, MASKS
from trustfill.report import report


@pytest.fixture
def config():
    return json.loads((Path(__file__).parents[1] / "configs/ranking.json").read_text())


def _row(method, dataset, kind, image="one", rep=0, **changes):
    row = {
        "method": method,
        "dataset": dataset,
        "mask_kind": kind,
        "image_id": image,
        "replicate": rep,
        "fold": 0,
        "case_id": f"{dataset}/{kind}/{image}/{rep}",
        "status": "ok",
        "mode": "standard",
        "n_holdout": 10,
        "ssim_windows": 2,
        "nrmse": 0.4,
        "nmae": 0.3,
        "psnr": 8.0,
        "ssim": 0.5,
        "pearson": 0.5,
        "crps": 0.4,
        "calib_error": 0.1,
        "coverage_90": 0.8,
        "unc_err_corr": 0.1,
    }
    row.update(changes)
    return row


def _read(directory, filename):
    with (directory / f"{filename}.csv").open(newline="") as stream:
        return list(csv.DictReader(stream))


def _find(rows, **keys):
    return next(row for row in rows if all(row[k] == v for k, v in keys.items()))


def test_aggregation_is_image_and_group_balanced(tmp_path, config):
    rows = []
    for dataset, kind in product(DATASETS, MASKS):
        rows.extend(
            (
                _row("axes", dataset, kind),
                _row("candidate", dataset, kind, nrmse=0.2, crps=0.2),
            )
        )
    dataset, kind = DATASETS[0], MASKS[0]
    rows.extend(
        (
            _row("axes", dataset, kind, rep=1, nrmse=0.8, n_holdout=1000),
            _row("candidate", dataset, kind, rep=1, nrmse=0.8, n_holdout=1000),
            _row("axes", dataset, kind, image="two", fold=1),
            _row("candidate", dataset, kind, image="two", fold=1, nrmse=0.2),
        )
    )
    report(rows, config, tmp_path)
    groups = _read(tmp_path, "groups")
    overall = _find(_read(tmp_path, "overall"), method="candidate")
    channel = _find(_read(tmp_path, "datasets"), method="candidate", dataset=dataset)
    group = _find(groups, method="candidate", dataset=dataset, mask_kind=kind)
    pair = _find(
        _read(tmp_path, "paired_differences"),
        method="candidate",
        dataset=dataset,
        mask_kind=kind,
        image_id="one",
    )

    assert len(groups) == 60
    assert group["n_cases_ok"] == "3"
    assert group["n_image_masks"] == "2"
    assert float(group["nrmse"]) == pytest.approx((0.5 + 0.2) / 2)
    assert pair["n_pairs"] == "2"
    assert float(pair["delta_nrmse"]) == pytest.approx(-0.1)
    assert float(group["delta_nrmse"]) == pytest.approx(-0.15)
    assert float(channel["nrmse"]) == pytest.approx((0.35 + 5 * 0.2) / 6)
    assert float(overall["nrmse"]) == pytest.approx((0.35 + 29 * 0.2) / 30)
    assert overall["reconstruction_rank"] == overall["probabilistic_rank"] == "1"
    assert (
        overall["reconstruction_weighted_rank"]
        == overall["probabilistic_weighted_rank"]
        == "1"
    )
    assert float(overall["coverage_90_gap"]) == pytest.approx(0.1)
    assert list(_read(tmp_path, "matrix_nrmse")[0]) == ["method", "dataset", *MASKS]
    assert len(_read(tmp_path, "matrix_crps")) == 10
    assert not _read(tmp_path, "incomplete")


def test_common_na_renormalizes_but_failure_has_no_ranking(tmp_path, config):
    dataset, kind = DATASETS[0], MASKS[0]
    no_ssim = {
        "ssim": None,
        "ssim_na_reason": "no_full_reference_window",
        "ssim_windows": 0,
    }
    rows = [
        _row("axes", dataset, kind, **no_ssim),
        _row("candidate", dataset, kind, nrmse=0.2, **no_ssim),
        _row("failed", dataset, kind, status="error"),
        _row("axes", dataset, MASKS[1]),
        _row("candidate", dataset, MASKS[1], nrmse=0.2),
        _row(
            "failed",
            dataset,
            MASKS[1],
            ssim=None,
            ssim_na_reason="no_full_reference_window",
        ),
    ]
    report(rows, config, tmp_path)
    groups = _read(tmp_path, "groups")
    ranking = _find(groups, method="candidate", dataset=dataset, mask_kind=kind)
    failed = _find(groups, method="failed", dataset=dataset, mask_kind=kind)
    incomplete_metric = _find(
        groups, method="failed", dataset=dataset, mask_kind=MASKS[1]
    )
    weights = _read(tmp_path, "effective_weights")
    ssim = _find(
        weights,
        dataset=dataset,
        mask_kind=kind,
        ranking="reconstruction",
        metric="ssim",
    )
    nrmse = _find(
        weights,
        dataset=dataset,
        mask_kind=kind,
        ranking="reconstruction",
        metric="nrmse",
    )
    overall = _find(_read(tmp_path, "overall"), method="candidate")

    assert ranking["ssim"] == "NA"
    assert ranking["ssim_na_reason"] == "no_full_reference_window"
    assert float(ranking["reconstruction_score"]) == pytest.approx(1 / 3)
    assert nrmse["effective_weight"] == "1.0"
    assert ssim["effective_weight"] == "0.0"
    assert ssim["status"] == "geometrically_unavailable"
    assert failed["n_cases_error"] == "1"
    assert failed["reconstruction_status"] == "incomplete_cases"
    assert failed["reconstruction_rank"] == "NA"
    assert (
        incomplete_metric["reconstruction_status"]
        == "method_metric_missing_or_inconsistent"
    )
    assert incomplete_metric["reconstruction_rank"] == "NA"
    assert overall["n_groups_scored"] == "2"
    assert overall["reconstruction_rank"] == "NA"
    assert len(_read(tmp_path, "incomplete")) > 2


def test_absent_replicate_is_excluded_from_comparison_and_pairing(tmp_path, config):
    dataset, kind = DATASETS[0], MASKS[0]
    rows = [
        _row("axes", dataset, kind),
        _row("axes", dataset, kind, rep=1, nrmse=0.8),
        _row("candidate", dataset, kind, nrmse=0.2, mode="quick"),
    ]
    report(rows, config, tmp_path)
    group = _find(
        _read(tmp_path, "groups"), method="candidate", dataset=dataset, mask_kind=kind
    )
    pair = _find(_read(tmp_path, "paired_differences"), method="candidate")
    assert group["ranking_scope"] == "diagnostic"
    assert group["n_cases_missing"] == "1"
    assert group["reconstruction_status"] == "incomplete_cases"
    assert group["reconstruction_rank"] == "NA"
    assert pair["n_pairs"] == "1"
    assert float(pair["delta_nrmse"]) == pytest.approx(-0.2)


def test_weight_changes_can_reverse_weighted_rank_without_predictions(tmp_path, config):
    dataset, kind = DATASETS[0], MASKS[0]
    rows = [
        _row("axes", dataset, kind, mode="exploratory"),
        _row("candidate", dataset, kind, nrmse=0.2, ssim=0.25, mode="exploratory"),
    ]
    output = tmp_path / "initial"
    report(rows, config, output)
    original = _find(
        _read(output, "groups"), method="candidate", dataset=dataset, mask_kind=kind
    )
    assert original["ranking_scope"] == "diagnostic"
    assert original["reconstruction_weighted_rank"] == "1"

    output = tmp_path / "updated"
    config["rankings"]["reconstruction"]["weights"] = {"ssim": 1}
    report(rows, config, output)
    updated = _find(
        _read(output, "groups"), method="candidate", dataset=dataset, mask_kind=kind
    )
    assert updated["reconstruction_rank"] == "1"
    assert updated["reconstruction_weighted_rank"] == "2"


def test_missing_weighted_metric_keeps_primary_rank_if_geometrically_unavailable(
    tmp_path, config
):
    dataset, kind = DATASETS[0], MASKS[0]
    rows = [
        _row(
            "axes", dataset, kind, ssim=None, ssim_na_reason="no_full_reference_window"
        )
    ]
    config["rankings"]["reconstruction"]["weights"] = {"ssim": 1}
    report(rows, config, tmp_path)
    group = _find(
        _read(tmp_path, "groups"), method="axes", dataset=dataset, mask_kind=kind
    )
    assert group["reconstruction_rank"] == "1"
    assert group["reconstruction_weighted_rank"] == "NA"


@pytest.mark.parametrize(
    ("weights", "message"),
    [
        ({"unknown": 1}, "unknown"),
        ({"nrmse": -1, "ssim": 2}, "nonnegative"),
        ({"nrmse": float("nan")}, "finite"),
        ({"nrmse": 0.9}, "sum to one"),
    ],
)
def test_invalid_weights_are_rejected(tmp_path, config, weights, message):
    config["rankings"]["reconstruction"]["weights"] = weights
    with pytest.raises(ValueError, match=message):
        report([], config, tmp_path)
