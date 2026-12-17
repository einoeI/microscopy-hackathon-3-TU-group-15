"""Issue #105. Deeper sigma for scan cutoffs only. Means stay bit-identical.

`distance` gives every cutoff pixel at least 32 px from a measurement one
shared relative RMSE. Two variants refine only that deepest class for the mask
kind `cutoff`. All other mask kinds and all pixels below 32 px keep exactly the
`distance` sigma.

* `edges` splits the deepest class at 48, 64 and 96 px. A new class needs at
  least two calibration groups. Otherwise it keeps the 32 px class, which
  itself follows the usual fallback.
* `power` sets rel(d) = rel_32 (d / 32) ** alpha for d >= 32. The calibrator
  chooses alpha from a small grid by the Gaussian likelihood of its own
  Calibration errors, pooled over channels with equal weight. rel_32 then
  matches the mean square of the scaled errors per channel. alpha = 0 is
  `distance`.

The command line evaluates the variants post hoc on a finished Full run. It
reads only the raw prediction cache, never writes into the run directory and
chooses per rotation with the #32 rule inside Calibration: leave one whole
origin group out per channel, minimise the mean CRPS over the supported cells,
prefer the simpler variant within 0.1 %.
"""

import argparse
import csv
import json
import time
from collections import Counter, defaultdict
from copy import deepcopy
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
from scipy.ndimage import distance_transform_edt
from scipy.special import erf

from trustfill import data
from trustfill.adapters import checked_array, make_input
from trustfill.api import Input, Prediction
from trustfill.calibration import (
    _DISTANCE_EDGES,
    _FLOAT32,
    _MIN_GROUPS,
    _RELATIVE_FLOOR,
    Calibrator,
    _MeanSquare,
    _root,
    _visible_range,
)
from trustfill.metrics import evaluate
from trustfill.storage import checksum, digest, load_prediction, save_json

EDGES = (*_DISTANCE_EDGES, 48, 64, 96)
ALPHAS = (0.0, 0.25, 0.5, 0.75, 1.0, 1.5)
ANCHOR = float(_DISTANCE_EDGES[-1])
VARIANTS = ("distance", "power", "edges")  # simplest first
TOLERANCE = 0.001
KIND = "cutoff"
DEEP = len(_DISTANCE_EDGES)  # index of the d >= 32 class in both edge lists
ROW_BANDS = ((1, 32), (33, 64), (65, 256), (33, 256))
DISTANCE_BANDS = ((0.0, 32.0), (32.0, 64.0), (64.0, np.inf))
METRICS = ("crps", "nrmse", "coverage_90", "calib_error", "unc_err_corr")


