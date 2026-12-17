"""Select one global rule on Train 0 only, then diagnose the inner rankings."""

import argparse
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from itertools import product
from pathlib import Path

import numpy as np
from scipy.ndimage import distance_transform_edt
from scipy.stats import kendalltau

from examples import equal, selfweight, strongweight
from research import lookup_oof as oof
from research import strongweight_oof as bank
from research.lookup_fit import id_hash
from research.nlm_paths import _aggregate
from research.selfweight_train import CHECKS, RIDGES, SEED
from trustfill import data
from trustfill.adapters import make_input
from trustfill.storage import checksum, digest, save_json

GRID = tuple(product(strongweight.PANELS, CHECKS, RIDGES))
SUPERSET = 4


def choose(grid):
    """The 0.1% window is relative to the global minimum, never transitive."""
    if not grid or not all(np.isfinite(g["nrmse"]) and g["nrmse"] >= 0 for g in grid):
        raise ValueError("Expected finite nonnegative Train losses")
    limit = min(row["nrmse"] for row in grid) * 1.001
    return min(
        (row for row in grid if row["nrmse"] <= limit),
        key=lambda r: (
            len(strongweight.PANELS[r["panel"]]),
            r["checks"],
            r["nrmse"],
            r["panel"],
            r["ridge"],
        ),
    )


def gram_for(grams, indices, checks):
    """Subsets share identical inner masks and member predictions."""
    if not len(grams):
        return np.zeros((len(indices), len(indices)))
    return np.mean(grams[:checks], axis=0)[np.ix_(indices, indices)]


def probe_case(case, members):
    x = make_input(case, {}, SEED)
    grams, checks = selfweight.probe(members, x, max(CHECKS))
    result = {
        "names": list(members),
        "grams": [m.tolist() for m in grams],
        "checks": checks,
    }
    if case.mask_kind == "cutoff":
        # Distance to a still measured pixel, accounting also for original gaps.
        result["inner_px"] = [
            float(distance_transform_edt(x.mask | inner)[inner].mean())
            for inner in selfweight.inner_masks(x, max(CHECKS))
        ]
    return result


def score_case(root, case, members, record):
    """Only this Train evaluator joins the inner statistics to the errors on H."""
    h = case.holdout
    names = record["names"]
    means = np.stack([bank.load_mean(root, members[n])[h] for n in names]).astype(float)
    span = np.ptp(case.truth[np.isfinite(case.truth)].astype(float)) or 1.0
    target = case.truth[h].astype(float)
    losses = []
    for panel in strongweight.PANELS:
        subset = strongweight.candidates(panel, case.dataset == "stem")
        idx = [names.index(n) for n in subset]
        for checks in CHECKS:
            gram = gram_for(record["grams"], idx, checks)
            for ridge in RIDGES:
                w = selfweight.weights(gram, "mix", ridge)
                # Same ordered float64 sum and final float32 cast as the adapter.
                mean = sum(v * means[j] for j, v in zip(idx, w, strict=True))
                error = (mean.astype(np.float32) - target) / span
                losses.append(float(np.sqrt(np.mean(error**2))))
    record["outer"] = {"all": [members[n]["nrmse"] for n in names]}
    if case.mask_kind == "cutoff":
        depth = distance_transform_edt(make_input(case, {}, SEED).mask)[h]
        record["outer_px"] = float(depth.mean())
        for part, selected in {
            "1-8": depth <= 8,
            "9-32": (depth > 8) & (depth <= 32),
            ">32": depth > 32,
        }.items():
            if selected.any():
                errors = (means[:, selected] - target[selected]) / span
                record["outer"][part] = np.sqrt(np.mean(errors**2, axis=1)).tolist()
    return losses


def ranking(gram, outer, harmonic):
    """Count ties on H as wins for any minimizer. Hard ties use sorted names."""
    inner = gram.diagonal()
    hard = int(np.argmin(inner))
    tau = (
        kendalltau(inner, outer).statistic if np.ptp(inner) and np.ptp(outer) else None
    )
    best = min(outer)
    return {
        "hit": float(outer[hard] == best),
        "harmonic_hit": float(outer[harmonic] == best),
        "hard_minus_harmonic": float(outer[hard] - outer[harmonic]),
        "regret": float(outer[hard] - best),
        "tau_b": tau,
    }


