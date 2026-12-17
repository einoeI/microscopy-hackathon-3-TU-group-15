"""Paired controls, route coverage and leave-one-group-out diagnostics."""

import numpy as np
import pytest

from examples import finalmix
from research import finalists_report, fixedweight_metrics
from research import finalmix_metrics as metrics
from research import finalmix_report as comparison
from tests.helpers import edge_case, grouped_cells
from trustfill.adapters import make_input
from trustfill.api import MASKS


def test_control_means_do_not_reintroduce_screened_cs_or_tv():
    x = make_input(edge_case(), {}, 42)
    raw = {
        n: np.full_like(x.image, i)
        for i, n in enumerate(finalmix.names("stem", True, True))
    }
    cell = {"weights": {"wavelet": 0.75, "fourier": 0.25, "axes": 0.0}}
    policy = {"cells": {"stem": {"blobs": cell}}, "tv": False}
    model = dict.fromkeys(("fixedweight", "finalmix", "finalmix4"), policy)
    model.update(start="half", cs=False)
    y = comparison.predictions(raw, x, model)
    expected = np.mean([raw[n] for n in raw if n not in ("cs", "tv")], axis=0)
    np.testing.assert_array_equal(y["equal_eligible"], expected)
    np.testing.assert_array_equal(
        y["equal_active"], (raw["wavelet"] + raw["fourier"]) / 2
    )
    np.testing.assert_array_equal(
        y["finalmix_start"], (raw["harmonic"] + raw["fourier"]) / 2
    )
    model["start"] = "finalmix"
    y = comparison.predictions(raw, x, model)
    np.testing.assert_array_equal(y["finalmix_start"], y["finalmix"])
    assert y["finalmix"].dtype == np.float32
    assert "cs" in y  # still available as a specialist control


def test_stage_verification_rejects_mismatched_start_and_members():
    c = edge_case()
    cell = {"route": "channel", "weights": {"axes": 1.0}}
    policy = {"cells": {"stem": {"blobs": cell}}}
    model = {"finalmix": policy, "finalmix4": policy, "start": "finalmix"}
    outputs = {
        n: {"route": "channel", "candidates": {"axes": {}}} for n in finalmix.VARIANTS
    }
    outputs["finalmix_refine"].update(
        kind="refine", stage={"start": "finalmix"}, start_sha256="wrong"
    )
    with pytest.raises(ValueError, match="refine input"):
        comparison.verify_paths(c, model, {"axes": {}}, outputs, c.truth)
    with pytest.raises(ValueError, match="members"):
        comparison.verify_paths(
            c, model, {"axes": {"fallback": "changed"}}, outputs, c.truth
        )


def test_paths_score_the_actual_refined_output_including_partial_fallback_pixels():
    c = edge_case()
    # The #69 scorer delegates all original paths to #39 with the actual refined arrays.
    fallback = np.array([[0, 1, 0], [0, 0, 0]], dtype=bool)
    metadata = {
        "nlm": {
            "nlm_pixels": 2,
            "fallback_pixels": 1,
            "fallback_packbits_hex": np.packbits(fallback).tobytes().hex(),
        },
        "tv": {"converged": False},
        "biharmonic": {"depth_fallback_pixels": 1, "fallback_reasons": {"size": 1}},
        "gmrf_aniso": {
            "fallback_reasons": {"excursion": 1},
            "depth_fallback_pixels": 1,
            "ratio_source": "visible",
            "ratio_raw": 12,
            "ratio": 10,
        },
        "wavelet": {"path": "limit"},
        "cs": {"converged": False},
    }
    mean = np.nan_to_num(c.truth)
    arrays = {
        "finalmix_refine": (mean + 1, np.ones_like(mean)),
        "axes": (mean, np.ones_like(mean) * 0.1),
    }
    rows = {n: {"nrmse": 1, "crps": 2} for n in arrays}
    paths = {
        key: (size, values)
        for key, size, values in metrics.path_scores(
            c,
            "finalmix_refine",
            {"route": "fallback_channel"},
            metadata,
            {"stage": {"start": "finalmix", "path": "tolerance"}},
            arrays,
            rows,
        )
    }
    assert {k for k in paths if k.startswith("active/")} == {"active/6"}
    for key in (
        "cases/nlm/mixed",
        "tv/limit",
        "biharmonic/size+depth",
        "gmrf_aniso/excursion+depth",
        "direction/visible_clipped",
        "wavelet/limit",
        "cs/limit",
        "refine/tolerance",
        "start/finalmix",
        "fallback_channel/stem",
    ):
        assert paths[key][0] == 2
    count, values = paths["pixels/nlm/fallback/one_axis"]
    assert count == 1 and values[0] == pytest.approx(1 / 3) and values[2] == 0
    assert values[1] > values[3]  # Each method uses its own calibrated sigma.


