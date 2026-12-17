"""Aggregate the single #86 comparison. Never fit a model or rescore an image."""

from collections import Counter, defaultdict

import numpy as np

from research import finalists_report as audit
from research import lookup_oof as oof
from research import spreadcal as sc
from research.fixedweight_fit import case_weights
from research.lookup_fit import id_hash
from research.spreadcal_evaluate import FIELDS, PAIRED, SW
from research.spreadcal_source import CASE_IDS, Archive, arguments
from trustfill import data, report
from trustfill.storage import checksum, digest, save_json

CONTRASTS = (
    ("A", "factor"),
    ("B", "factor"),
    ("A", "distance"),
    ("B", "distance"),
    ("A", "permuted"),
    ("A", "B"),
    ("factor", "distance"),
    ("distance", "mask"),
    ("mask", "constant"),
    ("distance", "axes"),
)


def paired(rows):
    """One deletion per origin, jointly across channels, always at frozen parameters."""
    result = {}
    for scope in ("all", "without_stem"):
        subset = [(c, r) for c, r in rows if scope == "all" or c.dataset != "stem"]
        groups = sorted({c.group_id for c, _ in subset})
        diffs = np.array(
            [
                [
                    r["scores"][left]["crps"] - r["scores"][right]["crps"]
                    for left, right in CONTRASTS
                ]
                for _, r in subset
            ]
        )
        delta = case_weights(subset) @ diffs
        omitted = []
        for g in groups:
            keep = [i for i, (c, _) in enumerate(subset) if c.group_id != g]
            remaining = [subset[i] for i in keep]
            if len({(c.dataset, c.mask_kind) for c, _ in remaining}) != (
                30 if scope == "all" else 24
            ):
                raise ValueError(f"Omitting {g} would remove a cell")
            omitted.append(case_weights(remaining) @ diffs[keep])
        result[scope] = {}
        for (left, right), diff, values in zip(
            CONTRASTS, delta, np.array(omitted).T, strict=True
        ):
            result[scope][f"{left}-{right}"] = {
                "delta": diff,
                "min": values.min(),
                "max": values.max(),
                "width": np.ptp(values),
                "groups": len(values),
                "omitted": dict(zip(groups, values, strict=True)),
            }
    return result


def decide(summaries, comparisons):
    details = {}
    for key in ("A", "B"):
        stable = {}
        for scope in ("all", "without_stem"):
            for ref in ("factor", "distance"):
                pair = comparisons[scope][f"{key}-{ref}"]
                stable[f"{scope}/{ref}"] = bool(
                    pair["delta"] < -pair["width"] and pair["max"] < 0
                )
        covered = {}
        for scope in ("all", "mask/cutoff"):
            metrics = summaries[f"all/{scope}"]
            covered[scope] = abs(metrics[key]["coverage_90"] - 0.9) <= abs(
                metrics["distance"]["coverage_90"] - 0.9
            )
        details[key] = {
            "stable": stable,
            "coverage": covered,
            "eligible": all(stable.values()) and all(covered.values()),
        }
    eligible = [key for key in ("B", "A") if details[key]["eligible"]]
    return {
        "details": details,
        "proposal": min(
            eligible, key=lambda key: summaries["all/all"][key]["crps"], default=None
        ),
    }


def summarize_path(rows):
    """Re-average only represented repeats, images and cells. Keep undefined r as NA."""
    cells = defaultdict(list)
    for c, _, scores in rows:
        cells[c.dataset, c.mask_kind].append((c.image_id, scores))
    result = {
        "cases": len(rows),
        "cells": len(cells),
        "pixels": sum(count for _, count, _ in rows),
    }
    for label in PAIRED:
        means = []
        for cell in cells.values():
            images = report._image_fields(
                [dict(s[label], image_id=i) for i, s in cell], FIELDS
            )
            means.append(report._aggregate(images.values(), FIELDS))
        result[label] = report._aggregate(means, FIELDS)
    return result


def matched_paths(rows):
    buckets = defaultdict(list)
    for c, row in rows:
        tags = [tag for part in row["paths"] for tag in part["tags"]]
        if len(tags) != len(set(tags)):
            raise ValueError(f"Duplicate path in {c.case_id}")
        complete = sum(tag.startswith("depth/") for tag in tags) == 5
        support = 0
        for part in row["paths"]:
            item = (c, part["pixels"], part.get("scores", row["scores"]))
            for tag in part["tags"]:
                buckets[tag].append(item)
                if tag in {"support/distance", "support/fallback"}:
                    support += part["pixels"]
                if complete and tag.startswith("depth/"):
                    buckets["matched/" + tag].append(item)
                if "A/spread" in tags and tag.startswith(("weight/", "support/")):
                    buckets["spread/" + tag].append(item)
        if support != int(c.holdout.sum()):
            raise ValueError(f"Unpaired distance paths on {c.case_id}")
        buckets[f"cell/{c.dataset}/{c.mask_kind}"].append((c, support, row["scores"]))
    return {key: summarize_path(values) for key, values in buckets.items()}


