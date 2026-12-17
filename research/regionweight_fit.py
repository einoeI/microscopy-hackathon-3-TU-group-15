"""S4. Nested selection on Train only. No calibration or validation examples."""

import argparse
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter

import numpy as np

from examples import regionweight as rw
from examples import regionweight_probes as probes
from research import fixedweight_fit as fixed
from research import lookup_oof as oof
from research import regionweight_data as rd
from research import selector_fit
from trustfill import data
from trustfill.api import DATASETS, MASKS
from trustfill.storage import checksum, digest, save_json

PRIOR_RIDGE = 0.01
# L6 was removed by the preregistered S2 test. No second choice on outer scores.
GRID = [
    {"rule": rule, "level": level, "ridge": ridge}
    for level in (1, 3)
    for rule, ridge in (
        ("self", rw.RIDGE),
        ("learned", 0.0),
        ("both", rw.RIDGE),
        ("both", 10 * rw.RIDGE),
    )
]


def choose(losses, *, primary):
    """Apply the band relative to the minimum within each eligible set."""
    if len(losses) != len(GRID) or not np.isfinite(losses).all() or min(losses) < 0:
        raise ValueError("Invalid selection scores")
    indices = [
        i
        for i, p in enumerate(GRID)
        if not primary or (p["level"] > 1 and p["rule"] != "learned")
    ]
    limit = min(losses[i] for i in indices) * 1.001
    # GRID is ordered by level, rule, then increasing self-check ridge.
    return next(i for i in indices if losses[i] <= limit)


@dataclass(frozen=True)
class Features:
    panel: list
    gram: np.ndarray
    regions: tuple
    joint: np.ndarray
    evidence: rw.Evidence
    failed: dict


def features(bank, c, members, names, memo):
    x, means = rd.outer(bank, c, members, names)
    raw, checks = memo(x)
    children, failed = probes.verify(x, raw, checks, names)
    available = [n for n in names if n not in failed]
    if not available:
        raise ValueError("No common probe candidates")
    stats = rw.evidence(x, available, children, raw)
    # From here down, the training evaluator alone sees H and its targets.
    errors = rd.loss_inputs(c, means, names)
    pi = rw.membership(c.mask_kind, 3, rw.depth(x, c.holdout))
    gram = errors @ errors.T / errors.shape[1]
    reference = [members[n]["nrmse"] for n in names]
    if not np.allclose(np.sqrt(gram.diagonal()), reference, rtol=1e-12, atol=1e-15):
        raise ValueError(f"{c.case_id}: different base scores")
    regions = tuple(rw.weighted_gram(errors, mass) for mass in pi)
    design = (pi[:, None] * errors).reshape(3 * len(names), -1)
    return Features(
        names, gram, regions, design @ design.T / design.shape[1], stats, failed
    )


def supported(rows, spec):
    groups = len({c.group_id for c, _ in rows})
    if rows and rows[0][0].dataset == "stem":
        groups = min(groups, spec["stem_frame_limit"])
    return groups >= spec["minimum_groups"]


def prior(rows, spec):
    """Reuse the normalized mean-case-NRMSE objective and solver of #39."""
    cells = {}
    for d in DATASETS:
        local = [(c, rec) for c, rec in rows if c.dataset == d]
        width = len(local[0][1].panel)
        channel = fixed.solve([(c, r.gram) for c, r in local], width, PRIOR_RIDGE)
        cells[d] = {}
        for mask in MASKS:
            subset = [(c, r) for c, r in local if c.mask_kind == mask]

            def shrink(pairs, parent, width=width):
                return fixed.solve(
                    pairs, width, PRIOR_RIDGE, parent, spec["shrink_to_channel"]
                )

            if supported(subset, spec):
                centre = shrink([(c, r.gram) for c, r in subset], channel)
                route = "cell"
            else:
                centre = channel
                route = "fallback_channel"
            anchors, routes = [], []
            for j in range(3):
                pairs = [
                    (c, r.regions[j]) for c, r in subset if r.regions[j] is not None
                ]
                if supported(pairs, spec):
                    anchors.append(shrink(pairs, centre).tolist())
                    routes.append("region")
                else:
                    anchors.append(centre.tolist())
                    routes.append("fallback_cell")
            cells[d][mask] = {
                "cell": centre.tolist(),
                "route": route,
                "regions": anchors,
                "routes": routes,
            }
    return cells


def held_predictions(features, cell, policy):
    """Weight estimation cannot see the held Gram, which is for scoring only."""
    panel = features.panel
    names = [
        n for n in panel if policy["rule"] == "learned" or n not in features.failed
    ]
    current = rw.restrict(cell, panel, names)
    w, routes = rw.weights_for(features.evidence, policy, current)
    full = np.zeros((len(w), len(panel)))
    full[:, [panel.index(n) for n in names]] = w
    return full, routes


def held_loss(record, weights):
    gram = record.gram if len(weights) == 1 else record.joint
    w = weights.ravel()
    return float(np.sqrt(max(w @ gram @ w, 0.0)))


