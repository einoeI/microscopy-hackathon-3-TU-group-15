"""Issue #106. Scale the distance sigma per image by the stored probe error.

strongweight hides extra visible pixels per image, fills them with every member
and stores the mean residual Gram matrix G (errors relative to the visible range
of the probe input) and the simplex weights w in the prediction metadata. The
relative probe MSE of the final mixture is therefore r² = wᵀGw. It uses only
visible measurements and needs no new inference.

    k = clip(r / r̄, 0.5, 2),    σ_new = σ_distance · k^γ

r̄ is the geometric mean of r on Calibration per channel and H mask kind (channel
level below two origin groups). γ = 0 returns the stored σ_distance unchanged.
γ is chosen on Calibration only, as in #32: leave one origin group out per
channel, minimise the mean CRPS, prefer the smaller γ within 0.1 %. The means
stay bit-identical. Only the offline routines below read Calibration targets.
"""

import argparse
import hashlib
import json
import time
from collections import defaultdict
from math import exp, log, sqrt
from pathlib import Path

import numpy as np

from research.finalists_calibration import raw_folder
from research.fixedweight_fit import case_weights
from research.lookup_oof import mean_hash, read
from trustfill import data
from trustfill.adapters import checked_array, make_input
from trustfill.calibration import Calibrator
from trustfill.metrics import evaluate
from trustfill.storage import digest, load_prediction, save_json

GAMMAS = (0.0, 0.25, 0.5, 0.75, 1.0)
CLIP = (0.5, 2.0)
TOLERANCE = 1e-3
MIN_GROUPS = 2
VARIANTS = {"clip": CLIP, "raw": None}
METHOD = "strongweight_distance"
QUANTILES = (0.05, 0.25, 0.5, 0.75, 0.95)
FIELDS = ("nrmse", "crps", "coverage_90", "calib_error", "unc_err_corr")


# ---------------------------------------------------------------------------
# Image operations. No targets, no holdouts, no origin groups.


def probe_error(metadata):
    """Relative probe RMSE sqrt(wᵀGw) of the mixture, or None without evidence."""
    gram, weights = metadata.get("gram"), metadata.get("weights")
    if not gram or not weights:
        return None
    # selfweight sorts its members. Rows of G follow that order.
    w = np.array([weights[name] for name in sorted(weights)], dtype=np.float64)
    g = np.asarray(gram, dtype=np.float64)
    finite = np.isfinite(g).all() and np.isfinite(w).all()
    if g.shape != (len(w), len(w)) or not finite:
        return None
    r2 = float(w @ g @ w)
    if not np.isfinite(r2) or r2 <= 0:
        return None
    return sqrt(r2)


def factor(r, reference, clip=CLIP):
    """k = r / r̄, optionally clipped. Missing evidence on either side gives 1."""
    if r is None or reference is None or not reference > 0:
        return 1.0
    k = r / reference
    return float(np.clip(k, *clip)) if clip else float(k)


def scaled(sigma, k, gamma):
    """σ · k^γ. γ = 0 or k = 1 returns the very same array."""
    if gamma == 0 or k == 1:
        return sigma
    return sigma.astype(np.float64) * k**gamma


class Reference:
    """Geometric mean of r: replicates, then images, then mask kinds of a channel."""

    def __init__(self):
        self.logs = defaultdict(list)  # (dataset, mask_kind, image_id) -> log r
        self.groups = {}  # (dataset, image_id) -> group

    def update(self, dataset, mask_kind, image_id, group_id, r):
        if r is None:
            return
        self.logs[dataset, mask_kind, image_id].append(log(r))
        self.groups[dataset, image_id] = group_id

    def without(self, dataset, group):
        out = Reference()
        out.groups = {
            k: g for k, g in self.groups.items() if not (k[0] == dataset and g == group)
        }
        out.logs = {k: v for k, v in self.logs.items() if (k[0], k[2]) in out.groups}
        return out

    def state(self):
        cells = defaultdict(list)
        support = defaultdict(set)
        for (dataset, kind, image), values in sorted(self.logs.items()):
            cells[dataset, kind].append(float(np.mean(values)))
            support[dataset, kind].add(self.groups[dataset, image])
        channels = defaultdict(dict)
        for (dataset, kind), values in cells.items():
            channels[dataset][kind] = {
                "images": len(values),
                "groups": len(support[dataset, kind]),
                "log_r": float(np.mean(values)),
            }
        return {
            dataset: {
                "log_r": float(np.mean([m["log_r"] for m in masks.values()])),
                "masks": masks,
            }
            for dataset, masks in channels.items()
        }

    def value(self, dataset, mask_kind, state=None):
        state = self.state() if state is None else state
        channel = state.get(dataset)
        if channel is None:
            return None
        mask = channel["masks"].get(mask_kind)
        if mask and mask["groups"] >= MIN_GROUPS:
            return exp(mask["log_r"])
        return exp(channel["log_r"])


