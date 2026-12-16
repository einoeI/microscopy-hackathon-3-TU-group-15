"""Shared checks and synthetic inputs for the offline tests."""

import json

import numpy as np
import pytest

from trustfill.api import DATASETS


def write_cutoff_source(source, *, noise_seed=None):
    """Five images per channel, with the last three scan lines missing."""
    source.mkdir()
    rng = np.random.default_rng(noise_seed) if noise_seed is not None else None
    for channel in DATASETS:
        meta, arrays = [], {}
        for i in range(5):
            name = f"{channel}_{i:04d}"
            if rng is None:
                truth = np.arange(400, dtype=np.float32).reshape(20, 20) + i
            else:
                truth = rng.normal(size=(24, 25)).astype(np.float32)
            truth[-3:] = np.nan
            arrays[name + "__masked"] = truth
            arrays[name + "__mask"] = np.isnan(truth)
            meta.append({"id": name, "mask_kind": "cutoff"})
        np.savez(source / f"{channel}.npz", **arrays)
        (source / f"{channel}_manifest.json").write_text(json.dumps(meta))


def assert_rejects_bad_pairs(run, report):
    """Alter one property of a valid set of saved predictions at a time."""
    path = run / "results.json"
    original = path.read_bytes()
    rows = json.loads(original)
    first, *rest = rows
    try:
        for bad, reason in [
            (rest, "Missing validation"),
            (rows + [first], "Invalid pair"),
            ([dict(first, fold=(first["fold"] + 1) % 5), *rest], "Invalid pair"),
            ([dict(first, calibration_id="wrong"), *rest], "Invalid pair"),
            ([dict(first, seed=-1), *rest], "unpaired"),
        ]:
            path.write_text(json.dumps(bad))
            with pytest.raises(ValueError, match=reason):
                report(run)
    finally:
        path.write_bytes(original)
