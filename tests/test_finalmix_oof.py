"""Role and provenance checks for the local #69 extension, using no real data."""

from dataclasses import replace

import pytest

from research import finalmix_generate as gen
from research import finalmix_oof as extended
from research import lookup_oof as oof
from research import strongweight_oof as bank
from tests.helpers import prediction_bank
from trustfill.storage import checksum, save_json


def test_extension_checks_identity_even_with_valid_file_checksums(tmp_path):
    cases = prediction_bank(tmp_path)
    folder = tmp_path / extended.FOLDER
    index = oof.read(folder / "index.json")
    part = folder / "2.json"
    rows = oof.read(part)
    next(iter(rows.values()))["seed"] += 1
    save_json(part, rows)

    def train(selected=cases):
        return list(extended.inner_rows(tmp_path, selected, "full", 0))

    with pytest.raises(ValueError, match="leaking"):
        train([replace(c, group_id="both") if c.fold in (1, 2) else c for c in cases])
    with pytest.raises(ValueError, match="Modified"):
        train()
    index["parts"]["2"] = checksum(part)
    save_json(folder / "index.json", index)
    with pytest.raises(ValueError, match="Unpaired new"):
        train()
    index["catalog"]["wavelet"]["method"]["params"]["level"] = 1
    save_json(folder / "index.json", index)
    with pytest.raises(ValueError, match="Incompatible"):
        train()


def test_cs_time_cut_is_strict_and_requires_completion(tmp_path):
    proof = {"cs_estimate_s": gen.CS_LIMIT}
    assert not extended.cs_available(tmp_path, proof)
    proof["cs_estimate_s"] = 1.0
    with pytest.raises(ValueError, match="completion"):
        extended.cs_available(tmp_path, proof)
    for seconds in (100.0, 1800.0, 1801.0):
        save_json(tmp_path / bank.RAW / "cs.json", {"seconds": seconds})
        assert extended.cs_available(tmp_path, proof) == (seconds < gen.CS_LIMIT)
