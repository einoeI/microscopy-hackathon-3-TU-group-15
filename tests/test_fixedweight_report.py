"""Matched controls, edge support and member path diagnostics for #39."""

from dataclasses import replace

import numpy as np
import pytest

from examples import fixedweight
from research import fixedweight_metrics as diagnostics
from research import fixedweight_report as comparison
from trustfill.adapters import make_input
from trustfill.api import DATASETS, MASKS, Case, Prediction
from trustfill.storage import save_json, save_prediction


def example():
    truth = np.array([[np.nan, 2, 4], [1, 2, 3]], dtype=np.float32)
    holdout = np.array([[0, 1, 1], [0, 0, 0]], dtype=bool)
    return Case("key", "stem", "tile", "group", 1, "blobs", 0, 42, truth, holdout)


def test_edges_skip_original_gaps_and_include_seams_and_interior():
    c = example()
    mean = np.array([[1e6, 3, 3], [1, 2, 3]], dtype=np.float32)
    metrics = diagnostics.edges(c, mean, 3)
    assert metrics["edge_pairs"] == 3
    assert metrics["edge_rmse"] == pytest.approx(np.sqrt(2) / 3)
    assert metrics["contrast_bias"] == pytest.approx(-2 / 9)
    isolated = np.where(c.holdout, c.truth, np.nan)
    isolated[0, 2] = np.nan
    empty = replace(c, truth=isolated, holdout=np.isfinite(isolated))
    assert diagnostics.edges(empty, mean, 1)["edge_rmse"] is None


def test_equal_eligible_keeps_zero_weights_excludes_nonadmitted_tv():
    x = make_input(example(), {}, 42)
    policies = {
        "selector": {
            "channels": {
                "stem": {
                    "fallback": {"blobs": {"route": "channel", "selected": "axes"}}
                }
            }
        },
        "lookup": {
            "cells": {"stem": {"blobs": {"route": "cell", "selected": "fourier"}}}
        },
    }
    names = fixedweight.names("stem", True)
    means = {n: np.full(x.image.shape, v, np.float32) for v, n in enumerate(names)}
    weights = dict.fromkeys(names[:-1], 0.0) | {"axes": 0.8, "fourier": 0.2}
    cell = {"route": "channel", "weights": weights}
    rows = comparison.predictions(means, x, cell, policies)
    assert np.all(rows["equal_eligible"] == 3.0)
    assert np.all(rows["equal_active"] == 2.0)
    assert np.all(rows["fixedweight"] == np.float32(0.8))
    assert np.all(rows["simple"] == 4.5)
    assert np.all(rows["selector"] == 0) and np.all(rows["lookup"] == 4)
    weights["tv"] = 0.0
    assert np.all(
        comparison.predictions(means, x, cell, policies)["equal_eligible"] == 3.5
    )


def test_scope_pooling_na_and_no_nonstem_fourier():
    def row(dataset, mask, image, fold, value, method="fixedweight"):
        return dict(
            dict.fromkeys(diagnostics.FIELDS, value),
            dataset=dataset,
            mask_kind=mask,
            image_id=image,
            method=method,
            fold=fold,
            ssim=value or None,
        )

    rows = [row("kpfm", "blobs", "a", 0, 0) for _ in range(5)]
    rows += [
        row("kpfm", "blobs", "b", 1, 0.4),
        row("stem", "cutoff", "c", 1, 1.0),
        row("stem", "cutoff", "c", 1, 0.8, "fourier"),
    ]
    summary = diagnostics.summaries(rows)
    full = summary["all/all"]["fixedweight"]
    assert full["nrmse"] == pytest.approx(0.6)
    assert full["ssim"] == pytest.approx(0.7)
    assert full["ssim_cases"] == 2
    assert "fourier" not in summary["all/all"]
    assert summary["all/without_stem"]["fixedweight"]["nrmse"] == 0.2
    assert summary["fold/1/without_cutoff"]["fixedweight"]["nrmse"] == 0.4
    assert summary["all/stem_cutoff"]["fourier"]["nrmse"] == 0.8


