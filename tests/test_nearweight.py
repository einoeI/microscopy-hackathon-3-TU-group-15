"""Visible-only weighting, geometry and locked #77 model selection."""

from dataclasses import replace
from types import SimpleNamespace

import numpy as np
import pytest
from scipy.ndimage import distance_transform_edt

from examples import equal, selfweight, strongweight
from examples import nearweight as nw
from examples import regionweight_probes as probes
from examples.nearweight_memo import combine
from research import nearweight_fit as fit
from trustfill.adapters import checked_prediction
from trustfill.api import DATASETS, MASKS, Input, Prediction
from trustfill.storage import save_json


def sample(kind="cutoff"):
    img = np.random.default_rng(16).normal(size=(80, 80)).astype(np.float32)
    mask = np.zeros_like(img, dtype=bool)
    mask[53:] = True
    mask[2:17, 7:34] = True
    return Input(np.where(mask, np.nan, img), mask, "kpfm", kind, {}, 17)


def fake_members(x):
    def predict(child):
        assert np.isnan(child.image[child.mask]).all()
        assert np.isfinite(child.image[~child.mask]).all()
        assert np.all(child.mask[x.mask])
        return Prediction(np.where(child.mask, child.config["v"], child.image))

    return {
        n: equal.Candidate(predict, {"v": v}, DATASETS, MASKS)
        for n, v in zip(nw.panel(x), (-1.0, 0.3, 0.5), strict=True)
    }


def test_ratio_uses_proportions_clips_and_has_right_open_bins():
    a = np.repeat([0, 1, 2], [40, 60, 100])
    b = np.repeat([0, 1, 3], [1, 6, 3])
    np.testing.assert_allclose(nw.ratios(a, b), [2] + [0.5] * 6 + [0.2] * 3)
    np.testing.assert_array_equal(nw.ratios(np.array([0]), b), [5] + [0.2] * 9)
    x = sample()
    p = np.zeros_like(x.mask)
    p[[3, 52, 53, 54, 56, 60, 68], 9] = True
    np.testing.assert_array_equal(nw.bins(x, p), [0, 0, 0, 1, 2, 3, 4])
    # Original holes above the scan edge have zero row depth, but positive EDT.
    assert nw.bins(replace(x, mask_kind="lakes"), p)[0] > 0


@pytest.mark.parametrize("kind", MASKS)
def test_unit_weights_have_identical_gram_and_solution_to_strongweight(kind):
    x = sample(kind)
    members = fake_members(x)
    reference, _ = selfweight.probe(members, x, 2)
    raw = probes.probe(x, members)
    plain = nw.fits(x, raw, [nw.BASE])[nw.BASE]
    expected = np.mean(reference, axis=0)
    np.testing.assert_array_equal(plain.gram, expected)
    np.testing.assert_array_equal(
        plain.weights, selfweight.weights(expected, "mix", 0.02)
    )
    assert np.min(plain.weights) >= 0
    assert plain.weights.sum() == pytest.approx(1.0)


def test_g_and_r_use_distinct_pre_and_post_mask_geometry():
    x = sample("lakes")
    raw = probes.probe(x, fake_members(x))
    chosen = nw.fits(x, raw, nw.GRID)
    target = np.digitize(distance_transform_edt(x.mask)[x.mask], [2, 4, 8, 16, 32])
    expected = []
    for i, (inner, child) in enumerate(probes.probe_inputs(x)):
        gap = distance_transform_edt(~x.mask)[inner]
        depth = np.digitize(
            distance_transform_edt(child.mask)[inner], [2, 4, 8, 16, 32]
        )
        ratio = np.array(
            [np.mean(target == j) / np.mean(depth == j) for j in np.unique(depth)]
        )
        w = np.exp(-gap / 16) * np.clip(
            ratio[np.searchsorted(np.unique(depth), depth)], 0.2, 5
        )
        errors = np.array(
            [raw[0][f"{i}_{n}"] - x.image[inner].astype(float) for n in nw.panel(x)]
        )
        errors /= np.ptp(child.image[~child.mask].astype(float))
        expected.append(np.einsum("ic,jc,c->ij", errors, errors, w) / w.sum())
    assert chosen["g16r"].route == "fit"
    np.testing.assert_allclose(
        chosen["g16r"].gram, np.mean(expected, axis=0), rtol=1e-12
    )
    assert not np.allclose(
        chosen["ratio"].gram, chosen["g16r"].gram, atol=1e-12, rtol=1e-9
    )


