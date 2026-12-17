"""Issue #107. A pure factor a on the distance sigma, chosen only inside Calibration.

The means stay bit-identical. For validation rotation k only Calibration fold
(k + 1) mod 5 decides on a. Within it each origin group is left out of the
channel-wise distance fit that predicts its own cases (as in #32 and #86).
Three rules choose from PRIMARY: CRPS alone, the team's probabilistic score
against axes from configs/ranking.json, and the old #86 coverage rule.
Validation losses are read only after all choices are fixed.

The run directory and its shared prediction cache are read-only inputs.
"""

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean
from time import perf_counter

import numpy as np

from trustfill import data
from trustfill.adapters import checked_array, make_input
from trustfill.api import DATASETS, MASKS
from trustfill.calibration import Calibrator
from trustfill.metrics import evaluate
from trustfill.report import report
from trustfill.storage import digest, load_prediction, save_json

PRIMARY = (0.75, 0.85, 1.0)
CURVE = (0.7, 0.75, 0.8, 0.85, 0.9, 0.95, 1.0)
FACTORS = tuple(sorted(set(PRIMARY) | set(CURVE)))
IDENTITY = 1.0
SW, REFERENCE = "strongweight_distance", "axes"
RULES = ("crps", "weighted", "coverage")
PROBABILISTIC = (
    "crps",
    "calib_error",
    "coverage_50",
    "coverage_80",
    "coverage_90",
    "coverage_95",
    "unc_err_corr",
)
KINDS = ("constant", "mask", "distance")
CONTROLS = {
    "constant": "strongweight_constant",
    "mask": "strongweight_mask",
    "distance": SW,
}
RANKING = Path(__file__).resolve().parents[1] / "configs/ranking.json"


def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def name(a):
    return f"a={a:.2f}"


def scaled(sigma, a):
    """Apply one frozen factor at payload precision. a = 1 returns the input."""
    if a == IDENTITY:
        return sigma
    return (a * np.asarray(sigma, dtype=np.float64)).astype(np.float32)


def point_metrics(truth, holdout, mean_, sigma):
    """evaluate on H plus the reference extrema, without a 2D SSIM map.

    Data range, Float32 conversion, sigma floor and all probabilistic
    formulas stay those of trustfill.metrics. Only SSIM is skipped.
    """
    target = np.r_[truth[holdout], np.nanmin(truth), np.nanmax(truth)][None, :]
    selected = np.ones_like(target, dtype=bool)
    selected[0, -2:] = False
    mu = np.zeros_like(target, dtype=np.float32)
    mu[selected] = mean_[holdout]
    sd = np.zeros_like(mu)
    sd[selected] = sigma[holdout]
    m = evaluate(target, selected, mu, sd)
    return {key: m[key] for key in PROBABILISTIC}


def factor_metrics(truth, holdout, mean_, sigma, factors=FACTORS):
    return {
        a: point_metrics(truth, holdout, mean_, scaled(sigma, a)) for a in factors
    }


def variant(row, a, metrics):
    """Copy a full SW row and replace only the sigma-dependent metrics."""
    out = dict(row, method=name(a), **metrics)
    out["coverage_90_gap"] = abs(out["coverage_90"] - 0.9)
    return out


# --- selection rules on inner Calibration summaries -------------------------


def choose_crps(summary, grid=PRIMARY):
    return min(grid, key=lambda a: (summary[a]["crps"], abs(a - 1), a))


def choose_weighted(summary, grid=PRIMARY):
    return min(grid, key=lambda a: (-summary[a]["score"], abs(a - 1), a))


def choose_coverage(summary, grid=PRIMARY):
    """#86: neither the overall nor the cutoff 90 % gap may grow vs a = 1."""
    base = summary[IDENTITY]
    admitted = [
        a
        for a in grid
        if all(
            abs(summary[a][key] - 0.9) <= abs(base[key] - 0.9)
            for key in ("coverage_90", "cutoff_90")
        )
    ]
    limit = 1.001 * min(summary[a]["crps"] for a in admitted)
    return min(
        (a for a in admitted if summary[a]["crps"] <= limit),
        key=lambda a: (abs(a - 1), a),
    )


CHOOSE = {"crps": choose_crps, "weighted": choose_weighted, "coverage": choose_coverage}


# --- project aggregation and ranking ------------------------------------------