def without_group(cal, dataset, group):
    """The same fit as a new Calibrator on all cases except this origin group."""
    out = Calibrator(cal.kind)
    out._groups = {
        k: g for k, g in cal._groups.items() if not (k[0] == dataset and g == group)
    }
    out._images = {k: v for k, v in cal._images.items() if (k[0], k[2]) in out._groups}
    return out


# ---------------------------------------------------------------------------
# Offline scoring. Only here are targets, holdouts and groups visible.


def compact(case):
    """H plus both reference extrema in one row. evaluate then skips 2D SSIM."""
    h = case.holdout
    truth = np.r_[case.truth[h], np.nanmin(case.truth), np.nanmax(case.truth)][None, :]
    selected = np.ones_like(truth, dtype=bool)
    selected[0, -2:] = False
    return truth, selected


def row_metrics(rowcase, mean_h, sigma_h):
    truth, selected = rowcase
    mu = np.zeros(truth.shape, dtype=np.float32)
    mu[selected] = mean_h
    sigma = np.zeros(truth.shape, dtype=np.float64)
    sigma[selected] = sigma_h
    m = evaluate(truth, selected, mu, sigma)
    return {key: m[key] for key in FIELDS}


def grid(rowcase, mean_h, sigma_h, r, reference):
    """All (variant, γ) metrics of one case. γ = 0 is shared by both variants."""
    base = row_metrics(rowcase, mean_h, sigma_h)
    out, ks = {}, {}
    for variant, clip in VARIANTS.items():
        k = factor(r, reference, clip)
        ks[variant] = k
        for gamma in GAMMAS:
            s = scaled(sigma_h, k, gamma)
            same = s is sigma_h
            out[variant, gamma] = base if same else row_metrics(rowcase, mean_h, s)
    return out, ks


def misfit(case, mean, sigma):
    """log of the realised RMSE on H over the RMS of the given sigma."""
    h = case.holdout
    error = mean[h].astype(np.float64) - case.truth[h]
    spread = sigma[h].astype(np.float64)
    return 0.5 * log(np.mean(error**2) / np.mean(spread**2))


def association(pairs):
    """Pearson r and OLS slope of the misfit on log k (descriptive only)."""
    pairs = np.array([(a, b) for a, b in pairs if np.isfinite(b)])
    if len(pairs) < 3 or not pairs[:, 0].std():
        return None
    x, y = pairs.T
    slope = float(np.polyfit(x, y, 1)[0])
    return {"n": len(x), "pearson": float(np.corrcoef(x, y)[0, 1]), "slope": slope}


def choose(scores):
    """#32 rule: smallest γ within 0.1 % of the minimum mean CRPS."""
    if not scores:
        return 0.0
    limit = min(scores.values()) * (1 + TOLERANCE)
    return next(g for g in GAMMAS if scores[g] <= limit)


