"""Frozen candidates, nested Train selection and live inference for #69."""

from dataclasses import replace

import numpy as np
import pytest

from examples import equal, finalmix, finalmix_gmrf, fixedweight, gmrf, wavelet
from research import finalmix_fit as fit
from research import finalmix_generate as gen
from research import fixedweight_fit as original
from tests.helpers import assert_masked_prediction, fixed_model, mixture_policy
from trustfill import runner
from trustfill.adapters import checked_prediction, make_input
from trustfill.api import DATASETS, MASKS, Case, Prediction
from trustfill.storage import fingerprint, save_json


def sample(d="topography", mask="blobs", fold=2, i=0, rep=0):
    img = f"{d}-{fold}-{i}"
    values = np.arange(32 * 36, dtype=np.float32).reshape(32, 36)
    values[0, 0] = np.nan
    h = np.zeros_like(values, dtype=bool)
    h[12:, 8:28] = True
    return Case(f"{img}/{mask}/{rep}", d, img, img, fold, mask, rep, 137, values, h)


def model(start="finalmix"):
    return {
        "fixedweight": mixture_policy(fixedweight.names, axes=1.0),
        "finalmix": mixture_policy(lambda d, tv: finalmix.names(d, tv, True), axes=1.0),
        "finalmix4": mixture_policy(
            lambda d, tv: finalmix.names(d, tv, True)[:4], axes=1.0
        ),
        "start": start,
        "cs": True,
    }


@pytest.mark.parametrize("kind", ["blobs", "cutoff"])
@pytest.mark.parametrize("n_exact", [0, 1000])
def test_gmrf_uses_exact_native_mean_and_paths_without_variance(
    kind, n_exact, monkeypatch
):
    cfg = dict(gen.method("gmrf_aniso")["params"], n_exact=n_exact, mc_samples=4)
    x = make_input(sample(mask=kind), cfg, 23)
    native = gmrf.predict_aniso(x)
    monkeypatch.setattr(
        gmrf.Posterior, "variance", lambda *_: pytest.fail("variance ran")
    )
    fast = finalmix_gmrf.predict(x)
    assert fast.std_raw is None and native.std_raw is not None
    np.testing.assert_array_equal(fast.mean, native.mean)
    assert fast.metadata["depth_fallback_pixels"] > 0
    assert fast.metadata.items() <= native.metadata.items()


def test_original_engine_unchanged_and_identical_on_original_columns():
    pytest.importorskip("sklearn")
    private = fit.engine(fixedweight.names)
    spec = original.settings()
    rows = []
    for f in (2, 3, 4):
        for d in ("stem", "topography"):
            c = sample(d, fold=f)
            n = len(fixedweight.names(d, True))
            rows.append((c, np.diag(np.arange(1, n + 1) + f)))
    assert private.select(rows, 0, spec) == original.select(rows, 0, spec)
    assert original.fixedweight is fixedweight
    assert len(private.options(spec)) == 24
    for d in DATASETS:
        keys = finalmix.names(d, True, True)
        assert keys[-1] == "tv" and keys[:-1] == finalmix.names(d, False, True)
        assert ("cs" in keys) == ("fourier" in keys) == (d == "stem")
        assert "cs" not in finalmix.names(d, False, False)


def test_cs_screen_is_strict_and_uses_cell_weighted_stem_only():
    def row(mask, loss, rep=0, d="stem"):
        return sample(d=d, mask=mask, rep=rep), {
            "cs": {"nrmse": loss},
            "axes": {"nrmse": 1.0},
        }

    rows = [row("blobs", 0.2, i) for i in range(5)] + [row("lakes", 2.0)]
    rows.append(row("lakes", 0.0, d="topography"))
    use, scores = fit.eligible(rows)
    assert not use and scores["cs"] == pytest.approx(1.1)
    assert not fit.eligible([row("cutoff", 1.0)])[0]
    assert fit.eligible([row("cutoff", 0.9)])[0]
    assert fit.eligible([(sample(d="stem"), {})]) == (False, {})