def test_mixed_member_pixels_use_mixture_and_its_own_sigma():
    c = example()
    fallback = np.array([[0, 1, 0], [0, 0, 0]], dtype=bool)
    meta = {
        "nlm": {
            "nlm_pixels": 2,
            "fallback_pixels": 1,
            "fallback_packbits_hex": np.packbits(fallback).tobytes().hex(),
        },
        "biharmonic": {"depth_fallback_pixels": 1, "fallback_reasons": {"size": 1}},
        "tv": {"converged": False},
    }
    mean = np.nan_to_num(c.truth)
    arr = {
        "fixedweight": (mean + 1, np.ones_like(mean)),
        "axes": (mean, np.ones_like(mean) * 0.1),
    }
    rows = {m: {"nrmse": 1, "crps": 2} for m in diagnostics.PAIR}
    path = {
        key: (n, v)
        for key, n, v in diagnostics.path_scores(
            c, {"route": "fallback_channel"}, meta, arr, rows
        )
    }
    assert path["cases/nlm/mixed"][0] == 2
    assert path["fallback_channel/stem"][0] == 2
    assert path["tv/limit"][0] == path["biharmonic/size+depth"][0] == 2
    n, values = path["pixels/nlm/fallback/one_axis"]
    assert n == 1
    assert values[0] == pytest.approx(1 / 3) and values[2] == 0
    assert values[1] > values[3]


def test_member_metadata_binds_bitmap_but_ignores_solver_time(tmp_path):
    metadata = {"fallback_bits": "first", "seconds": 1.5}
    save_prediction(
        tmp_path / "patch.npz", Prediction(np.zeros((3, 3)), metadata=metadata), 1.5
    )
    cell = {"weights": {"patch": 1.0, "axes": 0.0}, "route": "channel"}
    actual = dict(
        cell,
        candidates={"patch": fixedweight.path_metadata(dict(metadata, seconds=100.0))},
    )
    members = {"patch": {"path": "patch.npz"}}
    assert comparison.active_metadata(tmp_path, members, cell, actual) == {
        "patch": metadata
    }
    actual["candidates"]["patch"] = fixedweight.path_metadata({"fallback_bits": "new"})
    with pytest.raises(ValueError, match="routes"):
        comparison.active_metadata(tmp_path, members, cell, actual)


def test_group_sensitivity_refuses_to_drop_a_whole_cell():
    # Removing a KPFM pair on Fold 1 would erase all six KPFM cells.
    rows = []
    for dataset in DATASETS:
        for i in range(2):
            for mask in MASKS:
                group = "pair" if dataset == "kpfm" else f"{dataset}-{i}"
                c = replace(
                    example(),
                    dataset=dataset,
                    mask_kind=mask,
                    image_id=f"{dataset}-{i}",
                    group_id=group,
                )
                rows.append((c, 2, [float(i), -float(i)]))
    result = diagnostics.leave_one_out(rows)
    assert result["fold1"]["groups"] == 8
    assert result["fold1_without_stem"]["groups"] == 6
    assert result["all"]["min"] == pytest.approx([0.4, -0.6])
    assert result["without_stem"]["max"] == pytest.approx([0.625, -0.375])


def test_common_mode_weights_preserve_a_stable_sum(tmp_path):
    def model(v):
        return {
            "cells": {
                d: {
                    m: {"weights": {"harmonic": v, "patch_smooth": 1 - v}}
                    for m in MASKS
                }
                for d in DATASETS
            }
        }

    for k in range(5):
        save_json(tmp_path / str(k) / "model.pt", model(k / 4))
        save_json(
            tmp_path / str(k) / "inner.json",
            {"winner_models": [model(i / 2) for i in range(3)]},
        )
    stats = diagnostics.stability(tmp_path)
    channel = stats["stem/lakes/harmonic"]
    total = stats["stem/lakes/harmonic+patch_smooth"]
    assert channel["outer_sd"] > 0.3 and min(channel["inner_sd"]) > 0.4
    assert total["outer_sd"] == 0 and not any(total["inner_sd"])
    assert "kpfm/lakes/fourier" not in stats
