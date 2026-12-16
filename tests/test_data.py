import hashlib
import json
from collections import Counter

import numpy as np
import pytest

from trustfill.api import DATASETS, MASKS
from trustfill.data import ROLES, load, prepare, select


def _write_source(source, image_count=5):
    source.mkdir()
    shape = (40, 48)
    image = np.arange(np.prod(shape), dtype=np.float32).reshape(shape)

    for dataset in DATASETS:
        arrays = {}
        manifest = []
        for number in range(image_count):
            image_id = f"{dataset}_{number:04d}"
            mask = np.zeros(shape, dtype=bool)
            mask[-10:] = True
            masked = image + number
            masked[mask] = np.nan
            arrays[f"{image_id}__masked"] = masked
            arrays[f"{image_id}__mask"] = mask
            manifest.append(
                {
                    "id": image_id,
                    "mask_kind": "cutoff",
                    "dataset": dataset,
                    "shape": list(shape),
                }
            )
        np.savez(source / f"{dataset}.npz", **arrays)
        (source / f"{dataset}_manifest.json").write_text(
            json.dumps(manifest), encoding="utf-8"
        )


@pytest.fixture
def prepared(tmp_path):
    source = tmp_path / "source"
    _write_source(source)
    directory = tmp_path / "frozen"
    digest = prepare(source, directory, 42)
    return source, directory, digest


def test_reproducibility_and_holdout_geometry(prepared, tmp_path):
    source, directory, digest = prepared
    rebuilt = tmp_path / "rebuilt"
    assert prepare(source, directory, 42) == prepare(source, rebuilt, 42) == digest
    assert (directory / "manifest.json").read_bytes() == (
        rebuilt / "manifest.json"
    ).read_bytes()

    loaded_digest, cases = load(source, directory)
    assert loaded_digest == digest
    assert len(cases) == 25 * len(MASKS) * 5
    assert len({case.case_id for case in cases}) == len(cases)
    assert len({case.seed for case in cases}) == len(cases)

    for case in cases:
        original = np.isnan(case.truth)
        assert case.holdout.dtype == np.bool_
        assert case.holdout.any()
        assert not (case.holdout & original).any()
        assert (~(case.holdout | original)).any()

    manifest = json.loads((directory / "manifest.json").read_text())
    for image in manifest["images"]:
        cutoffs = [row for row in image["cases"] if row["mask_kind"] == "cutoff"]
        assert len({row["holdout_sha256"] for row in cutoffs}) == 5
        assert cutoffs[0]["geometry"]["start_row"] == 21
        assert cutoffs[0]["geometry"]["measured_prefix_rows"] == 30
        assert cutoffs[0]["overlap_pixels"] == 10 * 48
        assert cutoffs[0]["holdout_pixels"] == 9 * 48
        assert cutoffs[0]["remaining_visible_pixels"] == 21 * 48
        assert cutoffs[0]["contact_pixels"] == 48


def test_rotations_keep_acquisitions_together(prepared):
    source, directory, _ = prepared
    _, cases = load(source, directory)
    all_validation = Counter()
    for fold in range(5):
        sides = {role: select(cases, "full", fold, role) for role in ROLES}
        coverage = {
            role: {case.group_id for case in members} for role, members in sides.items()
        }
        assert len(set.union(*coverage.values())) == sum(map(len, coverage.values()))
        assert {role: len(groups) for role, groups in coverage.items()} == {
            "train": 12,
            "calibration": 4,
            "validation": 4,
        }
        assert {case.fold for case in sides["calibration"]} == {(fold + 1) % 5}
        all_validation.update(case.case_id for case in sides["validation"])
        quick = select(cases, "quick", fold, "validation")
        assert Counter(case.dataset for case in quick) == {
            dataset: len(MASKS) for dataset in DATASETS
        }
        assert {case.replicate for case in quick} == {0}
        assert all(
            any(case is candidate for candidate in sides["validation"])
            for case in quick
        )
    assert all_validation == {case.case_id: 1 for case in cases}
    for number in range(5):
        pair = [case for case in cases if case.group_id == f"afm_pfm/{number}"]
        assert {case.dataset for case in pair} == {"afm_height", "pfm_amplitude"}
        assert len({case.fold for case in pair}) == 1


