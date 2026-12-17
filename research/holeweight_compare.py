"""One paired #79 comparison. Read the other issues' runs without recomputing them."""

import argparse
from pathlib import Path

import numpy as np

from examples import holeweight as hw
from research import holeweight_diagnostics as diag
from research import holeweight_fit as fit
from research import holeweight_report as report
from research import lookup_oof as oof
from research import regionweight_report as previous
from research import regionweight_stats as stats
from research.lookup_fit import id_hash
from research.lookup_report import scores as pair_scores
from trustfill.api import MASKS
from trustfill.metrics import METRICS
from trustfill.storage import checksum, save_json

MAIN, SHUFFLED = hw.VARIANTS
REGIONS = {2: "regionweight", 4: "regionprobe"}
# Frozen comparison tables, including the distance rows produced under #32.
TABLES = {
    "regionweight": "950a0c6248d5e03dbdc00a3148e9ccd2fa4aca01a40c1696231a1c4a075a3b6d",
    "regionprobe": "82763f710c6a595b9e0d90f63e7be1a49735552f9f43f526acb9103f61798e3e",
    "nearprobe": "7c5ee5e15d62e31aad7000252b32754a4a4e49be66139e7697fb547da5dd434e",
    "finalists": "3db37d5cb5be706c9971c5027dc0dc05adec0d9ef23902d8ee82adbb440070f3",
}


def archived(run, method, ids):
    folder = run / f"{method}_report"
    proof = oof.read(folder / "comparison.json")
    record = proof["runs"]["full"]
    path = folder / "case_scores.json"
    values = oof.read(path)
    # #76 recorded its manifest in run.json only. Newer reports repeat it.
    manifest = oof.read(run / "run.json")["manifest"]
    recorded = proof.get("manifest", manifest if method == "regionweight" else None)
    if (
        manifest != oof.settings()["manifest"]
        or recorded != manifest
        or record["ids_sha256"] != id_hash(ids)
        or values.keys() != ids
        or record.get("name", record.get("run")) != run.name
        or (method in TABLES and checksum(path) != TABLES[method])
        or (
            "results_sha256" in record
            and checksum(run / "results.json") != record["results_sha256"]
        )
    ):
        raise ValueError(f"{method}: incompatible archived comparison")
    return values, checksum(path)


def references(cases, pairs, region, four, strong, stage1, stage2, finalists):
    """Match identities, all axes metrics, native results and prior comparison tables."""
    runs = [
        (region, "regionweight"),
        (region, "regionweight_l1"),
        (strong, "strongweight"),
        (stage1, "nearweight"),
        (stage2, "nearprobe"),
        (stage2, "nearprobe_random"),
    ]
    if four is not None:
        runs.extend([(four, "regionprobe"), (four, "regionprobe_l1")])
    proof = {n: previous.external(src, n, cases, pairs) for src, n in runs}
    prior, hashes = {}, {}
    for run, name in [
        (region, "regionweight"),
        (stage2, "nearprobe"),
        (four, "regionprobe"),
    ]:
        if run is None:
            continue
        table, hashes[name] = archived(run, name, pairs.keys())
        for key, row in table.items():
            dest = prior.setdefault(key, {})
            for method, metrics in row.items():
                if method in dest and any(
                    dest[method][m] != metrics[m] for m in ("nrmse", "crps")
                ):
                    raise ValueError("Mismatched common reference")
                dest[method] = metrics
    source = finalists / "cases.json"
    hashes["finalists"] = checksum(source)
    if hashes["finalists"] != TABLES["finalists"]:
        raise ValueError("Expected the #32 comparison")
    for row in oof.read(source):
        entry = prior[row["case_id"]]
        name = row["method"]
        if name in entry and any(entry[name][m] != row[m] for m in ("nrmse", "crps")):
            raise ValueError("Different #32 reference")
        if name.endswith("_distance"):
            entry[name] = row
    for key, row in pairs.items():
        for name in ("axes", *(n for _, n in runs)):
            if any(row[name][m] != prior[key][name][m] for m in previous.FIELDS):
                raise ValueError(f"{name}: changed score on {key}")
        for name, result in prior[key].items():
            if (
                name.endswith("_distance")
                and result["nrmse"]
                != prior[key][name.removesuffix("_distance")]["nrmse"]
            ):
                raise ValueError(f"{name}: different mean")
    return prior, {"runs": proof, "tables": hashes}


def subsets(cases, records):
    result = {
        "all": cases,
        "without_stem": [c for c in cases if c.dataset != "stem"],
        "without_cutoff": [c for c in cases if c.mask_kind != "cutoff"],
        "stem_cutoff": [
            c for c in cases if c.mask_kind == "cutoff" and c.dataset == "stem"
        ],
        "folds01_without_stem": [
            c for c in cases if c.fold < 2 and c.dataset != "stem"
        ],
        "multiple": [
            c for c in cases if records[c.case_id]["info"][MAIN]["groups"] > 1
        ],
        "single": [c for c in cases if records[c.case_id]["info"][MAIN]["groups"] == 1],
    }
    for k in range(5):
        result[f"fold/{k}"] = [c for c in cases if c.fold == k]
    for m in MASKS:
        result[f"mask/{m}"] = [c for c in cases if c.mask_kind == m]
    for key in (
        "without_stem",
        *(f"mask/{m}" for m in MASKS),
        *(f"fold/{k}" for k in range(5)),
    ):
        result["multiple/" + key] = [
            c for c in result[key] if records[c.case_id]["info"][MAIN]["groups"] > 1
        ]
    return {k: v for k, v in result.items() if v}


