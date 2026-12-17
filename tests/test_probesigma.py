from math import exp, log, sqrt

import numpy as np
import pytest

from research import probesigma as ps
from trustfill.api import Case, Input, Prediction
from trustfill.calibration import Calibrator
from trustfill.metrics import evaluate


def test_gamma_zero_and_unit_factor_return_the_stored_sigma():
    sigma = np.array([[0, 0.5, 2]], dtype=np.float32)
    assert ps.scaled(sigma, 1.7, 0.0) is sigma
    assert ps.scaled(sigma, 1.0, 0.75) is sigma
    np.testing.assert_allclose(ps.scaled(sigma, 4.0, 0.5), 2 * sigma)
    assert ps.GAMMAS[0] == 0.0


def test_probe_error_from_a_toy_gram_uses_the_sorted_member_order():
    # Rows of G follow the sorted names a, b. The dict order must not matter.
    metadata = {"weights": {"b": 0.25, "a": 0.75}, "gram": [[4.0, 1.0], [1.0, 9.0]]}
    w = np.array([0.75, 0.25])
    expected = sqrt(w @ np.array([[4.0, 1.0], [1.0, 9.0]]) @ w)
    assert ps.probe_error(metadata) == pytest.approx(expected)


@pytest.mark.parametrize(
    "metadata",
    [
        {},
        {"weights": {"a": 1.0}},
        {"weights": {"a": 1.0}, "gram": []},
        {"weights": {"a": 0.5, "b": 0.5}, "gram": [[0.0, 0.0], [0.0, 0.0]]},
        {"weights": {"a": 0.5, "b": 0.5}, "gram": [[1.0]]},
        {"weights": {"a": 0.5, "b": 0.5}, "gram": [[np.nan, 0.0], [0.0, 1.0]]},
    ],
)
def test_missing_or_degenerate_probe_evidence_gives_unit_factor(metadata):
    r = ps.probe_error(metadata)
    assert r is None
    assert ps.factor(r, 0.1) == 1.0


def test_factor_is_clipped_only_in_the_default_variant():
    assert ps.factor(1.0, 0.1) == 2.0
    assert ps.factor(0.01, 0.1) == 0.5
    assert ps.factor(0.15, 0.1) == pytest.approx(1.5)
    assert ps.factor(1.0, 0.1, clip=None) == pytest.approx(10.0)
    assert ps.factor(1.0, None) == 1.0
    assert ps.factor(1.0, 0.0) == 1.0


def test_reference_averages_logs_by_image_and_falls_back_below_two_groups():
    ref = ps.Reference()
    ref.update("afm", "blobs", "i1", "g1", 1.0)
    ref.update("afm", "blobs", "i1", "g1", 4.0)  # replicate: image log mean = log 2
    ref.update("afm", "blobs", "i2", "g2", 8.0)
    ref.update("afm", "cutoff", "i1", "g1", 16.0)  # one group only
    ref.update("afm", "cutoff", "i3", "g1", None)  # ignored
    blobs = (log(2) + log(8)) / 2
    assert ref.value("afm", "blobs") == pytest.approx(4.0)
    # Channel level: mask kinds equally, cutoff itself is unsupported.
    assert ref.value("afm", "cutoff") == pytest.approx(exp((blobs + log(16)) / 2))
    assert ref.value("stem", "blobs") is None
    left = ref.without("afm", "g2")
    assert left.value("afm", "blobs") == pytest.approx(exp((log(2) + log(16)) / 2))
    assert ref.value("afm", "blobs") == pytest.approx(4.0)


def _case(errors, image_id, kind="blobs", visible=(0, 2)):
    image = np.array([list(visible) + [np.nan] * len(errors)])
    mask = np.isnan(image)
    truth = np.array([list(visible) + list(errors)], dtype=np.float64)
    x = Input(image, mask, "afm_height", kind, {}, 0)
    return x, Prediction(np.where(mask, 0, image)), truth, mask.copy(), image_id


def test_without_group_equals_a_new_fit_on_the_remaining_groups():
    cases = [
        (_case([1, 2], "a"), "g1"),
        (_case([3], "b"), "g2"),
        (_case([5, 1, 1], "c"), "g2"),
        (_case([2], "d", "cutoff"), "g3"),
        (_case([4], "e", "cutoff"), "g1"),
    ]
    full, fresh = Calibrator("distance"), Calibrator("distance")
    for args, group in cases:
        full.update(*args, group)
        if group != "g2":
            fresh.update(*args, group)
    assert ps.without_group(full, "afm_height", "g2").state() == fresh.state()
    assert full.state()["cases"] == 5


def test_choose_prefers_the_smaller_gamma_within_tolerance():
    assert ps.choose({}) == 0.0
    scores = {0.0: 1.0, 0.25: 0.9995, 0.5: 0.99, 0.75: 0.9899, 1.0: 1.2}
    assert ps.choose(scores) == 0.5
    assert ps.choose(dict.fromkeys(ps.GAMMAS, 1.0)) == 0.0


def test_compact_scores_match_the_full_evaluation():
    rng = np.random.default_rng(3)
    truth = rng.normal(size=(12, 12))
    truth[0, :3] = np.nan
    holdout = np.zeros_like(truth, dtype=bool)
    holdout[4:9, 2:10] = True
    case = Case("c", "afm_height", "i", "g", 0, "lakes", 0, 0, truth, holdout)
    mean = np.where(holdout, truth + rng.normal(scale=0.3, size=truth.shape), 0)
    mean = mean.astype(np.float32)
    std = np.where(np.isnan(truth) | holdout, rng.uniform(0.1, 1, truth.shape), 0)
    std = std.astype(np.float32)
    full = evaluate(truth, holdout, mean, std)
    row = ps.row_metrics(ps.compact(case), mean[holdout], std[holdout])
    for field in ps.FIELDS:
        assert row[field] == full[field]
    metrics, ks = ps.grid(ps.compact(case), mean[holdout], std[holdout], 0.4, 0.1)
    assert ks == {"clip": 2.0, "raw": pytest.approx(4.0)}
    assert metrics["clip", 0.0] is metrics["raw", 0.0]
    assert metrics["clip", 0.0] == row
    # A per-image factor leaves the sigma-error correlation unchanged.
    assert metrics["clip", 1.0]["unc_err_corr"] == pytest.approx(row["unc_err_corr"])
    assert metrics["clip", 1.0]["coverage_90"] >= row["coverage_90"]


def test_permutation_control_never_keeps_the_own_image():
    truth, holdout = np.zeros((2, 2)), np.ones((2, 2), dtype=bool)
    cases = [
        Case(f"{i}/{j}", "afm_height", f"i{i}", "g", 0, "blobs", j, 0, truth, holdout)
        for i in range(4)
        for j in range(2)
    ]
    cases.append(Case("x/0", "stem", "x", "gx", 0, "blobs", 0, 0, truth, holdout))
    values = {c.case_id: float(i) for i, c in enumerate(cases)}
    out = ps.permutation(cases, values)
    assert out.keys() == values.keys()
    assert out["x/0"] == values["x/0"]  # a single image has no partner
    for c in cases[:-1]:
        partner = next(d for d in cases if values[d.case_id] == out[c.case_id])
        assert partner.image_id != c.image_id
        assert partner.replicate == c.replicate
    assert sorted(out[c.case_id] for c in cases[:-1]) == sorted(
        values[c.case_id] for c in cases[:-1]
    )