class CutoffDepthCalibrator(Calibrator):
    """`distance` everywhere except deep cutoff pixels."""

    def __init__(self, variant: str = "edges", edges=EDGES, alphas=ALPHAS) -> None:
        if variant not in VARIANTS:
            raise ValueError(f"unknown cutoff variant {variant!r}")
        edges, alphas = tuple(float(e) for e in edges), tuple(map(float, alphas))
        if edges[:DEEP] != _DISTANCE_EDGES or list(edges) != sorted(set(edges)):
            raise ValueError("cutoff edges must extend the distance edges")
        if not alphas or min(alphas) < 0 or list(alphas) != sorted(set(alphas)):
            raise ValueError("alphas must be sorted, unique and nonnegative")
        super().__init__("distance")
        self.variant, self.edges, self.alphas = variant, edges, alphas
        # (dataset, image_id) -> key -> moments over replicates. Keys are edge
        # class indices for `edges`, alphas and "log" for `power`.
        self._cutoff: dict[tuple[str, str], dict] = {}

    def update(self, x, p, truth, holdout, image_id, group_id=None) -> None:
        super().update(x, p, truth, holdout, image_id, group_id)
        if self.variant == "distance" or x.mask_kind != KIND:
            return
        scale = _visible_range(x)
        error = p.mean[holdout].astype(np.float64, copy=False) - truth[holdout]
        squared = np.square(error / scale)
        depth = distance_transform_edt(x.mask)[holdout]
        image = self._cutoff.setdefault((x.dataset, image_id), {})
        if self.variant == "edges":
            bins = np.searchsorted(self.edges, depth, side="right")
            counts = np.bincount(bins)
            totals = np.bincount(bins, weights=squared)
            for index in np.flatnonzero(counts):
                if index >= DEEP:
                    image.setdefault(int(index), _MeanSquare()).add(
                        float(totals[index] / counts[index])
                    )
            return
        deep = depth >= ANCHOR
        if not deep.any():
            return
        ratio = depth[deep] / ANCHOR
        log_ratio = np.log(ratio)
        image.setdefault("log", _MeanSquare()).add(float(log_ratio.mean()))
        for alpha in self.alphas:
            scaled = squared[deep] * np.exp(-2 * alpha * log_ratio)
            image.setdefault(alpha, _MeanSquare()).add(float(scaled.mean()))

    def discard(self, dataset: str) -> None:
        super().discard(dataset)
        self._cutoff = {k: v for k, v in self._cutoff.items() if k[0] != dataset}

    def _grouped(self):
        values = defaultdict(lambda: defaultdict(list))
        groups = defaultdict(lambda: defaultdict(set))
        for (dataset, image_id), moments in sorted(self._cutoff.items()):
            for key, moment in moments.items():
                values[dataset][key].append(moment.value)
                groups[dataset][key].add(self._groups[dataset, image_id])
        return values, groups

    def _fit(self) -> dict:
        if self._parameters is not None and "cutoff_depth" in self._parameters:
            return self._parameters
        params = super()._fit()
        extra = {"variant": self.variant, "mask_kind": KIND, "anchor": ANCHOR}
        values, groups = self._grouped()
        if self.variant == "edges":
            extra["edges"] = list(self.edges)
            extra["datasets"] = {
                dataset: [
                    {
                        "images": len(values[dataset].get(index, [])),
                        "groups": len(groups[dataset].get(index, ())),
                        "relative_std": _root(float(np.mean(values[dataset][index])))
                        if values[dataset].get(index)
                        else None,
                    }
                    for index in range(DEEP, len(self.edges) + 1)
                ]
                for dataset in sorted(values)
            }
        elif self.variant == "power":
            supported = sorted(
                d for d in values if len(groups[d].get("log", ())) >= _MIN_GROUPS
            )
            objective = {}
            for alpha in self.alphas:
                # Gaussian NLL per pixel up to constants after the optimal scale.
                terms = [
                    0.5 * np.log(max(np.mean(values[d][alpha]), _RELATIVE_FLOOR**2))
                    + alpha * np.mean(values[d]["log"])
                    for d in supported
                ]
                objective[alpha] = float(np.mean(terms)) if terms else 0.0
            alpha = min(self.alphas, key=lambda a: (objective[a], a))
            extra.update(
                alphas=list(self.alphas),
                alpha=alpha,
                objective={str(a): v for a, v in objective.items()},
                datasets={
                    d: {
                        "images": len(values[d]["log"]),
                        "groups": len(groups[d]["log"]),
                        "relative_std_32": _root(float(np.mean(values[d][alpha]))),
                    }
                    for d in sorted(values)
                },
            )
        params["cutoff_depth"] = extra
        self._parameters = params
        return params

    def predict(self, x: Input, p: Prediction) -> np.ndarray:
        sigma = super().predict(x, p)
        if self.variant == "distance" or x.mask_kind != KIND:
            return sigma
        extra = self._fit()["cutoff_depth"]
        entry = extra["datasets"].get(x.dataset)
        if entry is None:
            return sigma
        scale = _visible_range(x)
        floor = max(scale * _RELATIVE_FLOOR, float(_FLOAT32.smallest_subnormal))
        depth = distance_transform_edt(x.mask)
        relative = np.full(x.mask.shape, np.nan)
        if extra["variant"] == "edges":
            bins = np.searchsorted(extra["edges"], depth, side="right")
            for offset, stats in enumerate(entry):
                if stats["groups"] >= _MIN_GROUPS:
                    relative[bins == DEEP + offset] = stats["relative_std"]
        elif entry["groups"] >= _MIN_GROUPS:
            deep = depth >= extra["anchor"]
            relative[deep] = (
                entry["relative_std_32"]
                * (depth[deep] / extra["anchor"]) ** extra["alpha"]
            )
        # Only supported deep classes change. Everything else stays `distance`.
        change = x.mask & np.isfinite(relative)
        sigma[change] = np.clip(scale * relative[change], floor, _FLOAT32.max)
        return sigma

    @classmethod
    def from_state(cls, state: dict):
        extra = state["cutoff_depth"]
        instance = cls(
            extra["variant"],
            extra.get("edges", EDGES),
            extra.get("alphas", ALPHAS),
        )
        instance._parameters = deepcopy(state)
        return instance


