"""#77. Compare fixed, per-input rules on Train only and freeze one per fold."""

import argparse
from pathlib import Path
from time import perf_counter

import numpy as np

from examples import nearweight as nw
from examples import regionweight_probes as probes
from examples import strongweight
from examples.nearweight_memo import Memo
from research import finalists, selector_fit, strongweight_train
from research import lookup_oof as oof
from research import strongweight_oof as bank
from research.fixedweight_fit import case_weights
from research.regionweight_data import SEED, outer
from trustfill import data, runner
from trustfill.adapters import make_input
from trustfill.api import DATASETS, MASKS
from trustfill.storage import checksum, digest, save_json


def choose(scores, *, unrestricted):
    """Apply the relative band against the minimum of each eligible set."""
    if (
        scores.keys() != nw.GRID.keys()
        or not np.isfinite(list(scores.values())).all()
        or min(scores.values()) < 0
    ):
        raise ValueError("Incomplete or invalid #77 scores")
    keys = [k for k in nw.GRID if unrestricted or k != nw.BASE]
    limit = min(scores[k] for k in keys) * 1.001
    return next(k for k in keys if scores[k] <= limit)


def score_case(base, c, members, memo, diagnose):
    """The estimator sees the masked Input. Only the Train scorer opens H."""
    names = tuple(strongweight.candidates(3, c.dataset == "stem"))
    x, means = outer(base, c, members, names)
    estimates = nw.fits(x, memo.raw(x), nw.GRID)
    h = c.holdout
    y = c.truth[h].astype(float)
    span = np.ptp(c.truth[np.isfinite(c.truth)].astype(float)) or 1.0
    values = np.stack([means[n][h] for n in names]).astype(float)
    reference = np.array([members[n]["nrmse"] for n in names])
    actual = np.sqrt(np.mean(((values - y) / span) ** 2, axis=1))
    if not np.allclose(reference, actual, rtol=1e-12, atol=1e-15):
        raise ValueError(f"{c.case_id}: different base scores")
    losses, ranks = {}, {}
    for key, fit in estimates.items():
        # Keep the adapter's summation order and final Float32 rounding.
        pred = sum(w * v for w, v in zip(fit.weights, values, strict=True))
        error = (pred.astype(np.float32) - y) / span
        losses[key] = float(np.sqrt(np.mean(error**2)))
        if diagnose:
            ranks[key] = strongweight_train.ranking(
                fit.gram, reference, names.index("harmonic")
            )
    return losses, ranks


def diagnosis(rows):
    """Train 0 only. Exclude undefined tau for all variants on the same cases."""
    groups = {
        "all": rows,
        "without_stem": [(c, r) for c, r in rows if c.dataset != "stem"],
    }
    groups.update({m: [(c, r) for c, r in rows if c.mask_kind == m] for m in MASKS})
    result = {}
    for key, subset in groups.items():
        entry = {"cases": len(subset)}
        for metric in ("tau_b", "hit", "regret"):
            paired = [
                (c, [v[n][metric] for n in nw.GRID])
                for c, v in subset
                if all(v[n][metric] is not None for n in nw.GRID)
            ]
            entry[metric + "_cases"] = len(paired)
            entry[metric] = (
                dict(
                    zip(
                        nw.GRID,
                        case_weights(paired) @ np.asarray([s for _, s in paired]),
                        strict=True,
                    )
                )
                if paired
                else None
            )
        result[key] = entry
    return result


def folder(root, mode, fold):
    stage = "quick" if mode == "quick" else "full"
    return root / "nearweight" / stage / str(fold)


def experiment(root, mode, *, cached=True):
    """The same checkpoints also support inference without either prediction bank."""
    common = oof.read("configs/strongweight.json")
    methods = {"axes": common["methods"]["axes"]}
    for variant in nw.VARIANTS:
        method = oof.read("configs/nearweight.json")["method"]
        params = {"variant": variant}
        if cached:
            params["memo"] = str(root.resolve() / "nearweight/memo.json")
            method["sources"].append(params["memo"])
        methods[variant] = dict(
            method,
            params=params,
            checkpoint=str(folder(root.resolve(), mode, "{fold}") / "model.pt"),
        )
    return dict(common, mode=mode, methods=methods)


def select(rows):
    grid = np.asarray([[s[k] for k in nw.GRID] for _, s in rows])
    if len({(c.dataset, c.mask_kind) for c, _ in rows}) != len(DATASETS) * len(MASKS):
        raise ValueError("Incomplete Train cells")
    scores = dict(zip(nw.GRID, case_weights(rows) @ grid, strict=True))
    return {
        "scores": scores,
        "choice": choose(scores, unrestricted=False),
        "free": choose(scores, unrestricted=True),
    }


