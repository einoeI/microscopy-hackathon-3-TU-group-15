"""Only synthetic local proofs and receipts. No original images or server."""

import json
from itertools import product

import pytest

from research import finalists_report, official
from research.lookup_fit import id_hash
from tests import test_official as legacy
from trustfill.api import DATASETS, MASKS
from trustfill.storage import checksum, digest, save_json

sample = legacy.sample


def package(root, proof):
    folder = root / "staging"
    folder.mkdir(parents=True)
    for name in proof["files"]:
        (folder / name).write_bytes(name.encode())
        proof["files"][name] = checksum(folder / name)
    save_json(folder / "proposal.json", proof)
    return folder.rename(root / digest(proof))


def receipts(root, folder, datasets=DATASETS):
    proof = json.loads((folder / "proposal.json").read_text())
    target = root / "official"
    target.mkdir(exist_ok=True)
    with (target / "log.jsonl").open("a") as log:
        for ds in datasets:
            path = target / f"{folder.name}-{ds}.json"
            save_json(path, legacy.reply(proof["channels"][ds], False))
            record = dict(
                package=folder.name,
                method=proof["method"],
                dataset=ds,
                status="done",
                response=path.name,
                response_sha256=checksum(path),
                payload_sha256=proof["files"][f"{ds}-payload.npz"],
            )
            print(json.dumps(record), file=log)


def report(root, *packages):
    args = [v for folder in packages for v in ("--package", str(folder))]
    official.main(["report", "--root", str(root), *args])


def scores(omit=None):
    # Weighting repetitions directly would give 0.1 instead of 0.2.
    return {
        f"{d}/{d}_{i}/{m}/{rep}": dict(
            nrmse=0.4 * i, crps=0.12, coverage_90=0.9, ssim=0.6
        )
        for d, m, i in product(DATASETS, MASKS, range(2))
        if (d, m) != omit
        for rep in range(1 if i else 3)
    }


def native(root, sample, method="regionweight", *, omit=None):
    run = root / "full-abc"
    folder = run / "ensemble_report"
    save_json(run / "run.json", {"manifest": sample.proof["manifest"]})
    values = scores(omit)
    if method == "regionprobe":
        for v in values.values():
            v["nrmse"] *= 0.875
    name = method + "_distance"
    rows = {k: {name: v, method: dict(v, crps=0.98)} for k, v in values.items()}
    save_json(folder / "case_scores.json", rows)
    full = {"ids_sha256": id_hash(values), "cases": len(values), "run": run.name}
    table = []
    for key, result in values.items():
        d, image, mask, _ = key.split("/")
        table.append(
            dict(result, dataset=d, image_id=image, mask_kind=mask, fold=0, method=name)
        )
    paired = {"groups": 94, "omissions": 94, "low": [-0.03], "high": [-0.01]}
    contrast = method + "-harmonic"
    if method == "regionprobe":
        full["name"] = full.pop("run")
        contrast = "regionweight"
    evidence = dict(
        runs={"full": full},
        summary=finalists_report.summaries(table),
        paired={contrast: {"all": {"all": paired}}},
    )
    target = root / "ensemble" / "finalist"
    proof = dict(
        sample.proof,
        method=method,
        files=sample.proof["files"].copy(),
        source_run_sha256=checksum(run / "run.json"),
    )
    if method == "holeweight":  # #79 binds the table through its catalog.
        del evidence["summary"]
        sha = checksum(folder / "case_scores.json")
        catalog = {"methods": {method: {"case_scores_sha256": sha}}}
        save_json(target / "entry.json", {"catalog": catalog})
        proof["candidate_catalog_sha256"] = digest(catalog)
    save_json(folder / "comparison.json", evidence)
    proof["source_comparison_sha256"] = checksum(folder / "comparison.json")
    return package(target, proof), folder


def test_explicit_packages_use_their_own_full_distance_evidence(
    tmp_path, sample, capsys
):
    legacy.reference(sample)
    folder, _ = native(tmp_path, sample)
    receipts(tmp_path, folder)
    receipts(tmp_path, sample.package)
    report(tmp_path, folder, sample.package)
    output = capsys.readouterr().out
    assert "regionweight " + folder.name in output
    assert "harmonic " + sample.package.name in output
    assert (
        "Gesamt/30\tlokal_distance\t0.20000000\t—\t—\t0.60000000\t—\t0.12000000"
        in output
    )
    assert "Gesamt/30\tΔ\t0.05000000\t—\t—\t-0.35000000\t—\t0.13000000" in output
    assert "Regel #32" in output and output.rstrip().endswith("harmonic")
    report(tmp_path, folder)
    output = capsys.readouterr().out
    assert "harmonic " + sample.package.name not in output
    assert output.rstrip().endswith("regionweight")


def test_two_native_packages_with_distinct_evidence_and_paired_limits(
    tmp_path, sample, capsys
):
    two, _ = native(tmp_path / "two", sample)
    four, _ = native(tmp_path / "four", sample, "regionprobe")
    for p in (two, four):
        receipts(tmp_path, p)
    report(tmp_path, two, four)
    assert capsys.readouterr().out.rstrip().endswith("regionprobe")
    with pytest.raises(ValueError, match="mehrfach"):
        report(tmp_path, four, four)