def test_sparse_support_uses_inner_weights_and_refits_selected_columns():
    spec = original.settings()
    inner = [model()["finalmix"] for _ in range(3)]
    for k, policy_ in enumerate(inner):
        for cells in policy_["cells"].values():
            for cell in cells.values():
                cell["weights"].update(axes=0.1, harmonic=0.5, wavelet=0.25)
                cell["weights"]["gmrf_aniso" if k else "patch"] = 0.15
    columns = fit.sparse_members(inner, True)
    assert set(columns["stem"]) == {"axes", "harmonic", "wavelet", "gmrf_aniso"}
    rows = []
    for d in DATASETS:
        names = finalmix.names(d, True, True)
        diagonal = [0.01 if n == "gmrf_aniso" else 1.0 for n in names]
        rows.extend((sample(d, m), np.diag(diagonal)) for m in MASKS)
    option = {"tv": False, "level": "cell", "ridge": 0.001}
    cv = {"winner_models": inner, "winner": 0, "options": [option]}
    sparse = fit.sparse_refit(rows, cv, True, spec)
    for d, cells in sparse["cells"].items():
        for cell in cells.values():
            assert tuple(cell["weights"]) == columns[d]
            assert cell["weights"]["gmrf_aniso"] > 0.9
            assert cell["route"] == "fallback_channel"
    # Ties at zero follow the original column order and never vary by mask.
    assert (
        fit.sparse_members([model()["finalmix"]] * 3, True)["stem"]
        == finalmix.names("stem", False, True)[:4]
    )


def test_winner_is_best_refined_not_best_start_or_largest_relative_change():
    a, b = sample(mask="lakes"), sample(mask="blobs")
    rows = [replace(a, case_id=str(i), replicate=i) for i in range(5)] + [b]
    values = {c.case_id: [[0.08, 0.1], [1.0, 0.4], [0.3, 0.2]] for c in rows}
    values[b.case_id][0][1] = 0.4
    winner, losses = fit.choose_chain(rows, values)
    assert winner == "finalmix" and losses["half"][1] == pytest.approx(0.25)
    del values[b.case_id]
    with pytest.raises(ValueError, match="complete"):
        fit.choose_chain(rows, values)
    assert (
        fit.choose_chain(rows[:-1], {k: [[1.0, 0.5]] * 3 for k in values})[0] == "half"
    )


def test_inner_held_partition_drives_both_mixtures():
    values = {
        "cv": {
            "splits": [
                {
                    "held": {"folds": [f]},
                    "fit": {"folds": [j for j in (2, 3, 4) if j != f]},
                }
                for f in (3, 4, 2)
            ],
            "winner_models": [3, 4, 2],
        },
        "fixedweight_inner": [30, 40, 20],
    }
    assert fit.inner_models(values)[2] == {"fixedweight": 20, "finalmix": 2}
    values["cv"]["splits"][0]["fit"]["folds"].append(3)
    with pytest.raises(ValueError, match="partition"):
        fit.inner_models(values)


@pytest.mark.parametrize(
    "invalid", ["cs", "different", "excess", "nan", "route", "start"]
)
def test_checkpoint_rejects_bad_support_and_weights(invalid):
    m = model()
    finalmix.validate(m)
    cell = m["finalmix4"]["cells"]["topography"]["blobs"]
    if invalid == "cs":
        m["cs"] = False
    elif invalid == "different":
        cell["weights"].pop("nlm")
    elif invalid == "excess":
        cell["weights"]["harmonic"] = 0
    elif invalid == "nan":
        cell["weights"]["axes"] = float("nan")
    elif invalid == "route":
        cell["route"] = "held"
    else:
        m["start"] = "unknown"
    with pytest.raises(ValueError):
        finalmix.validate(m)


def test_runner_resources_and_metadata_cover_every_dynamic_adapter(tmp_path):
    cfg = fit.experiment(tmp_path, "full")
    runner.validate(cfg)
    methods = cfg["methods"]
    assert set(methods) == {"axes", *finalmix.VARIANTS}
    method = methods["finalmix"]
    assert method["calibration"] == "constant"
    names = set(finalmix.names("stem", True, True))
    assert method["params"]["candidates"].keys() == names
    assert set(method["params"]["candidates"].values()) <= set(method["sources"])
    files = fingerprint(method, [])["files"]
    assert "configs/selector-requirements.txt" in files
    assert "configs/wavelet-requirements.txt" in files
    assert {"examples/cs.py", "examples/wavelet.py", "examples/gmrf.py"} <= files.keys()
    assert fit.experiment(tmp_path, "standard")["methods"] == methods
    assert fit.experiment(tmp_path, "quick")["methods"] != methods