def ranked_groups(rows, config, directory):
    """Run trustfill.report and return its 5x6 group rows per method."""
    report(rows, config, directory)
    groups = defaultdict(dict)
    with (directory / "groups.csv").open(encoding="utf-8") as stream:
        for row in csv.DictReader(stream):
            groups[row["method"]][row["dataset"], row["mask_kind"]] = row
    return groups


def _number(value):
    return None if value in (None, "", "NA") else float(value)


def summarize(cells, datasets=DATASETS, masks=MASKS):
    """Equal cell means over the scored cells of one method, as trustfill.report."""
    chosen = [
        row
        for (dataset, kind), row in cells.items()
        if dataset in datasets and kind in masks and _number(row["nrmse"]) is not None
    ]
    out = {"cells": len(chosen)}
    for key in (*PROBABILISTIC, "nrmse"):
        values = [_number(row[key]) for row in chosen]
        out[key] = mean(values) if chosen else None
    scores = [_number(row["probabilistic_score"]) for row in chosen]
    complete = all(row["probabilistic_status"] == "complete" for row in chosen)
    out["score"] = mean(scores) if chosen and complete else None
    return out


def scopes(cells):
    no_stem = tuple(d for d in DATASETS if d != "stem")
    return {
        "all": summarize(cells),
        "cutoff": summarize(cells, masks=("cutoff",)),
        "no_stem": summarize(cells, datasets=no_stem),
        "no_stem_cutoff": summarize(cells, datasets=no_stem, masks=("cutoff",)),
    }


# --- read-only access to one trustfill run -----------------------------------


class Run:
    def __init__(self, root, run, source):
        self.root, self.folder = Path(root), Path(root) / run
        self.identity = load_json(self.folder / "run.json")
        self.mode = self.identity["config"]["mode"]
        self.seed = self.identity["config"]["seed"]
        manifest, self.cases = data.load(Path(source), self.root / "dataset")
        if manifest != self.identity["manifest"]:
            raise ValueError("dataset manifest differs from the run")

    def cache(self, method):
        """Same key as trustfill.runner for a training-free method."""
        config = self.identity["config"]["methods"][method]
        if "train" in config or "checkpoint" in config:
            raise ValueError("only training-free methods share one cache")
        key = digest(
            [
                self.identity["manifest"],
                self.identity["software"],
                self.identity["models"][method],
                {k: v for k, v in config.items() if k != "calibration"},
                self.seed,
                "",
            ]
        )
        return self.root / "cache" / key

    def raw(self, method, case):
        return load_prediction(self.cache(method) / f"{case.case_id}.npz")[0]

    def saved(self, method, fold, case):
        path = self.folder / method / str(fold) / f"{case.case_id}.npz"
        with np.load(path, allow_pickle=False) as z:
            return z["mean"], z["std"], json.loads(str(z["row"]))

    def has(self, method, fold, case):
        return (self.folder / method / str(fold) / f"{case.case_id}.npz").exists()

    def input(self, case):
        return make_input(case, {}, self.seed)


def sigma(cal, x, p):
    return checked_array(cal.predict(x, p), x, "std", sigma=True)


# --- inner selection ----------------------------------------------------------


def inner_rows(run, mode, fold):
    """Left-out-origin rows for axes (constant) and SW (distance x a)."""
    cases = data.select(run.cases, mode, fold, "calibration")
    groups = defaultdict(set)
    for c in cases:
        groups[c.dataset].add(c.group_id)
    fits = {
        (channel, g): {SW: Calibrator("distance"), REFERENCE: Calibrator("constant")}
        for channel, origins in groups.items()
        if len(origins) >= 2
        for g in origins
    }
    channels = {channel for channel, _ in fits}
    for c in cases:
        if c.dataset not in channels:
            continue
        x = run.input(c)
        p = {m: run.raw(m, c) for m in (SW, REFERENCE)}
        for g in groups[c.dataset] - {c.group_id}:
            for m, cal in fits[c.dataset, g].items():
                cal.update(x, p[m], c.truth, c.holdout, c.image_id, c.group_id)
    rows = []
    for c in cases:
        if c.dataset not in channels:
            continue
        x = run.input(c)
        base = dict(
            case_id=c.case_id,
            dataset=c.dataset,
            image_id=c.image_id,
            mask_kind=c.mask_kind,
            replicate=c.replicate,
            fold=fold,
            mode=mode,
            status="ok",
        )
        for m in (SW, REFERENCE):
            p = run.raw(m, c)
            sd = sigma(fits[c.dataset, c.group_id][m], x, p)
            row = dict(base, method=m, **evaluate(c.truth, c.holdout, p.mean, sd))
            if m == REFERENCE:
                rows.append(row)
                continue
            for a, metrics in factor_metrics(c.truth, c.holdout, p.mean, sd).items():
                rows.append(variant(row, a, metrics))
    skipped = sorted({c.dataset for c in cases} - channels)
    return rows, skipped


