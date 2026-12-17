"""Fit #35 inside Train only. No calibrated candidate outputs enter this module."""

import argparse
import time
from collections import defaultdict
from importlib.metadata import version
from pathlib import Path
from statistics import mean

import numpy as np

from examples import selector
from examples.lookup import candidates
from research import lookup_fit as lookup
from research import lookup_oof as oof
from research.selector_bank import checked_index
from trustfill import data
from trustfill.adapters import make_input
from trustfill.api import DATASETS, MASKS
from trustfill.storage import checksum, digest, save_json


def settings():
    return oof.read("configs/selector.json")


def variants(spec):
    choices = [{"kind": "ridge", "rate": a} for a in spec["ridge_alpha_per_case"]]
    forest = spec["extra_trees"].copy()
    for n in forest.pop("min_samples_leaf"):
        choices.append({"kind": "trees", "min_samples_leaf": n, **forest})
    return choices


def _node(tree, i=0):
    """Export just splits and leaves, without pickled Python objects."""
    if tree.children_left[i] == -1:
        return tree.value[i, :, 0].tolist()
    return {
        "feature": int(tree.feature[i]),
        "threshold": float(tree.threshold[i]),
        "left": _node(tree, tree.children_left[i]),
        "right": _node(tree, tree.children_right[i]),
    }


def regress(x, y, option, seed):
    from sklearn.ensemble import ExtraTreesRegressor
    from sklearn.linear_model import Ridge
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler

    params = option.copy()
    kind = params.pop("kind")
    if kind == "ridge":
        reg = Ridge(alpha=len(x) * params["rate"])
        fit = make_pipeline(StandardScaler(), reg).fit(x, y)
        model = {
            "kind": kind,
            "mean": fit[0].mean_.tolist(),
            "scale": fit[0].scale_.tolist(),
            "coef": reg.coef_.tolist(),
            "intercept": reg.intercept_.tolist(),
        }
    elif kind == "trees":
        fit = ExtraTreesRegressor(random_state=seed, n_jobs=1, **params).fit(x, y)
        model = {"kind": kind, "trees": [_node(t.tree_) for t in fit.estimators_]}
    else:
        raise ValueError(f"Unknown selector variant {kind}")
    return fit, model


def fit_channels(rows, values, table, option, seed):
    """No cross-channel targets. The Fourier column exists only for STEM."""
    channels = {}
    for dataset in DATASETS:
        fallback = {
            mask: {"route": cell["route"], "selected": cell["selected"]}
            for mask, cell in table["cells"][dataset].items()
            if cell["route"] != "cell"
        }
        channels[dataset] = {"fallback": fallback}
        if len(fallback) == len(MASKS):
            continue
        subset = [(c, m) for c, m in rows if c.dataset == dataset]
        x = np.array([values[c.case_id] for c, _ in subset])
        y = np.array([[m[n]["nrmse"] for n in candidates(dataset)] for _, m in subset])
        fit, model = regress(x, y, option, seed)
        exported = np.array([selector.estimate(model, v) for v in x])
        np.testing.assert_allclose(exported, fit.predict(x), atol=1e-12, rtol=1e-12)
        channels[dataset]["regressor"] = model
    return {"channels": channels}


def paired_loss(rows, decisions):
    """Use the NRMSE of the chosen reconstruction, not the regression residual."""
    images = defaultdict(list)
    cells = defaultdict(list)
    for c, members in rows:
        selected = decisions[c.case_id]["selected"]
        images[c.dataset, c.mask_kind, c.image_id].append(members[selected]["nrmse"])
    for (dataset, mask, _), repeats in images.items():
        cells[dataset, mask].append(mean(repeats))
    return mean(mean(scores) for scores in cells.values())


def membership(rows):
    return {
        "folds": sorted({c.fold for c, _ in rows}),
        "groups": sorted({c.group_id for c, _ in rows}),
        "cases": len(rows),
        "ids_sha256": lookup.id_hash(c.case_id for c, _ in rows),
    }


