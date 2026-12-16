"""The controls must use the same raw means, probes and evaluation subsets."""

from dataclasses import replace

import numpy as np
import pytest

from examples import selfweight, strongweight
from research import lookup_oof as oof
from research import strongweight_report as report
from trustfill import runner
from trustfill.api import Case
from trustfill.storage import fingerprint


def case():
    truth = np.arange(64, dtype=np.float32).reshape(8, 8)
    return Case("c", "stem", "i", "g", 1, "cutoff", 0, 87, truth, truth > 42)


def test_frozen_sources_cover_each_dynamic_candidate():
    cfg = report.experiment("standard")
    runner.validate(cfg)
    method = cfg["methods"]["strongweight"]
    assert cfg["methods"]["axes"] == oof.experiments()[0]["methods"]["axes"]
    assert method["calibration"] == "constant" and method["params"]["rule"] == "mix"
    sources = set(method["sources"])
    for name, file in strongweight.candidates(method["params"]["panel"], True).items():
        assert file in sources
        assert f"examples/{name}.py" in sources
    assert sources <= fingerprint(method, [0])["files"].keys()


def test_index_replay_rejects_mismatched_mixture_and_resolves_hard_tie(tmp_path):
    c = case()
    names = list(strongweight.candidates(4, True))
    raw = {}
    members = {}
    for value, name in enumerate([*names, "tv"]):
        mean = np.where(c.holdout, value, c.truth).astype(np.float32)
        path = report.bank.RAW / (name + ".npz")
        (tmp_path / path).parent.mkdir(parents=True, exist_ok=True)
        np.savez(tmp_path / path, mean=mean, std=np.full_like(mean, np.nan))
        raw[name] = mean
        members[name] = {"path": str(path), "sha256": oof.mean_hash(mean)}
    gram = np.diag([0.3, 0.1, 0.1, 0.4, 0.2])
    ridge = 0.02
    # Analytic simplex solution for a positive diagonal quadratic form.
    inverse = 1 / (gram.diagonal() + ridge * np.mean(gram.diagonal()))
    weights = selfweight.weights(gram, "mix", ridge)
    np.testing.assert_allclose(weights, inverse / inverse.sum(), atol=1e-6)
    mean = sum(w * raw[n].astype(float) for n, w in zip(names, weights, strict=True))
    meta = {
        "weights": dict(zip(names, weights, strict=True)),
        "candidates": {n: {} for n in names},
        "gram": gram.tolist(),
        "checks": [{"pixels": 12}],
    }
    params = {"panel": 4, "ridge": ridge, "checks": 1}
    means, hard = report.controls(
        tmp_path, c, members, params, mean.astype(np.float32), meta
    )
    assert hard == names[1]
    np.testing.assert_array_equal(means["hard"], raw[hard])
    np.testing.assert_array_equal(means["equal"][c.holdout], 2)
    with pytest.raises(ValueError, match="Different fitted mixture"):
        report.controls(tmp_path, c, members, params, mean + 1, meta)


def test_paths_only_include_active_members_and_score_the_right_method():
    c = case()
    meta = {
        "candidates": {"harmonic": {"fallback_reason": None}},
        "gram": [[1, 0], [0, 0]],
        "checks": [{"fourier_fallback": None}, {"fourier_fallback": "constant"}],
    }
    routes = dict(report.paths(c, meta, "harmonic"))
    assert set(routes) == {
        "active/harmonic",
        "hard/harmonic",
        "checks/2",
        "inner_fourier/1_fits",
        "harmonic/solved",
    }
    assert all(np.array_equal(h, c.holdout) for h in routes.values())
    assert report.path_pair("hard/harmonic") == ("hard", "axes")
    assert report.path_pair("harmonic/solved") == ("strongweight", "axes")
    assert report.path_pair("control/tv/limit") == ("tv", "axes")
    assert (
        report.biharmonic_path(
            {"fallback_reasons": {"excursion": 2}, "depth_fallback_pixels": 1}
        )
        == "excursion+depth"
    )


