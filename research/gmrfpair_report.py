"""Aggregate immutable #87 scores. No scoring, member selection or refitting."""

import argparse
import gzip
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from research import gmrfpair as pair
from research import gmrfpair_fit as fit
from research import gmrfpair_inputs as inputs
from research import gmrfpair_replay as replay
from research import gmrfpair_score as score
from research import lookup_oof as oof
from research.fixedweight_fit import case_weights
from research.fixedweight_metrics import subsets
from research.gmrfpair import FIT, SW, G
from research.lookup_fit import id_hash
from trustfill import data
from trustfill.storage import checksum, save_json

FIELDS = ("nrmse", "crps", "coverage_90", "crps_distance", "coverage_90_distance")
ALL = (*replay.METHODS, *inputs.EXTERNAL)
CONTRASTS = [(FIT, n) for n in ALL if n != FIT] + [("half", SW)]
SENSITIVITY = ("all", "without_stem", "without_cutoff", "without_both", "stem_cutoff")


def vector(values):
    c, d = values["constant"], values["distance"]
    if c["nrmse"] != d["nrmse"]:
        raise ValueError("Calibration changed the mean")
    return [c["nrmse"], c["crps"], c["coverage_90"], d["crps"], d["coverage_90"]]


def path_values(row, label):
    path = row["paths"][label]
    name = label.split("/", 1)[0]
    if path["pixels"] == row["pixels"]:
        return [vector(row["scores"][n]) for n in (name, "axes")]
    values = np.asarray([path[k] for k in replay.KINDS]).reshape(2, 2, 3)
    if not np.array_equal(values[0, :, 0], values[1, :, 0]):
        raise ValueError("Unpaired pixel scores")
    return np.column_stack((values[0], values[1, :, 1:]))


def aggregate(rows, names, matrix):
    """Use #39's exact weights, including on partial routes with unequal repeats."""
    if not np.isfinite(matrix).all():
        raise ValueError("Nonfinite scores")
    values = np.tensordot(case_weights(rows), matrix, axes=1)
    return {
        "cases": len(rows),
        "images": len({c.image_id for c, _ in rows}),
        "groups": len({c.group_id for c, _ in rows}),
        "cells": len({(c.dataset, c.mask_kind) for c, _ in rows}),
        "ids": id_hash(c.case_id for c, _ in rows),
        "pixels": sum(count for _, count in rows),
        "methods": {
            name: dict(zip(FIELDS, v.tolist(), strict=True))
            for name, v in zip(names, values, strict=True)
        },
    }


def paired(rows, matrix, names=ALL, contrasts=CONTRASTS):
    """Reweight after dropping a complete origin group, including related channels."""
    delta = np.stack(
        [matrix[:, names.index(a)] - matrix[:, names.index(b)] for a, b in contrasts],
        axis=1,
    )
    groups = sorted({c.group_id for c, _ in rows})
    changes = {}
    for group in groups:
        take = [i for i, (c, _) in enumerate(rows) if c.group_id != group]
        rest = [rows[i] for i in take]
        if len({(c.dataset, c.mask_kind) for c, _ in rest}) != len(
            {(c.dataset, c.mask_kind) for c, _ in rows}
        ):
            raise ValueError(f"Omission removes an entire cell: {group}")
        changes[group] = np.tensordot(case_weights(rest), delta[take], axes=1)
    values = np.stack(list(changes.values()))
    observed = np.tensordot(case_weights(rows), delta, axes=1)
    summary = {}
    for i, (a, b) in enumerate(contrasts):
        summary[f"{a}-{b}"] = {
            field: {
                "delta": float(observed[i, k]),
                "min": float(values[:, i, k].min()),
                "max": float(values[:, i, k].max()),
                "span": float(np.ptp(values[:, i, k])),
            }
            for k, field in enumerate(FIELDS)
        }
    return summary, {g: v.tolist() for g, v in changes.items()}


def winner(sensitivity):
    def passes(candidate, baseline):
        for scope in ("all", "without_stem"):
            result = sensitivity[scope][f"{candidate}-{baseline}"]["nrmse"]
            if not (result["max"] < 0 and -result["delta"] > result["span"]):
                return False
        return True

    if passes(FIT, SW) and passes(FIT, "half"):
        return FIT
    return "half" if passes("half", SW) else SW


def standard_files(root, c, row):
    files = row["standard"]
    if files.keys() != {"axes", *replay.ADDITIONS}:
        raise ValueError("Incomplete Standard outputs")
    for name, sha in files.items():
        path = root / "standard" / name / "0" / f"{c.case_id}.npz"
        if checksum(path) != sha:
            raise ValueError(f"{name}: Standard checksum mismatch")
        with np.load(path, allow_pickle=False) as z:
            inputs.checked_mean(c, z["mean"], row["means"][name])
            if (
                str(z["case_id"]) != c.case_id
                or json.loads(str(z["scores"])) != row["scores"][name]
            ):
                raise ValueError("Different Standard case or metrics")
            for key in ("std", "std_distance"):
                std = z[key]
                missing = c.holdout | np.isnan(c.truth)
                if (
                    std.dtype != np.float32
                    or std.shape != missing.shape
                    or not np.isfinite(std).all()
                    or (std[missing] <= 0).any()
                    or std[~missing].any()
                ):
                    raise ValueError(f"{name}: invalid Standard sigma")