def summary(rows, key):
    """Replicates → images → represented cells equally. Shares count cases."""
    if not rows:
        return None
    cells = {(c.dataset, c.mask_kind) for c, _ in rows}
    out = {"cases": len(rows), "cells": len(cells)}
    weights = case_weights(rows)
    for field in FIELDS:
        values = [m[key][field] for _, m in rows]
        ok = np.array([v is not None for v in values])
        w = case_weights([r for r, keep in zip(rows, ok, strict=True) if keep])
        out[field] = float(w @ np.array([v for v in values if v is not None]))
    cutoff = [r for r in rows if r[0].mask_kind == "cutoff"]
    if cutoff:
        cov = np.array([m[key]["coverage_90"] for _, m in cutoff])
        out["cutoff_90"] = float(case_weights(cutoff) @ cov)
    cov = np.array([m[key]["coverage_90"] for _, m in rows])
    out["narrow"] = float(np.mean(cov <= 0.80))
    out["wide"] = float(np.mean(cov >= 0.99))
    out["weight_check"] = float(weights.sum())
    return out


def available(run, info, cases, fold, mode):
    """All raw predictions of both roles exist. The run folder is optional."""
    cache = raw_folder(run, info, METHOD, fold)
    return all(
        (cache / f"{c.case_id}.npz").exists()
        for role in ("calibration", "validation")
        for c in data.select(cases, mode, fold, role)
    )


def load_raw(cache, case):
    p, _ = load_prediction(cache / f"{case.case_id}.npz")
    return p


def calibration_fold(run, info, cases, fold, mode):
    """Inner leave-one-group-out choice of γ and the refit on all of Calibration."""
    seed = info["config"]["seed"]
    cache = raw_folder(run, info, METHOD, fold)
    selected = data.select(cases, mode, fold, "calibration")
    splits = json.loads((run / "splits.json").read_text())[str(fold)]
    if [c.case_id for c in selected] != splits["calibration"]["cases"]:
        raise ValueError(f"fold {fold}: Calibration roles differ from the run")
    channels = defaultdict(lambda: Calibrator("distance"))
    full = Calibrator("distance")
    reference = Reference()
    probes = {}
    for c in selected:
        x, p = make_input(c, {}, seed), load_raw(cache, c)
        r = probe_error(p.metadata)
        probes[c.case_id] = r
        for cal in (channels[c.dataset], full):
            cal.update(x, p, c.truth, c.holdout, c.image_id, c.group_id)
        reference.update(c.dataset, c.mask_kind, c.image_id, c.group_id, r)
    stored = run / METHOD / str(fold) / "calibration.json"
    verified = stored.exists()
    if verified and dict(full.state(), failed_channels={}) != read(stored):
        raise ValueError(f"fold {fold}: raw cache does not reproduce the calibration")

    groups = defaultdict(set)
    for c in selected:
        groups[c.dataset].add(c.group_id)
    inner = {
        (d, g): (without_group(channels[d], d, g), reference.without(d, g))
        for d, gs in groups.items()
        if len(gs) >= MIN_GROUPS
        for g in gs
    }
    rows, pairs = [], []
    for c in selected:
        if (c.dataset, c.group_id) not in inner:
            continue
        cal, ref = inner[c.dataset, c.group_id]
        x, p = make_input(c, {}, seed), load_raw(cache, c)
        sigma = checked_array(cal.predict(x, p), x, "std", sigma=True)
        r_bar = ref.value(c.dataset, c.mask_kind)
        h = c.holdout
        metrics, ks = grid(compact(c), p.mean[h], sigma[h], probes[c.case_id], r_bar)
        rows.append((c, metrics))
        if probes[c.case_id] is not None and r_bar is not None:
            pairs.append((log(ks["raw"]), misfit(c, p.mean, sigma)))
    weights = case_weights(rows) if rows else np.zeros(0)
    scores = {
        variant: {
            g: float(weights @ np.array([m[variant, g]["crps"] for _, m in rows]))
            for g in GAMMAS
        }
        if rows
        else {}
        for variant in VARIANTS
    }
    coverage = {
        v: {g: summary(rows, (v, g)) for g in GAMMAS} for v in VARIANTS
    }
    values = [r for r in probes.values() if r is not None]
    return {
        "calibration_fold": (fold + 1) % data.FOLDS,
        "calibration_verified": verified,
        "cases": len(selected),
        "probe_missing": sum(r is None for r in probes.values()),
        "inner_cases": len(rows),
        "inner_cells": len({(c.dataset, c.mask_kind) for c, _ in rows}),
        "skipped": sorted(d for d, gs in groups.items() if len(gs) < MIN_GROUPS),
        "gamma": {v: choose(s) for v, s in scores.items()},
        "inner_crps": scores,
        "inner_association": association(pairs),
        "inner": coverage,
        "reference": reference.state(),
        "r_quantiles": np.quantile(values, QUANTILES).tolist()
        if values
        else None,
        "calibrator": full,
        "reference_fit": reference,
    }


