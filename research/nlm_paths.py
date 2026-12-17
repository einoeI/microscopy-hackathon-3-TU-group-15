"""Re-score saved NLM and axes on the same held-out pixels for each route."""

import argparse
import csv
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

from trustfill import data
from trustfill.metrics import evaluate
from trustfill.runner import split


def _routes(case, metadata):
    """Only the offline evaluator can distinguish H from the original mask."""
    missing = np.isnan(case.truth) | case.holdout
    packed = bytes.fromhex(metadata["fallback_packbits_hex"])
    bits = np.unpackbits(np.frombuffer(packed, np.uint8), count=missing.size)
    fallback = bits.reshape(missing.shape).astype(bool)
    if (
        np.any(fallback & ~missing)
        or fallback.sum() != metadata["fallback_pixels"]
        or missing.sum() - fallback.sum() != metadata["nlm_pixels"]
    ):
        raise ValueError(f"Inconsistent route mask for {case.case_id}")
    on_axes = case.holdout & fallback
    yield "nlm", case.holdout & ~fallback
    yield "fallback", on_axes
    if case.mask_kind == "cutoff":
        yield "fallback_cutoff_median", on_axes
    else:
        row = (~missing).any(axis=1, keepdims=True)
        col = (~missing).any(axis=0, keepdims=True)
        yield "fallback_both_axes", on_axes & row & col
        yield "fallback_one_axis", on_axes & (row ^ col)
        yield "fallback_no_axis_median", on_axes & ~row & ~col


def _score(case, paths):
    if paths.keys() != {"axes", "nlm"}:
        raise ValueError(f"Incomplete pair for {case.case_id}")
    arrays, saved = {}, {}
    for method in ("axes", "nlm"):
        with np.load(paths[method], allow_pickle=False) as archive:
            row = json.loads(str(archive["row"]))
            if (row["case_id"], row["method"], row["fold"]) != (
                case.case_id,
                method,
                0,
            ):
                raise ValueError(f"Unpaired prediction for {case.case_id}")
            saved[method] = row
            arrays[method] = archive["mean"], archive["std"]
            if method == "nlm":
                metadata = json.loads(str(archive["metadata"]))
    routes = dict(_routes(case, metadata))
    if not routes["nlm"].any():
        category = "case_fallback_only"
    elif not routes["fallback"].any():
        category = "case_nlm_only"
    else:
        category = "case_mixed"
    scores = [saved[name][key] for key in ("nrmse", "crps") for name in ("nlm", "axes")]
    yield category, int(case.holdout.sum()), scores

    for route, selected in routes.items():
        if not selected.any():
            continue
        if route == "fallback" and not np.array_equal(
            arrays["axes"][0][selected], arrays["nlm"][0][selected]
        ):
            raise ValueError(f"Fallback differs from axes for {case.case_id}")
        metrics = [
            evaluate(case.truth, selected, *arrays[name]) for name in ("nlm", "axes")
        ]
        scores = [m[key] for key in ("nrmse", "crps") for m in metrics]
        yield route, int(selected.sum()), scores


def _aggregate(rows):
    """Average available repetitions per image, then images per group, then groups."""
    images = defaultdict(list)
    for case, _, scores in rows:
        images[case.dataset, case.mask_kind, case.image_id].append(scores)
    groups = defaultdict(list)
    for (dataset, mask, _), scores in images.items():
        groups[dataset, mask].append(np.mean(scores, axis=0))
    means = np.mean([np.mean(values, axis=0) for values in groups.values()], axis=0)
    return len(groups), len(rows), sum(n for _, n, _ in rows), *means


def report(run):
    info = json.loads((run / "run.json").read_text())
    manifest, cases = data.load(Path(info["source"]), run.parent / "dataset")
    if manifest != info["manifest"] or info["folds"] != [0]:
        raise ValueError("Expected the matching Quick or Standard dataset")
    validation = split(cases, info["config"], 0)["validation"]
    pairs = {case.case_id: {} for case in validation}
    for row in json.loads((run / "results.json").read_text()):
        name = row["method"]
        if name in ("nlm", "axes"):
            pair = pairs[row["case_id"]]
            if name in pair or row["status"] != "ok" or row["fold"] != 0:
                raise ValueError(f"Invalid pair for {row['case_id']}")
            pair[name] = row["prediction"]
    summary = defaultdict(list)
    for case in validation:
        for route, count, scores in _score(case, pairs[case.case_id]):
            for scope in ("all", case.mask_kind):
                summary[scope, route].append((case, count, scores))
    writer = csv.writer(sys.stdout)
    writer.writerow(
        [
            "mask",
            "route",
            "groups",
            "cases",
            "pixels",
            "nlm_nrmse",
            "axes_nrmse",
            "nlm_crps",
            "axes_crps",
        ]
    )
    for key, rows in sorted(summary.items()):
        writer.writerow([*key, *_aggregate(rows)])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    report(parser.parse_args().run)