def test_unequal_probe_sizes_and_mass_scales_do_not_change_ridge():
    rng = np.random.default_rng(77)
    errors = [rng.normal(size=(4, n)) for n in (100, 450)]
    w = [rng.uniform(0.1, 2, size=e.shape[1]) for e in errors]
    fit1 = nw.estimate(errors, w, 9)
    fit2 = nw.estimate(errors, [w[0] * 2, w[1] * 0.03125], 9)
    omega = np.concatenate([a / a.sum() for a in w])
    assert fit1.effective == pytest.approx(omega.sum() ** 2 / (omega @ omega))
    assert fit1.effective == pytest.approx(fit2.effective)
    np.testing.assert_allclose(fit1.weights, fit2.weights, atol=1e-12)
    np.testing.assert_allclose(fit1.gram, fit2.gram, atol=1e-14)
    shuffled = nw.estimate(errors, w, 9, True)
    p = [np.random.default_rng([77, 9, i]).permutation(a) for i, a in enumerate(w)]
    assert shuffled.effective == fit1.effective
    np.testing.assert_allclose(shuffled.gram, nw.estimate(errors, p, 9).gram)
    assert not np.array_equal(shuffled.gram, fit1.gram)


def test_strict_effective_sample_boundary_and_no_evidence():
    rng = np.random.default_rng(10)
    errors = [rng.normal(size=(3, 32)) for _ in range(2)]
    mass = [np.ones(32) for _ in errors]
    plain = nw.estimate(errors, mass, 3)
    assert (plain.effective, plain.route) == (64, "fit")
    mass[1][0] = 100
    for shuffle in (True, False):
        fallback = nw.estimate(errors, mass, 3, shuffle)
        assert fallback.route == "few" and fallback.effective < 64
        np.testing.assert_array_equal(fallback.weights, plain.weights)
    x = sample()
    image = np.full_like(x.image, np.nan)
    image[0, 0] = 1
    x = replace(x, mask=np.isnan(image), image=image)
    empty = nw.fits(x, ({}, []), ["g16r"])["g16r"]
    assert empty.effective == 0 and empty.route == "few"
    np.testing.assert_allclose(empty.weights, 1 / 3)
    zero = nw.estimate([np.zeros((3, 100))], [np.ones(100)], 0)
    assert zero.route == "zero"
    np.testing.assert_allclose(zero.weights, 1 / 3)


def test_probe_integrity_and_panel():
    x = sample()
    members = fake_members(x)
    a = probes.probe(x, {"nlm": members["nlm"], "harmonic": members["harmonic"]})
    b = probes.probe(x, {"biharmonic": members["biharmonic"]})
    both = combine(x, a, b)
    nw.fits(x, both, ["ratio"])
    with pytest.raises(ValueError, match="Duplicate"):
        combine(x, a, a)
    b[1][0]["input"] = "alien"
    with pytest.raises(ValueError, match="Different probe"):
        combine(x, a, b)
    both[0]["0_nlm"][0] = np.nan
    with pytest.raises(ValueError, match="Invalid probe"):
        nw.fits(x, both, ["ratio"])
    for dataset in DATASETS:
        assert nw.panel(replace(x, dataset=dataset)) == tuple(
            strongweight.candidates(3, dataset == "stem")
        )