def train(root, source, base):
    cases = oof.dataset(source, root)
    path = root / "nearweight"
    index = oof.read(path / "probes.json")
    memo = Memo(path / "probes.json")
    if memo.bank != base.resolve() or memo.outer:
        raise ValueError("Expected the locked probe-only memo")
    cache, references = {}, {}
    hashes = {}
    for mode, fold in [("full", k) for k in range(data.FOLDS)] + [("quick", 0)]:
        start = perf_counter()
        train_rows = list(bank.inner_rows(base, cases, mode, fold))
        expected = data.select(cases, mode, fold, "train")
        membership = selector_fit.membership(train_rows)
        if membership != selector_fit.membership([(c, None) for c in expected]):
            raise ValueError("Mismatched Train membership")
        losses, ranks = [], []
        for i, (c, members) in enumerate(train_rows):
            # Each option is stateless and has no parameters fit on other images.
            # Reuse a case loss only when this fold's Train reader supplied the case.
            if c.case_id not in cache:
                scores, rank = score_case(
                    base, c, members, memo, mode == "full" and fold == 0
                )
                cache[c.case_id] = scores
                if rank:
                    ranks.append((c, rank))
                x = make_input(c, {}, SEED)
                references[probes.identity(x)] = {
                    n: {k: members[n][k] for k in ("path", "sha256")}
                    for n in nw.panel(x)
                }
            losses.append((c, cache[c.case_id]))
            if (i + 1) % 500 == 0:
                print(mode, fold, i + 1, len(cache), flush=True)
        if mode == "full" and fold == 0:
            if len(ranks) != len(expected):
                raise ValueError("Incomplete Train-0 diagnosis")
            summary = diagnosis(ranks)
            save_json(path / "diagnosis.json", summary)
            print("Train 0", summary["all"], flush=True)
        result = select(losses)
        directory = folder(root, mode, fold)
        save_json(directory / "losses.json", {c.case_id: s for c, s in losses})
        save_json(directory / "model.pt", {"choice": result["choice"]})
        sha = checksum(directory / "model.pt")
        hashes[f"{mode}/{fold}"] = sha
        log = {
            "sha256": sha,
            "outer_fold": fold,
            "seed": SEED,
            "mode": mode,
            "seconds": perf_counter() - start,
            "manifest": oof.settings()["manifest"],
            "train_images": sorted({c.image_id for c in expected}),
            **{f"train_{k}": v for k, v in membership.items()},
            "bank_sha256": digest(bank.read_index(base)),
            "probes_sha256": checksum(path / "probes.json"),
            "losses_sha256": checksum(directory / "losses.json"),
            "grid": list(nw.GRID.items()),
            **result,
        }
        save_json(directory / "training.json", log)
        print(mode, fold, result, sha, flush=True)
    if references.keys() != index["files"].keys() or len(references) != len(cases):
        raise ValueError("Incomplete visible input index")
    save_json(path / "memo.json", dict(index, outer=references))
    for mode in ("quick", "standard", "full"):
        config = experiment(root, mode)
        runner.validate(config)
        save_json(path / f"{mode}.json", config)
    save_json(
        path / "freeze.json", {"models": hashes, "memo": checksum(path / "memo.json")}
    )
    check(root, cases)


def check(root, cases):
    """Reconcile each decision with its exact Train groups before any evaluation."""
    path = root / "nearweight"
    gate = oof.read(path / "freeze.json")
    if checksum(path / "memo.json") != gate["memo"]:
        raise ValueError("Changed visible input index")
    for mode in ("quick", "full"):
        config = experiment(root, mode)
        count = 1 if mode == "quick" else data.FOLDS
        entry = {
            "checkpoint": True,
            mode: [gate["models"][f"{mode}/{k}"] for k in range(count)],
        }
        for k in range(count):
            roles = runner.split(cases, config, k)
            method = config["methods"][nw.VARIANTS[0]]
            finalists.check_model(method, entry, mode, k, roles)
            dest = folder(root, mode, k)
            log = oof.read(dest / "training.json")
            losses = oof.read(dest / "losses.json")
            rows = [(c, losses[c.case_id]) for c in roles["train"]]
            result = select(rows)
            scores = log["scores"]
            if (
                len(rows) != len(losses)
                or log["losses_sha256"] != checksum(dest / "losses.json")
                or log["probes_sha256"] != checksum(path / "probes.json")
                or log["train_ids_sha256"]
                != selector_fit.membership(rows)["ids_sha256"]
                or log["train_folds"] != selector_fit.membership(rows)["folds"]
                or log["grid"] != [[n, list(v)] for n, v in nw.GRID.items()]
                or log["bank_sha256"]
                != digest(bank.read_index(Path(oof.read(path / "probes.json")["bank"])))
                or log["choice"] != result["choice"]
                or log["free"] != result["free"]
                or any(abs(result["scores"][n] - scores[n]) > 1e-14 for n in nw.GRID)
                or oof.read(dest / "model.pt") != {"choice": result["choice"]}
            ):
                raise ValueError(f"Different selection: {mode}/{k}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "source", "base"):
        parser.add_argument("--" + name, type=Path, required=True)
    train(**vars(parser.parse_args()))