def test_unknown_name_with_partial_and_complete_receipts(tmp_path, sample, capsys):
    folder, _ = native(tmp_path, sample, "new_control")
    receipts(tmp_path, folder, DATASETS[:-1])
    report(tmp_path, folder)
    assert "keine Auswahl" in capsys.readouterr().out
    receipts(tmp_path, folder, DATASETS[-1:])
    report(tmp_path, folder)
    text = capsys.readouterr().out
    assert "Offiziell kleinste NRMSE new_control" in text
    assert "Regel #32 lokal nicht anwendbar" in text


@pytest.mark.parametrize("file", ["run.json", "comparison.json", "case_scores.json"])
def test_changed_local_evidence_is_rejected(tmp_path, sample, file):
    package, folder = native(tmp_path, sample)
    path = (folder.parent if file == "run.json" else folder) / file
    if file == "case_scores.json":
        rows = json.loads(path.read_text())
        next(iter(rows.values()))["regionweight_distance"]["crps"] += 1
        save_json(path, rows)
    else:
        path.write_text(path.read_text() + " ")
    with pytest.raises(ValueError, match="Nachweis|Vergleich"):
        report(tmp_path, package)


@pytest.mark.parametrize(
    "defect,reason",
    [
        ("case_id", "Fallmenge weicht vom Full-Nachweis ab"),
        ("run", "fremder Full-Nachweis"),
        ("cell", "Unvollständige Maskengruppen"),
        ("calibration", "Full-Vergleich erfordert distance"),
        ("table", "geänderte Falltabelle"),
        ("catalog", "geänderte Falltabelle"),
    ],
)
def test_rejects_inconsistent_native_evidence(tmp_path, sample, defect, reason):
    method = "holeweight" if defect in ("table", "catalog") else "regionweight"
    # Omit before hashing so count and case IDs still match the reduced table.
    omit = (DATASETS[0], MASKS[0]) if defect == "cell" else None
    if defect == "calibration":
        sample.proof["calibration"]["kind"] = "constant"
    folder, source = native(tmp_path, sample, method, omit=omit)
    table = source / "case_scores.json"
    if defect == "case_id":
        rows = json.loads(table.read_text())
        key = next(iter(rows))
        rows[key.rsplit("/", 1)[0] + "/99"] = rows.pop(key)
        save_json(table, rows)
    elif defect == "run":
        source.parent.rename(tmp_path / "full-other")  # runs.full still names full-abc.
    elif defect == "table":
        table.write_bytes(table.read_bytes() + b"\n")
    elif defect == "catalog":
        entry = folder.parent / "entry.json"
        record = json.loads(entry.read_text())
        record["catalog"]["manifest"] = "foreign"
        save_json(entry, record)
    with pytest.raises(ValueError, match=reason):
        report(tmp_path, folder)


def pair_package(tmp_path, sample, **changes):
    method = "gmrfpair"
    metrics = dict(nrmse=0.07, crps=0.8, crps_distance=0.05, coverage_90_distance=0.91)
    summary = {
        f"full/cell/{d}/{m}": {"methods": {method: metrics}}
        for d, m in product(DATASETS, MASKS)
    }
    summary["full/all"] = {"groups": 94}
    path = tmp_path / "report.json"
    save_json(
        path,
        dict(summary=summary, winner=method, freeze="fit", sensitivity={"all": {}})
        | changes,
    )
    proof = dict(
        sample.proof,
        method=method,
        report=checksum(path),
        freeze="fit",
        files=sample.proof["files"] | {"model.pt": "", "training.json": ""},
    )
    del proof["catalog_sha256"], proof["choice_sha256"]
    return package(tmp_path / "previews" / method, proof)


@pytest.mark.parametrize(
    "defect,reason",
    [
        ("report", "Nachweis für gmrfpair verändert"),
        ("freeze", "Fremder Nachweis für gmrfpair"),
        ("winner", "Fremder Nachweis für gmrfpair"),
    ],
)
def test_rejects_inconsistent_pair_evidence(tmp_path, sample, defect, reason):
    changes = {} if defect == "report" else {defect: "foreign"}
    folder = pair_package(tmp_path, sample, **changes)
    if defect == "report":
        path = tmp_path / "report.json"
        path.write_bytes(path.read_bytes() + b"\n")
    with pytest.raises(ValueError, match=reason):
        report(tmp_path, folder)


def test_pair_uses_signed_distance_cells_and_checks_checkpoint(
    tmp_path, sample, capsys
):
    folder = pair_package(tmp_path, sample)
    receipts(tmp_path, folder)
    report(tmp_path, folder)
    assert (
        "Gesamt/30\tlokal_distance\t0.07000000\t—\t—\t—\t—\t0.05000000"
        in capsys.readouterr().out
    )
    (folder / "model.pt").write_bytes(b"changed")
    with pytest.raises(ValueError, match="verändert"):
        report(tmp_path, folder)
