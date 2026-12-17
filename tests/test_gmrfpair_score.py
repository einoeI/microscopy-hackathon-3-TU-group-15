"""Paired H-pixel diagnostics and replay of the frozen tables."""

from dataclasses import replace

import numpy as np
import pytest

from research import gmrfpair as pair
from research import gmrfpair_replay as replay
from research import gmrfpair_score as score
from trustfill.api import Case
from trustfill.metrics import evaluate


def example():
    truth = np.arange(64, dtype=float).reshape(8, 8)
    truth[0, 0] = np.nan
    h = np.zeros_like(truth, dtype=bool)
    h[2:6, 3:6] = True
    return Case("a", "afm_height", "a", "group", 0, "blobs", 0, 0, truth, h)


def test_pixel_routes_use_same_pixels_for_axes_and_model():
    case = example()
    means = {"axes": np.zeros_like(case.truth), pair.FIT: np.ones_like(case.truth)}
    std = {k: {s: np.full_like(case.truth, 2.0) for s in replay.KINDS} for k in means}
    selected = case.holdout & (case.truth < 30)
    path = [(pair.FIT, "depth", selected)]
    result = score.paired_paths(case, path, means, std)["gmrfpair/depth"]
    expected = []
    for name in (pair.FIT, "axes"):
        values = evaluate(case.truth, selected, means[name], std[name]["constant"])
        expected.extend(values[k] for k in score.FIELDS)
    assert result["pixels"] == selected.sum()
    assert result["constant"] == result["distance"] == expected
    with pytest.raises(ValueError, match="outside H"):
        score.paired_paths(case, [(pair.FIT, "bad", ~selected)], means, std)
    with pytest.raises(ValueError, match="Duplicate"):
        score.paired_paths(case, path + path, means, std)


def test_all_replayed_variants_preserve_exclusions():
    c = example()
    sw = np.array([3, -0.0], dtype=np.float32)
    for case in (replace(c, dataset="stem"), replace(c, mask_kind="cutoff")):
        fields = {pair.SW: sw}
        replay.mixtures(case, {}, fields)
        assert all(fields[n] is sw for n in replay.ADDITIONS)


def test_independent_calibration_scales_excluded_cases():
    from trustfill.adapters import make_input
    from trustfill.api import Prediction
    from trustfill.calibration import Calibrator

    c = example()
    cutoff = replace(c, mask_kind="cutoff")
    x = make_input(cutoff, {}, 0)
    shared = Prediction(np.nan_to_num(c.truth) + 1)
    scales = []
    for error in (1, 3):
        model = Calibrator("constant")
        model.update(x, shared, c.truth, c.holdout, c.image_id, c.group_id)
        p = Prediction(np.nan_to_num(c.truth) + error)
        model.update(
            make_input(c, {}, 0), p, c.truth, c.holdout, c.image_id, c.group_id
        )
        scales.append(model.predict(x, shared)[c.holdout])
    assert np.all(scales[0] < scales[1])
