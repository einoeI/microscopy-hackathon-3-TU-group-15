"""Train isolation, exact NRMSE, nested choices and live #39 inference."""

from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest
from scipy.optimize import check_grad

from examples import equal, fixedweight
from research import fixedweight_check as check
from research import fixedweight_fit as fit
from research import lookup_oof as oof
from research import strongweight_oof as bank
from trustfill import runner
from trustfill.adapters import checked_prediction, make_input
from trustfill.api import DATASETS, MASKS, Case, Prediction
from trustfill.storage import checksum, fingerprint, save_json


def sample(fold=2, i=0, dataset="topography", mask="blobs", rep=0):
    image = f"{dataset}-{fold}-{i}"
    values = np.arange(100, dtype=np.float32).reshape(10, 10)
    values[0, 0] = np.nan
    h = values > 70
    return Case(
        f"{image}/{mask}/{rep}", dataset, image, image, fold, mask, rep, 137, values, h
    )


def gram(c, **errors):
    v = [errors.get(n, 1.0) for n in fixedweight.names(c.dataset, True)]
    return c, np.outer(v, v)


def checkpoint(tv=False):
    return {
        "tv": tv,
        "cells": {
            d: {
                m: {
                    "route": "channel",
                    "weights": dict.fromkeys(fixedweight.names(d, tv), 0.0)
                    | {"harmonic": 0.7, "axes": 0.3},
                }
                for m in MASKS
            }
            for d in DATASETS
        },
    }


def test_target_is_case_nrmse_and_matches_mixing_the_images(tmp_path):
    c = sample()
    ids = fixedweight.names(c.dataset, True)
    members, means = {}, {}
    for i, n in enumerate(ids):
        mean = np.nan_to_num(c.truth)
        mean[c.holdout] += (i - 2) * np.arange(c.holdout.sum())
        path = bank.RAW / f"{n}.npz"
        (tmp_path / path).parent.mkdir(exist_ok=True, parents=True)
        np.savez(tmp_path / path, mean=mean)
        means[n] = mean
        e = (mean[c.holdout].astype(float) - c.truth[c.holdout]) / 98
        members[n] = {
            "path": str(path),
            "sha256": oof.mean_hash(mean),
            "nrmse": np.sqrt(np.mean(e**2)),
        }
    g = fit.case_gram(tmp_path, c, members)
    mixed = 0.7 * means["harmonic"].astype(float) + 0.3 * means["axes"].astype(float)
    expected = np.sqrt(np.mean(((mixed[c.holdout] - c.truth[c.holdout]) / 98) ** 2))
    assert fit.held_loss(checkpoint(), c, g) == pytest.approx(expected)
    # The last column (TV) cannot affect a model trained without TV.
    g[-1, :] = g[:, -1] = 900
    assert fit.held_loss(checkpoint(), c, g) == pytest.approx(expected)
    members["axes"]["nrmse"] += 0.01
    with pytest.raises(ValueError, match="residuals"):
        fit.case_gram(tmp_path, c, members)
    del members["tv"]
    with pytest.raises(ValueError, match="Incomplete"):
        fit.case_gram(tmp_path, c, members)


def test_weighting_is_repeats_then_images_then_cells():
    rows = [gram(sample(rep=r)) for r in range(5)]
    rows += [gram(sample(i=1)), gram(sample(mask="cutoff"))]
    np.testing.assert_allclose(fit.case_weights(rows), [0.05] * 5 + [0.25, 0.5])


def test_mean_of_norms_and_pooled_mse_have_opposite_optima():
    # A has errors 0.1 and 3, B has 2 and 2. Mean norm prefers A,
    # pooled MSE has a much smaller weight for A.
    errors = np.array([[0.1, 2.0], [3.0, 2.0]])
    rows = [(sample(i=i), np.outer(e, e)) for i, e in enumerate(errors)]
    w = fit.solve(rows, 2, 0.001)
    np.testing.assert_allclose(w, [1, 0], atol=1e-10)
    assert np.mean((errors @ w) ** 2) > np.mean(errors[:, 1] ** 2)


