"""Eingefrorene Pakete prüfen und vergleichen. Nur send kontaktiert den Server."""

import argparse
import base64
import csv
import fcntl
import json
import os
from collections import defaultdict
from contextlib import ExitStack, closing
from datetime import datetime
from itertools import product
from math import isclose
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import numpy as np

from challenge import scoring_client as ch
from research import finalists
from research import finalists_preview as preview
from research.lookup_fit import id_hash
from research.lookup_oof import read
from trustfill import data
from trustfill.api import DATASETS, MASKS
from trustfill.calibration import Calibrator
from trustfill.report import _aggregate, _finite, _image_fields
from trustfill.storage import checksum, digest, encode

ORDER = ("harmonic", "wavelet", "fixedweight", "strongweight", "gmrfpair", "regionweight", "regionprobe")
IMAGE_COUNT, SHAPE = 122, (256, 256)
UNITS = ("nm", "Amplitude", "nm", "V", "Intensität")


def check(folder, source):
    proof, images = preview.verify_files(folder), list(data._images(source))
    state = proof["calibration"]
    if (len(images) != IMAGE_COUNT or any(i.truth.shape != SHAPE for i in images)
            or not proof["method"].isidentifier() or state["kind"] != "distance"
            or state["images"] != len(images) or state["input_scale"] != "visible_range_or_one"
            or proof.get("calibration_scope", "all-five") != "all-five"):
        raise ValueError("Originalbilder oder gemeinsame Kalibrierung unvollständig")
    cal, predictions = Calibrator.from_state(state), {}
    print(proof["method"], folder.name, state["kind"], len(images), "Bilder")
    for ds, unit in zip(DATASETS, UNITS, strict=True):
        group = [i for i in images if i.dataset == ds]
        # No model inference here. The frozen calibrator does not use a seed.
        records = {i.image_id: {"mask_kind": i.original_kind, "seed": 0} for i in group}
        with (np.load(folder / f"{ds}-full.npz", allow_pickle=False) as full,
              np.load(folder / f"{ds}-payload.npz", allow_pickle=False) as payload):
            if preview.verify_channel(group, full, payload, records, cal) != proof["channels"][ds]:
                raise ValueError(f"{ds}: abweichende Bild- oder Maskenzahlen")
            predictions[ds] = {i: {f: full[f"{i}__{f}"] for f in ("mean", "std")} for i in records}
        print(ds, len(group), unit, proof["files"][f"{ds}-payload.npz"])
    return proof, predictions


def validate(result, channel):
    groups = result.get("by_group", {})
    if "error" in result or not groups.keys() == channel["kinds"].keys() == set(MASKS):
        raise ValueError("Serverfehler oder fehlende Maskenart")
    for key, row in dict(groups, overall=result["overall"]).items():
        n = channel["images"] if key == "overall" else channel["kinds"][key]
        if row.get("n") != n or not all(_finite(row.get(k)) for k in ch.METRICS):
            raise ValueError(f"{key}: Bildzahl oder Kennzahl fehlt bzw. ungültig")
    for k, v in _aggregate(groups.values(), ch.METRICS).items():
        if not isclose(result["overall"][k], v, abs_tol=1e-6):
            raise ValueError(f"overall/{k} widerspricht by_group")


def request(args, ds, predictions):
    with TemporaryDirectory() as home, patch.dict(os.environ, HF_HOME=home,
            HF_HUB_DISABLE_IMPLICIT_TOKEN="1", HF_HUB_DISABLE_TELEMETRY="1",
            GRADIO_ANALYTICS_ENABLED="False"), ExitStack() as stack:
        for key in ("HF_TOKEN", "HUGGING_FACE_HUB_TOKEN", "HF_TOKEN_PATH"):
            os.environ.pop(key, None)

        def server():
            from gradio_client import Client
            client = Client(ch.SCORING_SPACE, verbose=False, token=False, analytics_enabled=False)
            return stack.enter_context(closing(client))

        with patch.multiple(ch, _server=server, _show_png=lambda *_: None):
            return ch.check(predictions, ds, data_dir=str(args.source), verbose=False, show_maps=args.maps)


