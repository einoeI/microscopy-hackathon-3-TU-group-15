"""Prespecified spatial contrast when the five-way winner uses r alone.

Use only the four already scored options with finite length. Reuse the primary
prediction and calibration whenever it made the same choice.
"""

import argparse
from collections import defaultdict
from pathlib import Path

from examples import nearweight as nw
from research import finalists
from research import finalists_calibration as calibration
from research import lookup_oof as oof
from research import nearweight_fit as fit
from research.regionweight_data import SEED
from trustfill import data, runner
from trustfill.adapters import checked_prediction, make_input
from trustfill.calibration import Calibrator
from trustfill.storage import checksum, save_json

NAMES = ("spatial", "spatial_shuffled")


def choose(scores):
    """Same band and order, restricted to the four finite lengths."""
    keys = [k for k, (length, _) in nw.GRID.items() if length is not None]
    limit = min(scores[k] for k in keys) * 1.001
    return next(k for k in keys if scores[k] <= limit)


def folder(root, fold):
    return root / "nearweight" / "spatial" / str(fold)


def prepare(root, cases):
    fit.check(root, cases)
    for k in range(data.FOLDS):
        source = fit.folder(root, "full", k)
        log = oof.read(source / "training.json")
        choice = choose(log["scores"])
        dest = folder(root, k)
        save_json(dest / "model.pt", {"choice": choice})
        save_json(
            dest / "training.json",
            dict(
                log,
                choice=choice,
                main=log["choice"],
                sha256=checksum(dest / "model.pt"),
                parent=checksum(source / "training.json"),
            ),
        )
        print(k, choice, checksum(dest / "model.pt"), flush=True)


def decision(root, k):
    src = fit.folder(root, "full", k) / "training.json"
    dest = folder(root, k)
    log = oof.read(src)
    choice = choose(log["scores"])
    if oof.read(dest / "training.json") != dict(
        log,
        choice=choice,
        main=log["choice"],
        sha256=checksum(dest / "model.pt"),
        parent=checksum(src),
    ) or oof.read(dest / "model.pt") != {"choice": choice}:
        raise ValueError(f"{k}: different spatial contrast")
    return choice if choice != log["choice"] else None


def calibrate(root, k, cases, control):
    """Same #32 update and grouped CRPS choice, no redundant validation runs."""
    key = decision(root, k)
    if key is None:
        return
    config = fit.experiment(root, "full")
    roles = runner.split(cases, config, k)
    method = dict(
        config["methods"][nw.VARIANTS[control]],
        checkpoint=str(folder(root, k) / "model.pt"),
    )
    params, _ = runner.model_config(method, roles["train"], SEED, root, k)
    predict = nw.build(params)
    spec = finalists.settings()
    kinds = spec["calibrations"]
    models = {n: Calibrator(n) for n in kinds}
    channels = defaultdict(list)
    for c in roles["calibration"]:
        x = make_input(c, {}, SEED)
        p = checked_prediction(x, predict(x))
        channels[c.dataset].append((c, x, p))
        calibration.update(models, c, x, p)
    scores, skipped, count = calibration.inner_scores(channels, kinds)
    record = {
        "choice": key,
        "selected": calibration.choose(scores, spec),
        "calibration_fold": (k + 1) % 5,
        "inner_cases": count,
        "inner_crps": scores,
        "skipped": skipped,
        "states": {n: dict(m.state(), failed_channels={}) for n, m in models.items()},
    }
    save_json(folder(root, k) / f"{NAMES[control]}.json", record)
    print(k, NAMES[control], key, record["selected"], flush=True)


def states(root, k, name):
    item = oof.read(folder(root, k) / f"{name}.json")
    if (
        item["choice"] != decision(root, k)
        or item["calibration_fold"] != (k + 1) % 5
        or item["selected"]
        != calibration.choose(item["inner_crps"], finalists.settings())
    ):
        raise ValueError("Invalid spatial calibration")
    return item["states"], item["selected"]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", *NAMES))
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--root", type=Path, required=True)
    args = parser.parse_args()
    cases = oof.dataset(args.source, args.root)
    if args.action == "prepare":
        prepare(args.root, cases)
    else:
        fit.check(args.root, cases)
        for k in range(data.FOLDS):
            calibrate(args.root, k, cases, NAMES.index(args.action))
