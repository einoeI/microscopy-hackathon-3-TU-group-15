"""Small synthetic cases for the local #31 comparison and figure generator."""

from dataclasses import replace

import numpy as np
import pytest

from research import midterm as mt
from trustfill.adapters import make_input
from trustfill.api import Case, Prediction
from trustfill.calibration import Calibrator
from trustfill.metrics import evaluate
from trustfill.runner import cutoff_profile
from trustfill.storage import encode


def case(name, kind="cutoff", rep=0, start=10):
    truth = np.arange(400, dtype=np.float32).reshape(50, 8)
    hidden = np.zeros_like(truth, dtype=bool)
    hidden[start:] = True
    key = f"pfm_amplitude/{name}/{kind}/{rep}"
    return Case(key, "pfm_amplitude", name, name, 1, kind, rep, 10, truth, hidden)


def test_scopes_and_hierarchical_weighting():
    cases = [case("A"), case("A", rep=1), case("B"), case("C", "scan_lines"), case("D")]
    cases[-1] = replace(cases[-1], dataset="stem", fold=0)
    pairs = {
        c.case_id: {"nrmse": x, "crps": x / 2, "coverage_90": 0.9, "n_holdout": 1}
        for c, x in zip(cases, [0.1, 0.3, 0.6, 0.2, 0.9], strict=True)
    }
    out = mt.compare(cases, pairs)
    # PFM Cutoff = ((0.1 + 0.3)/2 + 0.6)/2 = 0.4. Each of three cells counts once.
    assert out["full"]["nrmse"] == pytest.approx(0.5)
    assert out["full/no_stem"]["nrmse"] == pytest.approx(0.3)
    assert out["full/no_cutoff"]["crps"] == pytest.approx(0.1)
    assert out["full/cutoff"]["n"] == 4
    assert out["full/cutoff"]["nrmse"] == pytest.approx(0.65)
    assert out["0/stem_cutoff"]["n"] == 1
    assert out["1"]["n"] == 4


@pytest.mark.parametrize(
    "second,close", [(0.101, True), (0.1010001, False), (0.1, True)]
)
def test_gap_before_rounding_and_no_ensemble_in_matrix(second, close):
    cfg = {
        "a": {"kind": "single"},
        "b": {"kind": "single"},
        "new": {"kind": "ensemble"},
    }
    stats = {
        name: {"cell": {"nrmse": x}}
        for name, x in zip(cfg, (0.1, second, 0.01), strict=True)
    }
    top = mt.leaders(stats, cfg, "cell")
    assert (top["first"], top["second"], top["close"]) == ("a", "b", close)
    assert top["gap"] == pytest.approx(second - 0.1)


def test_only_complete_constant_pairs_are_accepted():
    expected = {"a": {"fold": 1, "n_holdout": 3, "seed": 22}}
    row = dict(
        expected["a"],
        case_id="a",
        method="x",
        mode="full",
        status="ok",
        calibration="constant",
        calibration_id="id",
        nrmse=0.1,
        crps=0.05,
        coverage_90=0.9,
    )

    def check(rows):
        return mt.checked_rows(rows, "x", expected, {1: "id"})

    assert check([row]) == {"a": row}
    for rows in ([], [row, row], [dict(row, case_id="b")]):
        with pytest.raises(ValueError):
            check(rows)
    for k, v in (
        ("seed", 3),
        ("fold", 2),
        ("n_holdout", 4),
        ("status", "error"),
        ("calibration", "distance"),
        ("calibration_id", "old"),
        ("crps", None),
        ("coverage_90", 1.1),
        ("nrmse", float("nan")),
    ):
        with pytest.raises(ValueError):
            check([{**row, k: v}])


def test_picture_selection_is_based_only_on_original_mask_then_id():
    b = case("B")
    b.truth[:3] = np.nan
    a = case("A")
    a.truth[:5] = np.nan
    c = case("C")
    c.truth[:3] = np.nan
    pool = [c, a, b, replace(case("D"), fold=0), case("E", rep=1)]
    both = pool + [replace(x, mask_kind="scan_lines") for x in pool]
    assert [x.image_id for x in mt.examples(both)] == ["B", "B"]


def test_distance_rows_must_match_constant_run_and_reconstruction():
    c = case("A")
    original = {
        **mt.identity(c, 123),
        "n_holdout": 320,
        "nrmse": 0.1,
        "data_range": 399.0,
    }
    pairs = {c.case_id: original}
    row = dict(
        original,
        method="x_distance",
        case_id=c.case_id,
        calibration="distance",
        mode="full",
        status="ok",
        crps=0.07,
        coverage_90=0.85,
    )
    del row["seed"]  # The comparison binds to the original run via its checksum.
    assert mt.paired_distance([row], "x", pairs) == {c.case_id: row}
    for bad in (
        [],
        [row, row],
        [dict(row, calibration="constant")],
        [dict(row, fold=0)],
        [dict(row, nrmse=0.100001)],
        [dict(row, n_holdout=319)],
        [dict(row, crps=None)],
    ):
        with pytest.raises(ValueError):
            mt.paired_distance(bad, "x", pairs)