def history(lines):
    rows = list(map(json.loads, lines))
    if any(r.get("server", ch.SCORING_SPACE) != ch.SCORING_SPACE for r in rows):
        raise ValueError("Fremdes Protokoll oder Attrappe")
    return rows


def send(args):
    def private(path, flags):
        return os.open(path, flags | os.O_NOFOLLOW | os.O_SYNC, 0o600)

    if args.again is not None and args.dataset == "all":
        raise ValueError("--again ist mit --dataset all nicht zulässig. Einzelnen Datensatz wählen.")
    proof, predictions = check(args.package, args.source)
    package, method = args.package.name, proof["method"]
    if args.confirm != package[:8] or (args.again is not None and not args.again.strip()):
        raise ValueError("Paket-ID oder Begründung falsch")
    datasets = DATASETS if args.dataset == "all" else [args.dataset]
    args.root.mkdir(mode=0o700, parents=True, exist_ok=True)
    with open(args.root / "log.jsonl", "a+", opener=private, encoding="utf-8") as log:
        fcntl.flock(log, fcntl.LOCK_EX | fcntl.LOCK_NB)
        os.fchmod(log.fileno(), 0o600)
        log.seek(0)
        rows = [r for r in history(log) if r["package"] == package]
        print(f"https://huggingface.co/spaces/{ch.SCORING_SPACE}",
              "Karten privat, keine Nachoptimierung!" if args.maps else "Karten aus.")
        for ds in datasets:
            previous = [(r["time"], r["status"]) for r in rows if r["dataset"] == ds]
            print(method, package, ds, len(predictions[ds]), "Bilder, bisher", previous, flush=True)
            if previous and not args.again:
                raise ValueError(f"{ds}: Versuch vorhanden. Empfang klären, ggf. --again GRUND")

        def note(ds, status, **extra):
            record = {"time": datetime.now().astimezone().isoformat(), "status": status, **extra,
                      "method": method, "package": package, "dataset": ds, "reason": args.again,
                      "server": ch.SCORING_SPACE, "payload_sha256": proof["files"][f"{ds}-payload.npz"]}
            print(encode(record), file=log, flush=True)

        for ds in datasets:
            path = args.root / f"{method}-{ds}.json"
            if path.exists():
                path = args.root / f"{method}-{ds}-{package}-{len(rows)}.json"
            receipt = {}
            note(ds, "started")
            try:
                result = request(args, ds, predictions[ds])
                with open(path, "xb", opener=private) as out:
                    out.write(json.dumps(result, ensure_ascii=False).encode())
                receipt = {"response": path.name, "response_sha256": checksum(path)}
                note(ds, "received", **receipt)
                validate(result, proof["channels"][ds])
                for n, item in enumerate((result.get("maps") or []) if args.maps else []):
                    with open(path.with_suffix(f".{n}.png"), "xb", opener=private) as out:
                        out.write(base64.b64decode(item["png_base64"], validate=True))
                note(ds, "done", **receipt)
            except BaseException as exc:
                note(ds, "unclear", error=repr(exc)[:500], **receipt)
                raise
            print(ds, "fertig", path.name, flush=True)


def full_cells(rows, cases, ids):
    """The ensemble archives key each case as dataset/image/mask/repeat."""
    if len(rows) != cases or id_hash(rows) != ids:
        raise ValueError("Fallmenge weicht vom Full-Nachweis ab")
    groups = defaultdict(list)
    for key, values in rows.items():
        ds, image, mask, _ = key.split("/")
        if (not all(_finite(values.get(k)) for k in ("nrmse", "crps", "coverage_90"))
                or any(values.get(k) is not None and not _finite(values[k]) for k in ch.METRICS)):
            raise ValueError("Ungültige Kennzahl im Full-Nachweis")
        groups[ds, mask].append(dict(values, image_id=image))
    if groups.keys() != set(product(DATASETS, MASKS)):
        raise ValueError("Unvollständige Maskengruppen im Full-Nachweis")
    return {key: _aggregate(_image_fields(group, ch.METRICS).values(), ch.METRICS)
            for key, group in groups.items()}


