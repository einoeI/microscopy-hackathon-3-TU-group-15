"""Simulated replies only. Exercise the stock packer and check without a network."""

import base64
import csv
import fcntl
import json
import os
import socket
import sys
from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pytest

from challenge import scoring_client as ch
from research import finalists, official
from research.lookup_oof import read
from trustfill.api import DATASETS, MASKS
from trustfill.storage import checksum, digest, save_json


def reply(channel, maps, offset=0):
    groups = {
        m: {"n": channel["kinds"][m], **dict.fromkeys(ch.METRICS, i / 10 + offset)}
        for i, m in enumerate(MASKS)
    }
    result = {
        "note": "ATTRAPPE – kein offizielles Ergebnis",
        "overall": {"n": channel["images"], **dict.fromkeys(ch.METRICS, 0.25 + offset)},
        "by_group": groups,
        "scoring_version": "ATTRAPPE",
    }
    if maps:
        image = {"title": "../test", "png_base64": base64.b64encode(b"PNG").decode()}
        result["maps"] = [image, image]
    return result


@pytest.fixture
def sample(tmp_path, monkeypatch):
    """Keep the original file contract but shrink the synthetic images."""
    source = tmp_path / "source"
    source.mkdir()
    folder = tmp_path / "staging"
    folder.mkdir()
    channels, archives = {}, {}
    state = {
        "input_scale": "visible_range_or_one",
        "images": 35,
        "kind": "distance",
        "cases": 1050,
        "datasets": {},
        "global_relative_std": 0.25,
    }
    monkeypatch.setattr(official, "IMAGE_COUNT", 35)
    monkeypatch.setattr(official, "SHAPE", (2, 2))
    for ds in DATASETS:
        meta, raw, full, payload = [], {}, {}, {}
        kinds = dict.fromkeys(MASKS, 1)
        kinds[MASKS[0]] += 1
        for i, kind in enumerate((*MASKS, MASKS[0])):
            sid = f"{ds}_{i}"
            meta.append({"id": sid, "mask_kind": kind})
            raw[sid + "__masked"] = np.array([[1, 5], [np.nan, np.nan]], np.float32)
            raw[sid + "__mask"] = np.isnan(raw[sid + "__masked"])
            full[sid + "__mean"] = np.array([[1, 5], [2, 3]], np.float32)
            full[sid + "__std"] = np.array([[0, 0], [1, 1]], np.float32)
            payload[sid + "__mean"] = np.array([2, 3], np.float32)
            payload[sid + "__std"] = np.ones(2, np.float32)
        channels[ds] = {"images": 7, "missing": 14, "kinds": kinds}
        np.savez(source / f"{ds}.npz", **raw)
        save_json(source / f"{ds}_manifest.json", meta)
        archives[f"{ds}-full.npz"] = full
        archives[f"{ds}-payload.npz"] = payload
    for name, arrays in archives.items():
        np.savez(folder / name, **arrays)
    spec = finalists.settings()
    proof = {
        "method": "harmonic",
        "status": "local-preview",
        "manifest": spec["manifest"],
        "catalog_sha256": digest(spec),
        "choice_sha256": "frozen",
        "calibration": state,
        "channels": channels,
        "files": {p.name: checksum(p) for p in folder.iterdir()},
    }
    base = tmp_path / "local"
    package = base / "previews" / "harmonic" / digest(proof)
    package.parent.mkdir(parents=True)
    save_json(folder / "proposal.json", proof)
    folder.rename(package)
    root = tmp_path / "ATTRAPPE"
    directory = root / "official"
    log = directory / "log.jsonl"
    calls = []

    def records():
        return (
            list(map(json.loads, log.read_text().splitlines())) if log.exists() else []
        )

    def send(ds="all", *options, confirm=package.name[:8]):
        cmd = ["send", str(package), "--root", str(root), "--source", str(source)]
        if confirm is not None:
            cmd.extend(["--confirm", confirm])
        official.main([*cmd, "--dataset", ds, *options])

    def report():
        official.main(["report", "--root", str(root), "--local", str(base)])

    class Client:
        def __init__(self, space, **kwargs):
            assert space == ch.SCORING_SPACE
            assert kwargs["token"] is kwargs["analytics_enabled"] is False
            assert os.environ["HF_HUB_DISABLE_IMPLICIT_TOKEN"] == "1"
            assert os.environ["HF_HUB_DISABLE_TELEMETRY"] == "1"
            assert os.environ["GRADIO_ANALYTICS_ENABLED"] == "False"
            assert not any(Path(os.environ["HF_HOME"]).iterdir())
            assert (
                not {"HF_TOKEN", "HUGGING_FACE_HUB_TOKEN", "HF_TOKEN_PATH"}
                & os.environ.keys()
            )
            assert records()[-1]["status"] == "started"

        def predict(self, path, ds, maps, *, api_name):
            assert api_name == "/score"
            assert records()[-1]["dataset"] == ds
            with (
                np.load(path) as actual,
                np.load(package / f"{ds}-payload.npz") as expected,
            ):
                assert set(actual) == set(expected)
                for k in expected:
                    np.testing.assert_array_equal(actual[k], expected[k], strict=True)
            calls.append((ds, maps))
            return control.response(channels[ds], maps)

        def close(self):
            pass

    def disconnected(*args, **kwargs):
        pytest.fail("No network or map display allowed")

    monkeypatch.setattr(socket.socket, "connect", disconnected)
    monkeypatch.setattr(socket, "getaddrinfo", disconnected)
    monkeypatch.setattr(ch, "_show_png", disconnected)
    monkeypatch.setattr(ch, "_server", disconnected)
    monkeypatch.setattr(ch, "SCORING_SPACE", "ATTRAPPE")
    monkeypatch.setenv("HF_TOKEN", "test-token")
    monkeypatch.setitem(
        sys.modules, "gradio_client", SimpleNamespace(Client=Client, handle_file=str)
    )
    control = SimpleNamespace(
        source=source,
        package=package,
        proof=proof,
        archives=archives,
        calls=calls,
        send=send,
        response=reply,
        base=base,
        report=report,
        records=records,
        log=log,
        directory=directory,
    )
    return control


