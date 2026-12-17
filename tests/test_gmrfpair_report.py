"""Frozen comparisons, balanced reductions, and the proof required for export."""

from types import SimpleNamespace

import numpy as np
import pytest

from research import gmrfpair as pair
from research import gmrfpair_export as export
from research import gmrfpair_report as report
from research import gmrfpair_score as score
from research.lookup_oof import mean_hash
from trustfill.api import DATASETS, MASKS
from trustfill.storage import checksum, save_json


def sample(channel, image, group):
    return SimpleNamespace(
        dataset=channel,
        mask_kind="lakes",
        image_id=image,
        group_id=group,
        case_id=f"{channel}/{image}",
    )


def test_deltas_drop_entire_origins_and_reweight_images():
    # A and B have unrelated image counts and share group g. Repeats of a1
    # count as one image. After dropping g, only a2/a3 and b2 remain.
    rows = [
        (sample("a", "a1", "g"), 100),
        (sample("a", "a1", "g"), 1),
        (sample("a", "a2", "h"), 2),
        (sample("a", "a3", "h"), 2),
        (sample("b", "b1", "g"), 100),
        (sample("b", "b2", "h"), 1),
    ]
    values = np.zeros((len(rows), 2, len(report.FIELDS)))
    values[:, 0, 0] = [1, 3, 4, 6, 8, 10]
    stats = report.aggregate(rows, ("a", "b"), values)
    assert stats["methods"]["a"]["nrmse"] == pytest.approx((4 + 9) / 2)
    diff, omissions = report.paired(
        rows, values, names=("a", "b"), contrasts=[("a", "b")]
    )
    assert omissions["g"][0][0] == pytest.approx((5 + 10) / 2)
    assert omissions["h"][0][0] == pytest.approx((2 + 8) / 2)
    assert diff["a-b"]["nrmse"]["span"] == pytest.approx(2.5)


def comparisons():
    return {
        scope: {
            f"{a}-{b}": {"nrmse": {"delta": -2.0, "max": -1.0, "span": 1.0}}
            for a, b in [(pair.FIT, pair.SW), (pair.FIT, "half"), ("half", pair.SW)]
        }
        for scope in ("all", "without_stem")
    }


@pytest.mark.parametrize("scope", ["all", "without_stem"])
@pytest.mark.parametrize("key,value", [("span", 2.0), ("max", 0.0), ("delta", 0.1)])
def test_margin_strict_and_sign_stable_against_both_controls(scope, key, value):
    table = comparisons()
    assert report.winner(table) == pair.FIT
    table[scope]["gmrfpair-half"]["nrmse"][key] = value
    assert report.winner(table) == "half"
    table["all"]["half-strongweight"]["nrmse"][key] = value
    assert report.winner(table) == pair.SW
    table = comparisons()
    table[scope]["gmrfpair-strongweight"]["nrmse"][key] = value
    assert report.winner(table) == "half"


def test_preview_is_average_not_best_fold():
    tables = [
        {
            key: {
                d: {m: t if pair.eligible(d, m) else 0 for m in MASKS} for d in DATASETS
            }
            for key in pair.PARTNERS
        }
        for t in (0.0, 0.0, 0.5, 0.5, 1.0)
    ]
    mean = export.average(tables)
    assert mean[pair.FIT]["afm_height"]["lakes"] == pytest.approx(0.4)
    assert mean[pair.FIT]["afm_height"]["cutoff"] == 0
    assert mean[pair.FIT]["stem"]["lakes"] == 0
    with pytest.raises(ValueError, match="five"):
        export.average(tables[:4])


def test_false_win_cannot_trigger_export(tmp_path):
    table = comparisons()
    table["without_stem"]["gmrfpair-half"]["nrmse"]["max"] = 0.01
    path = tmp_path / "report.json"
    save_json(path, {"winner": pair.FIT, "sensitivity": table})
    args = SimpleNamespace(root=tmp_path, source=tmp_path, report=checksum(path))
    with pytest.raises(ValueError, match="verified win"):
        export.pack(args)
    assert not (tmp_path / "previews").exists()


def test_standard_archive_binds_both_sigmas_to_case_and_mean(tmp_path):
    c = sample("kpfm", "img", "g")
    c.truth = np.array([[np.nan, 2], [3, 4]])
    c.holdout = np.array([[False, True], [False, False]])
    mean = np.array([[1, 2.5], [3, 4]], dtype=np.float32)
    std = np.array([[1, 1], [0, 0]], dtype=np.float32)
    sigmas = {"constant": std, "distance": std * 2}
    row = {"standard": {}, "scores": {}, "means": {}}
    for name in ("axes", *report.replay.ADDITIONS):
        row["means"][name] = mean_hash(mean)
        row["scores"][name] = {"constant": {"nrmse": 0.25}}
        row["standard"][name] = score.save_standard(
            tmp_path, c, name, mean, sigmas, row["scores"][name], 0.25
        )
    report.standard_files(tmp_path, c, row)
    row["standard"]["axes"] = "0" * 64
    with pytest.raises(ValueError, match="checksum"):
        report.standard_files(tmp_path, c, row)
    sigmas["distance"][0, 1] = 0
    row["standard"]["axes"] = score.save_standard(
        tmp_path, c, "axes", mean, sigmas, row["scores"]["axes"], None
    )
    with pytest.raises(ValueError, match="invalid Standard sigma"):
        report.standard_files(tmp_path, c, row)


def test_partial_path_packs_two_calibrations_in_the_same_order():
    label = "gmrfpair/gmrf_pixels/depth"
    partial = {
        "pixels": 2,
        "constant": [0.1, 0.2, 0.9, 0.3, 0.4, 0.8],
        "distance": [0.1, 0.5, 0.7, 0.3, 0.6, 0.6],
    }
    row = {"paths": {label: partial}, "pixels": 10}
    values = report.path_values(row, label)
    np.testing.assert_array_equal(
        values, [[0.1, 0.2, 0.9, 0.5, 0.7], [0.3, 0.4, 0.8, 0.6, 0.6]]
    )
    partial["distance"][3] = 0.8
    with pytest.raises(ValueError, match="Unpaired"):
        report.path_values(row, label)
