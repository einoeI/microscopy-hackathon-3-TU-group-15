"""Grouped Train-only selection and refit of #39. No outer scores or sigmas."""

import argparse
import time
from collections import Counter, defaultdict
from importlib.metadata import version
from itertools import product
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

from examples import fixedweight
from research import lookup_fit, selector_fit
from research import lookup_oof as oof
from research import strongweight_generate as generate
from research import strongweight_oof as bank
from trustfill import data
from trustfill.storage import checksum, digest, save_json


def settings():
    return oof.read("configs/fixedweight.json")


def case_gram(root, case, members):
    """One matrix per case. Averaging the matrices would change the target."""
    names = fixedweight.names(case.dataset, True)
    if members.keys() != set(names):
        raise ValueError(f"Incomplete candidate list for {case.case_id}")
    h = case.holdout
    truth = case.truth.astype(float)
    span = np.ptp(truth[np.isfinite(truth)]) or 1.0
    target = truth[h]
    errors = np.stack(
        [(bank.load_mean(root, members[n])[h] - target) / span for n in names]
    )
    gram = errors @ errors.T / target.size
    expected = [members[n]["nrmse"] for n in names]
    if not np.isfinite(gram).all() or not np.allclose(
        np.sqrt(gram.diagonal()), expected, rtol=1e-12, atol=1e-15
    ):
        raise ValueError(f"Different Train residuals for {case.case_id}")
    return gram


def case_weights(rows):
    """A unit mass divided equally among cells, images and repetitions."""
    keys = [(c.dataset, c.mask_kind, c.image_id) for c, _ in rows]
    repeats = Counter(keys)
    images = Counter(k[:2] for k in repeats)
    return np.array([1 / (len(images) * images[k[:2]] * repeats[k]) for k in keys])


def objective(w, grams, mass, ridge, uniform, parent, shrink):
    """Mean of norms and analytic gradient. Use the zero subgradient at zero."""
    product = grams @ w
    errors = np.sqrt(np.maximum(product @ w, 0))
    scale = np.divide(mass, errors, out=np.zeros_like(mass), where=errors > 0)
    penalty = w - uniform
    value = mass @ errors + ridge * (penalty @ penalty)
    gradient = scale @ product + 2 * ridge * penalty
    if parent is not None:
        delta = w - parent
        value += shrink * ridge * (delta @ delta)
        gradient += 2 * shrink * ridge * delta
    return value, gradient


def solve(rows, width, ridge, parent=None, shrink=0):
    """Fit the simplex on precisely these cases, optionally anchored to the channel."""
    grams = np.stack([g[:width, :width] for _, g in rows])
    mass = case_weights(rows)
    uniform = np.full(width, 1 / width)
    baseline = mass @ np.sqrt(np.maximum((grams @ uniform) @ uniform, 0))
    if baseline == 0:
        return uniform
    result = minimize(
        objective,
        uniform,
        args=(grams, mass / baseline, ridge, uniform, parent, shrink),
        jac=True,
        method="SLSQP",
        bounds=[(0, 1)] * width,
        constraints={
            "type": "eq",
            "fun": lambda w: w.sum() - 1,
            "jac": lambda w: np.ones(width),
        },
        options={"ftol": 1e-12, "maxiter": 300},
    )
    w = result.x
    if (
        not result.success
        or not np.isfinite(result.fun)
        or not np.isfinite(w).all()
        or np.min(w) < -1e-12
        or abs(w.sum() - 1) > 1e-10
    ):
        raise ValueError(f"Simplex fit failed: {result.message}")
    w = np.where(w < 1e-12, 0, w)
    return w / w.sum()


def fit(rows, option, spec):
    """Group by eligibility (a) or channel (b), then optionally refine cells (c)."""
    level, ridge, tv = option["level"], option["ridge"], option["tv"]
    grouped, cells = defaultdict(list), defaultdict(list)
    for c, g in rows:
        key = fixedweight.names(c.dataset, tv) if level == "global" else c.dataset
        grouped[key].append((c, g))
        cells[c.dataset, c.mask_kind].append((c, g))
    coarse = {}
    model = {}
    for (dataset, mask), subset in cells.items():
        names = fixedweight.names(dataset, tv)
        key = names if level == "global" else dataset
        if key not in coarse:
            coarse[key] = solve(grouped[key], len(names), ridge)
        weights, route = coarse[key], level
        if level == "cell":
            support = len({c.group_id for c, _ in subset})
            if dataset == "stem":
                support = min(support, spec["stem_frame_limit"])
            if support < spec["minimum_groups"]:
                route = "fallback_channel"
            else:
                weights = solve(
                    subset, len(names), ridge, weights, spec["shrink_to_channel"]
                )
        model.setdefault(dataset, {})[mask] = {
            "route": route,
            "weights": dict(zip(names, weights.tolist(), strict=True)),
        }
    return {"tv": tv, "cells": model}