def load_rows(folder, cases, mode, choices):
    """Bind all result pairs to their expected cases and check the retained Standard."""
    rows = []
    for c in cases:
        row = oof.read(folder / mode / f"{c.case_id}.json")
        scores, sig = row["scores"], row["signatures"]
        if (
            row["case_id"] != c.case_id
            or any(
                sig[k][0] != sig["constant"][0]
                or scores[k]["nrmse"] != scores["constant"]["nrmse"]
                for k in SW
            )
            or ("fourier" in scores) != (c.dataset == "stem")
        ):
            raise ValueError(f"Unmatched predictions for {c.case_id}")
        choice = choices["quick" if mode == "quick" else str(c.fold)]
        for label in (*sc.VARIANTS, "permuted"):
            pair = choice["pairs"]["A" if label == "permuted" else label]
            if tuple(pair) == sc.IDENTITY and sig[label] != sig["distance"]:
                raise ValueError(f"Identity failed on {c.case_id}")
        if (
            mode == "full"
            and c.fold == 0
            and row["standard"] != checksum(folder / "standard" / f"{c.case_id}.npz")
        ):
            raise ValueError(f"Changed Standard file for {c.case_id}")
        rows.append((c, row))
    if id_hash(c.case_id for c, _ in rows) != CASE_IDS[mode]:
        raise ValueError(f"Incomplete {mode} coverage")
    return rows


def aggregate(rows):
    entries = [
        dict(
            scores,
            method=label,
            dataset=c.dataset,
            mask_kind=c.mask_kind,
            image_id=c.image_id,
            fold=c.fold,
        )
        for c, row in rows
        for label, scores in row["scores"].items()
    ]
    return audit.summaries(entries)


def contributions(rows):
    """Split the Full delta without reweighting rare paths as whole cells."""
    result = defaultdict(Counter)
    for (_, row), weight in zip(rows, case_weights(rows), strict=True):
        zero = len(row["zero"])
        path = "all_active" if not zero else "some_zero"
        if row["members"] - zero == 1:
            path = "one_active"
        part = result[path]
        part["cases"] += 1
        for key in ("A", "B"):
            part[key + "_changed"] += (
                row["signatures"][key] != row["signatures"]["distance"]
            )
            part[key + "_delta"] += weight * (
                row["scores"][key]["crps"] - row["scores"]["distance"]["crps"]
            )
    return result


def costs(rows, choices, quick=False):
    totals = Counter()
    for c, row in rows:
        decision = choices["quick" if quick else str(c.fold)]
        totals.update(row["inference_s"])
        totals["potential"] += row["members"]
        totals["zeros"] += len(row["zero"])
        totals["A_extra"] += len(row["zero"]) if decision["pairs"]["A"][1] else 0
        if quick:
            totals.update(row["timing"])
    return dict(totals, B_extra=0)


def summarize(archive, root):
    folder = root / "comparison"
    record = oof.read(folder / "run.json")
    choices = sc.locked(root / record["choice"], archive.checked(root))
    if record["inputs"] != archive.inputs:
        raise ValueError("Different source inventory")
    quick = load_rows(
        folder, data.select(archive.cases, "quick", 0, "validation"), "quick", choices
    )
    full = load_rows(folder, archive.cases, "full", choices)
    standard = [(c, r) for c, r in full if c.fold == 0]
    if id_hash(c.case_id for c, _ in standard) != CASE_IDS["standard"]:
        raise ValueError("Incomplete Standard")
    summary = aggregate(full)
    summary["all/cutoff_without_stem"] = aggregate(
        [(c, row) for c, row in full if c.mask_kind == "cutoff" and c.dataset != "stem"]
    )["all/all"]
    comparisons = paired(full)
    result = {
        "selection": record["choice"],
        "quick": aggregate(quick)["all/all"],
        "summary": summary,
        "paths": matched_paths(full),
        "paired": comparisons,
        "contributions": contributions(full),
        "decision": decide(summary, comparisons),
        "mean_sha256": {
            key: digest({c.case_id: r["signatures"][key][0] for c, r in full})
            for key in PAIRED
        },
        "costs": {
            "quick": costs(quick, choices, True),
            "standard": costs(standard, choices),
            "full": costs(full, choices),
        },
    }
    save_json(folder / "summary.json", result)
    print(result["decision"], flush=True)


if __name__ == "__main__":
    args = arguments(__doc__).parse_args()
    summarize(Archive(args.source, args.root, args.bank), args.root)
