"""Frozen Train grid, visible-only execution and out-of-sample controls."""

import numpy as np
import pytest

from examples import equal, selfweight, strongweight
from research import lookup_oof as oof
from research import strongweight_train as train
from tests.helpers import assert_masked_prediction
from trustfill.adapters import checked_prediction, make_input
from trustfill.api import Case


def sample(dataset="stem"):
    truth = np.random.default_rng(42).normal(size=(40, 42)).astype(np.float32)
    truth[2:4, 3:6] = np.nan
    h = np.zeros_like(truth, dtype=bool)
    h[29:] = True
    return Case("a", dataset, "b", "c", 2, "cutoff", 0, 76, truth, h)


def test_preregistered_search_space_and_order():
    assert len(set(train.GRID)) == len(train.GRID) == 48
    assert train.CHECKS == (1, 2, 3) and train.RIDGES == (0.005, 0.02, 0.1, 0.5)
    for panel in range(1, 5):
        common = set(strongweight.candidates(panel, False))
        assert common == (
            {"harmonic", "nlm"}
            | ({"biharmonic"} if panel > 2 else set())
            | ({"patch"} if panel % 2 == 0 else set())
        )
        assert list(strongweight.candidates(panel, True)) == sorted(
            common | {"fourier"}
        )
    for bad in [0, 5, True]:
        with pytest.raises(ValueError):
            strongweight.candidates(bad, False)


def test_tolerance_is_global_and_prefers_smaller_then_fewer():
    grid = [
        {"panel": 4, "checks": 1, "nrmse": 1.0, "ridge": 0.1},
        {"panel": 2, "checks": 3, "nrmse": 1.0003, "ridge": 0.1},
        {"panel": 3, "checks": 2, "nrmse": 1.0009, "ridge": 0.1},
        {"panel": 1, "checks": 1, "nrmse": 1.0012, "ridge": 0.1},
    ]
    assert train.choose(grid) == grid[2]
    grid[-1].update(nrmse=1.001, checks=3)
    assert train.choose(grid) == grid[-1]
    with pytest.raises(ValueError):
        train.choose(grid + [dict(grid[0], nrmse=np.nan)])


@pytest.mark.parametrize("dataset", ["stem", "afm_height"])
def test_hidden_values_cannot_change_multimember_fit_or_output(dataset):
    c = sample(dataset)
    x = make_input(c, {}, train.SEED)
    config = {"panel": 4, "checks": 2, "ridge": 0.02, "rule": "mix"}
    clean = assert_masked_prediction(
        strongweight.build(config),
        x,
        hidden=-1e12,
        metadata_keys=("weights", "gram", "checks"),
    )
    w = clean.metadata["weights"]
    assert ("fourier" in w) == (dataset == "stem")
    assert set(clean.metadata["candidates"]) == {n for n in w if w[n] > 0}
    assert min(w.values()) >= 0 and sum(w.values()) == pytest.approx(1)


def test_precomputed_subsets_match_direct_probes_and_controls(monkeypatch):
    case = sample()
    x = make_input(case, {}, train.SEED)
    all_members = equal.load_candidates(strongweight.candidates(4, True))
    record = train.probe_case(case, all_members)
    outer = equal.run_candidates(all_members, x)
    members = {n: {"nrmse": 0.1, "mean": p.mean} for n, p in outer.items()}
    monkeypatch.setattr(train.bank, "load_mean", lambda root, m: m["mean"])
    scores = train.score_case(None, case, members, record)
    for panel, k, ridge in [(1, 1, 0.005), (2, 2, 0.02), (3, 3, 0.1), (4, 1, 0.5)]:
        cfg = {"panel": panel, "checks": k, "ridge": ridge, "rule": "mix"}
        result = checked_prediction(x, strongweight.build(cfg)(x))
        names = list(strongweight.candidates(panel, True))
        idx = [record["names"].index(n) for n in names]
        gram = train.gram_for(record["grams"], idx, k)
        np.testing.assert_allclose(gram, result.metadata["gram"], rtol=1e-12)
        h = case.holdout
        loss = np.sqrt(np.mean((result.mean[h].astype(float) - case.truth[h]) ** 2))
        span = np.ptp(case.truth[np.isfinite(case.truth)].astype(float))
        assert scores[train.GRID.index((panel, k, ridge))] == pytest.approx(loss / span)
        controls = {
            "hard": outer[names[np.argmin(gram.diagonal())]].mean,
            "equal": np.mean([outer[n].mean for n in names], axis=0, dtype=np.float64),
        }
        for rule, expected in controls.items():
            direct = strongweight.build(dict(cfg, rule=rule))(x)
            np.testing.assert_array_equal(
                checked_prediction(x, direct).mean, expected.astype(np.float32)
            )


def test_single_active_weight_reproduces_its_member_exactly():
    errors = [1.0, 2.0, 3.0]
    weights = selfweight.weights(np.outer(errors, errors), "mix", 0.02)
    np.testing.assert_array_equal(weights, [1.0, 0.0, 0.0])


def test_rank_diagnostic_handles_inversions_and_ties():
    assert train.ranking(np.diag([1, 2, 3]), [3, 2, 1], 1) == {
        "hit": 0,
        "harmonic_hit": 0,
        "hard_minus_harmonic": 1,
        "regret": 2,
        "tau_b": -1,
    }
    missing = train.gram_for([], [0, 1, 2], 2)
    tied = train.ranking(missing, [1, 2, 1], 2)
    assert tied["hit"] == 1 and tied["tau_b"] is None
    np.testing.assert_array_equal(
        selfweight.weights(missing, "mix", 0.5), np.full(3, 1 / 3)
    )


@pytest.mark.parametrize(
    "file,name,dataset",
    [
        ("selfweight_all", "selfweight_axes", "topography"),
        ("selfweight", "selfweight", "stem"),
    ],
)
def test_original_pairs_bitwise_with_pinned_candidate_configs(file, name, dataset):
    config = oof.read(f"configs/{file}.json")["methods"][name]["params"]
    x = make_input(sample(dataset), {}, train.SEED)
    before = selfweight.build(config)(x)
    paths = dict(config["candidates"], nlm=strongweight.FILES["nlm"])
    after = selfweight.build(dict(config, candidates=paths))(x)
    assert before.metadata == after.metadata
    np.testing.assert_array_equal(before.mean, after.mean)
