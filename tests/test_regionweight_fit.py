"""The grouped fit, the two distinct choices and the Train-only gate."""

from types import SimpleNamespace

import numpy as np
import pytest

from examples import regionweight as rw
from research import (
    fixedweight_fit,
    regionweight_data,
    regionweight_oracle,
    selector_fit,
)
from research import regionweight_fit as fit
from trustfill.api import DATASETS, MASKS


def test_preregistered_primary_is_not_the_unrestricted_winner():
    assert len(fit.GRID) == 8
    losses = [1.01, 1, 1, 1.1, 1.2009, 1.02, 1.2, 1.2]
    assert fit.choose(losses, primary=False) == 1
    assert fit.choose(losses, primary=True) == 4
    losses[4] = 1.3
    assert fit.choose(losses, primary=True) == 6
    losses[7] = 1.198
    assert fit.choose(losses, primary=True) == 7
    losses[0] = 1.00099
    assert fit.choose(losses, primary=False) == 0
    with pytest.raises(ValueError):
        fit.choose([np.nan] * 8, primary=True)


def test_oracle_joint_constraints_and_cross_terms():
    errors = np.array([[0, 1, 0.4], [1, 0, -0.4]])
    one = np.ones((1, 3))
    two = np.array([[1.0, 0, 0.5], [0, 1, 0.5]])
    np.testing.assert_allclose(
        regionweight_oracle.joint_minimum(errors, one), np.sqrt(1 / 6)
    )
    assert regionweight_oracle.joint_minimum(errors, two) < 1e-6
    np.testing.assert_allclose(
        rw.weighted_gram(errors, two[0]), (errors * two[0]) @ errors.T / 1.5
    )
    assert rw.weighted_gram(errors, np.zeros(3)) is None


def example(dataset, mask, group, fold):
    key = f"{dataset}-{group}"
    return SimpleNamespace(
        group_id=key,
        image_id=key,
        case_id=f"{key}/{mask}",
        fold=fold,
        dataset=dataset,
        mask_kind=mask,
    )


def rows():
    return [
        (
            example(d, k, i, 2 + i % 3),
            {
                "biharmonic": {"nrmse": 0.15},
                "gmrf_aniso": {"nrmse": 0.1 if i != 2 else 0.3},
            },
        )
        for d in DATASETS
        for k in MASKS
        for i in range(6)
    ]


def test_solver_screen_excludes_held_partition():
    pytest.importorskip("sklearn")
    pairs = rows()
    train, held = list(selector_fit.inner_splits(pairs, 0))[2]
    panel, _ = regionweight_data.choose_members(train)
    assert all("gmrf_aniso" in cols for cols in panel.values())
    assert all(
        len(cols) == 5
        and ("fourier" in cols) == (d == "stem")
        and ("patch" in cols) == (d != "stem")
        for d, cols in panel.items()
    )
    for _, m in held:
        m["gmrf_aniso"]["nrmse"] = 1e9
    assert regionweight_data.choose_members(train)[0] == panel
    assert all(
        "biharmonic" in cols
        for cols in regionweight_data.choose_members(pairs)[0].values()
    )


def test_leakage_and_missing_partitions_rejected():
    pytest.importorskip("sklearn")
    pairs = rows()
    with pytest.raises(ValueError, match="three Train"):
        list(selector_fit.inner_splits(pairs, 1))
    pairs[0][0].group_id = pairs[1][0].group_id
    with pytest.raises(ValueError, match="Leaking"):
        list(selector_fit.inner_splits(pairs, 0))


def test_channel_and_sparse_region_fallback():
    spec = fixedweight_fit.settings()
    items = []
    for c, _ in rows():
        rec = SimpleNamespace(
            gram=np.eye(2),
            panel=["a", "b"],
            regions=(np.diag([1.0, 5.0]), None, np.eye(2) if c.fold == 2 else None),
        )
        items.append((c, rec))
    cells = fit.prior(items, spec)
    assert cells["stem"]["cutoff"]["route"] == "fallback_channel"
    assert cells["stem"]["cutoff"]["routes"] == ["fallback_cell"] * 3
    supported = cells["pfm_amplitude"]["lakes"]
    assert supported["route"] == "cell"
    assert supported["routes"] == ["region", "fallback_cell", "fallback_cell"]
    assert supported["regions"][0][0] > supported["cell"][0]
    assert supported["regions"][1] == supported["cell"]
    scarce = [(c, r) for c, r in items if not c.image_id.endswith(("-3", "-4", "-5"))]
    assert fit.prior(scarce, spec)["kpfm"]["lakes"]["route"] == "fallback_channel"


def test_reject_incomplete_or_corrupt_checkpoint():
    panels = regionweight_data.choose_members(rows())[0]
    cell = {
        "cell": [0.2] * 5,
        "regions": [[0.2] * 5] * 3,
        "route": "cell",
        "routes": ["region"] * 3,
    }
    model = {
        "choice": fit.GRID[4],
        "panels": panels,
        "cells": {d: {k: cell for k in MASKS} for d in DATASETS},
    }
    rw.validate(model)
    with pytest.raises(ValueError):
        rw.validate(dict(model, choice=fit.GRID[5]))
    cell["cell"] = [-1.0, 2.0, 0, 0, 0]
    with pytest.raises(ValueError):
        rw.validate(model)


def test_inner_loss_matches_direct_soft_blend():
    rng = np.random.default_rng(42)
    e = rng.normal(size=(5, 144))
    pi = rw.membership("lakes", 3, np.arange(144) / 10)
    w = rng.dirichlet(np.ones(5), 3)
    design = (pi[:, None] * e).reshape(15, 144)
    rec = SimpleNamespace(joint=design @ design.T / 144)
    direct = np.sqrt(np.mean(((w.T @ pi * e).sum(axis=0)) ** 2))
    assert fit.held_loss(rec, w) == pytest.approx(direct)
