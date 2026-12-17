"""Contract, numerical hand-off, and the four frozen experiments for #62."""

import json
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

from examples import cascade, harmonic, nlm, patch
from research.cascade_train import EXPERIMENTS, select
from research.nlm_paths import _routes
from research.patch_report import fallback_map
from trustfill.adapters import checked_prediction, resolve
from trustfill.api import MASKS, Case, Input, Prediction
from trustfill.reference import axes
from trustfill.runner import validate
from trustfill.storage import fingerprint


def _input():
    y, x = np.indices((65, 53))
    mask = y >= 37
    image = 13.123456789 + np.cos(x / 4) + y / 12
    return Input(np.where(mask, np.nan, image), mask, "stem", "cutoff", {}, 62)


def _build(first):
    kind = "support" if first in ("nlm", "patch") else "residual"
    return cascade.build({"kind": kind, "stages": [first, "harmonic"]})


@pytest.mark.parametrize("experiment", EXPERIMENTS)
def test_pairs_share_params_sources_and_seeds_with_controls(experiment):
    spec = json.loads(Path(f"configs/{experiment}.json").read_text())
    validate(spec)
    methods = spec["methods"]
    assert spec["seed"] == 152026 and set(spec["masks"]) == set(MASKS)
    assert {m["calibration"] for m in methods.values()} == {"constant"}
    assert {"axes", "harmonic", "patch_smooth"} <= methods.keys()
    for name in EXPERIMENTS[experiment]:
        method = methods[name]
        first, last = method["params"]["stages"]
        equal = methods["equal_" + first]
        assert equal["factory"] == "examples.equal:build"
        paths = equal["params"]["candidates"]
        assert paths == {
            first: cascade._FIRST[method["params"]["kind"]][first],
            last: "configs/harmonic.json",
        }
        for stage, path in paths.items():
            member = json.loads(Path(path).read_text())["methods"][stage]
            assert methods[stage] == {**member, "calibration": "constant"}
            for entry in (method, equal):
                assert path in entry["sources"]
                assert (
                    fingerprint(member, [0])["files"].items()
                    <= fingerprint(entry, [0])["files"].items()
                )
        x = _input()
        f = resolve(method["factory"])(method["params"])
        y = f(x)
        assert np.isfinite(y.mean).all() and y.samples is y.std_raw is None
        np.testing.assert_array_equal(y.mean[~x.mask], x.image[~x.mask])
        json.dumps(y.metadata, allow_nan=False)
        for stage in y.metadata["stages"]:
            assert stage["seconds"] >= 0
            assert stage["fraction"] == stage["pixels"] / x.mask.sum()
        bad = replace(x, image=np.where(x.mask, 1e30, x.image))
        np.testing.assert_array_equal(f(bad).mean, y.mean)
        checked_prediction(x, y)


@pytest.mark.parametrize("name", ["nlm", "patch"])
def test_support_matches_independent_bitmaps_on_both_sides_of_cutoff(name):
    x = _input()
    p = (nlm if name == "nlm" else patch).predict(x)
    y = _build(name)(x)
    case = Case(
        "c", "stem", "i", "g", 0, "cutoff", 0, 62, np.where(x.mask, 0, x.image), x.mask
    )
    rest = (
        dict(_routes(case, p.metadata))["fallback"]
        if name == "nlm"
        else fallback_map(x.mask, p.metadata)
    )
    take = x.mask & ~rest
    assert take.any() and rest.any()
    np.testing.assert_array_equal(y.mean[take], p.mean[take])
    np.testing.assert_array_equal(y.mean[rest], harmonic.predict(x).mean[rest])
    assert [s["pixels"] for s in y.metadata["stages"]] == [take.sum(), rest.sum()]
    assert y.metadata["stages"][0]["fallback"] == "unsupported"


@pytest.mark.parametrize("name", ["nlm", "patch"])
def test_support_never_promotes_estimates_to_measurements(monkeypatch, name):
    x = _input()
    seen = []

    def spy(fn):
        def observe(child):
            assert child.seed == x.seed and child.mask_kind == x.mask_kind
            assert child.dataset == x.dataset
            assert not child.image.flags.writeable and not child.mask.flags.writeable
            np.testing.assert_array_equal(child.mask, x.mask)
            np.testing.assert_array_equal(child.image, x.image)
            seen.append(fn)
            return fn(child)

        return observe

    module = nlm if name == "nlm" else patch
    monkeypatch.setattr(module, "predict", spy(module.predict))
    monkeypatch.setattr(harmonic, "predict", spy(harmonic.predict))
    _build(name)(replace(x, image=np.nan_to_num(x.image, nan=99)))
    assert len(seen) == 2