def permutation(cases, values):
    """Control: r of another validation image in the same cell, fixed seed.

    Images are shuffled, then shifted by one, so no image keeps its own r.
    Replicate j receives replicate j of the partner (cyclically).
    """
    cells = defaultdict(lambda: defaultdict(list))
    for c in cases:
        cells[c.dataset, c.mask_kind][c.image_id].append(c.case_id)
    out = {}
    for images in cells.values():
        names = sorted(images)
        seed = hashlib.sha256(("106/" + "/".join(names)).encode()).digest()[:8]
        rng = np.random.default_rng(int.from_bytes(seed, "little"))
        order = [str(n) for n in rng.permutation(names)]
        for own, partner in zip(order, order[1:] + order[:1], strict=True):
            source = images[partner]
            for j, case_id in enumerate(images[own]):
                out[case_id] = values[source[j % len(source)]]
    return out


def validation_fold(run, info, cases, fold, mode, choice):
    seed = info["config"]["seed"]
    cache = raw_folder(run, info, METHOD, fold)
    selected = data.select(cases, mode, fold, "validation")
    cal, ref = choice["calibrator"], choice["reference_fit"]
    state = ref.state()
    folder = run / METHOD / str(fold)
    probes = {c.case_id: probe_error(load_raw(cache, c).metadata) for c in selected}
    shuffled = permutation(selected, probes)
    gamma = choice["gamma"]["clip"]
    rows, records = [], []
    for c in selected:
        raw = load_raw(cache, c)
        mean, metadata = raw.mean, raw.metadata
        x = make_input(c, {}, seed)
        # Exactly the runner's sigma: the same Calibrator on the same raw mean.
        std = checked_array(cal.predict(x, raw), x, "std", sigma=True)
        path = folder / f"{c.case_id}.npz"
        saved = None
        if path.exists():
            with np.load(path, allow_pickle=False) as z:
                if not (
                    np.array_equal(z["mean"], mean)
                    and np.array_equal(z["std"], std)
                    and json.loads(str(z["metadata"])) == metadata
                ):
                    raise ValueError(f"{c.case_id}: run, raw cache and refit differ")
                saved = json.loads(str(z["row"]))
        r, h = probe_error(metadata), c.holdout
        r_bar = ref.value(c.dataset, c.mask_kind, state)
        rowcase = compact(c)
        metrics, ks = grid(rowcase, mean[h], std[h], r, r_bar)
        k = factor(shuffled[c.case_id], r_bar)
        metrics["perm_clip"] = row_metrics(rowcase, mean[h], scaled(std[h], k, gamma))
        for field in FIELDS if saved else ():
            if metrics["clip", 0.0][field] != saved[field]:
                raise ValueError(f"{c.case_id}: γ = 0 does not reproduce {field}")
        rows.append((c, metrics))
        known = r is not None and r_bar is not None
        records.append(
            {
                "case_id": c.case_id,
                "fold": fold,
                "r": r,
                "k_raw": ks["raw"],
                "k": ks["clip"],
                "misfit": misfit(c, mean, std) if known else None,
                "mean_sha256": mean_hash(mean),
                "checked_against_run": saved is not None,
            }
        )
    return rows, records


def with_selection(rows, choices):
    keyed = []
    for c, m in rows:
        gamma = choices[str(c.fold)]["gamma"]
        keyed.append((c, m | {f"selected_{v}": m[v, gamma[v]] for v in VARIANTS}))
    return keyed


def label(key):
    return key if isinstance(key, str) else f"{key[0]}_{key[1]}"