def held_loss(model, case, gram):
    names = fixedweight.names(case.dataset, model["tv"])
    cell = model["cells"][case.dataset][case.mask_kind]
    w = np.array([cell["weights"][n] for n in names])
    return np.sqrt(max(w @ gram[: len(w), : len(w)] @ w, 0))


def options(spec):
    return [
        {"tv": tv, "level": level, "ridge": ridge}
        for tv, level, ridge in product((False, True), spec["levels"], spec["ridge"])
    ]


def winner(scores, spec):
    """Within the registered tie band prefer no TV, coarser fits, stronger ridge."""
    choices = options(spec)
    if len(scores) != len(choices) or not np.isfinite(scores).all() or min(scores) < 0:
        raise ValueError("Invalid inner scores")
    ceiling = min(scores) * (1 + spec["relative_tolerance"])
    return min(
        (i for i, score in enumerate(scores) if score <= ceiling),
        key=lambda i: (
            choices[i]["tv"],
            spec["levels"].index(choices[i]["level"]),
            -choices[i]["ridge"],
        ),
    )


def select(rows, outer, spec):
    """Each training group appears on the held side exactly once per option."""
    splits = list(selector_fit.inner_splits(rows, outer))
    # Pool held predictions by image, not by inner fold size or fold mean.
    held_rows = [row for _, held in splits for row in held]
    mass = case_weights(held_rows)
    scores, models = [], []
    for option in options(spec):
        inner = [fit(train, option, spec) for train, _ in splits]
        errors = [
            held_loss(model, c, g)
            for model, (_, held) in zip(inner, splits, strict=True)
            for c, g in held
        ]
        scores.append(float(mass @ errors))
        models.append(inner)
    best = winner(scores, spec)
    choice = options(spec)[best]
    final = fit(rows, choice, spec)
    inner = {
        "splits": [
            {
                "fit": selector_fit.membership(train),
                "held": selector_fit.membership(held),
            }
            for train, held in splits
        ],
        "options": options(spec),
        "nrmse": scores,
        "winner": best,
        "winner_models": models[best],
    }
    return final, inner


def train(root, source_bank, cases, mode, fold, index, spec):
    start = time.perf_counter()
    rows = [
        (c, case_gram(source_bank, c, members))
        for c, members in bank.inner_rows(source_bank, cases, mode, fold)
    ]
    membership = selector_fit.membership(rows)
    expected = data.select(cases, mode, fold, "train")
    if membership["ids_sha256"] != lookup_fit.id_hash(c.case_id for c in expected):
        raise ValueError("Incomplete Train cases")
    model, cv = select(rows, fold, spec)
    fixedweight.validate(model)
    folder = root / "fixedweight" / mode / str(fold)
    save_json(folder / "inner.json", cv)
    save_json(folder / "model.pt", model)
    best = cv["winner"]
    log = {
        "sha256": checksum(folder / "model.pt"),
        "seconds": time.perf_counter() - start,
        "seed": index["seed"],
        "manifest": index["manifest"],
        "outer_fold": fold,
        "mode": mode,
        "train_images": sorted({c.image_id for c, _ in rows}),
        **{f"train_{k}": v for k, v in membership.items()},
        "bank_sha256": digest(index),
        "config_sha256": digest(spec),
        "inner_sha256": checksum(folder / "inner.json"),
        "scikit_learn": version("scikit-learn"),
        "winner": cv["options"][best],
    }
    save_json(folder / "training.json", log)
    print(mode, fold, membership["cases"], log["winner"], cv["nrmse"][best], flush=True)


def experiment(root, mode):
    common, _ = oof.experiments()
    # Full fold 0 and Standard share one checkpoint. Quick trains on replicate 0.
    stage = "quick" if mode == "quick" else "full"
    method = dict(
        settings()["method"],
        checkpoint=str(root.resolve() / "fixedweight" / stage / "{fold}" / "model.pt"),
    )
    return dict(
        common,
        mode=mode,
        methods={"axes": common["methods"]["axes"], "fixedweight": method},
    )


def prepare(root, source_bank, cases):
    index = bank.read_index(source_bank)
    if index["catalog"] != oof.catalog() | generate.supplement():
        raise ValueError("Changed base adapters or parameters")
    spec = settings()
    for mode in ("quick", "full"):
        for fold in range(1 if mode == "quick" else data.FOLDS):
            train(root, source_bank, cases, mode, fold, index, spec)
    for mode in ("quick", "standard", "full"):
        save_json(root / "fixedweight" / f"{mode}.json", experiment(root, mode))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("root", "bank", "source"):
        parser.add_argument("--" + key, type=Path, required=True)
    args = parser.parse_args()
    prepare(args.root, args.bank, oof.dataset(args.source, args.root))
