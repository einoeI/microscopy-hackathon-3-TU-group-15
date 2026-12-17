"""Jackknife standard error over leave-one-group-out estimates (#103)."""

import gzip
import json
import math
from types import SimpleNamespace

import numpy as np
import pytest

from research import regionweight_stats as stats


def item(i, image, group, mask="lakes", dataset="kpfm"):
    return SimpleNamespace(
        case_id=str(i),
        image_id=str(image),
        group_id=str(group),
        fold=0,
        dataset=dataset,
        mask_kind=mask,
    )


def toy():
    """Group 0 alone holds the cutoff cell, so only groups 1 and 2 can be omitted."""
    return [
        (item(i, im, im, k), [v, v / 2, 0, 0])
        for i, (im, k, v) in enumerate(
            ((0, "cutoff", 1.0), (1, "lakes", 0.3), (2, "lakes", 0.6), (2, "lakes", 0.8))
        )
    ]


def test_known_values():
    np.testing.assert_allclose(stats.jackknife([1.0, 2.0, 3.0]), [math.sqrt(4 / 3)])
    np.testing.assert_allclose(
        stats.jackknife([[1.0, 10.0], [3.0, 10.0]]), [1.0, 0.0]
    )


def test_matches_standard_error_of_a_mean():
    x = np.array([0.2, 1.5, -0.7, 3.1, 0.4, 2.2])
    n = len(x)
    leave_out = (x.sum() - x) / (n - 1)
    np.testing.assert_allclose(
        stats.jackknife(leave_out), [x.std(ddof=1) / math.sqrt(n)]
    )


def test_single_or_no_estimate_has_no_error_bar():
    assert np.isnan(stats.jackknife([0.4])).all()
    assert np.isnan(stats.jackknife(np.empty((0, 2)))).all()


def test_zero_variance():
    se = stats.jackknife([[0.5, 0.0]] * 4)
    np.testing.assert_array_equal(se, [0.0, 0.0])
    r = stats.ratio([0.1, 0.0], se)
    assert r[0] == np.inf and np.isnan(r[1])
    assert stats.ratio([-0.1], [0.0])[0] == -np.inf


def test_paired_reports_se_on_the_same_omissions():
    result = stats.paired(toy(), jackknife_se=True)
    assert result["omissions"] == 2
    np.testing.assert_allclose(result["low"], [0.65, 0.325])
    np.testing.assert_allclose(result["se"], [0.1, 0.05])
    np.testing.assert_allclose(result["gap_over_se"], [7.5, 7.5])


def test_default_output_is_unchanged():
    plain = stats.paired(toy())
    assert "se" not in plain and "gap_over_se" not in plain
    extended = stats.paired(toy(), jackknife_se=True)
    assert {k: v for k, v in extended.items() if k not in ("se", "gap_over_se")} == plain


def test_without_omissions_se_is_undefined():
    rows = [(item(i, i, i, m), [0.2, 0.1, 0.3, 0.2]) for i, m in enumerate(("lakes", "cutoff"))]
    result = stats.paired(rows, jackknife_se=True)
    assert result["omissions"] == 0 and np.isnan(result["se"]).all()
    assert np.isnan(result["gap_over_se"]).all()


def test_subsets_pass_the_option():
    rows = toy() + [(item(9, 9, 9, "lakes", "stem"), [0.1, 0.1, 0.0, 0.0])]
    out = stats.subsets(rows, jackknife_se=True)
    assert {"all", "without_stem"} <= out.keys()
    assert all("se" in r for r in out.values())


def write_inputs(tmp_path):
    meta = [
        dict(case_id=f"c{i}", dataset="kpfm", mask_kind=k, image_id=f"im{i}",
             group_id=f"g{i}", status="ok")
        for i, k in enumerate(("lakes", "lakes", "lakes", "cutoff", "cutoff"))
    ]
    left = [0.30, 0.50, 0.40, 0.70, 0.90]
    right = [0.35, 0.52, 0.47, 0.71, 0.95]
    rows = [dict(m, method="a_distance", nrmse=v, crps=v / 2) for m, v in zip(meta, left)]
    (tmp_path / "cases.json").write_text(json.dumps(rows))
    scores = {m["case_id"]: {"b_distance": {"nrmse": v, "crps": v / 2}} for m, v in zip(meta, right)}
    (tmp_path / "case_scores.json").write_text(json.dumps(scores))
    with gzip.open(tmp_path / "full-0.jsonl.gz", "wt") as file:
        for m, v in zip(meta, right):
            line = {"case_id": m["case_id"], "scores": {"c": {"distance": {"nrmse": v, "crps": v}}}}
            file.write(json.dumps(line) + "\n")
    return rows, left, right


def test_loaders_pair_rows_and_command(tmp_path, capsys):
    rows, left, right = write_inputs(tmp_path)
    files = [tmp_path / n for n in ("cases.json", "case_scores.json", "full-0.jsonl.gz")]
    meta, values = stats.load(files)
    assert values["c4", "c_distance"] == (0.95, 0.95)
    paired = stats.pair_rows(meta, values, "a_distance", "b_distance")
    assert [v for _, v in paired][0] == [0.30, 0.15, 0.35, 0.175]
    out = tmp_path / "se.json"
    result = stats.main(
        ["--scores", *map(str, files), "--pair", "a_distance", "b_distance", "--json", str(out)]
    )
    full = result["a_distance", "b_distance"]["all"]
    assert full["omissions"] == 5
    direct = stats.paired(paired, jackknife_se=True)
    assert full == direct
    assert "gap/se" in capsys.readouterr().out
    saved = json.loads(out.read_text())
    assert saved[0]["subsets"]["all"]["se"] == pytest.approx(direct["se"])
    with pytest.raises(SystemExit):
        stats.main(["--scores", str(files[0]), "--pair", "a", "b", "--json", str(out)])


def test_unpaired_and_conflicting_inputs(tmp_path):
    rows, _, _ = write_inputs(tmp_path)
    meta, values = stats.load([tmp_path / "cases.json", tmp_path / "case_scores.json"])
    del values["c0", "b_distance"]
    with pytest.raises(ValueError, match="Unpaired"):
        stats.pair_rows(meta, values, "a_distance", "b_distance")
    with pytest.raises(ValueError, match="No scores"):
        stats.pair_rows(meta, values, "a_distance", "missing")
    rows[0]["nrmse"] = 0.99
    (tmp_path / "other.json").write_text(json.dumps(rows))
    with pytest.raises(ValueError, match="conflicting"):
        stats.load([tmp_path / "cases.json", tmp_path / "other.json"])


def test_file_filter_avoids_conflicts_of_unused_methods(tmp_path):
    rows, _, _ = write_inputs(tmp_path)
    clash = [dict(r, nrmse=0.99) for r in rows]
    (tmp_path / "other.json").write_text(json.dumps(clash))
    first, second = tmp_path / "cases.json", tmp_path / "other.json"
    meta, values = stats.load([first, f"{second}#none"])
    assert {n for _, n in values} == {"a_distance"} and len(meta) == 5
    _, values = stats.load([first, second, tmp_path / "case_scores.json"], {"b_distance"})
    assert {n for _, n in values} == {"b_distance"}
    rows[1]["status"] = "failed"
    (tmp_path / "failed.json").write_text(json.dumps(rows))
    with pytest.raises(ValueError, match="status"):
        stats.load([tmp_path / "failed.json"])
