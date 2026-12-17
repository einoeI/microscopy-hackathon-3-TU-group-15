"""#76 is a local #32 addition only when both deployment criteria hold."""

from types import SimpleNamespace

import numpy as np
import pytest

from research import finalists
from research import regionweight_finalist as finalist
from trustfill.storage import checksum, save_json


def sample_report():
    def comparison(n):
        return {
            "cases": n,
            "groups": 75 if n == 3090 else 94,
            "omissions": 75 if n == 3090 else 94,
            "delta": [-0.002, 0],
            "high": [-0.0015, 0],
            "width": [0.001, 0],
        }

    return {
        "decision": {"free_prefers_image_regions": True},
        "paired": {
            "regionweight-" + name: {
                "all": {"all": comparison(3660), "without_stem": comparison(3090)}
            }
            for name in finalist.SIMPLER
        },
    }


def test_gate_requires_winning_against_simpler_recipes_and_every_non_stem_omission():
    example = sample_report()
    finalist.eligible(example)
    example["decision"]["free_prefers_image_regions"] = False
    with pytest.raises(ValueError, match="simpler"):
        finalist.eligible(example)
    example = sample_report()
    strong = example["paired"]["regionweight-strongweight"]["all"]
    strong["without_stem"]["high"][0] = 0
    with pytest.raises(ValueError, match="without STEM"):
        finalist.eligible(example)
    example = sample_report()
    example["paired"]["regionweight-wavelet"]["all"]["all"]["width"][0] = 0.002
    with pytest.raises(ValueError, match="wavelet"):
        finalist.eligible(example)


def test_separate_candidate_catalog_pins_all_six_native_checkpoints(tmp_path):
    spec = finalist.specification()
    assert spec["methods"].keys() == {"axes", "regionweight"}
    entry = spec["methods"]["regionweight"]
    for mode, count in (("quick", 1), ("full", 5)):
        assert len(entry[mode]) == count
        assert all(len(s) == 64 for s in entry[mode])
        method = finalists.method("regionweight", entry, tmp_path, mode)
        assert method["checkpoint"].endswith(f"regionweight/{mode}/{{fold}}/model.pt")
        assert method["params"]["variant"] == "regionweight"
        assert method["calibration"] == "constant"


def test_reuse_selected_calibration_and_reject_an_incomplete_pool(tmp_path):
    spec = finalist.specification()
    path = tmp_path / "run.json"
    info = {"folds": list(range(5))}
    save_json(path, info)
    state = {"kind": "distance", "cases": 3660, "images": 122}
    choice = {
        "run_sha256": checksum(path),
        "pooled_calibration": {"distance": state},
        "folds": {
            str(k): {
                "calibration_fold": (k + 1) % 5,
                "selected": "distance",
                "inner_crps": {"constant": 0.1, "mask": 0.08, "distance": 0.05},
            }
            for k in info["folds"]
        },
    }
    out = tmp_path / "regionweight_report/calibration-regionweight.json"
    save_json(out, choice)
    assert finalist.decision(tmp_path, info, spec)["proposed_kind"] == "distance"
    state["images"] = 121
    save_json(out, choice)
    with pytest.raises(ValueError, match="Incomplete pooled"):
        finalist.decision(tmp_path, info, spec)


def test_original_record_rejects_an_extra_gap():
    img = SimpleNamespace(
        dataset="stem",
        image_id="sample",
        group_id="one",
        original_kind="lakes",
        original_mask=np.array([[False, True]]),
        truth=np.array([[1.0, np.nan]]),
    )
    record = finalist.original_record(img, 152026)
    assert record["mask_kind"] == "lakes" and isinstance(record["seed"], int)
    img.truth[0, 0] = np.nan
    with pytest.raises(ValueError, match="mask mismatch"):
        finalist.original_record(img, 152026)