def test_objective_gradient_shrinkage_and_identical_predictions():
    grams = np.array([np.diag([0.3, 0.8]), np.diag([0.6, 0.7])])
    u = np.full(2, 0.5)
    b = np.array([0.12, 0.88])
    args = (grams, u, 0.05, u, b, 4)
    assert (
        check_grad(
            lambda w: fit.objective(w, *args)[0],
            lambda w: fit.objective(w, *args)[1],
            np.array([0.33, 0.67]),
        )
        < 1e-6
    )
    rows = [(sample(i=i), g) for i, g in enumerate(grams)]
    plain = fit.solve(rows, 2, 0.05)
    shrunk = fit.solve(rows, 2, 0.05, b, 4)
    assert b[0] < shrunk[0] < plain[0]
    for g in (np.ones((2, 2)), np.zeros((2, 2))):
        np.testing.assert_equal(fit.solve([(sample(), g)], 2, 0.1), u)
    g = np.outer([0.2, 0.2, 1], [0.2, 0.2, 1])
    np.testing.assert_allclose(
        fit.solve([(sample(), g)], 3, 0.01), [0.5, 0.5, 0], atol=1e-10
    )


def test_eligibility_channel_and_sparse_cell_routes():
    rows = []
    for d in DATASETS:
        for i in range(6):
            for m in ("blobs", "lakes"):
                c = sample(dataset=d, i=i, mask=m)
                if d == "kpfm":
                    c = replace(c, group_id=f"pair-{i // 2}")
                if d == "afm_height" and m == "lakes" and i > 2:
                    continue
                rows.append(gram(c, **{"patch" if d == "topography" else "axes": 0.12}))
    spec = fit.settings()
    models = {
        level: fit.fit(rows, {"level": level, "tv": False, "ridge": 0.01}, spec)[
            "cells"
        ]
        for level in spec["levels"]
    }
    for d in DATASETS:
        for mask, item in models["cell"][d].items():
            thin = d in ("kpfm", "stem") or (d, mask) == ("afm_height", "lakes")
            assert item["route"] == ("fallback_channel" if thin else "cell")
            if thin:
                assert item["weights"] == models["channel"][d][mask]["weights"]
            assert ("fourier" in item["weights"]) == (d == "stem")
    assert models["global"]["topography"] == models["global"]["kpfm"]
    assert models["channel"]["topography"] != models["channel"]["kpfm"]


def test_inner_choice_penalizes_complexity_only_in_tie_band():
    spec = fit.settings()
    choices = fit.options(spec)
    assert len(choices) == 24
    scores = [1.0009] * len(choices)
    scores[-1] = 1.0
    assert choices[fit.winner(scores, spec)] == {
        "tv": False,
        "level": "global",
        "ridge": 0.2,
    }
    scores[-1] = 0.95
    assert fit.winner(scores, spec) == len(scores) - 1
    with pytest.raises(ValueError, match="inner"):
        fit.winner([np.nan] * len(scores), spec)


def test_inner_split_keeps_groups_and_only_uses_two_train_folds():
    pytest.importorskip("sklearn")
    spec = dict(fit.settings(), levels=["channel"], ridge=[0.01])
    rows = [gram(sample(f), axes=0.25, harmonic=0.5) for f in (1, 2, 3)]
    result, cv = fit.select(rows, 4, spec)
    assert [s["held"]["folds"] for s in cv["splits"]] == [[1], [2], [3]]
    for s in cv["splits"]:
        assert not set(s["fit"]["groups"]) & set(s["held"]["groups"])
        assert len(s["fit"]["folds"]) == 2
    assert result["cells"]["topography"]["blobs"]["weights"]["axes"] == pytest.approx(1)
    assert cv["nrmse"] == pytest.approx([0.25, 0.25])
    with pytest.raises(ValueError, match="Train folds"):
        fit.select([*rows, gram(sample(0))], 4, spec)
    with pytest.raises(ValueError, match="Duplicate"):
        fit.select([*rows, rows[0]], 4, spec)
    rows[0] = gram(replace(rows[0][0], group_id=rows[-1][0].group_id))
    with pytest.raises(ValueError, match="Leaking"):
        fit.select(rows, 4, spec)


def test_adapter_uses_only_visible_input_and_nonzero_members(tmp_path, monkeypatch):
    save_json(tmp_path / "model.pt", checkpoint())
    calls = []

    def member(x):
        calls.append(x)
        assert np.isnan(x.image[x.mask]).all()
        assert set(x.config) == {"value"}
        return Prediction(np.full(x.image.shape, x.config["value"]))

    candidates = {
        n: equal.Candidate(member, {"value": value}, DATASETS, MASKS)
        for n, value in (("axes", 1.25), ("harmonic", 2.5))
    }
    monkeypatch.setattr(equal, "load_candidates", lambda _: candidates)
    predict = fixedweight.build({"checkpoint": tmp_path / "model.pt", "candidates": {}})
    x = make_input(sample(), {}, 19)
    altered = replace(x, image=np.where(x.mask, 1e7, x.image))
    p = predict(altered)
    assert len(calls) == 2 and all(r.seed == x.seed for r in calls)
    assert set(p.metadata["candidates"]) == candidates.keys()
    np.testing.assert_allclose(p.mean[x.mask], 2.125)
    np.testing.assert_array_equal(p.mean[~x.mask], x.image[~x.mask])
    np.testing.assert_array_equal(p.mean, predict(x).mean)