def select_fold(run, mode, fold, config, out):
    rows, skipped = inner_rows(run, mode, fold)
    groups = ranked_groups(rows, config, out / "inner" / str(fold))
    summary = {}
    for a in FACTORS:
        s = scopes(groups[name(a)])
        summary[a] = dict(
            crps=s["all"]["crps"],
            calib_error=s["all"]["calib_error"],
            coverage_50=s["all"]["coverage_50"],
            coverage_90=s["all"]["coverage_90"],
            cutoff_90=s["cutoff"]["coverage_90"],
            score=s["all"]["score"],
            cells=s["all"]["cells"],
        )
    choices = {rule: CHOOSE[rule](summary) for rule in RULES}
    curve = {rule: CHOOSE[rule](summary, CURVE) for rule in RULES}
    return dict(
        calibration_fold=(fold + 1) % data.FOLDS,
        inner_cases=sum(r["method"] == REFERENCE for r in rows),
        skipped=skipped,
        choices=choices,
        curve_choices=curve,
        summary={name(a): v for a, v in summary.items()},
    )


# --- outer Validation ---------------------------------------------------------


def identity(c, fold, mode):
    return dict(
        case_id=c.case_id,
        group_id=c.group_id,
        dataset=c.dataset,
        image_id=c.image_id,
        mask_kind=c.mask_kind,
        replicate=c.replicate,
        fold=fold,
        mode=mode,
        status="ok",
    )


def available(run, fold):
    """A rotation is usable once its Calibration and Validation means are cached."""
    roles = {r: data.select(run.cases, run.mode, fold, r) for r in ("calibration", "validation")}
    cached = all(
        (run.cache(m) / f"{c.case_id}.npz").exists()
        for m in (SW, REFERENCE)
        for cases in roles.values()
        for c in cases
    )
    return cached and all(run.has(REFERENCE, fold, c) for c in roles["validation"])


def outer(run, choices, config, out, folds):
    """Score every factor and rule on Validation with the runner's own calibration.

    The calibrators are refitted on the whole Calibration fold exactly as
    trustfill.runner does. Wherever the run already archived a Validation
    case, mean and sigma must match it byte for byte.
    """
    rows, checked = [], 0
    for k in folds:
        fits = {kind: Calibrator(kind) for kind in KINDS}
        for c in data.select(run.cases, run.mode, k, "calibration"):
            x, p = run.input(c), run.raw(SW, c)
            for cal in fits.values():
                cal.update(x, p, c.truth, c.holdout, c.image_id, c.group_id)
        for c in data.select(run.cases, run.mode, k, "validation"):
            x, p = run.input(c), run.raw(SW, c)
            rows.append(run.saved(REFERENCE, k, c)[2])
            sds = {kind: sigma(cal, x, p) for kind, cal in fits.items()}
            sd = sds["distance"]
            for kind, method in CONTROLS.items():
                if run.has(method, k, c):
                    mu, saved, _ = run.saved(method, k, c)
                    if (
                        mu.tobytes() != p.mean.tobytes()
                        or saved.tobytes() != sds[kind].tobytes()
                    ):
                        raise ValueError(f"{method}: archive mismatch {c.case_id}")
                    checked += 1
            row = dict(identity(c, k, run.mode), method=SW)
            row.update(evaluate(c.truth, c.holdout, p.mean, sd))
            for kind in ("constant", "mask"):
                metrics = point_metrics(c.truth, c.holdout, p.mean, sds[kind])
                rows.append(dict(variant(row, 1.0, metrics), method=CONTROLS[kind]))
            scores = factor_metrics(c.truth, c.holdout, p.mean, sd)
            if any(scores[IDENTITY][key] != row[key] for key in PROBABILISTIC):
                raise ValueError("a = 1 must reproduce the distance metrics")
            for a, metrics in scores.items():
                rows.append(variant(row, a, metrics))
            for rule in RULES:
                a = choices[str(k)]["choices"][rule]
                rows.append(dict(variant(row, a, scores[a]), method=f"rule={rule}"))
    groups = ranked_groups(rows, config, out / "outer")
    methods = [
        REFERENCE,
        CONTROLS["constant"],
        CONTROLS["mask"],
        *map(name, FACTORS),
        *(f"rule={r}" for r in RULES),
    ]
    return dict(
        folds=list(folds),
        sw_cases=sum(r["method"] == name(IDENTITY) for r in rows),
        archive_checks=checked,
        table={m: scopes(groups[m]) for m in methods},
        cells={
            m: {f"{d}/{kk}": _number(v["crps"]) for (d, kk), v in groups[m].items()}
            for m in (name(0.75), name(0.85), name(IDENTITY))
        },
    )


