"""Role boundaries, source identity and Float32 integrity of the shared bank."""

from dataclasses import replace

import numpy as np
import pytest

from research import lookup_oof as oof
from research import strongweight_generate as gen
from research import strongweight_oof as bank
from trustfill import data
from trustfill.api import Case
from trustfill.storage import checksum, digest, save_json


def sample(fold, rep):
    dataset = "stem" if fold % 2 else "topography"
    image = f"{dataset}-{fold}"
    key = f"{dataset}/{image}/blobs/{rep}"
    truth = np.arange(100, dtype=np.float32).reshape(10, 10)
    truth[0, 0] = np.nan
    h = np.zeros_like(truth, dtype=bool)
    h[2:4, 4 + rep] = True
    return Case(key, dataset, image, image, fold, "blobs", rep, 34, truth, h)


@pytest.fixture(scope="module")
def info():
    info = gen.provenance()
    info["catalog"] = oof.catalog() | info["catalog"]
    assert digest(info["catalog"]) == bank.CATALOG_SHA256
    return info


@pytest.fixture
def indexed(tmp_path, info):
    cases = [sample(f, r) for f in range(data.FOLDS) for r in (0, 1)]
    folder = tmp_path / bank.FOLDER
    parts = {}
    for fold in range(data.FOLDS):
        part = folder / f"{fold}.json"
        rows = {}
        for case in cases:
            if case.fold != fold:
                continue
            members = {
                n: {"path": n, "sha256": "abc", "nrmse": 0.01}
                for n in info["catalog"]
                if n != "fourier" or case.dataset == "stem"
            }
            rows[case.case_id] = dict(
                bank._identity(case, info["seed"]),
                input_sha256=data._input_hash(case.truth, case.holdout),
                members=members,
            )
        save_json(part, rows)
        parts[str(fold)] = checksum(part)
    index = dict(info, parts=parts, split_id=bank._split_id(cases))
    save_json(folder / "index.json", index)
    return cases, folder


def test_training_opens_only_permitted_files_including_wraparound(tmp_path, indexed):
    cases, folder = indexed
    for fold in range(data.FOLDS):
        hidden = [folder / f"{i}.json" for i in (fold, (fold + 1) % data.FOLDS)]
        for path in hidden:
            path.rename(path.with_suffix(".hidden"))
        selected = list(bank.inner_rows(tmp_path, cases, "full", fold))
        assert {c.case_id for c, _ in selected} == {
            c.case_id for c in data.select(cases, "full", fold, "train")
        }
        assert len(selected) == 6
        for c, members in selected:
            assert ("fourier" in members) == (c.dataset == "stem")
            assert "nrmse" in members["harmonic"]
        for path in hidden:
            path.with_suffix(".hidden").rename(path)
        for role, part in [("calibration", (fold + 1) % 5), ("validation", fold)]:
            held = list(bank.evaluation_rows(tmp_path, cases, "full", fold, role))
            assert len(held) == 2 and all(c.fold == part for c, _ in held)
            assert all(
                set(m) == {"path", "sha256"} for _, ms in held for m in ms.values()
            )
    quick = list(bank.inner_rows(tmp_path, cases, "quick", 0))
    assert len(quick) == 3 and all(c.replicate == 0 for c, _ in quick)
    with pytest.raises(ValueError, match="calibration or validation"):
        list(bank.evaluation_rows(tmp_path, cases, "full", 0, "train"))


def test_incompatible_inputs_and_corrupt_partition_are_rejected(tmp_path, indexed):
    cases, folder = indexed

    def train(rows):
        return list(bank.inner_rows(tmp_path, rows, "standard", 0))

    leak = [replace(c, group_id="shared") if c.fold in (0, 3) else c for c in cases]
    with pytest.raises(ValueError, match="leaking"):
        train(leak)
    with pytest.raises(ValueError, match="Different cases"):
        train(cases[1:])
    with pytest.raises(ValueError, match="Unpaired"):
        train([replace(c, holdout=~c.holdout) if c.fold == 4 else c for c in cases])
    with pytest.raises(ValueError, match="Unpaired"):
        train([replace(c, truth=c.truth + 1) if c.fold == 2 else c for c in cases])
    (folder / "2.json").write_text("{}")
    with pytest.raises(ValueError, match="Modified"):
        train(cases)
    index = bank.read_index(tmp_path)
    index["catalog"]["tv"]["method"]["params"]["tol"] = 1.0
    save_json(folder / "index.json", index)
    with pytest.raises(ValueError, match="catalog"):
        train(cases)


def test_raw_generation_binds_case_seed_and_model_and_checks_mean(tmp_path):
    case = sample(2, 0)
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