@pytest.mark.parametrize("bad", [-1e-10, 1.1, np.inf, np.nan, True, 0.29])
def test_bad_simplex_or_candidate_fails(bad):
    model = checkpoint()
    cell = model["cells"]["topography"]["blobs"]
    cell["weights"]["axes"] = bad
    with pytest.raises(ValueError, match="simplex"):
        fixedweight.validate(model)
    cell["weights"].update(axes=0.3, fourier=0)
    with pytest.raises(ValueError, match="simplex"):
        fixedweight.validate(model)


def test_live_model_and_framework_hashes(tmp_path):
    config = fit.experiment(tmp_path, "standard")
    assert config["methods"] == fit.experiment(tmp_path, "full")["methods"]
    method = config["methods"]["fixedweight"]
    path = Path(method["checkpoint"].format(fold=0))
    c = sample()
    save_json(path, checkpoint())
    save_json(
        path.with_name("training.json"),
        {"sha256": checksum(path), "train_images": [c.image_id]},
    )
    params, _ = runner.model_config(method, [c], 7, tmp_path, 0)
    adapter = fixedweight.build(params)
    x = make_input(c, params, 7)
    pred = checked_prediction(x, adapter(x))
    members = equal.load_candidates(params["candidates"])
    outputs = equal.run_candidates({n: members[n] for n in ("axes", "harmonic")}, x)
    expected = sum(
        checkpoint()["cells"][c.dataset][c.mask_kind]["weights"][n]
        * p.mean.astype(float)
        for n, p in outputs.items()
    )
    np.testing.assert_array_equal(pred.mean, expected.astype(np.float32))
    files = fingerprint(method, [0])["files"]
    assert set(method["sources"]) <= files.keys()
    for name in fixedweight.names("stem", True):
        member = members[name]
        assert member.predict.__module__.replace(".", "/") + ".py" in files
        assert params["candidates"][name] in method["sources"]
    with pytest.raises(ValueError, match="outside"):
        runner.model_config(method, [sample(i=1)], 7, tmp_path, 0)
    save_json(path, checkpoint(tv=True))
    with pytest.raises(ValueError, match="hash mismatch"):
        runner.model_config(method, [c], 7, tmp_path, 0)


def test_rebuild_checkpoint_checks_train_membership_and_inner_splits(
    tmp_path, monkeypatch
):
    pytest.importorskip("sklearn")
    spec = dict(fit.settings(), levels=["channel"], ridge=[0.01])
    monkeypatch.setattr(fit, "settings", lambda: spec)
    cases = [
        sample(f, dataset=d, mask=m) for f in range(5) for d in DATASETS for m in MASKS
    ]
    train = [c for c in cases if c.fold in (1, 2, 3)]
    rows = [gram(c, harmonic=0.1) for c in train]
    monkeypatch.setattr(bank, "inner_rows", lambda *_: iter(rows))
    monkeypatch.setattr(fit, "case_gram", lambda _b, _c, g: g)
    index = {"manifest": "test", "seed": 152026}
    fit.train(tmp_path, None, cases, "full", 4, index, spec)
    model = check.checked_model(tmp_path, cases, "full", 4, index)
    assert model["cells"]["stem"]["cutoff"]["weights"]["harmonic"] == pytest.approx(1)
    with pytest.raises(ValueError, match="training"):
        check.checked_model(tmp_path, cases, "full", 4, dict(index, seed=10))
    path = tmp_path / "fixedweight/full/4/training.json"
    log = oof.read(path)
    assert log["train_folds"] == [1, 2, 3]
    log["train_images"].append(cases[0].image_id)
    save_json(path, log)
    with pytest.raises(ValueError, match="training"):
        check.checked_model(tmp_path, cases, "full", 4, index)


def test_bank_mix_uses_float64_and_rounds_once():
    cell = checkpoint()["cells"]["stem"]["blobs"]
    means = {
        "axes": np.array([3.125], dtype=np.float32),
        "harmonic": np.array([0.025], dtype=np.float32),
    }
    mixed = check.mix(means, "stem", cell)
    expected = 0.3 * float(means["axes"][0]) + 0.7 * float(means["harmonic"][0])
    assert mixed.dtype == np.float32
    np.testing.assert_array_equal(mixed, [np.float32(expected)])
