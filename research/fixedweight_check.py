"""Verify #39 checkpoints and compare live inference to #61 on Train only."""

import argparse
from pathlib import Path

import numpy as np

from examples import fixedweight
from research import fixedweight_fit as fit
from research import lookup_oof as oof
from research import selector_fit
from research import strongweight_oof as bank
from trustfill import data, runner
from trustfill.adapters import checked_prediction, make_input
from trustfill.api import DATASETS, MASKS
from trustfill.storage import checksum, digest


def checked_model(root, cases, mode, fold, index):
    stage = "quick" if mode == "quick" else "full"
    folder = root / "fixedweight" / stage / str(fold)
    model = oof.read(folder / "model.pt")
    fixedweight.validate(model)
    log = oof.read(folder / "training.json")
    cv = oof.read(folder / "inner.json")
    spec = fit.settings()
    train = data.select(cases, stage, fold, "train")
    membership = selector_fit.membership([(c, None) for c in train])
    parts = sorted(set(range(data.FOLDS)) - {fold, (fold + 1) % data.FOLDS})
    splits = [
        {
            "fit": selector_fit.membership([(c, None) for c in train if c.fold != k]),
            "held": selector_fit.membership([(c, None) for c in train if c.fold == k]),
        }
        for k in parts
    ]
    if (
        log["sha256"] != checksum(folder / "model.pt")
        or log["inner_sha256"] != checksum(folder / "inner.json")
        or log["config_sha256"] != digest(spec)
        or log["bank_sha256"] != digest(index)
        or log["manifest"] != index["manifest"]
        or log["seed"] != index["seed"]
        or (log["mode"], log["outer_fold"]) != (stage, fold)
        or log["train_images"] != sorted({c.image_id for c in train})
        or any(log[f"train_{k}"] != v for k, v in membership.items())
        or cv["splits"] != splits
        or cv["options"] != fit.options(spec)
        or cv["winner"] != fit.winner(cv["nrmse"], spec)
        or log["winner"] != cv["options"][cv["winner"]]
        or log["winner"]["tv"] != model["tv"]
    ):
        raise ValueError(f"{mode}/{fold}: inconsistent training or inner splits")
    return model


def mix(means, dataset, cell):
    """Independent bank calculation. Do not normalize unit weights a second time."""
    w = cell["weights"]
    names = fixedweight.names(dataset, "tv" in w)
    contributions = [np.float64(w[n]) * means[n] for n in names if w[n] > 0]
    return np.sum(contributions, axis=0, dtype=np.float64).astype(np.float32)


def check_train(root, source_bank, cases):
    index = bank.read_index(source_bank)
    config = fit.experiment(root, "full")
    model = checked_model(root, cases, "full", 0, index)
    train = data.select(cases, "full", 0, "train")
    params, _ = runner.model_config(
        config["methods"]["fixedweight"], train, config["seed"], root, 0
    )
    predict = fixedweight.build(params)
    checked = set()
    for c, members in bank.inner_rows(source_bank, cases, "full", 0):
        key = c.dataset, c.mask_kind
        if key in checked:
            continue
        x = make_input(c, params, index["seed"])
        p = checked_prediction(x, predict(x))
        cell = model["cells"][c.dataset][c.mask_kind]
        means = {n: bank.load_mean(source_bank, m) for n, m in members.items()}
        if not np.array_equal(p.mean, mix(means, c.dataset, cell)):
            raise ValueError(f"Different Float32 mixture for {c.case_id}")
        checked.add(key)
        if len(checked) == len(DATASETS) * len(MASKS):
            print(f"{len(checked)} Train cells matched bit for bit")
            return
    raise ValueError("Missing pilot cells")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("root", "bank", "source"):
        parser.add_argument("--" + key, type=Path, required=True)
    args = parser.parse_args()
    check_train(args.root, args.bank, oof.dataset(args.source, args.root))
