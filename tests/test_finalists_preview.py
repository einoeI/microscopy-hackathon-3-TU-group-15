"""Deployment previews use five checked folds and cannot change the measured input."""

from types import SimpleNamespace

import numpy as np
import pytest

from examples import fixedweight
from research import finalists as catalog
from research import finalists_preview as preview
from trustfill.api import DATASETS, MASKS, Input, Prediction
from trustfill.calibration import Calibrator
from trustfill.storage import checksum, digest, save_json


def model(tv):
    cells = {}
    for d in DATASETS:
        weights = dict.fromkeys(reversed(fixedweight.names(d, tv)), 0.0)
        weights["tv" if tv else "harmonic"] = 1.0
        cells[d] = {m: {"route": "cell", "weights": weights} for m in MASKS}
    return {"tv": tv, "cells": cells}


def test_named_average_preserves_simplex_with_one_optional_member():
    parts = [model(False) for _ in range(4)] + [model(True)]
    merged = preview.average(parts)
    for d in DATASETS:
        for m in MASKS:
            w = merged["cells"][d][m]["weights"]
            assert w["harmonic"] == 0.8
            assert w["tv"] == 0.2
            assert sum(w.values()) == 1
            assert ("fourier" in w) == (d == "stem")
    assert not parts[0]["tv"]
    with pytest.raises(ValueError, match="five"):
        preview.average(parts[:-1])
    parts[0]["cells"]["stem"]["cutoff"]["route"] = "channel"
    with pytest.raises(ValueError, match="common route"):
        preview.average(parts)


@pytest.mark.parametrize("recompute", [True, False])
def test_local_preview_reuses_or_replaces_mean_and_recalibrates(tmp_path, recompute):
    raw = np.array([[10, np.nan], [30, 50]], dtype=np.float32)
    mask = np.isnan(raw)
    img = SimpleNamespace(
        dataset="afm_height",
        image_id="one",
        original_kind="blobs",
        truth=raw,
        original_mask=mask,
    )
    base = {"one__mean": np.nan_to_num(raw, nan=17)}
    x = Input(raw, mask, "afm_height", "blobs", {}, 123)
    cal = Calibrator("constant")
    cal.update(
        x, Prediction(base["one__mean"]), np.nan_to_num(raw, nan=20), mask, "training"
    )

    def predict(current):
        assert current.seed == 123 and np.isnan(current.image[0, 1])
        return Prediction(np.full_like(raw, 25))

    result = preview.pack_channel(
        tmp_path,
        [img],
        base,
        {"one": {"seed": 123, "mask_kind": "blobs"}},
        predict if recompute else None,
        cal,
    )
    assert result["missing"] == 1
    with np.load(tmp_path / "afm_height-payload.npz", allow_pickle=False) as packed:
        assert packed["one__mean"].item() == (25 if recompute else 17)
        assert packed["one__std"].item() == 3


def test_changed_package_and_incomplete_file_list_fail_verification(tmp_path):
    spec = catalog.settings()
    files = {}
    for channel in DATASETS:
        for suffix in ("full", "payload"):
            key = f"{channel}-{suffix}.npz"
            (tmp_path / key).write_bytes(b"content")
            files[key] = checksum(tmp_path / key)
    proof = {
        "method": "harmonic",
        "status": "local-preview",
        "files": files,
        "manifest": spec["manifest"],
        "catalog_sha256": digest(spec),
    }
    folder = tmp_path / digest(proof)
    folder.mkdir()
    for key in files:
        (tmp_path / key).rename(folder / key)
    save_json(folder / "proposal.json", proof)
    assert preview.verify_files(folder) == proof
    (folder / "stem-full.npz").write_bytes(b"other")
    with pytest.raises(ValueError, match="Changed"):
        preview.verify_files(folder)
    del files["stem-full.npz"]
    new = tmp_path / digest(proof)
    folder.rename(new)
    save_json(new / "proposal.json", proof)
    with pytest.raises(ValueError, match="Changed"):
        preview.verify_files(new)