def inner_splits(rows, outer):
    from sklearn.model_selection import PredefinedSplit

    parts = [c.fold for c, _ in rows]
    if set(parts) != set(range(data.FOLDS)) - {outer, (outer + 1) % data.FOLDS}:
        raise ValueError("Expected exactly the three Train folds")
    if len({c.case_id for c, _ in rows}) != len(rows):
        raise ValueError("Duplicate training case")
    for train, held in PredefinedSplit(parts).split():
        left, right = [rows[i] for i in train], [rows[i] for i in held]
        if {c.group_id for c, _ in left} & {c.group_id for c, _ in right}:
            raise ValueError("Leaking inner group")
        yield left, right


def select(rows, values, outer, spec, seed):
    """Evaluate every variant out of group, then refit only the inner winner."""
    options = variants(spec)
    predictions = [{} for _ in options]
    splits = []
    for train, held in inner_splits(rows, outer):
        table = lookup.fit(train, spec["minimum_groups"])
        splits.append({"fit": membership(train), "held": membership(held)})
        for option, decisions in zip(options, predictions, strict=True):
            model = fit_channels(train, values, table, option, seed)
            for c, _ in held:
                decisions[c.case_id] = selector.choose(
                    model, c.dataset, c.mask_kind, values[c.case_id]
                )

    scores = [paired_loss(rows, decisions) for decisions in predictions]
    best = int(np.argmin(scores))
    table = lookup.fit(rows, spec["minimum_groups"])
    model = fit_channels(rows, values, table, options[best], seed)
    cv = {
        "splits": splits,
        "options": options,
        "nrmse": scores,
        "winner": best,
        "decisions": predictions[best],
    }
    return model, cv


def train(root, bank, cases, mode, fold, index, values):
    start = time.perf_counter()
    spec = settings()
    rows = list(oof.inner_rows(bank, cases, mode, fold))
    selected = membership(rows)
    expected = data.select(cases, mode, fold, "train")
    if selected["ids_sha256"] != lookup.id_hash(c.case_id for c in expected):
        raise ValueError("Incomplete Train cases")
    # Cache only stateless, visible-input features, never fitted transformations.
    for c, _ in rows:
        if c.case_id not in values:
            values[c.case_id] = selector.features(make_input(c, {}, index["seed"]))
    model, cv = select(rows, values, fold, spec, index["seed"])
    model.update(
        candidates=list(selector.PREDICT),
        features=list(selector.FEATURES),
        params={n: m["method"].get("params", {}) for n, m in index["catalog"].items()},
    )
    folder = root / "selector" / mode / str(fold)
    checkpoint = folder / "model.pt"
    save_json(checkpoint, model)
    save_json(folder / "inner.json", cv)
    save_json(
        folder / "training.json",
        {
            "sha256": checksum(checkpoint),
            "seconds": time.perf_counter() - start,
            "manifest": index["manifest"],
            "seed": index["seed"],
            "outer_fold": fold,
            "mode": mode,
            "train_images": sorted({c.image_id for c, _ in rows}),
            **{f"train_{k}": v for k, v in selected.items()},
            "bank_sha256": digest(index),
            "config_sha256": digest(spec),
            "inner_sha256": checksum(folder / "inner.json"),
            "scikit_learn": version("scikit-learn"),
            "winner": cv["options"][cv["winner"]],
        },
    )
    print(
        f"{mode} fold {fold}: {len(rows)} Train, option {cv['winner']}, {cv['nrmse']}",
        flush=True,
    )


def experiment(root, mode):
    common, _ = oof.experiments()
    # Full fold 0 and Standard have identical Train sets. Use one checkpoint.
    checkpoint_mode = "quick" if mode == "quick" else "full"
    method = dict(
        settings()["method"],
        checkpoint=str(
            root.resolve() / "selector" / checkpoint_mode / "{fold}" / "model.pt"
        ),
    )
    return dict(
        common,
        mode=mode,
        methods={"axes": common["methods"]["axes"], "selector": method},
    )


def prepare(root, bank, cases):
    index = checked_index(root, bank)
    values = {}
    for mode in ("quick", "full"):
        for fold in range(1 if mode == "quick" else data.FOLDS):
            train(root, bank, cases, mode, fold, index, values)
    for mode in ("quick", "standard", "full"):
        save_json(root / "selector" / f"{mode}.json", experiment(root, mode))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--bank", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    args = parser.parse_args()
    prepare(args.root, args.bank, oof.dataset(args.source, args.root))