def ensemble_local(root, folder, proof, limits):
    """Locate the Full comparison by both hashes, independent of the method's name."""
    name = proof["method"]
    path = next((p for run in root.glob("full-*/run.json")
                 if checksum(run) == proof["source_run_sha256"]
                 for p in run.parent.glob("*_report/comparison.json")
                 if checksum(p) == proof["source_comparison_sha256"]), None)
    if path is None:
        raise ValueError(f"{name}: Full-Nachweis fehlt oder wurde verändert")
    report = read(path)
    full = report["runs"]["full"]
    run = path.parent.parent
    manifest = read(run / "run.json")["manifest"]
    if (full.get("name", full.get("run")) != run.name or manifest != proof["manifest"]
            or report.get("manifest", manifest) != manifest):
        raise ValueError(f"{name}: fremder Full-Nachweis")
    table = path.with_name("case_scores.json")
    label = name + "_distance"
    rows = {key: scores[label] for key, scores in read(table).items()}
    cells = full_cells(rows, full["cases"], full["ids_sha256"])
    if "summary" in report:
        # The comparison signs aggregates, not the separate case table.
        scopes = defaultdict(list)
        for (ds, mask), values in cells.items():
            for key in ("all", f"dataset/{ds}", f"mask/{mask}"):
                scopes["all/" + key].append(values)
        for key, group in scopes.items():
            expected = report["summary"][key][label]
            actual = _aggregate(group, ch.METRICS)
            if any(actual[k] != expected[k] for k in ch.METRICS if k in expected):
                raise ValueError(f"{name}: {key} weicht vom Full-Nachweis ab")
    else:  # #79 binds the table directly via the candidate catalog.
        spec = read(folder.parent / "entry.json")["catalog"]
        if (digest(spec) != proof["candidate_catalog_sha256"]
                or checksum(table) != spec["methods"][name]["case_scores_sha256"]):
            raise ValueError(f"{name}: geänderte Falltabelle im Nachweis")
    # #76 names both methods, #93 keys its comparisons by the other method.
    for key, parts in report.get("paired", {}).items():
        other = key.removeprefix(name + "-")
        if other in ORDER and "all" in parts["all"]:
            loo = parts["all"]["all"]
            if loo["groups"] == loo["omissions"]:
                limits[f"{name}-{other}"] = dict(groups=loo["groups"], min=loo["low"], max=loo["high"])
    return cells


def pair_local(root, folder, proof, limits):
    """#87 binds the 30 distance cells via report.json and includes a checkpoint."""
    name = proof["method"]
    files = {f"{d}-{s}.npz" for d in DATASETS for s in ("full", "payload")}
    path = root / "report.json"
    if (digest(proof) != folder.name or proof["status"] != "local-preview"
            or proof["manifest"] != finalists.settings()["manifest"]
            or proof["files"].keys() != files | {"model.pt", "training.json"}
            or any(checksum(folder / k) != v for k, v in proof["files"].items())
            or checksum(path) != proof["report"]):
        raise ValueError("Paket oder lokaler Nachweis für gmrfpair verändert")
    report = read(path)
    if report["freeze"] != proof["freeze"] or report["winner"] != name:
        raise ValueError("Fremder Nachweis für gmrfpair")
    groups = report["summary"]["full/all"]["groups"]
    for key, values in report["sensitivity"]["all"].items():
        v = values["nrmse"]
        limits[key] = dict(groups=groups, min=[v["min"]], max=[v["max"]])
    cells = {}
    for d, m in product(DATASETS, MASKS):
        row = report["summary"][f"full/cell/{d}/{m}"]["methods"][name]
        cells[d, m] = dict(nrmse=row["nrmse"], crps=row["crps_distance"],
                           coverage_90=row["coverage_90_distance"])
    if not all(_finite(v) for row in cells.values() for v in row.values()):
        raise ValueError("Ungültige Kennzahl im Full-Nachweis")
    return cells


