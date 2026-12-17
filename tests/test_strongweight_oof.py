"""Role boundaries, source identity and Float32 integrity of the shared bank."""

from dataclasses import replace

import numpy as np
import pytest

from research import finalmix_oof as extended
from research import lookup_oof as oof
from research import strongweight_generate as gen
from research import strongweight_oof as bank
from tests.helpers import bank_case, prediction_bank
from trustfill import data
from trustfill.storage import digest, save_json


@pytest.mark.parametrize("reader", [bank, extended], ids=["base", "extended"])
def test_bank_roles_do_not_open_held_files(tmp_path, reader):
    cases = prediction_bank(tmp_path)
    root = tmp_path / extended.BASE if reader is bank else tmp_path
    folders = [tmp_path / extended.BASE / bank.FOLDER, tmp_path / extended.FOLDER]
    for fold in range(data.FOLDS):
        held = (fold, (fold + 1) % data.FOLDS)
        paths = [d / f"{i}.json" for d in folders for i in held]
        for path in paths:
            path.rename(path.with_suffix(".hidden"))
        selected = list(reader.inner_rows(root, cases, "full", fold))
        assert len(selected) == 6
        assert {c.case_id for c, _ in selected} == {
            c.case_id for c in cases if c.fold not in held
        }
        for c, members in selected:
            assert ("fourier" in members) == (c.dataset == "stem")
            assert "harmonic" in members and all("nrmse" in m for m in members.values())
            if reader is extended:
                assert ("cs" in members) == (c.dataset == "stem")
                assert {"gmrf_aniso", "wavelet"} <= members.keys()
        for path in paths:
            path.with_suffix(".hidden").rename(path)
        for role, part in zip(("validation", "calibration"), held, strict=True):
            rows = list(reader.evaluation_rows(root, cases, "full", fold, role))
            assert len(rows) == 2 and all(c.fold == part for c, _ in rows)
            assert all(
                m.keys() == {"path", "sha256"} for _, ms in rows for m in ms.values()
            )
    quick = list(reader.inner_rows(root, cases, "quick", 0))
    assert len(quick) == 3 and all(c.replicate == 0 for c, _ in quick)
    with pytest.raises(ValueError, match="calibration or validation"):
        list(reader.evaluation_rows(root, cases, "full", 0, "train"))


def test_rejects_leaks_modified_memberships_and_corrupt_partitions(
    tmp_path, monkeypatch
):
    cases = prediction_bank(tmp_path)
    root = tmp_path / extended.BASE

    def train(rows):
        return list(bank.inner_rows(root, rows, "standard", 0))

    leak = [replace(c, group_id="shared") if c.fold in (0, 3) else c for c in cases]
    with pytest.raises(ValueError, match="leaking"):
        train(leak)
    with pytest.raises(ValueError, match="Different cases"):
        train(cases[1:])
    target = next(c for c in cases if c.fold == 2)
    for change in (dict(holdout=~target.holdout), dict(truth=target.truth + 1)):
        with pytest.raises(ValueError, match="Unpaired"):
            train([replace(c, **change) if c is target else c for c in cases])

    # An erroneous Quick subset may never give training access to Calibration.
    select = data.select

    def leaked(rows, mode, fold, role):
        if mode == "quick" and role == "train":
            return [c for c in rows if c.fold == 1]
        return select(rows, mode, fold, role)

    with monkeypatch.context() as m:
        m.setattr(data, "select", leaked)
        with pytest.raises(ValueError, match="Forbidden Train"):
            list(bank.inner_rows(root, cases, "quick", 0))

    folder = root / bank.FOLDER
    (folder / "2.json").write_text("{}")
    with pytest.raises(ValueError, match="Modified"):
        train(cases)
    index = bank.read_index(root)
    index["catalog"]["tv"]["method"]["params"]["tol"] = 1.0
    save_json(folder / "index.json", index)
    with pytest.raises(ValueError, match="catalog"):
        train(cases)


def test_raw_generation_binds_case_seed_and_model_and_checks_mean(tmp_path):
    case = bank_case(2)
    gen.generate(tmp_path, [case], threads=1)
    info = oof.read(tmp_path / bank.RAW / "provenance.json")
    seed = oof.identity(case, info["seed"])["seed"]
    for name in gen.NEW:
        record = bank._raw_member(tmp_path, case, name, seed, digest(info))
        assert set(record) == {"path", "nrmse", "sha256"}
        mean = bank.load_mean(tmp_path, record)
        assert np.isfinite(mean).all() and mean.dtype == np.float32
        assert record["nrmse"] >= 0
        with pytest.raises(ValueError, match="wrong origin"):
            bank._raw_member(tmp_path, case, name, seed + 1, digest(info))
        with pytest.raises(ValueError, match="wrong origin"):
            bank._raw_member(tmp_path, case, name, seed, "changed")
        with pytest.raises(ValueError, match="Invalid prediction path"):
            bank.load_mean(tmp_path, dict(record, path="strongweight/raw/../bad"))
        np.savez(tmp_path / record["path"], mean=mean + 1)
        with pytest.raises(ValueError, match="Changed OOF prediction"):
            bank.load_mean(tmp_path, record)