def test_depth_uses_same_cases_and_only_h_in_every_band(tmp_path):
    short = case("A", rep=1, start=18)  # Exactly 32 lines, too short for band 5.
    gap = case("B")
    gap.truth[14:18] = np.nan  # Reaches band 5, but no targets at depths 5–8.
    gap.holdout[14:18] = False
    cases = [case("A", "scan_lines"), case("A"), short, gap]
    cal = Calibrator("distance")
    for name in ("cal1", "cal2"):
        sample = case(name)
        mean = sample.truth.copy()
        mean[10:18] += 2
        mean[18:] += 20
        cal.update(
            make_input(sample, {}, 123),
            Prediction(mean),
            sample.truth,
            sample.holdout,
            name,
        )
    folds = {"1": {"states": {"distance": cal.state()}}}
    rows, adaptive = {}, {}
    for c in cases:
        c.truth[20, 0] = np.nan  # pre-existing unknown M
        c.holdout[20, 0] = False
        mu = np.nan_to_num(c.truth, nan=1e6)
        mu[c.holdout] += 10
        sd = np.where(c.holdout | np.isnan(c.truth), 8, 0).astype(np.float32)
        row = evaluate(c.truth, c.holdout, mu, sd)
        profile = cutoff_profile(c, Prediction(mu), sd, row["data_range"])
        row.update(case_id=c.case_id, cutoff=profile if c.mask_kind == "cutoff" else [])
        rows[c.case_id] = row
        distance = cal.predict(make_input(c, {}, 123), Prediction(mu))
        adaptive[c.case_id] = evaluate(c.truth, c.holdout, mu, distance)
        path = tmp_path / mt.FOCUS / "1" / f"{c.case_id}.npz"
        path.parent.mkdir(parents=True, exist_ok=True)
        np.savez(path, row=encode(row), mean=mu, std=sd)
    result, maps = mt.diagnostics(cases, tmp_path, rows, adaptive, folds)
    assert len(maps) == 2 and result["cutoff_cases"] == 3
    assert result["excluded"] == {"short": 1, "missing_band": 1}
    for band in result["depth"]["all"]:
        assert band["n"] == 1
        assert band["nrmse"] == pytest.approx(10 / 399)
        assert band["sigma"] == pytest.approx(8 / 399)
        assert band["coverage_90"] == 1
    assert sum(b["pixels"] for b in result["depth"]["all"]) == 319
    first, last = result["depth"]["all"][0], result["depth"]["all"][-1]
    assert first["coverage_distance"] == 0 and last["coverage_distance"] == 1
    assert first["sigma_distance"] < first["sigma"] < last["sigma_distance"]
    assert first["crps_distance"] > first["crps"]
    assert len(maps[1]) == 5
    assert (
        result["examples"][1]["coverage_distance"]
        == adaptive[cases[1].case_id]["coverage_90"]
    )
    rows[cases[1].case_id]["coverage_90"] = 0
    with pytest.raises(ValueError, match="Unpaired prediction"):
        mt.diagnostics(cases, tmp_path, rows, adaptive, folds)


def test_rank_accepts_extra_ensemble_rows_and_excludes_stem_specialist():
    methods = mt.read("configs/midterm.json")
    assert methods[mt.FOCUS]["kind"] == "ensemble"
    extras = ("finalmix", "pixel", "cascade_patch")
    for extra in extras:
        methods[extra] = {"label": extra, "kind": "ensemble", "run": "synthetic"}
    methods["finalmix"]["distance"] = "synthetic-comparison"
    scores = {
        name: {
            scope: {"n": 20, "nrmse": 0.2, "crps": 0.1}
            for scope in ("full", "full/no_stem", "1", "1/no_stem", "full/cutoff")
        }
        for name, cfg in methods.items()
        if cfg["kind"] != "stem"
    }
    scores["wavelet"]["full"]["nrmse"] = 0.16666
    scores["harmonic"]["full"]["nrmse"] = 0.16669
    distance = {n: scores[n] for n, m in methods.items() if "distance" in m}
    fig = mt.ranking_figure({"methods": methods, "stats": scores, "distance": distance})
    labels = [t.get_text() for t in fig.texts]
    assert "Fourier" not in labels
    assert (
        labels.index("Einzelverfahren")
        < labels.index("Harmonisch")
        < labels.index("Wavelet")
    )
    split = labels.index("Feste Streuung je Bild")
    assert (
        labels.index("Wavelet")
        < labels.index("Ensembles")
        < labels.index("Strongweight")
        < split
    )
    assert "Achsen" not in labels[:split] and "Achsen" in labels[split:]
    assert labels.count("finalmix") == labels.count("Strongweight") == 2
    # Both single methods round to the same best value in each calibration block.
    tied = [t for t in fig.texts if t.get_text() == "0,1667"]
    assert len(tied) == 4 and all(t.get_weight() == "bold" for t in tied)
    assert all(len(s) == 6 for s in labels if s.startswith("0,"))
    assert [s for s in labels[split:] if s in extras] == sorted(extras)
