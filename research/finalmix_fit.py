"""Fit #69 on the three Train partitions, using #39's original selection code."""

import argparse
from importlib.util import module_from_spec
from pathlib import Path
from time import perf_counter
from types import SimpleNamespace

import numpy as np

from examples import finalmix as mix
from research import finalmix_oof as extended
from research import fixedweight_check as check
from research import fixedweight_fit as fit
from research import lookup_oof as oof
from research import selector_fit
from research import strongweight_oof as bank
from trustfill import data
from trustfill.adapters import make_input
from trustfill.api import DATASETS, MASKS
from trustfill.storage import checksum, digest, save_json


def settings():
    return oof.read("configs/finalmix.json")


def engine(columns):
    """Bind the candidate provider in a private module, never mutate shared #39.

    #39 calls fixedweight.names directly in case_gram, fit and held_loss.
    A private instance keeps select, solve, objective, options and winner intact
    and allows multiple candidate sets in the same interpreter.
    """
    module = module_from_spec(fit.__spec__)
    fit.__spec__.loader.exec_module(module)
    module.fixedweight = SimpleNamespace(names=columns)
    return module


def eligible(rows):
    """One predeclared Train-only screen. CS has no columns outside STEM."""
    stem = [(c, m) for c, m in rows if c.dataset == "stem"]
    if not any("cs" in m for _, m in stem):
        return False, {}
    mass = fit.case_weights(stem)
    scores = {n: float(mass @ [m[n]["nrmse"] for _, m in stem]) for n in ("cs", "axes")}
    if not np.isfinite(list(scores.values())).all():
        raise ValueError("Invalid CS screening loss")
    return scores["cs"] < scores["axes"], scores


def sparse_members(models, cs):
    """Select one support per channel *only* from the three inner fits."""
    result = {}
    if len(models) != 3:
        raise ValueError("Expected three inner fits")
    for d in DATASETS:
        keys = mix.names(d, models[0]["tv"], cs)
        weights = {
            k: np.mean(
                [m["cells"][d][mask]["weights"][k] for m in models for mask in MASKS]
            )
            for k in keys
        }
        top = sorted(keys, key=lambda k: -weights[k])[:4]
        result[d] = tuple(k for k in keys if k in top)
    return result


def sparse_refit(rows, cv, cs, spec):
    columns = sparse_members(cv["winner_models"], cs)
    chosen = cv["options"][cv["winner"]]
    projection = {}
    for d, subset in columns.items():
        keys = mix.names(d, True, cs)
        indices = [keys.index(k) for k in subset]
        projection[d] = np.ix_(indices, indices)
    projected = [(c, g[projection[c.dataset]]) for c, g in rows]
    return engine(lambda d, tv: columns[d]).fit(projected, chosen, spec)


def folder(root, mode, fold):
    stage = "quick" if mode == "quick" else "full"
    return root / "finalmix" / stage / str(fold)


def fit_parallel(root, reference, cases, mode, fold):
    start = perf_counter()
    index = extended.read_index(root)
    base = bank.read_index(root / extended.BASE)
    prior = check.checked_model(reference, cases, mode, fold, base)
    old = oof.read(reference / "fixedweight" / mode / str(fold) / "inner.json")
    members = list(extended.inner_rows(root, cases, mode, fold))
    membership = selector_fit.membership(members)
    train = data.select(cases, mode, fold, "train")
    if membership != selector_fit.membership([(c, None) for c in train]):
        raise ValueError("Incomplete Train cases")
    cs, screen = eligible(members)
    solver = engine(lambda d, tv: mix.names(d, tv, cs))
    rows = []
    for c, m in members:
        if not cs:
            m.pop("cs", None)
        rows.append((c, solver.case_gram(root, c, m)))
    spec = fit.settings()
    dense, cv = solver.select(rows, fold, spec)
    if old["splits"] != cv["splits"]:
        raise ValueError("#39 used different inner groups")
    sparse = sparse_refit(rows, cv, cs, spec)
    policies = {"finalmix": dense, "finalmix4": sparse, "fixedweight": prior, "cs": cs}
    mix.validate(dict(policies, start="half"))
    out = folder(root, mode, fold)
    # #39 models come from the corresponding inner fits, never the outer refit.
    save_json(
        out / "parallel.json",
        {
            "policies": policies,
            "cv": cv,
            "fixedweight_inner": old["winner_models"],
            "train": membership,
            "cs_train": screen,
            "bank_sha256": digest(index),
            "config_sha256": digest([settings(), spec]),
            "seconds": perf_counter() - start,
        },
    )
    print(
        mode, fold, membership["cases"], cv["options"][cv["winner"]], screen, flush=True
    )