@pytest.mark.parametrize("name", ["nlm", "patch"])
def test_pure_paths_use_support_even_when_both_members_predict_same_value(name):
    x = _input()
    one = np.zeros_like(x.mask)
    one[20, 20] = True
    for missing, fraction in [(one, 1), (~one, 0)]:
        child = replace(x, image=np.where(missing, np.nan, 7.0), mask=missing)
        y = _build(name)(child)
        a, b = y.metadata["stages"]
        assert a["fraction"] == fraction and b["fraction"] == 1 - fraction
        assert (b["seconds"] == 0) == bool(fraction)
        np.testing.assert_allclose(y.mean, 7)


def test_nlm_corrupt_or_visible_fallback_rejected():
    x = _input()
    m = nlm.predict(x).metadata
    with pytest.raises(ValueError, match="length"):
        cascade.fallback_pixels("nlm", x.mask, {**m, "fallback_packbits_hex": ""})
    bits = np.packbits(~x.mask).tobytes().hex()
    with pytest.raises(ValueError, match="inconsistent"):
        cascade.fallback_pixels("nlm", x.mask, {**m, "fallback_packbits_hex": bits})


def test_residual_is_signed_float64_in_original_units_without_clipping(monkeypatch):
    x = _input()
    raw = np.where(x.mask, 60.0, x.image + 100.123456789)
    error = x.image - raw

    def fake_trend(child):
        np.testing.assert_array_equal(child.image, x.image)
        return Prediction(raw.copy(), metadata={"fallback": None})

    def check_second(child):
        np.testing.assert_array_equal(child.mask, x.mask)
        np.testing.assert_array_equal(child.image, error)
        assert not child.image.flags.writeable
        assert (child.seed, child.dataset, child.mask_kind) == (62, "stem", "cutoff")
        return Prediction(
            np.full(x.mask.shape, -100.123456789), metadata={"fallback_reason": None}
        )

    monkeypatch.setattr(cascade, "trend", fake_trend)
    monkeypatch.setattr(harmonic, "predict", check_second)
    out = _build("gaussian")(replace(x, image=np.nan_to_num(x.image, nan=52)))
    np.testing.assert_array_equal(out.mean[x.mask], 60.0 - 100.123456789)
    np.testing.assert_array_equal(out.mean[~x.mask], x.image[~x.mask])
    assert [s["fraction"] for s in out.metadata["stages"]] == [1, 1]


def test_real_lattice_adds_harmonic_residual_and_preserves_affine_units():
    r, c = np.indices((96, 112))
    mask = r >= 67
    values = 7 + 4 * np.cos(2 * np.pi * (0.0813 * r + 0.124 * c) + 0.7)
    values += 2.5 * np.cos(2 * np.pi * (-0.144 * r + 0.026 * c) - 1.4) + r / 160
    x = replace(_input(), image=np.where(mask, np.nan, values), mask=mask)
    p = cascade.trend(replace(x, config={"max_peaks": 12, "phase_sigma": 4}))
    assert p.metadata["fallback"] is None
    assert not np.array_equal(p.mean[~mask], x.image[~mask])
    np.testing.assert_array_equal(
        checked_prediction(x, p).mean[~mask], x.image[~mask].astype(np.float32)
    )
    residual = harmonic.predict(replace(x, image=x.image - p.mean))
    predict = _build("lattice")
    y = predict(x)
    np.testing.assert_array_equal(y.mean[mask], (p.mean + residual.mean)[mask])
    scaled = predict(replace(x, image=3.25 * x.image - 123.75))
    np.testing.assert_allclose(scaled.mean, 3.25 * y.mean - 123.75, atol=1e-10, rtol=0)


def test_sparse_fourier_fallback_equals_gaussian_and_solver_sees_residual(monkeypatch):
    x = _input()
    x = replace(x, image=x.image[33:41, :9], mask=x.mask[33:41, :9])
    p = _build("lattice")(x)
    assert p.metadata["stages"][0]["fallback"] == "sparse"
    np.testing.assert_array_equal(p.mean, _build("gaussian")(x).mean)
    monkeypatch.setattr(harmonic, "spsolve", lambda *args: np.nan)
    y = _build("lattice")(x)
    assert y.metadata["stages"][1]["fallback"] == "nonfinite"
    trend = cascade.trend(x).mean
    correction = axes(replace(x, image=x.image - trend)).mean
    np.testing.assert_array_equal(y.mean[x.mask], (trend + correction)[x.mask])


@pytest.mark.parametrize(
    "stages",
    [
        ["axes", "harmonic"],
        ["harmonic", "harmonic"],
        ["nlm", "harmonic"],
        ["gaussian"],
        ["lattice", "axes"],
        ["lattice", "nlm", "harmonic"],
    ],
)
def test_interpolating_unknown_and_nested_stages_rejected(stages):
    with pytest.raises(ValueError, match="non-interpolating"):
        cascade.build({"kind": "residual", "stages": stages})