def diagnose(rows, selected):
    grouped = defaultdict(lambda: defaultdict(list))
    for case, record in rows:
        names = list(strongweight.candidates(selected["panel"], case.dataset == "stem"))
        idx = [record["names"].index(n) for n in names]
        k = selected["checks"]
        gram = gram_for(record["grams"], idx, k)
        for part, outer in record["outer"].items():
            key = case.mask_kind if part == "all" else f"cutoff/{part}"
            metrics = ranking(gram, np.asarray(outer)[idx], names.index("harmonic"))
            if key == "cutoff" and record["inner_px"]:
                inner_px = np.mean(record["inner_px"][:k])
                metrics.update(
                    inner_px=inner_px,
                    outer_px=record["outer_px"],
                    inner_closer=float(inner_px < record["outer_px"]),
                )
            for metric, value in metrics.items():
                if value is not None:
                    grouped[key][metric].append((case, 0, [value]))
    return {
        kind: {
            metric: {"cases": len(items), "value": _aggregate(items)[3]}
            for metric, items in fields.items()
        }
        for kind, fields in grouped.items()
    }


def select(root, cases, threads):
    train = list(bank.inner_rows(root, cases, "standard", 0))
    if not train or {c.case_id for c, _ in train} != {
        c.case_id for c in data.select(cases, "standard", 0, "train")
    }:
        raise ValueError("Incomplete Train 0")
    panels = {
        stem: equal.load_candidates(strongweight.candidates(SUPERSET, stem))
        for stem in (False, True)
    }
    index = bank.read_index(root)
    if index["seed"] != SEED or any(
        member.params != index["catalog"][n]["method"].get("params", {})
        for n, member in panels[True].items()
    ):
        raise ValueError("Inner parameters differ from frozen bank")
    # Keep compact sufficient statistics for resuming the expensive inner calls.
    key = digest(
        [
            index["manifest"],
            index["seed"],
            bank.CATALOG_SHA256,
            [
                checksum(p)
                for p in (
                    selfweight.__file__,
                    equal.__file__,
                    strongweight.__file__,
                    __file__,
                )
            ],
        ]
    )
    directory = root / "strongweight" / "probes" / key

    def process(item):
        case, members = item
        file = directory / f"{case.case_id}.json"
        panel = panels[case.dataset == "stem"]
        if file.exists():
            record = oof.read(file)
            if record["names"] != list(panel) or record["case_id"] != case.case_id:
                raise ValueError("Mismatched inner probe")
        else:
            record = dict(probe_case(case, panel), case_id=case.case_id)
            save_json(file, record)
        return case, record, score_case(root, case, members, record)

    scores, records = [], []
    with ThreadPoolExecutor(max_workers=threads) as pool:
        for i, (case, record, losses) in enumerate(pool.map(process, train), 1):
            scores.append((case, int(case.holdout.sum()), losses))
            records.append((case, record))
            if i % 100 == 0 or i == len(train):
                print(f"Train {i}/{len(train)}", flush=True)
    groups, count, _, *losses = _aggregate(scores)
    grid = [
        {"panel": panel, "checks": k, "ridge": r, "nrmse": loss}
        for (panel, k, r), loss in zip(GRID, losses, strict=True)
    ]
    selected = choose(grid)
    result = {
        "manifest": index["manifest"],
        "seed": SEED,
        "probe_id": key,
        "groups": groups,
        "cases": count,
        "images": len({c.image_id for c, _ in train}),
        "train_folds": sorted({c.fold for c, _ in train}),
        "train_ids_sha256": id_hash(c.case_id for c, _ in train),
        "grid": grid,
        "selected": selected,
        "diagnostics": diagnose(records, selected),
        "incomplete_checks": sum(len(r["grams"]) < max(CHECKS) for _, r in records),
    }
    save_json(root / "strongweight" / "selection.json", result)
    print("Selected", selected, flush=True)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--threads", type=int, choices=range(1, 4), default=1)
    args = parser.parse_args()
    select(args.root, oof.dataset(args.source, args.root), args.threads)
