"""Contract tests for the one-dimensional Train fit and deployable adapter."""

from dataclasses import replace
from itertools import product

import numpy as np
import pytest

from research import gmrfpair as pair
from research import gmrfpair_fit as fit
from research import gmrfpair_inputs as inputs
from trustfill.adapters import make_input
from trustfill.api import DATASETS, MASKS, Case, Prediction
from trustfill.storage import checksum, save_json


def sample(i=0, fold=0, repeat=0):
    y = np.arange(256, dtype=float).reshape(16, 16)
    h = np.zeros_like(y, dtype=bool)
    h[2:4, 3:6] = True
    return Case(
        f"case/{i}/{repeat}",
        "kpfm",
        f"image{i}",
        f"group{i}",
        fold,
        "lakes",
        repeat,
        42,
        y,
        h,
    )


def model(t):
    return {
        method: {
            d: {m: t if pair.eligible(d, m) else 0 for m in MASKS} for d in DATASETS
        }
        for method in pair.PARTNERS
    }


def write_model(folder, t):
    path = folder / "model.pt"
    save_json(path, model(t))
    save_json(folder / "training.json", {"sha256": checksum(path)})
    return {"checkpoint": str(path)}


@pytest.mark.parametrize("outer", range(5))
def test_three_train_folds_and_disjoint_groups(outer):
    cases = [sample(k, k) for k in range(5)]
    cal = (outer + 1) % 5
    rows = [(c, None) for c in cases if c.fold not in (outer, cal)]
    log = fit.train_roles(cases, outer, rows)
    assert log["train_folds"] == sorted(set(range(5)) - {outer, cal})
    for invalid in [
        rows[:-1],
        [*rows, rows[0]],
        *[[*rows, (cases[i], None)] for i in (cal, outer)],
    ]:
        with pytest.raises(ValueError, match="Train"):
            fit.train_roles(cases, outer, invalid)
    cases[cal] = replace(cases[cal], group_id=rows[0][0].group_id)
    with pytest.raises(ValueError, match="Train"):
        fit.train_roles(cases, outer, rows)


@pytest.mark.parametrize("target,expected", [(-1, 0), (0.25, 0.25), (2, 1)])
def test_endpoints_and_known_interior(target, expected):
    rows = []
    for i in (0, 1):
        c = sample(i)
        c.truth[0, 0] = np.nan
        a, b = c.truth.copy(), c.truth.copy()
        a[c.holdout] -= target
        b[c.holdout] += 1 - target
        rows.append((c, fit.products(c, a, b)))
    t, reason = fit.fit_cell(rows)
    assert reason == "fit"
    if expected in (0, 1):
        assert t == expected
    else:
        assert t == pytest.approx(expected, abs=1e-7)


def test_image_weights_and_mean_of_roots():
    # Image 0 occurs five times. Image 1 has a steeper absolute error.
    # Per-case weighting would choose zero, pooled MSE would choose 0.8.
    rows = [(sample(0, repeat=i), (0, 0, 1)) for i in range(5)]
    rows.append((sample(1), (4, -4, 4)))
    assert fit.fit_cell(rows) == (1, "fit")


def test_support_identity_constant_and_nonfinite():
    a, b = sample(), sample(1)
    assert fit.fit_cell([(a, (1, -1, 1))]) == (0, "support")
    assert fit.fit_cell([(c, (2, 0, 0)) for c in (a, b)]) == (0, "identical")
    assert fit.fit_cell([(a, (0, 0, 1)), (b, (1, -1, 1))]) == (0, "constant")
    for value in (np.nan, np.inf):
        with pytest.raises(ValueError, match="moments"):
            fit.fit_cell([(a, (value, 0, 0))])
    with pytest.raises(ValueError, match="Missing"):
        fit.fit_cell([])


@pytest.mark.parametrize(
    "t,active", [(0, [pair.SW]), (0.25, [pair.SW, pair.G]), (1, [pair.G])]
)
def test_adapter_uses_only_active_members(tmp_path, monkeypatch, t, active):
    seen = []

    def member(x, name):
        assert np.isnan(x.image[x.mask]).all()
        seen.append(name)
        return Prediction(np.full(x.mask.shape, 4 if name == pair.G else 2))

    monkeypatch.setattr(
        pair.strongweight, "build", lambda params: lambda x: member(x, pair.SW)
    )
    monkeypatch.setattr(pair.finalmix_gmrf, "predict", lambda x: member(x, pair.G))
    predict = pair.build(write_model(tmp_path, t))
    x = make_input(sample(), {}, 0)
    out = predict(x)
    assert seen == active
    assert (out.mean[x.mask] == 2 + t * 2).all()
    np.testing.assert_array_equal(out.mean[~x.mask], x.image[~x.mask])


def test_exclusions_all_variants_bitwise():
    raw = np.array([1.0, -0.0, 1e-14], dtype=np.float32)
    cells = [(d, m) for d, m in product(DATASETS, MASKS) if not pair.eligible(d, m)]
    assert len(cells) == 10
    for d, m in cells:
        for name in (*pair.PARTNERS, *pair.FIXED):
            t = pair.contribution(model(0.7), name, d, m)
            assert t == 0
            assert (
                pair.combine(t, {pair.SW: raw}.__getitem__).tobytes() == raw.tobytes()
            )
    broken = model(0.2)
    broken[pair.FIT]["stem"]["lakes"] = 0.1
    with pytest.raises(ValueError, match="outside"):
        pair.validate(broken)


def test_constant_visible_input_end_to_end_and_changed_checkpoint(tmp_path):
    c = sample()
    c.truth.fill(7.5)
    x = make_input(c, {}, 152026)
    cfg = write_model(tmp_path, 0.5)
    p = pair.build(cfg)(x)
    assert np.isfinite(p.mean).all() and (p.mean == 7.5).all()
    save_json(tmp_path / "model.pt", model(0.6))
    with pytest.raises(ValueError, match="checkpoint"):
        pair.build(cfg)
    with pytest.raises(ValueError, match="changed mean"):
        inputs.checked_mean(c, p.mean, "0" * 64)