def decision(paired, free, best):
    """#32 and the additional same-sign condition without STEM."""
    simpler = (
        "harmonic",
        "wavelet",
        "fixedweight",
        "strongweight",
        "regionweight",
        best,
        "single",
    )
    wins = {n: stats.wins(paired[n]["all"]) for n in dict.fromkeys(simpler)}
    stable = stats.stable_without_stem(paired[best]["without_stem"])
    inner = len(free) == 5 and all(name in hw.GRID for name in free)
    return {
        "wins": wins,
        "stable_without_stem": stable,
        "best_region": best,
        "free": free,
        "eligible": bool(inner and all(wins.values()) and stable),
    }


def compare(cases, scores, records, name):
    scopes = subsets(cases, records)
    baselines = [
        "single",
        SHUFFLED,
        "regionweight",
        "regionweight_l1",
        "strongweight",
        "nearweight",
        "nearprobe",
        "nearprobe_random",
        "harmonic",
        "axes",
        "fixedweight",
        "wavelet",
        "gmrf_aniso",
        "patch_smooth",
        "patch",
        "nlm",
        "equal",
        "hard",
    ]
    if name != "regionweight":
        baselines.extend([name, name + "_l1"])
    result = {}
    for other in baselines:
        for suffix in ("", "_distance"):
            right = other + suffix
            if right not in scores[cases[0].case_id]:
                if suffix and other in (
                    "gmrf_aniso",
                    "patch_smooth",
                    "patch",
                    "nlm",
                    "equal",
                    "hard",
                ):
                    continue
                raise ValueError(f"Missing {right}")
            left = MAIN + suffix
            result[right] = {}
            for scope, selected in scopes.items():
                if other not in (
                    "single",
                    SHUFFLED,
                    name,
                    "strongweight",
                    "harmonic",
                    "axes",
                    "nearprobe",
                    "nearprobe_random",
                    "nearweight",
                ) and scope not in (
                    "all",
                    "without_stem",
                    "without_cutoff",
                    "stem_cutoff",
                    "multiple",
                ):
                    continue
                rows = [
                    (c, pair_scores(scores[c.case_id], (left, right))) for c in selected
                ]
                result[right][scope] = stats.paired(rows)
    stem = [
        (c, pair_scores(scores[c.case_id], (MAIN, "fourier")))
        for c in cases
        if c.dataset == "stem"
    ]
    result["fourier"] = {"stem": stats.paired(stem)}
    return result


def combine(
    root,
    source,
    quick,
    standard,
    full,
    region,
    strong,
    stage1,
    stage2,
    finalists,
    four=None,
):
    cases = oof.dataset(source, root)
    _, gate = report.verified(root, full, cases)
    if (four is not None) != (gate["count"] == 4):
        raise ValueError("Use the matching probe count")
    name = REGIONS[gate["count"]]
    selected = report.decisions(full)
    runs, pairs = report.native(root, cases, quick, standard, full)
    prior, proof = references(
        cases, pairs, region, four, strong, stage1, stage2, finalists
    )
    folder = full / report.FOLDER
    records, scores = {}, {}
    for k in range(5):
        part = oof.read(folder / f"checked-{k}.json")
        if part.keys() != {c.case_id for c in cases if c.fold == k}:
            raise ValueError("Incomplete #79 replay")
        records.update(part)
    for c in cases:
        key = c.case_id
        checked = records[key]
        local = checked["scores"]
        if any(
            local[n][m] != pairs[key][n][m] for n in report.METHODS for m in METRICS
        ):
            raise ValueError("Different native result")
        row = prior[key] | local
        # The one-group control is exactly #76 or #93, at the selected depth.
        # Check the recomputed Float32 mean on EVERY case, including multi-hole.
        control = name if checked["level"] == 3 else name + "_l1"
        path = (four or region) / control / str(c.fold) / f"{key}.npz"
        with np.load(path, allow_pickle=False) as z:
            if checked["control"] != oof.mean_hash(z["mean"]):
                raise ValueError(f"{key}: changed one-group control")
        for suffix in ("", "_distance"):
            row["single" + suffix] = row[control + suffix]
        scores[key] = {n: {m: v[m] for m in previous.FIELDS} for n, v in row.items()}
    paired = compare(cases, scores, records, name)
    free = [
        oof.read(fit.folder(root, "full", k) / "training.json")["free"]
        for k in range(5)
    ]
    best = "regionweight"
    if (
        four
        and oof.read(four / "regionprobe_report/comparison.json")["decision"][
            "eligible"
        ]
    ):
        best = name
    support, paths = diag.diagnostics(cases, records)
    summary = {
        "manifest": oof.settings()["manifest"],
        "runs": runs,
        "sources": proof,
        "reference": name,
        "paired": paired,
        "support": support,
        "paths": paths,
        "decision": decision(paired, free, best),
        "calibration": {
            n: [t["folds"][str(k)]["selected"] for k in range(5)]
            for n, t in selected.items()
        },
    }
    save_json(folder / "case_scores.json", scores)
    save_json(folder / "comparison.json", summary)
    print(summary["decision"], paired[name]["all"], paired["axes"]["all"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in (
        "root",
        "source",
        "quick",
        "standard",
        "full",
        "region",
        "strong",
        "stage1",
        "stage2",
        "finalists",
        "four",
    ):
        parser.add_argument("--" + name, type=Path, required=name != "four")
    combine(**vars(parser.parse_args()))
