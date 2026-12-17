"""Reconcile the grouped fits and compare live outer members on Train before use."""

import argparse
from pathlib import Path

import numpy as np

from examples import regionweight as rw
from examples import regionweight_probes as checks
from research import fixedweight_fit, selector_fit
from research import lookup_oof as oof
from research import regionweight_data as rd
from research import regionweight_fit as fit
from trustfill import data, runner
from trustfill.adapters import checked_prediction
from trustfill.api import DATASETS, MASKS
from trustfill.storage import checksum, digest, save_json


def checked_model(root, bank, cases, mode, fold):
    stage = "quick" if mode == "quick" else "full"
    directory = fit.folder(root, stage, fold)
    model = oof.read(directory / "model.pt")
    log = oof.read(directory / "training.json")
    cv = oof.read(directory / "inner.json")
    rw.validate(model)
    rows = list(rd.rows_for(bank, cases, stage, fold))
    membership = selector_fit.membership(rows)
    panels, screen = rd.choose_members(rows)
    # The memo is a storage optimization only. Verify each independent solver
    # choice against its five columns, including the held-out inner refits.
    available = oof.read(root / "regionweight/probes/index.json")["panels"]
    if panels != available:
        raise ValueError(f"{mode}/{fold}: unsupported refit panel")
    splits = list(selector_fit.inner_splits(rows, fold))
    for (train, test), record in zip(splits, cv["splits"], strict=True):
        if (
            record["panels"] != available
            or record["fit"] != selector_fit.membership(train)
            or record["held"] != selector_fit.membership(test)
            or rd.choose_members(train) != (record["panels"], record["scores"])
        ):
            raise ValueError(f"{mode}/{fold}: inconsistent grouped split")
    gathered = [(c, cv["held"][c.case_id]["losses"]) for c, _ in rows]
    scores = fixedweight_fit.case_weights(gathered) @ np.asarray(
        [v for _, v in gathered]
    )
    if (
        log["sha256"] != checksum(directory / "model.pt")
        or log["inner_sha256"] != checksum(directory / "inner.json")
        or log["probe_sha256"] != checksum(root / "regionweight/probes/index.json")
        or log["config_sha256"] != digest(fit.settings())
        or log["prior_sha256"] != digest(fixedweight_fit.settings())
        or log["prior_ridge"] != fit.PRIOR_RIDGE
        or log["bank_sha256"] != digest(rd.index_for(bank))
        or log["manifest"] != oof.settings()["manifest"]
        or log["seed"] != rd.SEED
        or (log["mode"], log["outer_fold"]) != (stage, fold)
        or log["train_images"] != sorted({c.image_id for c, _ in rows})
        or any(log[f"train_{k}"] != v for k, v in membership.items())
        or cv["options"] != fit.GRID
        or len(cv["held"]) != len(rows)
        or not np.allclose(scores, cv["nrmse"], rtol=0, atol=1e-14)
        or cv["winner"] != fit.choose(scores, primary=True)
        or cv["unrestricted"] != fit.choose(scores, primary=False)
        or log["winner"] != fit.GRID[cv["winner"]]
        or log["unrestricted"] != fit.GRID[cv["unrestricted"]]
        or model["choice"] != log["winner"]
        or model["panels"] != panels
        or screen != log["scores"]
    ):
        raise ValueError(f"{mode}/{fold}: inconsistent training, choice or checkpoint")
    return model, log


def check(root, source, bank):
    cases = oof.dataset(source, root)
    folder = root / "regionweight"
    hashes = {}
    for mode in ("full", "quick"):
        for fold in range(1 if mode == "quick" else data.FOLDS):
            _, log = checked_model(root, bank, cases, mode, fold)
            hashes[f"{mode}/{fold}"] = log["sha256"]
    for mode in ("quick", "standard", "full"):
        cfg = fit.experiment(root, mode)
        runner.validate(cfg)
        save_json(folder / f"{mode}.json", cfg)

    model = oof.read(fit.folder(root, "full", 0) / "model.pt")
    methods = fit.experiment(root, "standard")["methods"]
    train = data.select(cases, "full", 0, "train")
    params, _ = runner.model_config(methods["regionweight"], train, rd.SEED, root, 0)
    predict = rw.build(params)
    memo = checks.Memo(params["probe_index"], params["candidates"])
    seen = set()
    for c, members in rd.rows_for(bank, cases, "full", 0):
        pair = c.dataset, c.mask_kind
        if pair in seen:
            continue
        names = model["panels"][c.dataset]
        x, outer = rd.outer(bank, c, members, names)
        live = checked_prediction(x, predict(x))
        cell = model["cells"][c.dataset][c.mask_kind]
        p, w = rw.predict_from(x, names, cell, model["choice"], outer, memo(x))
        if (
            not np.array_equal(live.mean, p.mean.astype(np.float32))
            or np.min(w) < 0
            or np.max(np.abs(w.sum(axis=0) - 1)) > 1e-12
        ):
            raise ValueError(f"{c.case_id}: different live mixture")
        seen.add(pair)
        if len(seen) == len(DATASETS) * len(MASKS):
            break
    if len(seen) != len(DATASETS) * len(MASKS):
        raise ValueError("Missing pilot cells")
    save_json(
        folder / "freeze.json", {"checkpoints": hashes, "train_parity": len(seen)}
    )
    print(hashes, len(seen))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("root", "source", "bank"):
        parser.add_argument("--" + key, type=Path, required=True)
    check(**vars(parser.parse_args()))