def package_reference(folder, base, limits):
    """Resolve native .../METHOD/finalist/ID and .../previews/METHOD/ID layouts."""
    if folder.parent.name == "finalist" or folder.parent.parent.name == "previews":
        base = folder.parent.parent.parent
    proof = read(folder / "proposal.json")
    name = proof["method"]
    if (not name.isidentifier() or proof["calibration"]["kind"] != "distance"
            or proof.get("calibration_scope", "all-five") != "all-five"):
        raise ValueError(f"{name}: Full-Vergleich erfordert distance")
    if name == "gmrfpair" and "report" in proof:
        return proof, pair_local(base, folder, proof, limits)
    proof = preview.verify_files(folder)
    if "source_comparison_sha256" in proof:
        return proof, ensemble_local(base, folder, proof, limits)
    return proof, local(base, proof, limits)


def local(base, proof, limits):
    name, keys = proof["method"], ("manifest", "choice_sha256")
    folder = base / f"comparison-{name}"
    if not folder.is_dir():
        folder = base / "comparison"
    summary = read(folder / "summary.json")
    if any(proof[k] != summary[k] for k in keys):
        raise ValueError(f"{name}: lokaler Vergleich passt nicht zum Paket")
    limits.update({k: v["all"] for k, v in summary["sensitivity"].items()})
    if (folder / "paired.json").is_file():
        for key, parts in read(folder / "paired.json")["comparisons"].items():
            limits[key] = parts["all/all"]["leave_one_out"]
    with (folder / "rank/groups.csv").open() as stream:
        rows = [r for r in csv.DictReader(stream) if r["method"] == name + "_distance"]
    cells = {(r["dataset"], r["mask_kind"]): {k: float(r[k]) for k in ch.METRICS}
             for r in rows if r["n_cases_ok"] == r["n_cases_expected"]}
    if (cells.keys() != set(product(DATASETS, MASKS)) or len(rows) != len(cells)
            or not all(_finite(v) for c in cells.values() for v in c.values())):
        raise ValueError(f"{name}: lokaler Vergleich unvollständig")
    return cells


def selection(scores, limits):
    """#32 is a local Full rule. The server does not expose per-image errors."""
    if scores.keys() - set(ORDER):
        return None  # No preregistered complexity order for a new participant.
    best = min(scores, key=lambda n: (scores[n]["nrmse"], ORDER.index(n),
                                      scores[n]["crps"], abs(scores[n]["coverage_90"] - 0.9)))
    for other in (n for n in ORDER[:ORDER.index(best)] if n in scores):
        loo = limits.get(f"{best}-{other}") or limits.get(f"{other}-{best}")
        if loo is None:
            return None
        lo, hi = loo["min"][0], loo["max"][0]
        if loo["groups"] != 94:
            raise ValueError("Unvollständige Auslassungen")
        if scores[other]["nrmse"] - scores[best]["nrmse"] <= hi - lo or lo <= 0 <= hi:
            return other
    return best


def show(label, official, offline):
    delta = {k: official[k] - offline[k] for k in ch.METRICS if offline.get(k) is not None}
    for source, values in (("offiziell", official), ("lokal_distance", offline), ("Δ", delta)):
        fields = (f"{values[k]:.8f}" if values.get(k) is not None else "—" for k in ch.METRICS)
        print(label, source, *fields, sep="\t")


