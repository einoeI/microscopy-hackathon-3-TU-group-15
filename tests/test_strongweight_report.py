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
