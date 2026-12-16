"""Accounting for mixed routes must respect the original gaps and group weights."""

from dataclasses import replace

import numpy as np
import pytest

from research.nlm_paths import _aggregate, _routes
from trustfill.api import Case


def _case():
    truth = np.ones((4, 5))
    truth[0, 0] = np.nan
    holdout = np.zeros_like(truth, dtype=bool)
    holdout[-1, :] = holdout[:, -1] = True
    holdout[1, 1:3] = True
    return Case("a", "stem", "i", "g", 0, "lakes", 0, 1, truth, holdout)


def test_routes_split_heldout_pixels_only():
    case = _case()
    fallback = np.isnan(case.truth) | case.holdout
    fallback[1, 2] = False
    metadata = {
        "fallback_packbits_hex": np.packbits(fallback).tobytes().hex(),
        "fallback_pixels": int(fallback.sum()),
        "nlm_pixels": 1,
    }
    paths = dict(_routes(case, metadata))
    assert paths["nlm"][1, 2]
    assert paths["fallback"].sum() == 9
    assert paths["fallback_no_axis_median"][-1, -1]
    assert paths["fallback_both_axes"][1, 1]
    assert paths["fallback_one_axis"].sum() == 7
    parts = [v for k, v in paths.items() if k != "fallback"]
    np.testing.assert_array_equal(np.sum(parts, axis=0), case.holdout)
    cutoff = dict(_routes(replace(case, mask_kind="cutoff"), metadata))
    np.testing.assert_array_equal(cutoff["fallback_cutoff_median"], paths["fallback"])
    with pytest.raises(ValueError, match="Inconsistent route"):
        dict(_routes(case, {**metadata, "nlm_pixels": 0}))


def test_path_summary_weights_images_and_groups_equally():
    case = _case()
    rows = [
        (case, 3, [0.0]),
        (replace(case, replicate=1), 1, [0.2]),
        (replace(case, image_id="j"), 8, [0.3]),
        (replace(case, dataset="kpfm"), 6, [0.6]),
    ]
    groups, cases, pixels, score = _aggregate(rows)
    assert (groups, cases, pixels) == (2, 4, 18)
    assert score == pytest.approx(0.4)
