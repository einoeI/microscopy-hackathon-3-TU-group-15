"""Role and provenance checks for the local #69 extension, using no real data."""

from dataclasses import replace

import numpy as np
import pytest

from research import finalmix_generate as gen
from research import finalmix_oof as extended
from research import lookup_oof as oof
from research import strongweight_generate as original
from research import strongweight_oof as bank
from trustfill import data
from trustfill.api import Case
from trustfill.storage import checksum, digest, save_json


def sample(fold):
    d = "stem" if fold % 2 else "kpfm"
    image = f"{d}-{fold}"
    truth = np.arange(100, dtype=np.float32).reshape(10, 10)
    h = truth > 89
    return Case(f"{image}/blobs/0", d, image, image, fold, "blobs", 0, 19, truth, h)


@pytest.fixture(scope="module")
def catalogs():
    old = original.provenance()
    old["catalog"] = oof.catalog() | original.supplement()
    return old, {n: gen.candidate(n) for n in gen.COMMITS}


@pytest.fixture
def index(tmp_path, catalogs):
    base, additions = catalogs
    cases = [sample(f) for f in range(data.FOLDS)]
    parts = {}
    more = {}
    for c in cases:
        key = str(c.fold)
        for folder, refs, columns in (
            (extended.BASE / bank.FOLDER, parts, base["catalog"]),
            (extended.FOLDER, more, additions),
        ):
            target = tmp_path / folder / f"{key}.json"
            members = {
                n: {"path": f"strongweight/raw/{n}", "sha256": "abc", "nrmse": 0.1}
                for n in columns
                if n not in ("fourier", "cs") or c.dataset == "stem"
            }
            row = dict(
                bank._identity(c, base["seed"]),
                input_sha256=data._input_hash(c.truth, c.holdout),
                members=members,
            )
            save_json(target, {c.case_id: row})
            refs[key] = checksum(target)
    base = dict(base, split_id=bank._split_id(cases), parts=parts)
    save_json(tmp_path / extended.BASE / bank.FOLDER / "index.json", base)
    new = dict(
        base, catalog=base["catalog"] | additions, base_sha256=digest(base), parts=more
    )
    save_json(tmp_path / extended.FOLDER / "index.json", new)
    return cases


def test_fit_does_not_open_forbidden_partitions_even_on_wraparound(tmp_path, index):
    for fold in (0, 4):
        paths = [
            tmp_path / directory / f"{f}.json"
            for directory in (extended.BASE / bank.FOLDER, extended.FOLDER)
            for f in (fold, (fold + 1) % data.FOLDS)
        ]
        for path in paths:
            path.rename(path.with_suffix(".hidden"))
        selected = list(extended.inner_rows(tmp_path, index, "full", fold))
        assert {c.fold for c, _ in selected} == set(range(5)) - {fold, (fold + 1) % 5}
        for c, members in selected:
            assert ("cs" in members) == ("fourier" in members) == (c.dataset == "stem")
            assert "gmrf_aniso" in members and "wavelet" in members
            assert all("nrmse" in m for m in members.values())
        for path in paths:
            path.with_suffix(".hidden").rename(path)
        for role, expected in (("calibration", (fold + 1) % 5), ("validation", fold)):
            (row,) = extended.evaluation_rows(tmp_path, index, "full", fold, role)
            case, members = row
            assert case.fold == expected
            assert all(m.keys() == {"path", "sha256"} for m in members.values())
    with pytest.raises(ValueError, match="calibration or validation"):
        list(extended.evaluation_rows(tmp_path, index, "full", 0, "train"))


def test_rejects_leaks_modified_memberships_and_corrupt_additions(tmp_path, index):
    def train(cases):
        return list(extended.inner_rows(tmp_path, cases, "full", 0))

    with pytest.raises(ValueError, match="leaking"):
        train([replace(c, group_id="both") if c.fold in (1, 2) else c for c in index])
    with pytest.raises(ValueError, match="Unpaired"):
        train([replace(c, holdout=~c.holdout) if c.fold == 4 else c for c in index])
    folder = tmp_path / extended.FOLDER
    (folder / "2.json").write_text("{}")
    with pytest.raises(ValueError, match="Modified"):
        train(index)
    cfg = oof.read(folder / "index.json")
    cfg["catalog"]["wavelet"]["method"]["params"]["level"] = 1
    save_json(folder / "index.json", cfg)
    with pytest.raises(ValueError, match="Incompatible"):
        train(index)


def test_cs_time_cut_is_strict_and_requires_completion(tmp_path):
    proof = {"cs_estimate_s": gen.CS_LIMIT}
    assert not extended.cs_available(tmp_path, proof)
    proof["cs_estimate_s"] = 1.0
    with pytest.raises(ValueError, match="completion"):
        extended.cs_available(tmp_path, proof)
    for seconds in (100.0, 1800.0, 1801.0):
        save_json(tmp_path / bank.RAW / "cs.json", {"seconds": seconds})
        assert extended.cs_available(tmp_path, proof) == (seconds < gen.CS_LIMIT)