def rotations():
    return [("quick", 0), *(("full", k) for k in range(data.FOLDS))]


def experiment(root, mode):
    common, _ = oof.experiments()
    spec = settings()
    base = oof.read(spec["base"])["method"]
    cfg = spec["method"]
    method = dict(
        cfg,
        sources=base["sources"] + cfg["sources"],
        checkpoint=str(folder(root.resolve(), mode, "{fold}") / "model.pt"),
    )
    paths = base["params"]["candidates"] | spec["additions"]
    methods = {"axes": common["methods"]["axes"]}
    for variant in mix.VARIANTS:
        methods[variant] = dict(
            method, params={"candidates": paths, "variant": variant}
        )
    return dict(common, mode=mode, methods=methods)


def check_parallel(root, cases, mode, fold):
    file = folder(root, mode, fold) / "parallel.json"
    values = oof.read(file)
    spec = fit.settings()
    cv = values["cv"]
    train = [(c, None) for c in data.select(cases, mode, fold, "train")]
    splits = [
        {"fit": selector_fit.membership(left), "held": selector_fit.membership(right)}
        for left, right in selector_fit.inner_splits(train, fold)
    ]
    if (
        values["bank_sha256"] != digest(extended.read_index(root))
        or values["config_sha256"] != digest([settings(), spec])
        or values["train"] != selector_fit.membership(train)
        or cv["splits"] != splits
        or cv["options"] != fit.options(spec)
        or cv["winner"] != fit.winner(cv["nrmse"], spec)
    ):
        raise ValueError(f"{mode}/{fold}: inconsistent inner selection or Train split")
    return values


def inner_models(values):
    """Key the two inner mixtures by their held partition, not by loop order."""
    cv = values["cv"]
    policies = {}
    for split, old, new in zip(
        cv["splits"], values["fixedweight_inner"], cv["winner_models"], strict=True
    ):
        (held,) = split["held"]["folds"]
        if held in policies or held in split["fit"]["folds"]:
            raise ValueError("Invalid inner partition")
        policies[held] = {"fixedweight": old, "finalmix": new}
    return policies


def losses(case, x, means, policies, start, wave):
    cell = mix.cell_for(policies, start, case.dataset, case.mask_kind)
    first = mix.mix(means, case.dataset, cell)
    last = mix.refine(x, first, start, wave)
    h = case.holdout
    truth = case.truth.astype(float)
    span = np.ptp(truth[np.isfinite(truth)]) or 1.0
    return [
        float(np.sqrt(np.mean(((a[h] - truth[h]) / span) ** 2)))
        for a in (first, last.mean)
    ]


def chain_shard(root, cases, shard, shards):
    """Cross-fit each stage on grouped Train only. No access to other roles."""
    if not 0 <= shard < shards <= 4:
        raise ValueError("Invalid chain shard")
    wave = oof.read(settings()["additions"]["wavelet"])["methods"]["wavelet"]["params"]
    seed = oof.settings()["seed"]
    half = {}
    for mode, fold in rotations():
        out = folder(root, mode, fold)
        values = check_parallel(root, cases, mode, fold)
        inner = inner_models(values)
        target = out / f"chains-{shards}-{shard}.json"
        source = digest(values)
        if target.exists() and oof.read(target)["parallel_sha256"] == source:
            continue
        begin = perf_counter()
        scores = {}
        for case, members in extended.inner_rows(root, cases, mode, fold):
            if case.seed % shards != shard:
                continue
            policies = inner[case.fold]
            cid = case.case_id
            x = make_input(case, {}, seed)
            needed = set()
            for start in mix.STARTS:
                if start != "half" or cid not in half:
                    cell = mix.cell_for(policies, start, case.dataset, case.mask_kind)
                    needed.update(mix.active(case.dataset, cell))
            means = {n: bank.load_mean(root, members[n]) for n in needed}
            # The fixed half/half pair has no fit. Reuse its two scalar losses
            # only after the current Train reader admitted the same case again.
            if cid not in half:
                half[cid] = losses(case, x, means, policies, "half", wave)
            scores[cid] = [
                half[cid],
                *(losses(case, x, means, policies, n, wave) for n in mix.STARTS[1:]),
            ]
            if len(scores) % 100 == 0:
                print(
                    mode, fold, shard, len(scores), perf_counter() - begin, flush=True
                )
        save_json(
            target,
            {
                "parallel_sha256": source,
                "scores": scores,
                "seconds": perf_counter() - begin,
            },
        )
        print(mode, fold, shard, "complete", len(scores), flush=True)


