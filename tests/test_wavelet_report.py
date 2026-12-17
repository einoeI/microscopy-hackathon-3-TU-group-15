"""Checks on the offline-only edge, spectrum and selection diagnostics."""

from types import SimpleNamespace

import numpy as np
import pytest

from research import wavelet_report as diagnostics
from research import wavelet_train as train
from trustfill.api import DATASETS, MASKS, Prediction
from trustfill.storage import encode, save_prediction


def test_edges_only_consider_known_pairs_touching_holdout():
    truth = np.arange(14, dtype=float)[None, :]
    truth[0, 0] = -100  # strongest, but neither endpoint in H
    truth[0, 5] = np.nan  # unobserved before the extra masking
    truth[0, 9:] += 10
    h = np.ones_like(truth, dtype=bool)
    h[0, :2] = h[0, 5] = h[0, 8] = False
    a, b, targets = diagnostics.edge_indices(truth, h)
    np.testing.assert_array_equal(a, [8])
    np.testing.assert_array_equal(b, [9])
    np.testing.assert_array_equal(targets, [9])
    case = SimpleNamespace(holdout=h, truth=truth)
    pred = np.nan_to_num(truth)
    pred[0, 9] -= 2
    n, pixels, scores = diagnostics.edges(case, {"test": (pred, None, {})}, 40.0)
    assert (n, pixels) == (1, 1)
    assert scores["test"] == pytest.approx((0.05, 0.05))
    assert not diagnostics.edge_indices(truth, np.zeros_like(h))[0].size


def test_grid_and_fit_amplitudes_remove_dc_and_use_only_h():
    y, x = np.indices((16, 16))
    h = y < 8
    phase = np.cos(2 * np.pi * x / 4)
    error = 5.0 + phase
    error[~h] = 1e5
    info = {"fallback": None, "frequency_yx": [[0, 0.25]]}
    case = SimpleNamespace(holdout=h, truth=np.zeros_like(error))
    arrays = {"fourier": (error, None, info)}
    grid, lattice = diagnostics.periodic(case, arrays, 2.0)
    assert grid["fourier"] == pytest.approx(0.25)
    assert lattice["fourier"] == pytest.approx(0.25)
    info["fallback"] = "weak_peaks"
    assert not diagnostics.periodic(case, arrays, 2.0)[1]
    assert diagnostics.grid_amplitude(2 * (x[h] % 2) + 10, y[h], x[h]) == pytest.approx(
        1
    )


def test_paired_averages_preserve_image_and_cell_weights():
    def row(dataset, image, score):
        case = SimpleNamespace(dataset=dataset, mask_kind="lakes", image_id=image)
        return case, 1, {"wavelet": (score, 1.0)}

    result = diagnostics.summary(
        [
            row("stem", "a", 0),
            row("stem", "a", 2),
            row("stem", "b", 3),
            row("kpfm", "c", 6),
        ]
    )
    assert result["groups"] == 2
    assert result["cases"] == 4
    assert result["wavelet"] == [4.0, 1.0]


def test_selection_uses_candidate_order_and_excludes_controls(monkeypatch):
    cases = [
        SimpleNamespace(
            dataset=d,
            mask_kind=m,
            image_id=d,
            case_id=f"{d}/{m}",
            holdout=np.ones((1, 1), dtype=bool),
        )
        for d in DATASETS
        for m in MASKS
    ]
    nrmse = [0.0] * 3 + [2.0, 1.0, 1.0] + [4.0] * 9
    monkeypatch.setattr(train, "compare", lambda _: (nrmse, ["limit"] * 12))
    result = train.select(cases)
    assert result["selected"] == train.GRID[1]
    assert result["trials"][1]["paths"] == {"limit": 30}
    config = train.experiment(result["selected"])
    methods = config["methods"]
    assert set(methods) == set(diagnostics.METHODS)
    assert all(m["calibration"] == "constant" for m in methods.values())
    assert methods["wavelet_swap"]["params"] == dict(result["selected"], start="axes")


def test_report_rejects_mismatched_archives(tmp_path):
    c = SimpleNamespace(
        case_id="stem/image/blobs/0",
        fold=0,
        truth=np.array([[0.0, 1.0, np.nan]]),
        holdout=np.array([[False, True, False]]),
    )
    row = {"method": "wavelet", "n_holdout": 1, "nrmse": 0.5, "data_range": 1.0}
    p = Prediction(np.array([[0, 0.5, 0]], dtype=np.float32))
    path = tmp_path / "wavelet" / "0" / f"{c.case_id}.npz"
    std = np.array([[0, 0.1, 0.1]], dtype=np.float32)
    save_prediction(path, p, 0.1, std=std, row=encode(row))
    np.testing.assert_array_equal(diagnostics._load(tmp_path, c, row)[0], p.mean)
    with pytest.raises(ValueError, match="Unpaired prediction"):
        diagnostics._load(tmp_path, c, dict(row, nrmse=0))
    p.mean[0, 1] = 0.8
    save_prediction(path, p, 0.1, std=std, row=encode(row))
    with pytest.raises(ValueError, match="Invalid arrays"):
        diagnostics._load(tmp_path, c, row)