def select(rows, fold, getter, spec):
    splits, held, diagnostics = [], [], {}
    for train, test in selector_fit.inner_splits(rows, fold):
        panels, scores = rd.choose_members(train)
        cells = prior(getter(train, panels), spec)
        splits.append(
            {
                "fit": selector_fit.membership(train),
                "held": selector_fit.membership(test),
                "panels": panels,
                "scores": scores,
                "cells": cells,
            }
        )
        for c, record in getter(test, panels):
            cell = cells[c.dataset][c.mask_kind]
            losses, weights = [], {}
            for policy in GRID:
                w, routes = held_predictions(record, cell, policy)
                losses.append(held_loss(record, w))
                if policy["level"] == 3 and policy["ridge"] == rw.RIDGE:
                    weights[policy["rule"]] = {"w": w.tolist(), "routes": routes}
            held.append((c, losses))
            diagnostics[c.case_id] = {"losses": losses, "weights": weights}
    if {c.case_id for c, _ in rows} != diagnostics.keys() or len(held) != len(rows):
        raise ValueError("Incomplete grouped inner scores")
    losses = fixed.case_weights(held) @ np.asarray([loss for _, loss in held])
    selected = choose(losses, primary=True)
    free = choose(losses, primary=False)
    return {
        "splits": splits,
        "options": GRID,
        "nrmse": losses.tolist(),
        "winner": selected,
        "unrestricted": free,
        "held": diagnostics,
    }


def settings():
    return oof.read("configs/regionweight.json")


def folder(root, mode, fold):
    stage = "quick" if mode == "quick" else "full"
    return root / "regionweight" / stage / str(fold)


def train(root, source, bank, fold, mode):
    start = perf_counter()
    if mode == "quick" and fold != 0:
        raise ValueError("Quick has only one rotation")
    cases = oof.dataset(source, root)
    work = root / "regionweight"
    gate = oof.read(work / "oracle.json")
    if gate["l6"] or gate["gain"] >= 0.01:
        raise ValueError("Grid does not follow S2")
    probe_index = work / "probes/index.json"
    memo = probes.Memo(probe_index, settings()["candidates"])
    index = rd.index_for(bank)
    rows = list(rd.rows_for(bank, cases, mode, fold))
    membership = selector_fit.membership(rows)
    expected = data.select(cases, mode, fold, "train")
    if membership != selector_fit.membership([(c, None) for c in expected]):
        raise ValueError("Incomplete Train split")

    cache = {}

    def getter(subset, panels):
        result = []
        for c, members in subset:
            names = panels[c.dataset]
            key = c.case_id, tuple(names)
            if key not in cache:
                cache[key] = features(bank, c, members, names, memo)
            result.append((c, cache[key]))
        return result

    spec = fixed.settings()
    cv = select(rows, fold, getter, spec)
    panels, scores = rd.choose_members(rows)
    refit = prior(getter(rows, panels), spec)
    choice, free = GRID[cv["winner"]], GRID[cv["unrestricted"]]
    model = {"choice": choice, "panels": panels, "cells": refit}
    rw.validate(model)
    directory = folder(root, mode, fold)
    save_json(directory / "inner.json", cv)
    save_json(directory / "model.pt", model)
    log = dict(
        sha256=checksum(directory / "model.pt"),
        seed=rd.SEED,
        manifest=index["manifest"],
        seconds=perf_counter() - start,
        outer_fold=fold,
        mode=mode,
        train_images=sorted({c.image_id for c, _ in rows}),
        **{f"train_{k}": v for k, v in membership.items()},
        bank_sha256=digest(index),
        config_sha256=digest(settings()),
        probe_sha256=checksum(probe_index),
        inner_sha256=checksum(directory / "inner.json"),
        prior_sha256=digest(spec),
        prior_ridge=PRIOR_RIDGE,
        scores=scores,
        winner=choice,
        unrestricted=free,
    )
    save_json(directory / "training.json", log)
    print(mode, fold, choice, free, cv["nrmse"], log["sha256"], flush=True)


def experiment(root, mode, *, cached=True):
    common, _ = oof.experiments()
    spec = settings()
    methods = {"axes": common["methods"]["axes"]}
    for variant in rw.VARIANTS:
        method = spec["method"]
        params = {"candidates": spec["candidates"], "variant": variant}
        resources = list(method["sources"])
        if cached and variant != "regionweight_learned":
            params["probe_index"] = str(
                root.resolve() / "regionweight/probes/index.json"
            )
            resources.append(params["probe_index"])
        methods[variant] = dict(
            method,
            sources=resources,
            params=params,
            checkpoint=str(folder(root.resolve(), mode, "{fold}") / "model.pt"),
        )
    return dict(common, mode=mode, methods=methods)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("root", "source", "bank"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--mode", choices=("quick", "full"), default="full")
    parser.add_argument("--fold", choices=range(5), type=int, required=True)
    train(**vars(parser.parse_args()))