def choose_chain(train, scores):
    if set(scores) != {c.case_id for c in train} or len(scores) != len(train):
        raise ValueError("Expected complete, unique inner predictions")
    values = np.asarray([scores[c.case_id] for c in train], dtype=float)
    if (
        values.shape != (len(train), len(mix.STARTS), 2)
        or not np.isfinite(values).all()
        or (values < 0).any()
    ):
        raise ValueError("Expected paired nonnegative losses for each start")
    mass = fit.case_weights([(c, None) for c in train])
    results = np.einsum("i,ijk->jk", mass, values)
    return mix.STARTS[int(np.argmin(results[:, 1]))], dict(
        zip(mix.STARTS, results.tolist(), strict=True)
    )


def freeze(root, cases, shards):
    for mode, fold in rotations():
        out = folder(root, mode, fold)
        values = check_parallel(root, cases, mode, fold)
        train = data.select(cases, mode, fold, "train")
        scores = {}
        seconds = []
        for i in range(shards):
            part = oof.read(out / f"chains-{shards}-{i}.json")
            expected = {c.case_id for c in train if c.seed % shards == i}
            if (
                part["parallel_sha256"] != digest(values)
                or part["scores"].keys() != expected
            ):
                raise ValueError("Incompatible inner predictions")
            scores.update(part["scores"])
            seconds.append(part["seconds"])
        best, summary = choose_chain(train, scores)
        model = dict(values["policies"], start=best)
        mix.validate(model)
        cv = values["cv"]
        # The unrefined OOF mixture must reproduce #39's analytical objective
        # up to the single rounding of the first-stage payload to Float32.
        if abs(summary["finalmix"][0] - cv["nrmse"][cv["winner"]]) > 1e-6:
            raise ValueError("Inconsistent inner mixture loss")
        save_json(out / "model.pt", model)
        log = {
            "sha256": checksum(out / "model.pt"),
            "shards": shards,
            "parallel_sha256": checksum(out / "parallel.json"),
            "chains_sha256": digest(scores),
            "seconds": values["seconds"] + sum(seconds),
            "mode": mode,
            "outer_fold": fold,
            "train_images": sorted({c.image_id for c in train}),
            **{f"train_{k}": v for k, v in values["train"].items()},
            "bank_sha256": values["bank_sha256"],
            "config_sha256": values["config_sha256"],
            "seed": oof.settings()["seed"],
            "manifest": oof.settings()["manifest"],
            "winner": cv["options"][cv["winner"]],
            "start": best,
            "inner_nrmse": summary,
        }
        save_json(out / "training.json", log)
        print(mode, fold, best, summary, log["sha256"], flush=True)
    for mode in ("quick", "standard", "full"):
        save_json(root / "finalmix" / f"{mode}.json", experiment(root, mode))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("task", choices=("parallel", "chains", "freeze"))
    for key in ("root", "source"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--fixed", type=Path)
    parser.add_argument("--shard", type=int, default=0)
    parser.add_argument("--shards", type=int, choices=range(1, 5), default=1)
    args = parser.parse_args()
    cases = oof.dataset(args.source, args.root)
    if args.task == "parallel":
        if args.fixed is None:
            parser.error("--fixed must point to the verified #39 run root")
        for mode, fold in rotations():
            fit_parallel(args.root, args.fixed, cases, mode, fold)
    elif args.task == "chains":
        chain_shard(args.root, cases, args.shard, args.shards)
    else:
        freeze(args.root, cases, args.shards)