def test_preflight_confirmation_and_checksum_fail_before_client(sample):
    with pytest.raises(SystemExit):
        sample.send("stem", confirm=None)
    with pytest.raises(ValueError, match="Paket-ID"):
        sample.send("stem", confirm="WRONG")
    with pytest.raises(ValueError, match="--again.*all"):
        sample.send("all", "--again", "Test")
    with pytest.raises(ValueError, match="Begründung"):
        sample.send("stem", "--again", " ")
    (sample.package / "stem-full.npz").write_bytes(b"other package")
    with pytest.raises(ValueError, match="Changed"):
        sample.send()
    assert not sample.calls and not sample.log.exists()


@pytest.mark.parametrize(
    "defect,reason",
    [
        ("visible", "modified measurements"),
        ("sigma", "invalid sigma"),
        ("units", "original measurement scale"),
        ("float64", "precision"),
        ("nan", "nonfinite"),
        ("shape", "wrong shape"),
        ("payload", "mask order"),
        ("order", "mask order"),
        ("key", "archive keys"),
        ("file", "Changed preview"),
    ],
)
def test_check_reads_arrays_even_if_checksums_are_consistent(sample, defect, reason):
    files = sample.proof["files"]
    mean, std = "stem_0__mean", "stem_0__std"
    full = sample.archives["stem-full.npz"]
    payload = sample.archives["stem-payload.npz"]
    if defect == "file":
        del files["stem-full.npz"]
    elif defect == "key":
        del payload[mean]
    elif defect == "order":
        payload[mean] = payload[mean][::-1]
    elif defect == "payload":
        payload[std][0] = 3
    elif defect == "units":  # Full and payload agree, but in the wrong units.
        full[std] *= 3
        payload[std] *= 3
    elif defect == "float64":
        full[mean] = full[mean].astype(np.float64)
    elif defect == "visible":
        full[mean][0, 0] = 2
    elif defect == "nan":
        full[mean][-1, -1] = np.nan
    elif defect == "shape":
        full[std] = full[std].ravel()
    elif defect == "sigma":
        full[std][-1, -1] = 0

    for name in files:
        if name.startswith("stem-"):
            np.savez(sample.package / name, **sample.archives[name])
            files[name] = checksum(sample.package / name)
    save_json(sample.package / "proposal.json", sample.proof)
    new = sample.package.rename(sample.package.with_name(digest(sample.proof)))
    with pytest.raises(ValueError, match=reason):
        official.main(["check", str(new), "--source", str(sample.source)])
    assert not sample.calls and not sample.log.exists()


