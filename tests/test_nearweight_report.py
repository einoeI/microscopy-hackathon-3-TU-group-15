"""Audit the preregistered spatial contrast and the paired #77 decision."""

from types import SimpleNamespace

import pytest

from examples import nearweight as nw
from research import nearweight_fit as fit
from research import nearweight_report as report
from research import nearweight_spatial as spatial
from trustfill.api import MASKS
from trustfill.storage import checksum, save_json


def test_spatial_cross_check_uses_only_prespecified_finite_lengths(tmp_path):
    scores = dict(zip(nw.GRID, [0.8, 1.0009, 1, 0.9, 1.04, 1.02], strict=True))
    assert fit.choose(scores, unrestricted=False) == "ratio"
    assert spatial.choose(scores) == "g48"
    log = {"scores": scores, "choice": "ratio"}
    source = fit.folder(tmp_path, "full", 0) / "training.json"
    dest = spatial.folder(tmp_path, 0)
    save_json(source, log)
    save_json(dest / "model.pt", {"choice": "g48"})
    save_json(
        dest / "training.json",
        dict(
            log,
            choice="g48",
            main="ratio",
            sha256=checksum(dest / "model.pt"),
            parent=checksum(source),
        ),
    )
    assert spatial.decision(tmp_path, 0) == "g48"
    save_json(dest / "model.pt", {"choice": "g16"})
    with pytest.raises(ValueError, match="different spatial"):
        spatial.decision(tmp_path, 0)


def test_support_check_pairs_routes_and_detects_wrong_fallback_boundary():
    names = (*nw.VARIANTS, *spatial.NAMES)
    cases, values = [], {}
    for mask in MASKS:
        for i, (n, tag) in enumerate(((63.5, "few"), (64, "fit"))):
            key = f"{mask}-{i}"
            cases.append(
                SimpleNamespace(
                    case_id=key, mask_kind=mask, image_id=key, dataset="stem"
                )
            )
            values[key] = {
                "checks": 2,
                "support": {name: [n, tag] for name in names},
                "paths": [
                    (name + "/model/support/" + tag, 42, [1, 2, 3, 4]) for name in names
                ],
            }
    counts, paths = report.support(cases, values)
    for name in names:
        assert all(cell["few"] == 1 for cell in counts[name].values())
        route = paths[name + "/model/support/few"]
        assert route["cases"] == len(MASKS)
        assert route["method"] == [1, 2]
        assert route["axes"] == [3, 4]
    values[cases[-1].case_id]["support"][names[0]][0] = 63
    with pytest.raises(ValueError, match="fallback"):
        report.support(cases, values)


def test_paired_contrast_preserves_cells_and_averages_repetitions_first():
    cases, scores = [], {}
    for key, dataset, image, error in [
        ("x0", "stem", "x", 1.0),
        ("x1", "stem", "x", 3.0),
        ("y", "stem", "y", 6.0),
        ("z", "kpfm", "z", 10.0),
    ]:
        cases.append(
            SimpleNamespace(
                case_id=key,
                dataset=dataset,
                mask_kind="lakes",
                image_id=image,
                group_id=image,
            )
        )
        scores[key] = {
            "a": {"nrmse": error, "crps": 0.25},
            "b": {"nrmse": 8, "crps": 0.5},
        }
    row = report.compare(cases, scores, "a", "b", detail=False)["all"]["all"]
    assert row["left"] == [7, 0.25]
    assert row["delta"] == [-1, -0.25]
    assert row["omissions"] == 2  # Excluding z would discard the kpfm cell.
    assert row["inconclusive"] == [True, False]


def test_gate_requires_winning_against_simpler_methods_and_train_consent():
    win = {"groups": 3, "omissions": 3, "delta": [-2], "width": [1], "high": [-1]}
    contrasts = {
        report.MAIN + "-" + n: {"all": {"all": win.copy(), "without_stem": win.copy()}}
        for n in ("harmonic", "wavelet", "fixedweight", nw.BASE)
    }
    assert report.decision(contrasts, ["ratio"] * 5)["eligible"]
    assert not report.decision(contrasts, [nw.BASE, *(["ratio"] * 4)])["eligible"]
    ref = contrasts[report.MAIN + "-" + nw.BASE]["all"]
    ref["without_stem"]["high"] = [0.01]
    assert not report.decision(contrasts, ["ratio"] * 5)["eligible"]
    ref["without_stem"] = win.copy()
    ref["all"]["width"] = [2.0]
    assert not report.decision(contrasts, ["ratio"] * 5)["eligible"]