@pytest.mark.parametrize(
    "adapter,recipe,active,expected",
    [
        (fixedweight, fixed_model, {"axes": 1.25, "harmonic": 2.5}, 2.125),
        (finalmix, model, {"axes": 7.0}, 7.0),
    ],
)
def test_only_active_members_see_masked_input(
    tmp_path, monkeypatch, adapter, recipe, active, expected
):
    path = tmp_path / "model.pt"
    save_json(path, recipe())
    x = make_input(sample(), {}, 42)
    calls = []

    def member(child):
        assert np.isnan(child.image[child.mask]).all()
        assert not child.image.flags.writeable and child.seed == x.seed
        assert set(child.config) == {"name"}
        name = child.config["name"]
        calls.append(name)
        return Prediction(np.full_like(child.image, active[name]))

    candidates = {
        n: equal.Candidate(member, {"name": n}, DATASETS, MASKS)
        for n in finalmix.names("stem", True, True)
    }
    monkeypatch.setattr(equal, "load_candidates", lambda _: candidates)
    monkeypatch.setattr(finalmix_gmrf, "predict", member)
    params = dict(checkpoint=path, variant="finalmix", candidates={})
    p = assert_masked_prediction(adapter.build(params), x)
    assert sorted(calls) == sorted(list(active) * 2)
    assert p.metadata["candidates"].keys() == active.keys()
    np.testing.assert_allclose(p.mean[x.mask], expected)


@pytest.mark.parametrize("dataset,partner", [("stem", "fourier"), ("kpfm", "nlm")])
def test_refine_matches_unmodified_wavelet_from_same_half_start(
    tmp_path, dataset, partner
):
    pytest.importorskip("pywt")
    path = tmp_path / "model.pt"
    save_json(path, model("half"))
    cfg = fit.experiment(tmp_path, "full")["methods"]["finalmix_refine"]
    params = dict(cfg["params"], checkpoint=str(path))
    x = make_input(sample(dataset), params, 42)
    members = equal.load_candidates(params["candidates"])
    pair = equal.run_candidates({n: members[n] for n in ("harmonic", partner)}, x)
    seed = np.mean([p.mean for p in pair.values()], axis=0, dtype=np.float64).astype(
        np.float32
    )
    expected = wavelet.refine(
        x, Prediction(seed), **dict(members["wavelet"].params, start="half")
    )
    actual = finalmix.build(params)(x)
    np.testing.assert_array_equal(actual.mean, checked_prediction(x, expected).mean)
    assert actual.metadata["stage"] == expected.metadata
    assert actual.metadata["kind"] == "refine"
    assert set(actual.metadata["candidates"]) == set(pair)


def test_real_runner_calibrates_refinement_and_rejects_foreign_train_image(tmp_path):
    pytest.importorskip("pywt")
    import json

    from research import fixedweight_report
    from trustfill.calibration import Calibrator
    from trustfill.storage import checksum, read_json

    name = "finalmix_refine"
    config = fit.experiment(tmp_path, "full")
    method = config["methods"][name]
    roles = {
        "train": [sample(fold=2)],
        "calibration": [sample(fold=1)],
        "validation": [sample(fold=0)],
    }
    out = fit.folder(tmp_path, "full", 0)
    save_json(out / "model.pt", model())
    valid = {
        "sha256": checksum(out / "model.pt"),
        "train_images": [roles["train"][0].image_id],
    }
    save_json(out / "training.json", valid)
    run = tmp_path / "run"
    (row,) = runner.rotation(
        name, method, roles, run, tmp_path / "cache", config["seed"], 0, "full"
    )
    assert row["status"] == "ok" and row["calibration"] == "constant"
    file = run / name / "0" / "calibration.json"
    state = json.loads(read_json(file))
    assert state["cases"] == 1 and not state["failed_channels"]
    c = roles["validation"][0]
    x = make_input(c, {}, config["seed"])
    params = dict(method["params"], checkpoint=str(out / "model.pt"))
    p = checked_prediction(x, finalmix.build(params)(x))
    std = Calibrator.from_state(state).predict(x, p).astype(np.float32)
    fixedweight_report.checked_archive(run, c, row, p.mean, std)
    save_json(out / "training.json", dict(valid, train_images=[c.image_id]))
    with pytest.raises(ValueError, match="training images"):
        runner.model_config(method, roles["train"], config["seed"], run, 0)