@pytest.mark.parametrize(
    "failure",
    ["disconnect", "interrupt", "error", "metric", "count", "seventh", "overall"],
)
def test_all_stops_at_first_failure_and_locks_uncertain_pair(
    sample, failure, monkeypatch
):
    validate = official.validate

    def after_receipt(result, channel):
        received = sample.records()[-1]
        assert received["status"] == "received"
        path = sample.directory / received["response"]
        assert path.stat().st_mode & 0o777 == 0o600
        assert checksum(path) == received["response_sha256"]
        assert read(path) == result
        validate(result, channel)

    monkeypatch.setattr(official, "validate", after_receipt)

    def fail(channel, maps):
        result = reply(channel, maps)
        if len(sample.calls) == 1:
            return json.dumps(result)
        if failure == "disconnect":
            raise ConnectionResetError("lost reply")
        if failure == "interrupt":
            raise KeyboardInterrupt
        if failure == "error":
            return {"error": "cannot score"}
        if failure == "metric":
            del result["by_group"]["cutoff"]["crps"]
        if failure == "count":
            result["overall"]["n"] -= 1
        if failure == "seventh":
            result["by_group"]["unexpected"] = result["by_group"]["blobs"]
        if failure == "overall":
            result["overall"]["nrmse"] = 0.1
        return result

    sample.response = fail
    with pytest.raises(
        (ConnectionResetError, KeyboardInterrupt, RuntimeError, ValueError)
    ):
        sample.send()
    assert sample.calls == [(DATASETS[0], 0), (DATASETS[1], 0)]
    rows = sample.records()
    assert [r["status"] for r in rows[:4]] == ["started", "received", "done", "started"]
    assert rows[-1]["status"] == "unclear"
    if failure in ("disconnect", "interrupt", "error"):
        assert len(rows) == 5 and "response" not in rows[-1]
    else:
        assert len(rows) == 6 and rows[-2]["status"] == "received"
        path = sample.directory / rows[-1]["response"]
        assert path.name == rows[-2]["response"]
        assert (
            checksum(path) == rows[-1]["response_sha256"] == rows[-2]["response_sha256"]
        )
    with pytest.raises(ValueError, match="Versuch"):
        sample.send(DATASETS[1])
    assert len(sample.calls) == 2


def test_received_without_completion_blocks_and_does_not_count(sample, capsys):
    reference(sample)
    sample.send("stem")
    received = sample.records()[1]
    assert received["status"] == "received"
    sample.log.write_text(json.dumps(received) + "\n")
    with pytest.raises(ValueError, match="Versuch"):
        sample.send("stem")
    assert sample.calls == [("stem", 0)]
    sample.report()
    out = capsys.readouterr().out
    assert "Bewertungen 0" in out and "Fehlt harmonic stem" in out


def test_maps_are_private_never_displayed_and_repeats_preserve_original(sample):
    sample.send("stem", "--maps")
    first = sample.log.read_bytes()
    path = sample.directory / "harmonic-stem.json"
    original = path.read_bytes()
    with pytest.raises(ValueError, match="Versuch"):
        sample.send("all")
    sample.send("stem", "--again", "Freigabe dokumentiert")
    assert sample.calls == [("stem", 1), ("stem", 0)]
    assert sample.log.read_bytes().startswith(first)
    assert path.read_bytes() == original and len(read(path)["maps"]) == 2
    records = sample.records()
    assert [r["status"] for r in records] == ["started", "received", "done"] * 2
    assert all(r["reason"] == "Freigabe dokumentiert" for r in records[-3:])
    assert records[1]["response"] == records[2]["response"] != records[-1]["response"]
    assert records[-1]["payload_sha256"] == sample.proof["files"]["stem-payload.npz"]
    assert len(list(sample.directory.glob("*.png"))) == 2
    assert all(f.stat().st_mode & 0o777 == 0o600 for f in sample.directory.iterdir())
    assert os.environ["HF_TOKEN"] == "test-token"