def tables(keyed):
    """Selected γ per outer fold, plus every fixed γ as a description only."""
    keys = ["selected_clip", "selected_raw", "perm_clip"]
    keys += [(v, g) for v in VARIANTS for g in GAMMAS]
    subsets = {
        "full": keyed,
        "without_stem": [r for r in keyed if r[0].dataset != "stem"],
        "stem": [r for r in keyed if r[0].dataset == "stem"],
    }
    for kind in sorted({c.mask_kind for c, _ in keyed}):
        subsets[kind] = [r for r in keyed if r[0].mask_kind == kind]
    for fold in sorted({c.fold for c, _ in keyed}):
        subsets[f"fold_{fold}"] = [r for r in keyed if r[0].fold == fold]
    return {
        name: {label(k): summary(subset, k) for k in keys}
        for name, subset in subsets.items()
        if subset
    }


def robustness(keyed, key, base=("clip", 0.0)):
    """Δ CRPS when one whole origin group is left out of the outer evaluation."""
    out = {}
    for name, subset in (
        ("full", keyed),
        ("without_stem", [r for r in keyed if r[0].dataset != "stem"]),
    ):
        if not subset:
            continue
        deltas = []
        for group in sorted({c.group_id for c, _ in subset}):
            left = [r for r in subset if r[0].group_id != group]
            deltas.append(summary(left, key)["crps"] - summary(left, base)["crps"])
        total = summary(subset, key)["crps"] - summary(subset, base)["crps"]
        out[name] = {
            "groups": len(deltas),
            "delta": total,
            "min": min(deltas),
            "max": max(deltas),
            "all_negative": max(deltas) < 0,
        }
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args(argv)
    start = time.perf_counter()
    info = json.loads((args.run / "run.json").read_text())
    mode = info["config"]["mode"]
    manifest, cases = data.load(args.source, args.run.parent / "dataset")
    if manifest != info["manifest"]:
        raise ValueError("Changed dataset")
    folds = [k for k in info["folds"] if available(args.run, info, cases, k, mode)]
    if not folds:
        raise SystemExit("No rotation with complete raw predictions yet")
    choices, rows, records = {}, [], []
    for fold in folds:
        choice = calibration_fold(args.run, info, cases, fold, mode)
        inner = {
            v: {g: round(s, 7) for g, s in sc.items()}
            for v, sc in choice["inner_crps"].items()
        }
        print(fold, choice["gamma"], choice["inner_cases"], inner, flush=True)
        found, extra = validation_fold(args.run, info, cases, fold, mode, choice)
        rows += found
        records += extra
        choices[str(fold)] = {
            k: v for k, v in choice.items() if k not in ("calibrator", "reference_fit")
        }
    keyed = with_selection(rows, choices)
    result = {
        "run": args.run.name,
        "mode": mode,
        "folds": folds,
        "complete": folds == info["folds"],
        "manifest": manifest,
        "method": METHOD,
        "gammas": GAMMAS,
        "clip": CLIP,
        "tolerance": TOLERANCE,
        "choices": choices,
        "validation": tables(keyed),
        "robustness": {v: robustness(keyed, f"selected_{v}") for v in VARIANTS}
        | {"selected_vs_perm": robustness(keyed, "selected_clip", "perm_clip")},
        "k_quantiles": {
            v: np.quantile([r[f"k{s}"] for r in records], QUANTILES).tolist()
            for v, s in (("clip", ""), ("raw", "_raw"))
        },
        "association": association(
            (log(r["k_raw"]), r["misfit"]) for r in records if r["misfit"] is not None
        ),
        "k_clipped_share": float(np.mean([r["k"] != r["k_raw"] for r in records])),
        "probe_missing": sum(r["r"] is None for r in records),
        "checked_against_run": sum(r["checked_against_run"] for r in records),
        "means": digest({r["case_id"]: r["mean_sha256"] for r in records}),
        "seconds": time.perf_counter() - start,
    }
    args.out.mkdir(parents=True, exist_ok=True)
    tag = args.run.name + ("" if result["complete"] else "-partial")
    save_json(args.out / f"probesigma-{tag}.json", result)
    save_json(args.out / f"probesigma-{tag}-cases.json", records)
    print(json.dumps(result["validation"]["full"]["selected_clip"]), flush=True)
    print("seconds", round(result["seconds"], 1), flush=True)
    return result


if __name__ == "__main__":
    main()