@pytest.mark.parametrize("report", [finalists_report, fixedweight_metrics, metrics])
def test_pool_folds_before_images_and_cells_and_exclude_missing_scores(report):
    # Five repeats, an uneven fold split and a second cell with a single image.
    rows = []
    for image, value in enumerate([0, 0.3, 0.6, 0.9]):
        stem = image == 3
        row = dict(
            dataset="stem" if stem else "kpfm",
            mask_kind="cutoff" if stem else "blobs",
            image_id=str(image),
            method="test",
            fold=int(image > 0),
            crps=value,
            nrmse=value,
            ssim=value or None,
            edge_rmse=None,
        )
        rows.extend([row] * (1 if image else 5))
    result = report.summaries(rows)
    full = result["all/all"]["test"]
    assert full["nrmse"] == full["crps"] == pytest.approx(0.6)
    assert full["ssim"] == pytest.approx(0.675)
    assert result["all/without_stem"]["test"]["crps"] == pytest.approx(0.3)
    assert result["fold/1/without_cutoff"]["test"]["nrmse"] == pytest.approx(0.45)
    assert result["fold/1/stem_cutoff"]["test"]["crps"] == pytest.approx(0.9)
    if report is not finalists_report:
        assert full["ssim_cases"] == 3


def test_specialists_never_enter_a_full_channel_rank():
    row = dict.fromkeys(fixedweight_metrics.FIELDS, 0.8)
    row.update(dataset="stem", image_id="img", fold=0)
    # #69 uses the #39 scorer for Fourier and adds CS on the same support.
    names = ("cs", "fourier")
    rows = [
        dict(row, mask_kind=m, method=n) for m in MASKS for n in (*names, "finalmix")
    ]
    result = metrics.summaries(rows)
    for name in names:
        assert name not in result["all/all"]
        assert name not in result["fold/0/without_cutoff"]
        assert result["all/dataset/stem"][name]["cases"] == 6
        assert result["fold/0/stem_cutoff"][name]["cases"] == 1
        assert result["all/stem_cutoff"][name]["nrmse"] == 0.8


def test_leave_out_whole_multichannel_group_and_compare_width_to_gain():
    # The first provenance group spans all channels and has five repeats.
    # It must not get extra weight or be partly retained in a deletion.
    pairs = []
    methods = (*finalmix.VARIANTS, "finalmix_start")
    for i, c in grouped_cells([5, 1, 1]):
        delta = (0.2, -0.1, 0.0)[i]
        rows = {n: {"nrmse": 1.0, "crps": 0.5} for n in methods}
        rows["fixedweight"] = {"nrmse": 1.0 + delta, "crps": 0.6}
        pairs.append((c, rows))
    result = metrics.sensitivity(pairs)["fixedweight-finalmix"]["all"]
    assert result["groups"] == 3
    np.testing.assert_allclose(result["gain"], [1 / 30, 0.1])
    np.testing.assert_allclose(result["min"], [-0.05, 0.1])
    np.testing.assert_allclose(result["max"], [0.1, 0.1])
    assert result["inconclusive"] == [True, False]