def make(variant):
    return CutoffDepthCalibrator(variant)


# --------------------------------------------------------------------------
# Post-hoc evaluation on a finished run. Reads raw predictions only.


def case_weights(cases):
    """A unit mass divided equally among cells, images and repetitions."""
    keys = [(c.dataset, c.mask_kind, c.image_id) for c in cases]
    repeats = Counter(keys)
    images = Counter(k[:2] for k in repeats)
    return np.array([1 / (len(images) * images[k[:2]] * repeats[k]) for k in keys])


def choose(scores):
    """#32 rule: the simplest variant within 0.1 % of the minimum mean CRPS."""
    if not scores:
        return "distance"
    limit = min(scores.values()) * (1 + TOLERANCE)
    return next(v for v in VARIANTS if v in scores and scores[v] <= limit)


class Source:
    """Raw cache and role lists of one method in one finished run directory."""

    def __init__(self, run: Path, method: str, cases, mode=None):
        self.run, self.method = Path(run), method
        self.info = json.loads((self.run / "run.json").read_text(encoding="utf-8"))
        config = self.info["config"]
        if method not in config["methods"]:
            raise ValueError(f"{method} not in {self.run}")
        self.mode = mode or config["mode"]
        self.seed = config["seed"]
        self.folds = self.info["folds"]
        self.config = config
        self.cases = [
            c
            for c in cases
            if c.dataset in config["datasets"] and c.mask_kind in config["masks"]
        ]

    def cache(self, fold):
        cfg = self.info["config"]
        model = cfg["methods"][self.method]
        key = digest(
            [
                self.info["manifest"],
                self.info["software"],
                self.info["models"][self.method],
                {k: v for k, v in model.items() if k != "calibration"},
                cfg["seed"],
                model.get("checkpoint", "").format(fold=fold),
            ]
        )
        folder = self.run.parent / "cache" / key
        training = self.run / self.method / str(fold) / "training.json"
        if training.exists():
            folder /= json.loads(training.read_text())["sha256"]
        return folder

    def folder(self, fold):
        folder = self.run / self.method / str(fold)
        training = folder / "training.json"
        if training.exists():
            folder /= json.loads(training.read_text())["sha256"]
        return folder

    def select(self, fold, role):
        return data.select(self.cases, self.mode, fold, role)

    def rows(self, fold, role):
        cache = self.cache(fold)
        for c in self.select(fold, role):
            x = make_input(c, {}, self.seed)
            p, _ = load_prediction(cache / f"{c.case_id}.npz")
            if (
                p.mean.dtype != np.float32
                or p.mean.shape != x.image.shape
                or not np.isfinite(p.mean).all()
            ):
                raise ValueError(f"Bad cached prediction on {c.case_id}")
            yield c, x, Prediction(p.mean, p.std_raw)


def sigma(cal, x, p):
    return checked_array(cal.predict(x, p), x, "std", sigma=True)


