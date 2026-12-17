import json

import numpy as np
import pytest

from research.cutoffdepth import (
    CutoffDepthCalibrator,
    case_weights,
    choose,
)
from trustfill.api import Input, Prediction
from trustfill.calibration import Calibrator


def _case(slope, *, kind="cutoff", dataset="afm_height", rows=160, cols=6, seed=0):
    """Row 0 is measured. Errors grow linearly with the distance to it."""
    rng = np.random.default_rng(seed)
    truth = np.zeros((rows, cols))
    truth[0] = [0, 1] * (cols // 2)
    mask = np.zeros_like(truth, dtype=bool)
    mask[1:] = True
    if kind != "cutoff":
        mask[1:, ::2] = False
    depth = np.arange(rows, dtype=float)[:, None] * np.ones((1, cols))
    signs = rng.choice([-1.0, 1.0], size=truth.shape)
    truth = np.where(mask, signs * (0.02 + slope * depth), truth)
    image = np.where(mask, np.nan, truth)
    x = Input(image, mask, dataset, kind, {}, 0)
    p = Prediction(np.where(mask, 0.0, image).astype(np.float32))
    return x, p, truth, mask.copy()


def _fit(variant, cases, groups):
    cal = CutoffDepthCalibrator(variant)
    plain = Calibrator("distance")
    for (x, p, truth, holdout), (image, group) in zip(cases, groups, strict=True):
        cal.update(x, p, truth, holdout, image, group)
        plain.update(x, p, truth, holdout, image, group)
    return cal, plain


GROUPS = [("a", "g1"), ("b", "g2"), ("c", "g3")]


@pytest.mark.parametrize("variant", ["edges", "power"])
def test_deeper_cutoff_pixels_get_larger_sigma(variant):
    cases = [_case(0.002, seed=s) for s in range(3)]
    cal, plain = _fit(variant, cases, GROUPS)
    x, p, _, _ = _case(0.002, seed=9)
    sigma, base = cal.predict(x, p), plain.predict(x, p)
    column = sigma[:, 0]
    # Below 32 px the sigma is exactly `distance`.
    np.testing.assert_array_equal(sigma[:32], base[:32])
    # `distance` is flat from 32 px, the variants keep growing.
    assert np.ptp(base[32:, 0]) == 0
    assert column[100] > column[50] > column[33]
    assert column[150] > base[150, 0]


def test_power_law_recovers_growth_and_flat_errors():
    growing, _ = _fit("power", [_case(0.002, seed=s) for s in range(3)], GROUPS)
    flat, plain = _fit("power", [_case(0.0, seed=s) for s in range(3)], GROUPS)
    assert growing.state()["cutoff_depth"]["alpha"] > 0.5
    assert flat.state()["cutoff_depth"]["alpha"] == 0
    x, p, _, _ = _case(0.0, seed=9)
    np.testing.assert_allclose(flat.predict(x, p), plain.predict(x, p), rtol=1e-12)


@pytest.mark.parametrize("variant", ["distance", "edges", "power"])
def test_other_mask_kinds_are_identical_to_distance(variant):
    cases = [_case(0.002, seed=s) for s in range(3)]
    cases += [_case(0.002, kind="blobs", seed=s) for s in range(3)]
    cal, plain = _fit(variant, cases, GROUPS * 2)
    for kind in ("blobs", "scan_lines"):
        x, p, _, _ = _case(0.002, kind=kind, seed=7)
        x = Input(x.image, x.mask, x.dataset, kind, {}, 0)
        assert cal.predict(x, p).tobytes() == plain.predict(x, p).tobytes()
    # Another channel without own cutoff support is untouched as well.
    x, p, _, _ = _case(0.002, dataset="stem", seed=7)
    assert cal.predict(x, p).tobytes() == plain.predict(x, p).tobytes()


@pytest.mark.parametrize("variant", ["edges", "power"])
def test_single_group_falls_back_to_distance(variant):
    cases = [_case(0.002, seed=s) for s in range(3)]
    cal, plain = _fit(variant, cases, [("a", "g"), ("b", "g"), ("c", "g")])
    x, p, _, _ = _case(0.002, seed=9)
    assert cal.predict(x, p).tobytes() == plain.predict(x, p).tobytes()


def test_unsupported_deep_class_keeps_the_32_px_class():
    # Only one group reaches beyond 96 px, two groups reach 64 to 96 px.
    cases = [_case(0.002, seed=0), _case(0.002, rows=96, seed=1)]
    cal, plain = _fit("edges", cases, [("a", "g1"), ("b", "g2")])
    bins = cal.state()["cutoff_depth"]["datasets"]["afm_height"]
    assert [b["groups"] for b in bins] == [2, 2, 2, 1]
    x, p, _, _ = _case(0.002, seed=9)
    sigma, base = cal.predict(x, p), plain.predict(x, p)
    np.testing.assert_array_equal(sigma[96:], base[96:])
    assert sigma[80, 0] > sigma[50, 0] > sigma[40, 0]
    assert sigma[80, 0] != base[80, 0]


@pytest.mark.parametrize("variant", ["edges", "power"])
def test_frozen_state_round_trips_through_json(variant):
    cal, _ = _fit(variant, [_case(0.002, seed=s) for s in range(3)], GROUPS)
    state = json.loads(json.dumps(cal.state(), allow_nan=False))
    frozen = CutoffDepthCalibrator.from_state(state)
    x, p, _, _ = _case(0.002, seed=9)
    assert frozen.predict(x, p).tobytes() == cal.predict(x, p).tobytes()
    assert state["kind"] == "distance"


def test_selection_prefers_the_simpler_variant_within_tolerance():
    assert choose({"distance": 1.0, "power": 0.9995, "edges": 0.9992}) == "distance"
    assert choose({"distance": 1.0, "power": 0.9975, "edges": 0.997}) == "power"
    assert choose({"distance": 1.0, "power": 0.999, "edges": 0.99}) == "edges"
    assert choose({}) == "distance"


def test_case_weights_balance_cells_images_and_replicates():
    class C:
        def __init__(self, d, k, i):
            self.dataset, self.mask_kind, self.image_id = d, k, i

    rows = [C("a", "cutoff", "1"), C("a", "cutoff", "1"), C("a", "cutoff", "2")]
    rows += [C("b", "blobs", "3")]
    np.testing.assert_allclose(case_weights(rows), [0.125, 0.125, 0.25, 0.5])
