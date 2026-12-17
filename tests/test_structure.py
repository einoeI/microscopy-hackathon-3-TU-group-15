"""Synthetic reconstruction failures, support, stability and pairing for #30."""

from dataclasses import replace

import numpy as np
import pytest

from research import structure_metrics as sm
from trustfill.api import Case


def case(truth, channel="afm_height", mask="lakes", h=None):
    if h is None:
        h = np.ones_like(truth, bool)
    return Case("a", channel, "im", "g", 0, mask, 0, 0, truth, h)


def measure(c, **images):
    return sm.measurements(c, images, dict.fromkeys(images, 0.02))


def wall(offset=0.0, width=1.5, amplitude=1.0, angle=0.0):
    y, x = np.mgrid[-32:33, -32:33]
    along = x * np.cos(angle) + y * np.sin(angle)
    return 1 - amplitude * np.exp(-0.5 * ((along - offset) / width) ** 2)


def lattice(dx=0.0, skip=(), add=()):
    y, x = np.mgrid[:80, :80]
    centers = [(j, i) for i in range(8, 76, 12) for j in range(8, 76, 12)]
    return sum(
        np.exp(-((y - j - 0.2) ** 2 + (x - i - dx) ** 2) / 3)
        for j, i in [*centers, *add]
        if (j, i) not in skip
    )


@pytest.mark.parametrize("angle", [0.0, np.pi / 2, 0.55])
def test_wall_normal_displacement_contrast_width_and_absence(angle):
    ref = wall(angle=angle)
    obj = measure(
        case(ref, "pfm_amplitude"),
        truth=ref,
        shifted=wall(offset=2, angle=angle),
        wide=wall(width=2.7, angle=angle),
        faint=wall(amplitude=0.5, angle=angle),
        gone=np.ones_like(ref),
    )["wall"]
    assert obj["n"] >= 3
    values = obj["values"]
    assert values["truth"]["loss"] == values["truth"]["position"] == 0
    assert values["truth"]["width_ratio"] == pytest.approx(1)
    assert values["shifted"]["position"] == pytest.approx(2, abs=0.15)
    assert values["shifted"]["loss"] > 0.9
    assert values["wide"]["width_ratio"] > 1.5
    assert values["wide"]["width_error"] > 1
    assert values["wide"]["loss"] > 0.9
    assert values["faint"]["contrast"] == pytest.approx(0.5)
    assert values["faint"]["failed_coverage"] == 0
    assert values["gone"]["missing"] == values["gone"]["loss"] == 1
    assert values["gone"]["position"] is None


def test_split_wall_and_unstable_point_are_not_single_profiles():
    ref = wall()
    double = np.minimum(wall(-2, 0.8), wall(2, 0.8))
    item = measure(case(ref, "pfm_amplitude"), double=double)["wall"]["values"][
        "double"
    ]
    assert item["multiple"] == 1 and item["contrast"] is None
    ref[1::2] = 1.0
    assert sm.wall_sites(ref, np.ones_like(ref, bool), 1.0) == []


def test_matching_prioritizes_count_then_distance_and_honors_radius():
    a = np.array([[0, 0], [1, 0], [4, 4]])
    b = np.array([[0.2, 0], [-1, 0], [4, 6]])
    i, j, d = sm.match(a, b, 1)
    assert i.tolist() == [0, 1] and j.tolist() == [1, 0]
    assert d.sum() == pytest.approx(1.8)
    assert not sm.match(a, b[:0], 1)[0].size
    assert len(sm.match(a, b[:1], 1)[0]) == 1


def test_stem_shift_loss_invention_and_undefined_survivor_measures():
    ref = lattice()
    val = measure(
        case(ref, "stem"),
        true=ref,
        shifted=lattice(0.6),
        mixed=lattice(skip=[(8, 8)], add=[(14, 14)]),
        blank=np.zeros_like(ref),
    )["peak"]
    assert val["n"] == 36 and val["scale_f1"] == 1
    obs = val["values"]
    assert obs["true"]["position"] == obs["true"]["loss"] == 0
    assert 0 < obs["shifted"]["position"] < 1 and obs["shifted"]["loss"] == 0
    assert obs["mixed"]["lost"] == obs["mixed"]["invented"] == 1 / 36
    assert obs["mixed"]["loss"] == pytest.approx(1 / 36)
    assert obs["blank"]["loss"] == 1 and obs["blank"]["failed_coverage"] == 0
    assert obs["blank"]["invented"] is None and obs["blank"]["position"] is None