def verify_row(row, c, model, names):
    if (
        c.fold != row["fold"]
        or int(c.holdout.sum()) != row["pixels"]
        or any(set(row[k]) != set(names) for k in ("scores", "seconds", "means"))
    ):
        raise ValueError(f"{c.case_id}: wrong role, H or methods")
    for n in replay.ADDITIONS:
        t = pair.contribution(model, n, c.dataset, c.mask_kind)
        route = f"{n}/t/{pair.route(c.dataset, c.mask_kind, t)}"
        if t != row["weights"][n] or row["paths"][route]["pixels"] != row["pixels"]:
            raise ValueError(f"{c.case_id}: incorrect route or weight")
        if t in (0, 1):
            other = SW if t == 0 else pair.PARTNERS.get(n, G)
            if row["means"][n] != row["means"][other]:
                raise ValueError(f"{c.case_id}: changed endpoint")
    for prefix, used in (
        (FIT + "/sigma/", True),
        (FIT + "/gmrf_pixels/", row["weights"][FIT] > 0),
        (G + "/gmrf_pixels/", True),
    ):
        size = sum(p["pixels"] for k, p in row["paths"].items() if k.startswith(prefix))
        if size != (row["pixels"] if used else 0):
            raise ValueError(f"{c.case_id}: incomplete pixel partition {prefix}")


def records(root, cases, models, receipt):
    for mode, fold in replay.STAGES:
        key = f"{mode}-{fold}"
        source = root / "scores" / (key + ".jsonl.gz")
        part = receipt["parts"][key]
        expected = {c.case_id: c for c in data.select(cases, mode, fold, "validation")}
        if checksum(source) != part["sha256"] or len(expected) != part["cases"]:
            raise ValueError(f"{key}: altered part")
        with gzip.open(source, "rt") as file:
            for line in file:
                row = json.loads(line)
                c = expected.pop(row["case_id"])
                verify_row(
                    row, c, models[fold], ALL if mode == "full" else replay.METHODS
                )
                if mode == "full" and fold == 0:
                    standard_files(root, c, row)
                yield mode, c, row
        if expected:
            raise ValueError(f"Missing scores in {key}")


def scopes(mode, c):
    if mode == "quick":
        yield "quick"
        return
    for fold in ("full", f"fold/{c.fold}", "folds01" if c.fold < 2 else "folds234"):
        for label in subsets(c.dataset, c.mask_kind):
            yield f"{fold}/{label}"
        yield f"{fold}/cell/{c.dataset}/{c.mask_kind}"
        if c.mask_kind == "cutoff":
            yield f"{fold}/cutoff"
            if c.dataset != "stem":
                yield f"{fold}/cutoff_other"


def reduce_rows(rows):
    parts, paths = defaultdict(list), defaultdict(list)
    for mode, c, row in rows:
        names = replay.METHODS if mode == "quick" else ALL
        values = [vector(row["scores"][name]) for name in names]
        seconds = [row["seconds"][n] for n in names]
        for scope in scopes(mode, c):
            parts[scope].append(((c, row["pixels"]), values, seconds))
        for key, path in row["paths"].items():
            paths[mode + "/" + key].append(((c, path["pixels"]), path_values(row, key)))
    summary, sensitivity, omissions = {}, {}, {}
    for scope, entries in parts.items():
        names = replay.METHODS if scope == "quick" else ALL
        subset, values, times = zip(*entries, strict=True)
        matrix = np.asarray(values)
        summary[scope] = aggregate(subset, names, matrix)
        summary[scope]["seconds"] = dict(
            zip(names, np.sum(times, axis=0).tolist(), strict=True)
        )
        label = scope.removeprefix("full/")
        if scope.startswith("full/") and label in SENSITIVITY:
            sensitivity[label], omissions[label] = paired(subset, matrix)
    diagnostics = {}
    for key, entries in paths.items():
        subset, values = zip(*entries, strict=True)
        diagnostics[key] = aggregate(subset, ("method", "axes"), np.asarray(values))
    return {
        "summary": summary,
        "sensitivity": sensitivity,
        "paths": diagnostics,
        "winner": winner(sensitivity),
    }, omissions


def report(args):
    receipt = oof.read(args.root / "scores/receipt.json")
    if (
        receipt["freeze"] != args.freeze
        or "seconds" not in receipt
        or checksum(args.root / "calibration.json") != receipt["calibration"]
        or checksum(score.__file__) != receipt["scorer"]
        or checksum(replay.__file__) != receipt["replay"]
    ):
        raise ValueError("Incomplete or changed scoring run")
    cases = inputs.cases_for(args)
    models = fit.frozen(args.root, cases, args.freeze)
    results, omitted = reduce_rows(records(args.root, cases, models, receipt))
    for mode, key in (
        ("quick", "quick"),
        ("standard", "fold/0/all"),
        ("full", "full/all"),
    ):
        summary = results["summary"][key]
        if (summary["cases"], summary["ids"]) != inputs.IDS[mode]:
            raise ValueError(f"Wrong coverage for {mode}")
    save_json(
        args.root / "omissions.json",
        {"fields": FIELDS, "contrasts": CONTRASTS, "rows": omitted},
    )
    results.update(
        receipt=checksum(args.root / "scores/receipt.json"), freeze=args.freeze
    )
    save_json(args.root / "report.json", results)
    print("Pair rule", results["winner"], checksum(args.root / "report.json"))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--freeze", required=True)
    report(parser.parse_args())
