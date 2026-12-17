"""Append-only finalist comparisons and package checks. No external data or network."""

from types import SimpleNamespace

import numpy as np
import pytest

from research import finalists as catalog
from research import finalists_add as extra
from research import finalists_package as package
from research import finalists_report as audit
from trustfill.api import DATASETS, MASKS
from trustfill.metrics import METRICS
from trustfill.storage import checksum, digest, save_json


def sample_rows():
    cases, original, new = [], [], []
    for fold in range(5):
        for dataset in DATASETS:
            for mask in MASKS:
                key = f"{fold}/{dataset}/{mask}"
                props = {
                    "dataset": dataset,
                    "mask_kind": mask,
                    "image_id": f"{dataset}-{fold}",
                    "group_id": f"g{fold}-{int(dataset in DATASETS[:2])}",
                    "case_id": key,
                    "replicate": 0,
                    "fold": fold,
                }
                cases.append(SimpleNamespace(**props))
                axes = dict(
                    props,
                    method="axes",
                    status="ok",
                    n_holdout=42,
                    **dict.fromkeys(METRICS, 1.0),
                )
                original.extend([axes, dict(axes, method="fixedweight_selected")])
                delta = (fold - 1) / 10 + (0.25 if dataset == "stem" else 0)
                new.extend(
                    [
                        axes.copy(),
                        dict(
                            axes,
                            method="strongweight_selected",
                            nrmse=1 + delta,
                            crps=1 - delta,
                        ),
                    ]
                )
    return cases, original, new


def compare(cases, original, new):
    return extra.paired(new, original, cases, "strongweight", ["fixedweight"])


def test_pooled_leave_one_out_uses_whole_groups_and_fixed_direction():
    result = compare(*sample_rows())["strongweight-fixedweight"]
    assert result["fold/0/without_stem"]["delta"] == pytest.approx([-0.1, 0.1])
    one = result["folds/01/without_stem"]
    assert one["delta"] == pytest.approx([-0.05, 0.05])
    assert one["leave_one_out"]["min"] == pytest.approx([-0.075, 0.025])
    assert one["leave_one_out"]["max"] == pytest.approx([-0.025, 0.075])
    assert one["leave_one_out"]["groups"] == 4
    assert one["pixels"] == 42 * 48
    assert result["folds/01/all"]["delta"] == pytest.approx([0, 0])
    assert result["all/all"]["delta"] == pytest.approx([0.15, -0.15])


@pytest.mark.parametrize("defect", ["duplicate", "absent", "axes", "group"])
def test_addition_rejects_mismatched_cases_or_reference(defect):
    cases, old, rows = sample_rows()
    if defect == "duplicate":
        rows.append(rows[1])
    if defect == "absent":
        rows.pop()
    if defect == "axes":
        rows[0]["crps"] = 0.1
    if defect == "group":
        rows[1]["group_id"] = "different"
    with pytest.raises(ValueError):
        compare(cases, old, rows)


def test_addition_cannot_invalidate_or_reuse_the_original_choices(tmp_path):
    base = catalog.settings()
    spec = extra.strongweight_spec()
    assert catalog.settings() == base
    method = catalog.method(
        "strongweight", spec["methods"]["strongweight"], tmp_path, "full"
    )
    assert method["params"] == {"rule": "mix", "panel": 3, "checks": 2, "ridge": 0.02}
    assert "checkpoint" not in method
    doc = {
        "manifest": spec["manifest"],
        "catalog_sha256": digest(spec),
        "methods": {"strongweight": {}},
    }
    path = tmp_path / f"calibration-{digest(doc)}.json"
    save_json(path, doc)
    assert catalog.read_choices(path, spec) == doc["methods"]
    with pytest.raises(ValueError, match="changed"):
        catalog.read_choices(path)


def test_moved_export_is_a_verified_copy_not_a_link(tmp_path):
    src = tmp_path / "foreign" / "standard"
    root = tmp_path / "ours"
    cal = {"kind": "constant"}
    save_json(src / "run.json", {"metadata": "frozen"})
    save_json(src / "strongweight/0/calibration.json", cal)
    hashes = {"run.json": checksum(src / "run.json")}
    out = package.stage(root, src, "strongweight", hashes, cal)
    assert (out / "run.json").read_bytes() == (src / "run.json").read_bytes()
    (out / "run.json").write_text("different")
    assert checksum(src / "run.json") == hashes["run.json"]
    with pytest.raises(ValueError, match="different"):
        package.stage(root, src, "strongweight", hashes, cal)
    with pytest.raises(ValueError, match="separate"):
        package.stage(src.parent, src, "strongweight", hashes, cal)


def test_real_cutoff_diagnostic_keeps_inactive_weights_and_fourier_fallbacks():
    images = [
        SimpleNamespace(dataset="stem", original_kind="cutoff", image_id=str(i))
        for i in range(3)
    ]
    meta = {
        "weights": {"fourier": 0.74, "harmonic": 0.26, "nlm": 0, "biharmonic": 0},
        "candidates": {"fourier": {"fallback": "weak_peaks"}, "harmonic": {}},
        "checks": [{"fourier_fallback": None}, {"fourier_fallback": "collinear"}],
    }
    records = {img.image_id: {"metadata": meta} for img in images}
    before = digest(records)
    result = package.original_cutoffs(records, images)
    assert digest(records) == before
    assert result["0"]["fourier"] == "weak_peaks"
    assert result["0"]["checks"] == ["lattice", "collinear"]
    assert result["0"]["weights"]["fourier"] == 0.74
    meta["weights"]["fourier"] = 1.0
    with pytest.raises(ValueError, match="weights"):
        package.original_cutoffs(records, images)


def test_strongweight_paths_do_not_turn_the_hard_control_into_a_member():
    case = SimpleNamespace(holdout=np.ones((1, 1), dtype=bool), dataset="stem")
    meta = {
        "candidates": {"harmonic": {"fallback_reason": None}},
        "checks": [{"fourier_fallback": None}],
        "gram": [[0]],
    }
    routes = dict(audit.route_masks(case, "strongweight", meta))
    assert set(routes) == {
        "active/harmonic",
        "checks/1",
        "inner_fourier/1_fits",
        "harmonic/solved",
        "uniform/zero_gram",
    }


def test_wrong_finalmix_handoff_fails_before_validation(tmp_path):
    model = tmp_path / "finalmix/quick/0/model.pt"
    model.parent.mkdir(parents=True)
    model.write_bytes(b"other candidate")
    with pytest.raises(ValueError, match="different frozen"):
        extra.finalmix_spec(tmp_path, "test")
