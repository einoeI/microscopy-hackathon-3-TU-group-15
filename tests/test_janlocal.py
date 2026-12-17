"""Regression tests for the separate #32 trials, using only small synthetic inputs."""

from dataclasses import replace

import numpy as np
import pytest

from examples import jancut, janregional
from research import jan_blend, jan_pairs
from research.jan_configs import MANIFEST, generate
from trustfill.adapters import make_input
from trustfill.api import Case, Prediction
from trustfill.storage import save_json


def sample(fold=2):
    truth = np.arange(64, dtype=np.float32).reshape(8, 8)
    truth[2, 1] = np.nan
    mask = np.zeros_like(truth, dtype=bool)
    mask[-2:] = True
    return Case(
        f"case-{fold}",
        "kpfm",
        f"im-{fold}",
        f"group-{fold}",
        fold,
        "cutoff",
        0,
        123,
        truth,
        mask,
    )


def test_outer_holdout_invisible_during_all_predictions(tmp_path):
    c = sample()
    x = make_input(c, {}, 1)
    truth = c.truth.copy()
    truth[c.holdout] += 999
    y = make_input(replace(c, truth=truth), {}, 1)
    i = np.zeros_like(x.mask)
    i[0, :3] = True
    calls = []

    def pred(z):
        assert np.array_equal(np.isnan(z.image), z.mask)
        assert not z.mask.flags.writeable and not z.image.flags.writeable
        calls.append(z.mask.copy())
        return Prediction(np.full_like(z.image, np.nanmean(z.image)))

    def values(z, target):
        return janregional.member_values(z, target, {}, pred, "a", tmp_path)

    bank = ({f"m{n}": x.image for n in range(5)}, {}, {}, [{"failed": {}}])
    p, _, inputs, _ = janregional.append_member(x, [i], bank, "new", values)
    q, _, other, _ = janregional.append_member(y, [i], bank, "new", values)
    assert len(calls) == 2  # both rereads are memo hits
    np.testing.assert_array_equal(calls[0], x.mask | i)
    np.testing.assert_array_equal(calls[1], x.mask)
    np.testing.assert_array_equal(p["new"], q["new"])
    np.testing.assert_array_equal(p["new"][~x.mask], x.image[~x.mask])
    np.testing.assert_array_equal(inputs["0_new"], other["0_new"])
    assert "new" not in bank[0] and not bank[2]
    with pytest.raises(ValueError):
        values(x, i)
    with pytest.raises(ValueError):
        values(x, np.zeros_like(i))
    values(replace(x, seed=x.seed + 1), x.mask)
    assert len(calls) == 3


def test_missing_member_rejected():
    x = make_input(sample(), {}, 0)
    with pytest.raises(ValueError):
        janregional.append_member(
            x, [], ({}, {}, {}, [{"failed": {"a": 1}}]), "b", None
        )


def test_selection_rejects_bad_scope(tmp_path):
    model = tmp_path / "model.pt"
    base = {
        "method": "ar",
        "manifest": MANIFEST,
        "role": "train",
        "by_dataset": {},
        "mask_kind": "cutoff",
    }
    for patch in (
        {"method": "damped"},
        {"role": "calibration"},
        {"manifest": "old"},
        {"mask_kind": "scan_lines"},
    ):
        save_json(model, {"selection": {**base, **patch}})
        with pytest.raises(ValueError):
            jancut.build({"checkpoint": model, "method": "ar", "manifest": MANIFEST})
    with pytest.raises(ValueError):
        generate(tmp_path, tmp_path, "full", "cut")


def test_fit_rejects_outer_folds_before_reading_any_prediction():
    for fold in range(5):
        for other in (fold, (fold + 1) % 5):
            with pytest.raises(ValueError, match="Train"):
                jan_blend.fit_weight(
                    [sample(other)], fold, lambda c: pytest.fail("read")
                )
    with pytest.raises(ValueError):
        jan_blend.fit_weight([sample(), sample()], 0, lambda c: pytest.fail("read"))