def reference(sample):
    folder = sample.base / "comparison"
    (folder / "rank").mkdir(parents=True)
    save_json(
        folder / "summary.json",
        {
            "manifest": sample.proof["manifest"],
            "choice_sha256": "frozen",
            "sensitivity": {},
        },
    )
    with (folder / "rank/groups.csv").open("w") as stream:
        writer = csv.writer(stream)
        writer.writerow(
            [
                "dataset",
                "mask_kind",
                "method",
                "n_cases_ok",
                "n_cases_expected",
                *ch.METRICS,
            ]
        )
        for ds in DATASETS:
            for mask in MASKS:
                for method, value in [("harmonic", 0.7), ("harmonic_distance", 0.2)]:
                    writer.writerow(
                        [ds, mask, method, 35, 35, *([value] * len(ch.METRICS))]
                    )


def test_legacy_log_unfinished_attempt_and_report_by_complete_package(sample, capsys):
    reference(sample)
    assert official.check(sample.package, sample.source)[0] == sample.proof
    sample.send()
    assert sample.calls == [(d, 0) for d in DATASETS]
    assert not list(sample.directory.glob("*.png"))
    rows = [r for r in sample.records() if r["status"] != "received"]
    for r in rows:
        r.pop("server", None)
        r.pop("response", None)
        r.pop("response_sha256", None)
    sample.log.write_text("".join(json.dumps(r) + "\n" for r in rows[:-1]))
    previous = sample.log.read_bytes()
    with pytest.raises(ValueError, match="Versuch"):
        sample.send("stem")
    sample.report()
    out = capsys.readouterr().out
    assert "Fehlt harmonic stem" in out and "keine Auswahl" in out
    assert "Gesamt/30" not in out
    assert sample.log.read_bytes() == previous
    sample.log.write_text("".join(json.dumps(r) + "\n" for r in rows))
    sample.response = lambda group, maps: reply(group, maps, offset=-0.1)
    sample.send("stem", "--again", "Test")
    sample.report()
    out = capsys.readouterr().out
    assert "Bewertungen 6 Versuche 6" in out
    assert "Gesamt/30\toffiziell" + "\t0.25000000" * 9 in out
    assert "Gesamt/30\tlokal_distance" + "\t0.20000000" * 9 in out
    assert "Gesamt/30\tΔ" + "\t0.05000000" * 9 in out
    assert "Regel #32" in out


def test_selection_uses_full_range_and_simpler_method_on_instability():
    scores = {
        "harmonic": {"nrmse": 0.3, "crps": 0.1, "coverage_90": 0.9},
        "strongweight": {"nrmse": 0.25, "crps": 0.2, "coverage_90": 0.9},
    }
    limits = {"groups": 94, "min": [-0.06], "max": [-0.04]}
    assert (
        official.selection(scores, {"strongweight-harmonic": limits}) == "strongweight"
    )
    limits["max"] = [-0.005]
    assert official.selection(scores, {"strongweight-harmonic": limits}) == "harmonic"
    limits.update(min=[-0.01], max=[0.01])
    assert official.selection(scores, {"harmonic-strongweight": limits}) == "harmonic"


def test_protocol_cannot_mix_test_and_official_or_parallel_writes(sample, monkeypatch):
    sample.send("stem")
    with sample.log.open("r") as locked:
        fcntl.flock(locked, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with pytest.raises(BlockingIOError):
            sample.send("kpfm")
    monkeypatch.setattr(ch, "SCORING_SPACE", "other")
    with pytest.raises(ValueError, match="Attrappe"):
        sample.report()
    with pytest.raises(ValueError, match="Attrappe"):
        sample.send("kpfm")
    assert sample.calls == [("stem", 0)]


def test_response_digest_and_local_provenance(sample):
    reference(sample)
    sample.send("stem")
    path = sample.directory / "harmonic-stem.json"
    path.write_bytes(path.read_bytes() + b" ")
    with pytest.raises(ValueError, match="Beleg"):
        sample.report()
    save_json(sample.base / "comparison/summary.json", {"manifest": "different"})
    with pytest.raises(ValueError, match="Vergleich"):
        sample.report()
