import numpy as np
import pytest

from tests.helpers import write_cutoff_source
from trustfill import data
from trustfill.export import export
from trustfill.runner import run_experiment


def test_original_export_offline(tmp_path, monkeypatch):
    from challenge import scoring_client

    monkeypatch.setattr(
        scoring_client, "_server", lambda: pytest.fail("unexpected server contact")
    )
    source = tmp_path / "source"
    write_cutoff_source(source)
    data.prepare(source, tmp_path / "dataset", 42)
    config = {
        "mode": "quick",
        "seed": 42,
        "datasets": ["stem"],
        "masks": list(data.MASKS),
        "methods": {
            "axes": {"predict": "trustfill.reference:axes", "calibration": "constant"}
        },
    }
    run, stats = run_experiment(config, source, tmp_path)
    assert stats["failures"] == 0
    destination = export(run, "axes", 0)
    with (
        np.load(destination / "stem-full.npz") as full,
        np.load(destination / "stem-payload.npz") as payload,
    ):
        assert len(full.files) == len(payload.files) == 10
        assert payload["stem_0000__mean"].shape == (60,)
        assert np.all(payload["stem_0000__std"] > 0)
        np.testing.assert_array_equal(
            full["stem_0000__mean"][:-3], np.arange(340).reshape(17, 20)
        )
    with pytest.raises(ValueError, match="evaluated fold"):
        export(run, "axes", 1)
    (run / "axes/0/calibration.json").write_text("{}")
    with pytest.raises(ValueError, match="inconsistent calibration"):
        export(run, "axes", 0)