def test_integrity_errors(prepared, tmp_path):
    source, directory, _ = prepared
    with pytest.raises(ValueError, match="already exists with seed 42"):
        prepare(source, directory, 7)

    with pytest.raises(FileNotFoundError, match="afm_height.npz.*stem_manifest.json"):
        prepare(tmp_path / "missing", tmp_path / "unused", 42)

    source_manifest = source / "stem_manifest.json"
    original_source = source_manifest.read_bytes()
    source_manifest.write_bytes(original_source + b"\n")
    with pytest.raises(ValueError, match="source file checksums"):
        load(source, directory)
    source_manifest.write_bytes(original_source)

    manifest_path = directory / "manifest.json"
    original_manifest = manifest_path.read_bytes()
    manifest_path.write_bytes(original_manifest + b"\n")
    with pytest.raises(ValueError, match="manifest checksum"):
        load(source, directory)
    manifest_path.write_bytes(original_manifest)

    archive_path = directory / "masks.npz"
    with np.load(archive_path, allow_pickle=False) as archive:
        arrays = {key: archive[key] for key in archive.files}
    arrays["image_0000"][0, 0] ^= 1
    np.savez_compressed(archive_path, **arrays)
    with pytest.raises(ValueError, match="afm_height/afm_height_0000/scan_lines/0"):
        load(source, directory)


def test_empty_holdouts_are_recorded_and_complete_examples_excluded(tmp_path):
    source = tmp_path / "source"
    _write_source(source, image_count=2)
    path = source / "stem.npz"
    with np.load(path, allow_pickle=False) as archive:
        arrays = {key: archive[key] for key in archive.files}
    arrays["stem_0000__mask"][:] = True
    arrays["stem_0000__masked"][:] = np.nan
    arrays["stem_0001__mask"][:] = False
    arrays["stem_0001__masked"][:] = 1
    np.savez(path, **arrays)

    directory = tmp_path / "dataset"
    prepare(source, directory, 42)
    _, cases = load(source, directory)
    assert all(case.dataset != "stem" for case in cases)
    manifest = json.loads((directory / "manifest.json").read_text())
    stem = [image for image in manifest["images"] if image["dataset"] == "stem"]
    assert [image["image_id"] for image in stem] == ["stem_0000"]
    assert len(stem[0]["skipped"]) == len(MASKS) * 5
    assert {row["reason"] for row in stem[0]["skipped"]} == {
        "insufficient_visible_pixels"
    }


def test_group_mapping_keeps_frames_together_and_reports_uncovered_roles(tmp_path):
    source = tmp_path / "source"
    _write_source(source)
    mapping = tmp_path / "groups.json"
    groups = {
        f"stem_{index:04d}": "frame-a" if index < 3 else "frame-b" for index in range(5)
    }
    groups.update({"afm_height_0000": "sample-a"})
    folds = {"frame-a": 0, "frame-b": 2, "sample-a": 1}
    mapping.write_text(json.dumps({"groups": groups, "folds": folds}), encoding="utf-8")
    directory = tmp_path / "dataset"
    digest = prepare(source, directory, 42, mapping)
    assert load(source, directory)[0] == digest
    _, cases = load(source, directory)
    for group, fold in folds.items():
        assert {case.fold for case in cases if case.group_id == group} == {fold}
    assert {case.dataset for case in cases if case.group_id == "sample-a"} == {
        "afm_height",
        "pfm_amplitude",
    }

    manifest = json.loads((directory / "manifest.json").read_text())
    assert manifest["group_mapping"] == {
        "groups": groups,
        "folds": folds,
        "sha256": hashlib.sha256(mapping.read_bytes()).hexdigest(),
    }
    assert manifest["rotations"][0]["calibration"]["images"]["stem"] == 0
    assert manifest["rotations"][0]["validation"]["images"]["stem"] == 3
    assert manifest["rotations"][0]["train"]["images"]["stem"] == 2
    assert "stem: 2 groups span 2 of 5 folds." in manifest["limitations"]
    assert "stem: rotation 1 has no cases for calibration." in manifest["limitations"]
    assert prepare(source, directory, 42, mapping) == digest
    with pytest.raises(ValueError, match="different group mapping"):
        prepare(source, directory, 42)


@pytest.mark.parametrize(
    ("specification", "error"),
    [
        ({"groups": {"unknown": "frame-a"}}, "unknown image IDs: unknown"),
        ({"folds": {"unknown": 2}}, "unknown groups: unknown"),
        ({"folds": {"frame-a": True}}, "integers 0 through 4"),
        ({"groups": {"stem_0000": ""}}, "nonempty group names"),
    ],
)
def test_invalid_group_mapping_does_not_publish(tmp_path, specification, error):
    source = tmp_path / "source"
    _write_source(source, image_count=1)
    mapping = tmp_path / "groups.json"
    mapping.write_text(json.dumps(specification), encoding="utf-8")
    directory = tmp_path / "dataset"
    with pytest.raises(ValueError, match=error):
        prepare(source, directory, 3, mapping)
    assert not directory.exists()