def test_gp_weight_and_measurement_invariance():
    train = [sample(f) for f in (2, 3, 4)]

    def get(c):
        return Prediction(c.truth - 1), Prediction(c.truth + 3, np.ones_like(c.truth))

    w = jan_blend.fit_weight(train, 0, get)
    assert w == pytest.approx(0.25, abs=1e-6)
    x = make_input(train[0], {}, 1)
    base, gp = get(train[0])
    out = jan_blend.mix(x, base, gp, w)
    np.testing.assert_array_equal(out.mean[~x.mask], x.image[~x.mask])
    np.testing.assert_allclose(
        out.mean[train[0].holdout], train[0].truth[train[0].holdout]
    )
    assert out.std_raw is gp.std_raw
    with pytest.raises(ValueError):
        jan_blend.mix(x, base, gp, 1.01)


def test_pairing_not_by_position():
    def row(key, group, dataset, error):
        return {
            "case_id": key,
            "image_id": key,
            "group_id": group,
            "dataset": dataset,
            "mask_kind": "cutoff",
            "nrmse": error,
            "crps": error,
            "coverage_90": 0.9,
        }

    a = {"1": row("1", "g1", "kpfm", 1), "2": row("2", "g2", "stem", 3)}
    b = dict(reversed(list(a.items())))
    result = jan_pairs.summarize({"a": a, "b": b}, refs=("b",))
    assert result["comparisons"]["a-b"]["all"]["delta"] == [0, 0]
    assert result["methods"]["a"]["without_stem"]["nrmse"] == 1
    with pytest.raises(ValueError):
        jan_pairs.summarize({"a": a, "b": {"1": b["1"]}})


def test_weight_uses_mean_norm_not_mean_squared_error():
    # Equal-sized errors on three independent images. Two prefer w=0 and the
    # last w=1. Mean NRMSE has its optimum at 0, squared error at 1/3.
    train = [sample(f) for f in (2, 3, 4)]

    def get(c):
        delta = -1 if c.fold == 4 else 0
        return Prediction(c.truth + delta), Prediction(c.truth + delta + 1)

    w = jan_blend.fit_weight(train, 0, get)
    assert w == pytest.approx(0, abs=1e-6)


def test_vertical_constant_rts_failure_is_local_to_this_member():
    from examples import jancombo
    from examples.equal import Candidate
    from examples.regionweight_probes import run_members

    case = sample()
    truth = np.tile(np.arange(8, dtype=np.float32), (8, 1))
    x = make_input(replace(case, truth=truth, mask_kind="scan_lines"), {}, 0)

    def candidate(predict):
        return Candidate(predict, {}, ("kpfm",), ("scan_lines",))

    predictions, failed, _ = run_members(
        x,
        {
            "reference": candidate(lambda z: Prediction(np.zeros_like(z.image))),
            "kalman_rts": candidate(jancombo.safe_rts),
        },
    )
    assert set(predictions) == {"reference"}
    assert failed.keys() == {"kalman_rts"}
    assert np.isfinite(predictions["reference"].mean).all()


def test_joint_gp_keeps_weight_of_base_panel_and_only_uses_specialist_on_its_mask():
    from types import SimpleNamespace

    from research.jan_replay import TRIALS, Trial

    train = [sample(fold) for fold in (2, 3, 4)]
    reads = []

    def pred(c, diff):
        return (
            Prediction(
                np.nan_to_num(c.truth + diff),
                np.ones_like(c.truth),
                metadata={
                    "names": ["ar", "a", "b", "c", "d", "e"],
                    "failed": {},
                    "probe_failures": {},
                },
            ),
            1,
            None,
        )

    def specialist(fold, c, x):
        reads.append((fold, c.fold))
        return pred(c, -2)

    joint = Trial.__new__(Trial)
    joint.active = TRIALS["ar_rts_gp"]
    joint.members = {"cutoff": SimpleNamespace(raw=specialist)}
    joint.get_base = lambda fold, c, x: pred(c, -1)
    joint.gp = SimpleNamespace(raw=lambda fold, c, x: pred(c, 3))
    weight = joint.fit(train, 0)
    assert weight == pytest.approx(0.25, abs=1e-6) and reads == []
    c = sample(0)
    x, p, *_ = joint.predict(c, 0, weight)
    np.testing.assert_array_equal(x.image[~x.mask], p.mean[~x.mask])
    np.testing.assert_allclose(p.mean[c.holdout], c.truth[c.holdout] - 0.75)
    d = replace(c, mask_kind="lakes")
    _, other, *_ = joint.predict(d, 0, weight)
    np.testing.assert_allclose(other.mean[d.holdout], d.truth[d.holdout])
    assert reads == [(0, 0)]