def inner(source, fold):
    """Leave one origin group out per channel inside Calibration. No outer data."""
    cases = source.select(fold, "calibration")
    origins = defaultdict(set)
    for c in cases:
        origins[c.dataset].add(c.group_id)
    fits = {
        channel: {g: {v: make(v) for v in VARIANTS} for g in sorted(groups)}
        for channel, groups in origins.items()
        if len(groups) >= _MIN_GROUPS
    }
    for c, x, p in source.rows(fold, "calibration"):
        for excluded, cals in fits.get(c.dataset, {}).items():
            if excluded != c.group_id:
                for cal in cals.values():
                    cal.update(x, p, c.truth, c.holdout, c.image_id, c.group_id)
    scored, values = [], []
    for c, x, p in source.rows(fold, "calibration"):
        if c.dataset not in fits:
            continue
        cals = fits[c.dataset][c.group_id]
        if c.mask_kind != KIND:
            crps = evaluate(c.truth, c.holdout, p.mean, sigma(cals["distance"], x, p))
            row = [crps["crps"]] * len(VARIANTS)
        else:
            row = [
                evaluate(c.truth, c.holdout, p.mean, sigma(cals[v], x, p))["crps"]
                for v in VARIANTS
            ]
        scored.append(c)
        values.append(row)
    if not scored:
        return {}, 0, 0, sorted(origins)
    means = case_weights(scored) @ np.asarray(values)
    cells = len({(c.dataset, c.mask_kind) for c in scored})
    skipped = sorted(set(origins) - set(fits))
    return dict(zip(VARIANTS, means.tolist(), strict=True)), len(scored), cells, skipped


def pixel_scores(case, mean, std):
    """Per-pixel CRPS and 90 % hits with the exact precision of `evaluate`."""
    h = case.holdout
    truth = np.asarray(case.truth, dtype=np.float64)
    span = float(np.ptp(truth[~np.isnan(truth)])) or 1.0
    mu = mean[h].astype(np.float32).astype(np.float64)
    s = np.maximum(std[h].astype(np.float32).astype(np.float64), 1e-6 * span)
    err = np.abs(mu - truth[h])
    z = err / s
    crps = err / span * erf(z / np.sqrt(2.0)) + s / span * (
        np.sqrt(2 / np.pi) * np.exp(-0.5 * z**2) - 1 / np.sqrt(np.pi)
    )
    return crps, z <= 1.645


def depth_bands(case, x):
    rows, _ = np.nonzero(case.holdout)
    row_depth = rows - rows.min() + 1
    dist = distance_transform_edt(x.mask)[case.holdout]
    out = {}
    for lo, hi in ROW_BANDS:
        out[f"row_{lo}_{hi}"] = (row_depth >= lo) & (row_depth <= hi)
    for lo, hi in DISTANCE_BANDS:
        out[f"dist_{lo:g}_{hi:g}"] = (dist >= lo) & (dist < hi)
    return out


def outer(source, fold, choice):
    """Refit all variants on the whole Calibration fold, score Validation once."""
    cals = {v: make(v) for v in VARIANTS}
    for c, x, p in source.rows(fold, "calibration"):
        for cal in cals.values():
            cal.update(x, p, c.truth, c.holdout, c.image_id, c.group_id)
    states = {v: cal.state() for v, cal in cals.items()}
    rows = []
    for c, x, p in source.rows(fold, "validation"):
        bands = depth_bands(c, x) if c.mask_kind == KIND else {}
        record = {
            "case_id": c.case_id,
            "dataset": c.dataset,
            "image_id": c.image_id,
            "mask_kind": c.mask_kind,
            "fold": fold,
        }
        for v in VARIANTS:
            if v != "distance" and c.mask_kind != KIND:
                # Identical sigma by construction, see the tests.
                for key in METRICS:
                    record[f"{v}.{key}"] = record[f"distance.{key}"]
                continue
            std = sigma(cals[v], x, p)
            m = evaluate(c.truth, c.holdout, p.mean, std)
            for key in METRICS:
                record[f"{v}.{key}"] = m[key]
            if bands:
                crps, hit = pixel_scores(c, p.mean, std)
                if not np.isclose(crps.mean(), m["crps"], rtol=1e-9, atol=0):
                    raise ValueError("pixel CRPS differs from evaluate")
                for name, take in bands.items():
                    if take.any():
                        record[f"{v}.{name}.crps"] = float(crps[take].mean())
                        record[f"{v}.{name}.coverage_90"] = float(hit[take].mean())
                        record[f"{name}.n"] = int(take.sum())
        record["selected"] = choice
        rows.append(record)
    return rows, states


