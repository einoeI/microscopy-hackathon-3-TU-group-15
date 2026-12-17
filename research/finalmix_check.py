"""Verify frozen #69 provenance and compare live inference with Train means."""

import argparse
from pathlib import Path

import numpy as np

from examples import finalmix as mix
from research import finalmix_fit as fit
from research import finalmix_generate as gen
from research import finalmix_oof as extended
from research import lookup_oof as oof
from research import strongweight_oof as bank
from trustfill import data, runner
from trustfill.adapters import checked_prediction, make_input
from trustfill.storage import checksum, digest


def checked_model(root, cases, mode, fold):
    stage = "quick" if mode == "quick" else "full"
    out = fit.folder(root, stage, fold)
    parallel = fit.check_parallel(root, cases, stage, fold)
    log = oof.read(out / "training.json")
    model = oof.read(out / "model.pt")
    mix.validate(model)
    train = data.select(cases, stage, fold, "train")
    scores = {}
    for i in range(log["shards"]):
        record = oof.read(out / f"chains-{log['shards']}-{i}.json")
        if (
            record["parallel_sha256"] != digest(parallel)
            or scores.keys() & record["scores"].keys()
        ):
            raise ValueError(f"{mode}/{fold}: stale or duplicate inner scores")
        scores.update(record["scores"])
    start, summary = fit.choose_chain(train, scores)
    cv = parallel["cv"]
    if (
        log["sha256"] != checksum(out / "model.pt")
        or log["parallel_sha256"] != checksum(out / "parallel.json")
        or log["chains_sha256"] != digest(scores)
        or log["inner_nrmse"] != summary
        or log["start"] != start
        or log["winner"] != cv["options"][cv["winner"]]
        or model != dict(parallel["policies"], start=start)
        or (log["mode"], log["outer_fold"]) != (stage, fold)
        or log["train_images"] != sorted({c.image_id for c in train})
        or any(log["train_" + k] != v for k, v in parallel["train"].items())
        or any(log[k] != parallel[k] for k in ("bank_sha256", "config_sha256"))
        or any(log[k] != oof.settings()[k] for k in ("seed", "manifest"))
    ):
        raise ValueError(f"{mode}/{fold}: incompatible frozen #69 model")
    return model


def replay(means, dataset, cell):
    """Independent application of weights to raw Float32 means in candidate order."""
    keys = mix.active(dataset, cell)
    parts = [np.float64(cell["weights"][n]) * means[n] for n in keys]
    # Avoid a tree reduction, which can differ from sequential summation.
    return np.add.accumulate(parts, axis=0, dtype=np.float64)[-1].astype(np.float32)


def check_fold(root, cases, fold, covered):
    config = fit.experiment(root, "full")
    model = checked_model(root, cases, "full", fold)
    train = data.select(cases, "full", fold, "train")
    predictors = {}
    for n in mix.VARIANTS:
        params, _ = runner.model_config(
            config["methods"][n], train, config["seed"] + fold, root, fold
        )
        predictors[n] = mix.build(params)
    # All 30 pilot cells on fold 0, then cover any remaining active
    # candidates (notably CS and TV) on that rotation's own Train cases.
    chosen = set()
    for c in train:
        cell = mix.cell_for(model, "finalmix", c.dataset, c.mask_kind)
        names = set(mix.active(c.dataset, cell))
        if names - covered:
            chosen.add(c.case_id)
            covered.update(names)
    if fold == 0:
        chosen.update(c.case_id for c in gen.pilot_cases(cases))
    if not chosen:
        return 0
    wave = gen.method("wavelet")["params"]
    count = 0
    for case, members in extended.inner_rows(root, cases, "full", fold):
        if case.case_id not in chosen:
            continue
        x = make_input(case, {}, config["seed"])
        means = {n: bank.load_mean(root, m) for n, m in members.items()}
        for name, predict in predictors.items():
            cell = mix.cell_for(model, name, x.dataset, x.mask_kind)
            expected = replay(means, x.dataset, cell)
            if name == "finalmix_refine":
                expected = mix.refine(x, expected, model["start"], wave).mean
            actual = checked_prediction(x, predict(x))
            if not np.array_equal(expected, actual.mean):
                raise ValueError(f"{case.case_id}: different live {name} mean")
            if actual.metadata["candidates"].keys() != set(mix.active(x.dataset, cell)):
                raise ValueError(f"{case.case_id}: inconsistent active members")
        count += 1
    if count != len(chosen):
        raise ValueError("Missing pilot cases")
    return count


def check_train(root, cases):
    covered = set()
    count = sum(check_fold(root, cases, k, covered) for k in range(data.FOLDS))
    print(
        f"{count} Train cases, {count * len(mix.VARIANTS)} live means match",
        sorted(covered),
        flush=True,
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("root", "source"):
        parser.add_argument("--" + key, type=Path, required=True)
    args = parser.parse_args()
    check_train(args.root, oof.dataset(args.source, args.root))