def test_biharmonic_region_in_original_gap_is_not_counted_on_h():
    truth = np.arange(400, dtype=np.float32).reshape(20, 20)
    truth[1:3, 1:3] = np.nan
    h = np.zeros_like(truth, dtype=bool)
    h[9:17, 9:17] = True
    c = replace(case(), truth=truth, holdout=h)
    meta = {
        "params": {"max_depth": 1.0},
        "fallback_pixels": 40,
        "depth_fallback_pixels": 36,
        "fallback_regions": 1,
        "fallback_reasons": {"excursion": 1},
    }
    parts = dict(report.biharmonic_pixels(c, meta))
    assert not parts["excursion"].any()
    assert parts["depth"].sum() == 36 and parts["depth"][10:16, 10:16].all()
    assert parts["solved"].sum() == 28
    np.testing.assert_array_equal(sum(parts.values()), h)
    # The same two components, but now the large one on H was rejected.
    meta.update(fallback_pixels=64, depth_fallback_pixels=0)
    parts = dict(report.biharmonic_pixels(c, meta))
    np.testing.assert_array_equal(parts["excursion"], h)
    assert not parts["solved"].any() and not parts["depth"].any()
    # Never infer the path from the coincidence of two predicted values.
    h[11:, :] = h[:, 11:] = False
    with pytest.raises(ValueError, match="Ambiguous"):
        dict(report.biharmonic_pixels(c, dict(meta, fallback_pixels=4)))


def test_biharmonic_pixel_paths_use_each_methods_own_calibrated_arrays():
    c = case()
    meta = {
        "params": {"max_depth": 1.0},
        "fallback_pixels": 13,
        "depth_fallback_pixels": 13,
        "fallback_regions": 0,
        "fallback_reasons": {},
    }
    details = {
        "biharmonic": meta,
        "tv": {"converged": False},
        "strongweight": {
            "candidates": {"biharmonic": meta},
            "checks": [{"fourier_fallback": None}],
            "gram": [[1]],
        },
    }
    arrays = {
        name: (c.truth + value, np.ones_like(c.truth))
        for value, name in enumerate(("axes", "biharmonic", "strongweight"))
    }
    scores = {name: {"nrmse": 0.9, "crps": 0.8} for name in (*arrays, "hard", "tv")}
    routes = {
        name: (count, values)
        for name, count, values in report.path_rows(
            c, scores, arrays, details, "biharmonic"
        )
    }
    for route, n in (("depth", 13), ("solved", 8)):
        group = "biharmonic/pixels/" + route
        assert routes[group][0] == routes["control/" + group][0] == n
        assert routes[group][1][0] == pytest.approx(2 / 63)
        assert routes["control/" + group][1][0] == pytest.approx(1 / 63)
        assert routes[group][1][2:] == routes["control/" + group][1][2:]
    with pytest.raises(ValueError, match="Inconsistent"):
        dict(report.biharmonic_pixels(c, dict(meta, depth_fallback_pixels=1)))


def test_mask_channel_subsets_and_group_weighted_sensitivity():
    c = case()
    assert "stem_cutoff" in report.scopes(c)
    assert "without_stem_cutoff" not in report.scopes(c)
    assert "without_either" not in report.scopes(replace(c, dataset="afm_height"))
    generic = replace(c, dataset="afm_height", mask_kind="lakes")
    assert {"without_stem", "without_cutoff", "without_either"} <= set(
        report.scopes(generic)
    )
    rows = []
    for group, n, loss in (("a", 5, 0.4), ("b", 1, 0.1), ("c", 2, 0.2)):
        for i in range(n):
            sample = replace(c, group_id=group, image_id=group, replicate=i)
            rows.append(
                (
                    sample,
                    10,
                    {
                        "strongweight": {"nrmse": loss, "crps": loss},
                        "harmonic": {"nrmse": 0.2, "crps": 0.2},
                        "equal": {"nrmse": 0.3, "crps": 0.3},
                    },
                )
            )
    result = report.sensitivity(rows)["harmonic"]
    assert result["groups"] == 3
    np.testing.assert_allclose(result["min"], [-0.05, -0.05])
    np.testing.assert_allclose(result["max"], [0.1, 0.1])