def test_live_adapter_cannot_use_concealed_values(tmp_path, monkeypatch):
    x = sample()
    monkeypatch.setattr(equal, "load_candidates", lambda paths: fake_members(x))
    model = tmp_path / "model.pt"
    save_json(model, {"choice": "g16r"})
    predictions = []
    for variant in nw.VARIANTS:
        predict = nw.build({"checkpoint": model, "variant": variant})
        p = checked_prediction(x, predict(x))
        poisoned = replace(x, image=np.where(x.mask, 1e15, x.image))
        q = checked_prediction(poisoned, predict(poisoned))
        np.testing.assert_array_equal(p.mean, q.mean)
        assert p.metadata == q.metadata
        np.testing.assert_array_equal(p.mean[~x.mask], x.image[~x.mask])
        predictions.append(p)
    assert not np.array_equal(predictions[0].mean, predictions[1].mean)
    save_json(model, {"choice": nw.BASE})
    with pytest.raises(ValueError, match="frozen"):
        nw.build({"checkpoint": model, "variant": nw.VARIANTS[0]})


def test_admission_order_is_relative_to_the_eligible_minimum():
    scores = dict.fromkeys(nw.GRID, 2.0)
    scores.update(strongweight=1.00099, g48=1.00101, g16=1.0009, ratio=1.0)
    assert fit.choose(scores, unrestricted=True) == nw.BASE
    assert fit.choose(scores, unrestricted=False) == "g16"
    scores["g48"] = 1.001
    assert fit.choose(scores, unrestricted=False) == "g48"
    scores[nw.BASE] = 0.98
    assert fit.choose(scores, unrestricted=False) == "g48"
    for bad in (np.nan, -0.1, np.inf):
        with pytest.raises(ValueError):
            fit.choose(dict(scores, g48=bad), unrestricted=False)


def test_selection_pools_images_before_equal_cells():
    rows = []
    for d in DATASETS:
        for m in MASKS:
            for image, copies, loss in (("x", 5, 0.0), ("y", 1, 2.0)):
                c = SimpleNamespace(dataset=d, mask_kind=m, image_id=image)
                rows.extend([(c, dict.fromkeys(nw.GRID, loss))] * copies)
    result = fit.select(rows)
    assert result["scores"]["g48"] == pytest.approx(1)
    assert result["choice"] == "g48" and result["free"] == nw.BASE
    with pytest.raises(ValueError, match="Incomplete"):
        fit.select(rows[:-6])


def test_rank_diagnostic_keeps_tied_denominators_paired():
    rows = []
    for kind in MASKS:
        for i in range(2):
            c = SimpleNamespace(dataset="kpfm", mask_kind=kind, image_id=str(i))
            ranks = {
                k: {"hit": float(i), "regret": float(1 - i), "tau_b": float(i)}
                for k in nw.GRID
            }
            if not i:
                ranks["ratio"]["tau_b"] = None
            rows.append((c, ranks))
    summary = fit.diagnosis(rows)
    assert summary["all"]["tau_b_cases"] == 6
    assert summary["all"]["hit_cases"] == 12
    for name in nw.GRID:
        assert summary["all"]["tau_b"][name] == pytest.approx(1.0)
        assert summary["without_stem"]["hit"][name] == pytest.approx(0.5)
        assert summary["cutoff"]["regret"][name] == pytest.approx(0.5)


def test_only_memo_is_optional_and_both_builds_share_the_checkpoint(tmp_path):
    a = fit.experiment(tmp_path, "full")
    b = fit.experiment(tmp_path, "standard", cached=False)
    assert set(a["methods"]) == set(nw.VARIANTS) | {"axes"}
    for n in nw.VARIANTS:
        cached, live = a["methods"][n], b["methods"][n]
        assert cached["params"]["memo"] in cached["sources"]
        assert live["params"] == {"variant": n}
        assert cached["checkpoint"] == live["checkpoint"]
        assert live["checkpoint"].endswith("full/{fold}/model.pt")
        for name, path in strongweight.candidates(3, True).items():
            assert path in live["sources"] and f"examples/{name}.py" in live["sources"]