def report(args):
    log = args.root / "log.jsonl"
    rows = history(log.read_text().splitlines()) if log.exists() else []
    scores, limits, totals = {}, {}, {}
    print(ch.SCORING_SPACE, "Δ = offiziell − lokal (Full distance). 30 gleich gewichtete Maskengruppen.")
    print("— = im lokalen Nachweis nicht verfügbar")
    print("Datensatz/Maske", "Quelle", *ch.METRICS, sep="\t")
    selected = getattr(args, "packages", None)
    if selected:
        folders = [p.resolve() for p in selected]
    else:
        folders = sorted(p.parent for p in (args.local / "previews").glob("*/*/proposal.json"))
    ids = {p.name for p in folders}
    if not folders or (not selected and {r["package"] for r in rows} - ids):
        raise ValueError("Paket zu den Belegen fehlt")
    if len(ids) != len(folders):
        raise ValueError("Paket mehrfach angegeben")
    for folder in folders:
        proof, reference = package_reference(folder, args.local, limits)
        name, package = proof["method"], folder.name
        status = [r["status"] for r in rows if r["package"] == package]
        print(name, package, "Bewertungen", status.count("done"), "Versuche", status.count("started"))
        cells = {}
        for ds in DATASETS:
            done = [r for r in rows if (r["package"], r["dataset"], r["status"]) == (package, ds, "done")]
            if not done:
                print("Fehlt", name, ds)
                continue
            row = done[0]  # Never choose a repeat by score.
            file = args.root / row.get("response", f"{name}-{ds}.json")
            if (file.parent != args.root or row["method"] != name
                    or row["payload_sha256"] != proof["files"][f"{ds}-payload.npz"]
                    or "response_sha256" in row and checksum(file) != row["response_sha256"]):
                raise ValueError(f"{name}/{ds}: falscher Beleg")
            result = read(file)
            validate(result, proof["channels"][ds])
            for kind, values in result["by_group"].items():
                cells[ds, kind] = values
                show(f"{ds}/{kind}", values, reference[ds, kind])
            show(f"{ds}/overall", result["overall"], _aggregate([reference[ds, m] for m in MASKS], ch.METRICS))
        if len(cells) == 30:
            if name in scores:
                raise ValueError(f"{name}: mehrere vollständige Pakete")
            scores[name] = _aggregate(reference.values(), ch.METRICS)
            totals[name] = _aggregate(cells.values(), ch.METRICS)
            show("Gesamt/30", totals[name], scores[name])
    if not scores:
        return print("Keine vollständige Bewertung, keine Auswahl.")
    print("Offiziell kleinste NRMSE", min(totals, key=lambda n: totals[n]["nrmse"]))
    winner = selection(scores, limits)
    if winner is None:
        print("Regel #32 lokal nicht anwendbar, Reihenfolge oder gepaarte Auslassungen fehlen.")
    else:
        print("Regel #32 lokal (94 Auslassungen, nur vollständig bewertet)", winner)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    send_cmd = commands.add_parser("send", help="Nach Freigabe bewerten, kein automatischer Neuversuch")
    report_cmd = commands.add_parser("report", help="Private Ergebnisse lokal vergleichen")
    for cmd in (commands.add_parser("check", help="Paket lokal prüfen"), send_cmd):
        cmd.add_argument("package", type=Path)
        cmd.add_argument("--source", type=Path, default=Path("challenge/data"))
    for cmd in (send_cmd, report_cmd):
        cmd.add_argument("--root", type=Path, required=True, help="gemeinsamer Ordner über official/")
    send_cmd.add_argument("--dataset", required=True, choices=(*DATASETS, "all"))
    send_cmd.add_argument("--confirm", required=True, help="erste acht Zeichen der Paket-ID")
    send_cmd.add_argument("--again", metavar="GRUND", help="nur für einen Datensatz, Grund protokollieren")
    send_cmd.add_argument("--maps", action="store_true", help="Karten privat sichern, keine Nachoptimierung")
    report_cmd.add_argument("--local", type=Path, default=Path("runs/issue-32"),
                            help="Lokaler Vergleichsordner, wenn der Paketpfad keinen Laufordner vorgibt")
    report_cmd.add_argument("--package", dest="packages", action="append", type=Path, metavar="PFAD",
                            help="Nur angegebene Paketordner auswerten (wiederholbar). "
                                 "Ohne diese Option alle Vorschauen unter --local verwenden.")
    args = parser.parse_args(argv)
    if args.action == "check":
        return check(args.package, args.source)
    args.root = args.root if args.root.name == "official" else args.root / "official"
    return send(args) if args.action == "send" else report(args)


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, RuntimeError, KeyError) as error:
        raise SystemExit(str(error)) from error