def verify(source, fold, state):
    """Bitwise check of the refit `distance` against the run's own outputs."""
    saved = source.folder(fold) / "calibration.json"
    if not saved.exists():
        return False
    reference = json.loads(saved.read_text(encoding="utf-8"))
    plain = {k: v for k, v in state.items() if k != "cutoff_depth"}
    if dict(plain, failed_channels={}) != reference:
        raise ValueError(f"fold {fold}: distance state differs from the run")
    cal = CutoffDepthCalibrator.from_state(state)
    cases = source.select(fold, "validation")
    if not all((source.folder(fold) / f"{c.case_id}.npz").exists() for c in cases):
        return False
    for c, x, p in source.rows(fold, "validation"):
        with np.load(source.folder(fold) / f"{c.case_id}.npz") as z:
            if (
                z["mean"].tobytes() != p.mean.tobytes()
                or z["std"].astype(np.float32).tobytes() != sigma(cal, x, p).tobytes()
            ):
                raise ValueError(f"{c.case_id}: differs from the run's distance")
    return len(cases)


def ready(source, fold):
    cache = source.cache(fold)
    return all(
        (cache / f"{c.case_id}.npz").exists()
        for role in ("calibration", "validation")
        for c in source.select(fold, role)
    )


def aggregate(rows, values, stem=True):
    """Replicates, then images, then cells with equal weight. None is absent."""
    take = [
        (r, v)
        for r, v in zip(rows, values, strict=True)
        if v is not None and (stem or r["dataset"] != "stem")
    ]
    if not take:
        return None, 0
    w = case_weights([_Key(r) for r, _ in take])
    return float(w @ np.array([v for _, v in take])), len(take)


class _Key:
    def __init__(self, row):
        self.dataset, self.mask_kind = row["dataset"], row["mask_kind"]
        self.image_id = row["image_id"]


BANDS = [f"row_{lo}_{hi}" for lo, hi in ROW_BANDS] + [
    f"dist_{lo:g}_{hi:g}" for lo, hi in DISTANCE_BANDS
]


def summary(rows):
    table = {}
    cut = [r for r in rows if r["mask_kind"] == KIND]
    for stem in (True, False):
        for v in (*VARIANTS, "selected"):

            def pick(r, metric, v=v):
                return r.get(f"{r['selected'] if v == 'selected' else v}.{metric}")

            out = {}
            for metric in METRICS:
                out[metric], out["cases"] = aggregate(
                    rows, [pick(r, metric) for r in rows], stem
                )
                out[f"cutoff.{metric}"], out["cutoff.cases"] = aggregate(
                    cut, [pick(r, metric) for r in cut], stem
                )
            for name in BANDS:
                for metric in ("crps", "coverage_90"):
                    out[f"{name}.{metric}"], out[f"{name}.cases"] = aggregate(
                        cut, [pick(r, f"{name}.{metric}") for r in cut], stem
                    )
            table[("all" if stem else "no_stem") + ":" + v] = out
    return table


def pooled(source):
    """Fit every variant on all Calibration folds together for packaging."""
    cals = {v: make(v) for v in VARIANTS}
    seen = set()
    for k in source.folds:
        for c, x, p in source.rows(k, "calibration"):
            if c.case_id in seen:
                raise ValueError(f"{c.case_id} in two Calibration folds")
            seen.add(c.case_id)
            for cal in cals.values():
                cal.update(x, p, c.truth, c.holdout, c.image_id, c.group_id)
    return {v: cal.state() for v, cal in cals.items()}, len(seen)