def test_fail_closed_for_unsupported_or_degenerate_inputs():
    x = _input()
    with pytest.raises(ValueError, match="zero residual"):
        _build("gaussian")(replace(x, image=np.where(x.mask, np.nan, 0.1)))
    with pytest.raises(ValueError, match="cover"):
        _build("lattice")(replace(x, dataset="kpfm"))
    with pytest.raises(ValueError, match="visible"):
        _build("patch")(replace(x, mask=np.ones_like(x.mask)))
    with pytest.raises(ValueError, match="support"):
        cascade.build(
            {"kind": "support", "stages": ["nlm", "harmonic"], "checkpoint": "model.pt"}
        )


def test_selection_only_uses_train_zero_and_keeps_first_on_exact_tie():
    truth = np.arange(16).reshape(4, 4)
    h = truth == 2
    case = Case("c", "stem", "i", "g", 2, "lakes", 0, 1, truth, h)

    def call(c):
        assert c.fold in (2, 3, 4)
        return None, Prediction(c.truth + 1), 0

    result = select(
        [case, replace(case, fold=0, truth=None), replace(case, fold=1, truth=None)],
        ["stem"],
        {"b": call, "c": call},
    )
    assert result["cases"] == 1 and result["primary"] == "b"
    assert result["nrmse"]["b"] == pytest.approx(1 / 15)


def test_seam_checks_signed_jumps_in_both_directions_only_within_holdout():
    from research.cascade_report import seam

    truth = np.array([[1.0, 3.0, 9.0], [2.0, np.nan, 2.0]])
    h = np.array([[True, True, False], [True, False, False]])
    c = Case("c", "stem", "i", "g", 0, "cutoff", 0, 62, truth, h)
    route = np.array([[True, False, True], [False, True, True]])
    reversed_jump = np.array([[3.0, 1.0, 1000.0], [2.0, 400.0, 50.0]])
    # Horizontal jump +2 becomes -2. Vertical jump +1 becomes -1.
    n, values = seam(c, route, [truth, reversed_jump], span=8)
    assert n == 2
    np.testing.assert_array_equal(values, [0, 3 / 8])
    assert seam(c, h, [truth], span=8) == (0, None)


def test_pooled_paths_count_cells_and_images_before_averaging():
    from research.cascade_report import summaries

    truth = np.arange(4).reshape(2, 2)
    c = Case("c", "stem", "i", "g", 0, "cutoff", 0, 62, truth, truth == 0)
    rows = [
        (c, 10, [0.0, 0.0]),
        (replace(c, replicate=1), 2, [0.2, 0.4]),
        (replace(c, fold=1, image_id="j"), 20, [0.3, 0.6]),
        (replace(c, dataset="kpfm", mask_kind="lakes"), 1, [0.6, 1.2]),
    ]
    table = summaries(rows, ["b"])
    assert table["pooled"]["all"]["pixels"] == 33
    assert table["pooled"]["all"]["b"] == pytest.approx([0.4, 0.8])
    assert table["pooled"]["without_stem"]["b"] == pytest.approx([0.6, 1.2])
    assert table["0"]["stem_cutoff"]["b"] == pytest.approx([0.1, 0.2])
    assert "without_cutoff" not in table["1"]


def test_report_rejects_bad_routing_even_outside_holdout():
    from research.cascade_report import check_pair

    x = _input()
    truth = x.image.copy()
    h = np.zeros_like(x.mask)
    h[-1] = True
    truth[h] = 0.0
    case = Case("c", "stem", "i", "g", 0, "cutoff", 0, 62, truth, h)
    cfg = json.loads(Path("configs/cascade.json").read_text())["methods"]
    pred, meta = {}, {}
    for name in ("axes", "nlm", "harmonic", "cascade_nlm", "equal_nlm"):
        spec = cfg[name]
        child = replace(x, config=spec.get("params", {}))
        fn = (
            resolve(spec["factory"])(child.config)
            if "factory" in spec
            else resolve(spec["predict"])
        )
        p = checked_prediction(child, fn(child))
        pred[name], meta[name] = (p.mean, None), p.metadata
    args = (case, pred, meta, "cascade_nlm", cfg["cascade_nlm"]["params"])
    check_pair(*args)
    pred["cascade_nlm"][0][-2, 2] += 1
    with pytest.raises(ValueError, match="routed pixels"):
        check_pair(*args)


def test_stored_residual_detects_clipping_or_wrong_sign():
    from research.cascade_report import check_residual

    x = _input()
    raw = cascade.trend(x).mean
    y = checked_prediction(x, _build("gaussian")(x))
    check_residual(x, raw, y.mean, None, 1e-6)
    y.mean[-1, -1] += 0.1
    with pytest.raises(ValueError, match="harmonic equation"):
        check_residual(x, raw, y.mean, None, 1e-6)
