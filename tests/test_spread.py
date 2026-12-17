"""Small, deterministic fixtures for the paired #29 analysis."""

from collections import defaultdict

import numpy as np
import pytest

from research import spread
from trustfill.adapters import make_input
from trustfill.api import Case, Prediction
from trustfill.calibration import Calibrator
from trustfill.metrics import evaluate
from trustfill.storage import save_json, save_prediction


def test_distance_uses_remaining_measurements_and_scores_only_h():
    mask = np.ones((1, 34), dtype=bool)
    mask[0, 0] = False
    h = mask.copy()
    h[0, 3] = False  # Originally missing. Not a measurement or a target.
    parts = dict(spread.bands(mask, h))
    assert np.array_equal(sum(parts.values()), h)
    assert [int(region.sum()) for region in parts.values()] == [1, 1, 4, 8, 16, 2]
    for i, boundary in enumerate((1, 2, 4, 8, 16, 32)):
        assert parts[i][0, boundary]
    mask = np.ones((3, 3), dtype=bool)
    mask[0, 0] = False
    parts = dict(spread.bands(mask, mask))
    assert parts[0][1, 1] and parts[1][1, 2]  # Euclidean, not Manhattan.


def test_band_metrics_use_image_range_and_detect_mismatched_cases():
    t = np.array([[0, 1, 2, np.nan, 4, 5]], dtype=float)
    h = np.array([[False, True, True, False, True, True]])
    c = Case("a", "stem", "a", "a", 0, "cutoff", 0, 42, t, h)
    mu = np.zeros_like(t)
    sd = np.ones_like(t)
    regions = list(spread.bands(make_input(c, {}, 1).mask, h))
    full = evaluate(t, h, mu, sd)
    parts = dict(spread.regional_scores(c, regions, mu, sd, full))
    assert parts[0]["nrmse"] == 0.2
    assert parts[0]["unc_err_corr"] is None
    assert parts[2]["unc_err_corr"] == 0
    assert parts[2]["calib_error"] == pytest.approx((0.5 + 0.8 + 0.9 + 0.95) / 4)
    for k in ("nrmse", "crps", "coverage_90"):
        with pytest.raises(ValueError, match="disagree"):
            list(spread.regional_scores(c, regions, mu, sd, {**full, k: full[k] + 0.1}))


def test_illustration_filter_does_not_change_frequencies_or_break_median_ties():
    def row(key, cov, **extra):
        return {
            "case_id": key,
            "method": "strongweight_distance",
            "dataset": "afm_height",
            "n_holdout": 1024,
            "coverage_90": cov,
            "varying": True,
            **extra,
        }

    rows = [
        row("z", 0.64),
        row("a", 0.8),
        row("b", 0.99),
        row("c", 1.0),
        row("d", 0.993),
        row("e", 0.11, dataset="stem"),
        row("f", 0.11, n_holdout=1023),
        row("g", 1.0, varying=False),
        row("h", 0.9, method="axes"),
    ]
    counts, examples = spread.examples(rows)
    assert counts["strongweight_distance"] == {"narrow": 4, "wide": 4}
    assert counts["axes"] == {"narrow": 0, "wide": 0}
    assert examples["narrow"]["case_id"] == "a"
    assert examples["wide"]["case_id"] == "d"
    assert examples["wide"]["eligible"] == 3
    assert spread.examples(rows[5:])[1] == {}


def test_axes_calibration_rotates_groups_and_preserves_channel_fallback(tmp_path):
    run, std = tmp_path / "full", tmp_path / "standard"
    info = {
        "manifest": "test",
        "software": {},
        "models": {"axes": {}},
        "config": {"seed": 1, "methods": {"axes": {}}},
    }
    save_json(run / "run.json", info)
    folder = spread.calibration.raw_folder(run, info, "axes", 0)
    cases = []
    for k in range(5):
        c = Case(
            str(k),
            "kpfm",
            str(k),
            str(k),
            k,
            "cutoff",
            0,
            1,
            np.array([[0.0, 2.0, 1.0]]),
            np.array([[False, False, True]]),
        )
        cases.append(c)
        x = make_input(c, {}, 1)
        p = Prediction(np.array([[0.0, 2.0, k + 2.0]], dtype=np.float32))
        save_prediction(folder / f"{c.case_id}.npz", p, 0)
        for label, kind in zip(spread.AXES, spread.KINDS, strict=True):
            fit = Calibrator(kind)
            fit.update(x, p, c.truth, c.holdout, c.image_id, c.group_id)
            state = dict(fit.state(), failed_channels={})
            if kind == "constant":
                save_json(run / "axes" / str((k - 1) % 5) / "calibration.json", state)
            if k == 1:
                save_json(std / label / "0/calibration.json", state)
    states, _ = spread.axes_states(cases, run, std)
    for k, s in states.items():
        assert s["constant"]["datasets"]["kpfm"]["relative_std"] == ((k + 1) % 5 + 1) / 2
        paths = defaultdict(list)
        spread.axes_paths(paths, cases[k], make_input(cases[k], {}, 1), s["distance"], [], [0] * 6)
        assert set(paths) == {"sigma/channel", "axes/cutoff_median"}
    save_json(std / "axes_mask/0/calibration.json", states[1]["mask"])
    with pytest.raises(ValueError, match="different Standard"):
        spread.axes_states(cases, run, std)