def run_fold(source, k):
    t0 = time.perf_counter()
    scores, count, cells, skipped = inner(source, k)
    choice = choose(scores)
    rows, states = outer(source, k, choice)
    record = {
        "calibration_fold": (k + 1) % data.FOLDS,
        "selected": choice,
        "inner_crps": scores,
        "inner_cases": count,
        "inner_cells": cells,
        "skipped": skipped,
        "states": states,
        "rows": rows,
        "seconds": time.perf_counter() - t0,
    }
    print(k, choice, scores, count, cells, skipped, f"{record['seconds']:.0f}s",
          flush=True)
    return record


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True, help="finished run dir")
    parser.add_argument("--method", required=True, help="method name in run.json")
    parser.add_argument("--source", type=Path, required=True, help="challenge data")
    parser.add_argument("--out", type=Path, required=True, help="own output dir")
    parser.add_argument("--folds", type=int, nargs="*", help="default: all")
    args = parser.parse_args(argv)
    run, out = args.run.resolve(), args.out.resolve()
    if out == run.parent or run.parent in out.parents:
        raise ValueError("Write outside the run root")
    out.mkdir(parents=True, exist_ok=True)
    start = time.perf_counter()
    _, cases = data.load(args.source, run.parent / "dataset")
    source = Source(run, args.method, cases)
    tag = f"{args.method}-{run.name}"
    records = {}
    for k in source.folds:
        path = out / f"fold-{k}-{tag}.json"
        if path.exists():
            records[k] = json.loads(path.read_text(encoding="utf-8"))
        elif (args.folds is None or k in args.folds) and ready(source, k):
            records[k] = run_fold(source, k)
            save_json(path, records[k])
        else:
            print(k, "raw predictions not complete yet", flush=True)
    if set(records) != set(source.folds):
        return
    checked = {}
    for k, record in records.items():
        if not record.get("verified"):
            record["verified"] = verify(source, k, record["states"]["distance"])
            save_json(out / f"fold-{k}-{tag}.json", record)
        checked[str(k)] = record["verified"]
    rows = [r for k in source.folds for r in records[k]["rows"]]
    votes = Counter(records[k]["selected"] for k in source.folds)
    proposal = max(VARIANTS, key=lambda v: (votes[v], -VARIANTS.index(v)))
    states, n = pooled(source)
    table = summary(rows)
    with (out / f"cases-{tag}.csv").open("w", newline="") as f:
        writer = csv.DictWriter(f, sorted({key for r in rows for key in r}))
        writer.writeheader()
        writer.writerows(rows)
    frozen = {
        "issue": 105,
        "run": run.name,
        "method": args.method,
        "run_sha256": checksum(run / "run.json"),
        "code_sha256": checksum(Path(__file__)),
        "proposed_variant": proposal,
        "votes": dict(votes),
        "pooled_cases": n,
        "pooled_calibration": states,
        "utc": datetime.now(UTC).isoformat(),
    }
    save_json(out / f"frozen-{tag}.json", frozen)
    choices = {
        str(k): {key: v for key, v in r.items() if key not in ("rows", "states")}
        for k, r in records.items()
    }
    save_json(
        out / f"summary-{tag}.json",
        {"choices": choices, "distance_reproduced": checked, "summary": table},
    )
    for name, row in table.items():
        print(name, *(f"{m}={row[m]:.6f}" for m in ("crps", "nrmse", "coverage_90",
              "cutoff.coverage_90", "calib_error")))
    print("verified", checked)
    print("frozen", out / f"frozen-{tag}.json", f"{time.perf_counter() - start:.0f}s")


def apply(state, x, p):
    """Frozen sigma for one input, e.g. original images at packaging time."""
    return CutoffDepthCalibrator.from_state(state).predict(x, p)


if __name__ == "__main__":
    main()