# --- KPFM: pooled Calibration, leave one KPFM group out -----------------------


def kpfm(run):
    """All KPFM cases (every one is Calibration in some rotation), raw SW means."""
    cases = [c for c in run.cases if c.dataset == "kpfm"]
    if run.mode == "quick":  # development only: whatever the shared cache holds
        cases = [c for c in cases if (run.cache(SW) / f"{c.case_id}.npz").exists()]
    origins = sorted({c.group_id for c in cases})
    fits = {g: {k: Calibrator(k) for k in KINDS} for g in origins}
    for c in cases:
        x, p = run.input(c), run.raw(SW, c)
        for g in origins:
            if g != c.group_id:
                for cal in fits[g].values():
                    cal.update(x, p, c.truth, c.holdout, c.image_id, c.group_id)
    rows = []
    for c in cases:
        x, p = run.input(c), run.raw(SW, c)
        for k, cal in fits[c.group_id].items():
            m = point_metrics(c.truth, c.holdout, p.mean, sigma(cal, x, p))
            rows.append(dict(m, kind=k, group=c.group_id, image=c.image_id, mask=c.mask_kind))
    return dict(cases=len(cases), groups=origins, **kpfm_table(rows))


def _cell_mean(rows, key):
    """Replicates -> images -> mask cells, then equal cells."""
    images = defaultdict(list)
    for r in rows:
        images[r["mask"], r["image"]].append(r[key])
    cells = defaultdict(list)
    for (mask, _), values in images.items():
        cells[mask].append(mean(values))
    return mean(mean(v) for v in cells.values())


def kpfm_table(rows):
    keys = ("crps", "coverage_90", "calib_error")
    overall = {
        k: {key: _cell_mean([r for r in rows if r["kind"] == k], key) for key in keys}
        for k in KINDS
    }
    by_group = {
        g: {
            k: {
                key: _cell_mean(
                    [r for r in rows if r["kind"] == k and r["group"] == g], key
                )
                for key in keys
            }
            for k in KINDS
        }
        for g in sorted({r["group"] for r in rows})
    }
    cutoff = {
        k: {
            key: _cell_mean(
                [r for r in rows if r["kind"] == k and r["mask"] == "cutoff"], key
            )
            for key in keys
        }
        for k in KINDS
    }
    return dict(overall=overall, cutoff=cutoff, by_group=by_group)


# --- command line ---------------------------------------------------------------


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--run", required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument(
        "--part", choices=("select", "outer", "kpfm", "all"), default="all"
    )
    parser.add_argument("--folds", type=int, nargs="*", help="default: all usable")
    args = parser.parse_args(argv)
    out = args.out.resolve()
    if out.is_relative_to(args.root.resolve()):
        raise ValueError("write outside the read-only run root")
    out.mkdir(parents=True, exist_ok=True)
    config = load_json(RANKING)
    start = perf_counter()
    run = Run(args.root, args.run, args.source)
    folds = args.folds
    if folds is None:
        folds = [k for k in run.identity["folds"] if available(run, k)]
    print("folds", folds, flush=True)
    keys = [str(k) for k in folds]
    if args.part in ("select", "all"):
        path = out / "choices.json"
        choices = load_json(path) if path.exists() else {}
        for k in keys:
            choices[k] = select_fold(run, run.mode, int(k), config, out)
            print(k, choices[k]["choices"], choices[k]["curve_choices"], flush=True)
            save_json(path, choices)
    if args.part in ("outer", "all"):
        choices = load_json(out / "choices.json")
        save_json(out / "outer.json", outer(run, choices, config, out, folds))
        print("outer done", flush=True)
    if args.part in ("kpfm", "all"):
        save_json(out / "kpfm.json", kpfm(run))
        print("kpfm done", flush=True)
    print(f"elapsed {perf_counter() - start:.0f} s", flush=True)


if __name__ == "__main__":
    main()