def test_height_variation_power_scale_invariance_and_frequency_loss():
    y, x = np.mgrid[:64, :64]
    ref = np.sin(2 * np.pi * x / 8) + np.cos(2 * np.pi * y * 5 / 16)
    smooth = np.sin(2 * np.pi * x / 8)
    obj = measure(case(ref), half=ref * 0.5 + 2.0, smooth=smooth, copy=ref)
    assert obj["rms"]["values"]["half"]["ratio"] == pytest.approx(0.5)
    for band in sm.SPECTRA:
        assert obj[band]["values"]["half"]["ratio"] == pytest.approx(0.25)
        assert obj[band]["values"]["copy"]["loss"] == 0
    assert obj["high"]["values"]["smooth"]["ratio"] < 0.01
    assert obj["mid"]["values"]["smooth"]["ratio"] > 0.95
    assert obj["high"]["n"] == 49


def test_incomplete_windows_and_unstable_truth_are_counted():
    y, x = np.mgrid[:64, :64]
    ref = np.sin(x) * np.where((y // 4 + x // 4) % 2, 1, 3)
    h = x % 4 != 0
    result = measure(case(ref, h=h), same=ref)
    assert result["rms"]["excluded"] == "unstable_rms"
    assert result["high"]["excluded"] == "too_few_windows"
    assert measure(case(ref, "stem", h=h), same=ref)["peak"]["excluded"] == "no_7x7"
    assert "excluded" in measure(case(ref, "pfm_amplitude", h=h), same=ref)["wall"]
    flat = measure(case(np.ones_like(ref), mask="cutoff"), same=ref)
    assert all(v["excluded"] == "flat" for v in flat.values())


def test_depth_counts_empty_rows_compares_locations_and_requires_all_bands():
    y, x = np.mgrid[:64, :64]
    z = np.sin(0.5 * x)
    h = (y >= 7) & (y != 22)
    c = case(z, "kpfm", "cutoff", h)
    reversed_far = np.where(y >= 39, -z, z)
    result = measure(c, reversed=reversed_far, flat=z * 0)["depth"]["values"]
    assert result["reversed"]["ratio_33"] == pytest.approx(1)
    assert result["reversed"]["error_17"] == 0
    assert result["reversed"]["loss"] == pytest.approx(2)
    assert result["flat"]["ratio_33"] == 0 and result["flat"]["loss"] == 1
    gap = replace(c, holdout=h & ~((y >= 11) & (y <= 14)))
    assert measure(gap, same=z)["depth"] == {"excluded": "too_few_pairs", "band": 5}
    unstable = replace(c, truth=np.cumsum((x % 2).astype(float), axis=1))
    assert measure(unstable, same=z)["depth"]["excluded"] == "unstable_gradient"


@pytest.mark.parametrize(
    "channel,ref",
    [
        ("stem", lattice()),
        ("pfm_amplitude", wall(angle=0.5)),
        ("topography", np.random.default_rng(42).normal(size=(80, 80))),
    ],
)
def test_only_h_even_for_interpolation_filters_and_spectra(channel, ref):
    h = np.ones_like(ref, bool)
    h[:, :8] = False
    h[21:27, 21:27] = False
    c = case(ref, channel, "cutoff", h)
    expected = measure(c, same=ref)
    assert any("values" in d for d in expected.values())
    poisoned = replace(c, truth=np.where(h, ref, np.nan))
    got = measure(poisoned, same=np.where(h, ref, 1e30))
    assert got == expected


def _record(key, loss=0.15, error=0.01, image="A", mask="lakes"):
    from types import SimpleNamespace

    methods = ("axes", "harmonic", "strongweight")
    scores = {
        m: {"nrmse": error if m == "strongweight" else 0.02, "coverage_90": 0.8}
        for m in methods
    }
    values = {m: {"loss": loss if m == "strongweight" else 0.1} for m in methods}
    return SimpleNamespace(
        case_id=key,
        image_id=image,
        dataset="afm_height",
        mask_kind=mask,
        fold=0,
        scores=scores,
        diagnostics={"rms": {"n": 123, "values": values}},
    )


def test_disagreement_overlapping_cutoffs_ties_and_secondary_only():
    from research import structure_report as report

    a, b, c, d = (
        _record("a"),
        _record("b", error=0.02 - 5e-7),
        _record("c"),
        _record("d"),
    )
    a.diagnostics["depth"] = a.diagnostics["rms"]
    c.diagnostics = {"rms": {"excluded": "unstable"}}
    d.diagnostics = {"high": d.diagnostics["rms"]}
    counts, ids = report.conflicts([a, b, c, d], report.MAIN)
    assert counts == {"total": 4, "eligible": 2, "wins": 1, "conflicts": 1}
    assert ids == [a]
    assert report.conflicts([a, b, c, d], report.MAIN, ("high",))[1] == [d]
    assert report.conflicts([a, b, c, d], ("fourier", "axes"))[0]["total"] == 0


def test_predeclared_example_is_lower_median_including_tie_break():
    from research.structure_report import MAIN, illustration

    a, b, c, d = [
        _record(k, v) for k, v in zip("abcd", (0.25, 0.35, 0.25, 0.16), strict=True)
    ]
    assert illustration([c, b, d, a], "rms") == (a, MAIN, True)
    low = [_record(k, 0.11) for k in ("z", "x", "y")]
    assert illustration(low, "rms") == (low[-1], MAIN, False)
    assert illustration(low, "wall") is None


def test_conditional_means_average_repeats_images_cells_and_skip_undefined():
    from research.structure_report import average, describe

    a, b, c, d = (
        _record("a", 0),
        _record("b", 1),
        _record("c", 1, image="B"),
        _record("d", 0, mask="blobs"),
    )
    rows = [a, b, c, d]
    # ((0 + 1)/2 + 1)/2 in lakes, 0 in blobs.
    summary = describe(rows, "rms")
    assert summary["methods"]["strongweight"]["loss"] == {"mean": 0.375, "n": 4}
    assert average(rows, lambda r: None if r is c else 1) == {"mean": 1, "n": 3}
    assert average([], lambda _: 0) == {"mean": None, "n": 0}


def test_nlm_route_uses_only_holdout_not_the_original_gap():
    from research.structure import route

    z = np.zeros((3, 3))
    z[0] = np.nan
    h = np.zeros_like(z, bool)
    h[2] = True
    c = case(z, h=h)

    def category(fallback):
        return route(
            c,
            "nlm",
            {
                "fallback_packbits_hex": np.packbits(fallback).tobytes().hex(),
                "fallback_pixels": int(fallback.sum()),
                "nlm_pixels": 6 - int(fallback.sum()),
            },
        )

    assert category(np.isnan(z)) == "supported"
    assert category(h) == "fallback"
    h2 = h.copy()
    h2[2, 0] = False
    assert category(h2) == "mixed"


def test_feature_stability_does_not_depend_on_the_reconstruction():
    x = lattice()
    c = case(x, "stem")
    z = np.zeros_like(x)
    result = measure(c, truth=x, blank=z)["peak"]
    assert measure(c, blank=z)["peak"]["n"] == result["n"]
    single = np.zeros_like(x)
    single[5:15, 5:15] = x[5:15, 5:15]
    assert "excluded" in measure(case(single, "stem"), truth=x)["peak"]


def test_small_holes_cannot_be_treated_as_spectral_windows():
    ref = np.arange(60).reshape(6, 10)
    r = measure(case(ref), same=ref)
    assert r["high"]["excluded"] == "too_few_windows"
    assert r["rms"]["excluded"] == "too_small"


def test_uncertain_reference_peaks_do_not_count_as_inventions(monkeypatch):
    z = np.zeros((20, 20))
    main = np.array([[5, 5], [5, 10], [10, 5], [10, 10], [15, 5]], dtype=float)
    unstable = np.array([[15, 15]])
    candidate = np.vstack((main, [15.2, 15.1], [4, 15]))
    detections = iter(((main, unstable, 10 / 11), (candidate, unstable[:0], 1)))
    monkeypatch.setattr(sm, "peak_sites", lambda *_: next(detections))
    scores = sm.peaks(z, np.ones_like(z, bool), 1.0, {"m": z}, {"m": 0.1})["values"][
        "m"
    ]
    assert scores["extra"] == scores["unclear"] == 1
    assert scores["invented"] == 1 / 6 and scores["matched"] == 5
    assert scores["loss"] == pytest.approx(1 / 11)


def test_one_calibrated_archive_is_bound_to_case_and_oof_mean(tmp_path, monkeypatch):
    from research import structure
    from research.lookup_oof import mean_hash
    from trustfill.metrics import evaluate
    from trustfill.storage import encode

    z = np.arange(256, dtype=float).reshape(16, 16)
    h = np.zeros(z.shape, bool)
    h[2:10, 3:10] = True
    c = case(z, h=h)
    monkeypatch.setattr(structure, "METHODS", ("axes",))
    folder = tmp_path / "axes" / "0"
    folder.mkdir(parents=True)
    mean = z.astype(np.float32)
    mean[h] += 1
    std = h.astype(np.float32)
    row = {
        **evaluate(z, h, mean, std),
        "case_id": c.case_id,
        "method": "axes",
        "inference_s": 0.1,
        "cutoff": [],
    }

    def write(data):
        np.savez(folder / "a.npz", mean=mean, std=std, row=encode(data), metadata="{}")

    def read(sha):
        return structure.load_case(
            c, {"axes": {"sha256": sha}}, {"axes": tmp_path}, {"axes": {c.case_id: row}}
        )

    sha = mean_hash(mean)
    write(row)
    _, sigma, stats = read(sha)
    assert sigma["axes"] == 1 and stats["axes"]["crps"] == row["crps"]
    with pytest.raises(ValueError, match="OOF mean mismatch"):
        read("wrong")
    write({**row, "case_id": "other"})
    with pytest.raises(ValueError, match="Unpaired prediction"):
        read(sha)
    std[4, 5] *= 2
    write(row)
    with pytest.raises(ValueError, match="Invalid constant prediction"):
        read(sha)


def test_case_paths_mark_solver_and_mixture_fallbacks():
    from research.structure import route

    c = case(np.ones((8, 8)))
    assert (
        route(c, "wavelet", {"path": "solver_axes", "reason": "error"}) == "axes/error"
    )
    assert route(c, "harmonic", {"fallback_reason": "residual"}) == "residual"
    assert route(c, "fourier", {"fallback": None}) == "lattice"
    assert route(c, "strongweight", {"checks": []}) == "no_checks"
    assert route(c, "strongweight", {"checks": [{}], "gram": [[0]]}) == "zero_gram"


def test_report_distinguishes_cutoff_subset_images_and_peak_exclusions():
    from research import structure_report as report

    cut = [_record(name, mask="cutoff") for name in ("a", "b")]
    lake = _record("c", image="B")
    for item in [*cut, lake]:
        for m, score in item.scores.items():
            score["crps"] = score["nrmse"]
            v = item.diagnostics["rms"]["values"][m]
            v["ratio"] = 1 - v["loss"]
    cut[1].scores["strongweight"]["crps"] = 1
    tables, _ = report.conflict_tables([*cut, lake])
    main = tables["strongweight/harmonic"]
    row = main["cutoff/rms"]
    assert row == main["afm_height/cutoff/rms"]
    assert row["conflicts"] == row["wins"] == row["eligible"] == row["total"] == 2
    assert row["images"] == row["lower_crps"] == 1
    assert row["below_reference"] == {"harmonic": 2, "strongweight": 2}
    assert main["full"]["conflicts"] == 3 and main["full"]["images"] == 2

    for item, n, f1 in zip([*cut, lake], [10, 4, 5], [0.6, 1, 0.7], strict=True):
        item.diagnostics = {
            "peak": {
                "n": n,
                "scale_f1": f1,
                "excluded": "unstable_peaks" if n >= 5 else "too_few_peaks",
            }
        }
    peaks = report.diagnosis_tables([*cut, lake])["peak"]
    assert peaks["n"] == 0 and not peaks["methods"]
    cross_scale = peaks["scale_f1_at_least_five"]
    assert cross_scale["n"] == 2 and cross_scale["max"] == 0.7
    assert cross_scale["median"] == pytest.approx(0.65)
    assert report.describe([], "peak")["scale_f1_at_least_five"]["max"] is None


def test_cutoff_baseline_separates_nrmse_losses_and_ties():
    from research.structure_report import cutoff_rates

    rows = [
        _record(str(j), error=e, mask="cutoff")
        for j, e in enumerate((0.01, 0.03, 0.02, 0.0200005))
    ]
    rows[2].diagnostics["rms"]["values"]["strongweight"]["loss"] = 0.1
    rows.append(_record("outside", mask="lakes"))
    missing = _record("missing", mask="cutoff")
    missing.diagnostics = {"rms": {"excluded": "unstable_rms"}}
    assert cutoff_rates([*rows, missing]) == {
        "win": {"n": 1, "worse": 1},
        "loss": {"n": 1, "worse": 1},
        "tie": {"n": 2, "worse": 1},
        "non_win": {"n": 3, "worse": 2},
    }


def test_level_each_surface_independently_only_on_h_and_reject_flat_residuals():
    y, x = np.mgrid[:80, :80]
    h = (y >= 16) & (x >= 8) & (x < 72)
    signal = np.sin(2 * np.pi * x / 8)
    ref = np.where(h, x + 3 * y + signal, np.nan)
    pred = np.where(h, -2 * x + 0.5 * signal + 19, 1e20)
    raw = sm.height_variation(ref, h, 200, {"pred": pred})
    check = sm.height_variation(ref, h, 100, {"pred": pred}, remove_plane=True)
    assert raw["values"]["pred"]["ratio"] != pytest.approx(0.5)
    assert check["values"]["pred"]["ratio"] == pytest.approx(0.5)
    flat = sm.height_variation(x + y, h, 100, {"pred": pred}, remove_plane=True)
    assert flat["excluded"] == "unstable_rms"
    line = np.zeros_like(h)
    line[0] = True
    line = np.tile(line, (1, 4))
    assert (
        sm.height_variation(line, line, 1, {}, remove_plane=True)["excluded"]
        == "degenerate_plane"
    )


def test_distance_uses_fixed_reference_minima_even_when_all_are_lost():
    from research.structure_report import pfm_coverage

    ref = wall()
    c = case(ref, "pfm_amplitude")
    blank = np.ones_like(ref)
    diag = measure(c, strongweight=blank)["wall"]
    assert diag["values"]["strongweight"]["loss"] == 1
    row = _record("a")
    row.diagnostics = {"wall": diag}
    row.scores["strongweight"].update(sigma=0.02, data_range=1)
    detail = diag["detail"]
    pixels = sm.wall_pixels(np.array(detail["coords"]), np.array(detail["reference"]))
    std = np.full_like(ref, 0.02)
    std[pixels[0][::2], pixels[1][::2]] = 1.0
    assert pfm_coverage(c, row, detail, blank, std) == (
        0,
        len(pixels[0][::2]) / diag["n"],
    )
    with pytest.raises(ValueError, match="Different constant coverage"):
        pfm_coverage(c, row, detail, ref, std)
    h = c.holdout.copy()
    h[pixels] = False
    with pytest.raises(ValueError, match="reference support"):
        pfm_coverage(replace(c, holdout=h), row, detail, blank, std)
