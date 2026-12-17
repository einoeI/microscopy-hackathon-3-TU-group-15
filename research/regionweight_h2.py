"""H2 on inner held predictions, with cross-fitted sigma within the two fit folds."""

import argparse
from pathlib import Path

import numpy as np

from examples import regionweight as rw
from examples import regionweight_probes as checks
from research import fixedweight_fit, selector_fit
from research import lookup_oof as oof
from research import regionweight_data as rd
from research import regionweight_fit as fit
from research import regionweight_stats as stats
from trustfill.adapters import checked_array, checked_prediction
from trustfill.api import Prediction
from trustfill.calibration import Calibrator
from trustfill.metrics import evaluate
from trustfill.storage import checksum, save_json

RULES = ("both", "self")


def predict(x, means, record, weights):
    names = record.panel
    pi = rw.membership(x.mask_kind, 3, rw.depth(x, x.mask))
    return checked_prediction(x, Prediction(rw.blend(x, means, names, weights, pi)[0]))


def calibration(bank, train, features, panels):
    """Refit the anchors on one fit partition to measure errors on the other."""
    result = {rule: Calibrator("constant") for rule in RULES}
    folds = sorted({c.fold for c, _ in train})
    if len(folds) != 2:
        raise ValueError("Expected the two inner fit partitions")
    for test in folds:
        fit_rows = [(c, features[c.case_id]) for c, _ in train if c.fold != test]
        model = fit.prior(fit_rows, fixedweight_fit.settings())
        for c, members in train:
            if c.fold != test:
                continue
            x, means = rd.outer(bank, c, members, panels[c.dataset])
            record = features[c.case_id]
            cell = model[c.dataset][c.mask_kind]
            for rule, cal in result.items():
                policy = {"rule": rule, "level": 3, "ridge": rw.RIDGE}
                weights, _ = fit.held_predictions(record, cell, policy)
                p = predict(x, means, record, weights)
                cal.update(x, p, c.truth, c.holdout, c.image_id, c.group_id)
    return result


def compare(root, bank, cases, fold):
    directory = fit.folder(root, "full", fold)
    if (
        checksum(directory / "inner.json")
        != oof.read(directory / "training.json")["inner_sha256"]
    ):
        raise ValueError("Changed inner predictions")
    cv = oof.read(directory / "inner.json")
    rows = list(rd.rows_for(bank, cases, "full", fold))
    memo = checks.Memo(
        root / "regionweight/probes/index.json", fit.settings()["candidates"]
    )
    entries, features = {}, {}
    for split, (train, test) in zip(
        cv["splits"], selector_fit.inner_splits(rows, fold), strict=True
    ):
        panels, scores = rd.choose_members(train)
        if (
            split["panels"] != panels
            or split["scores"] != scores
            or split["held"] != selector_fit.membership(test)
        ):
            raise ValueError("Different H2 split")
        for c, members in rows:
            panel = panels[c.dataset]
            if c.case_id not in features or features[c.case_id].panel != panel:
                features[c.case_id] = fit.features(bank, c, members, panel, memo)
        calibrators = calibration(bank, train, features, panels)
        for c, members in test:
            ref = cv["held"][c.case_id]
            record = features[c.case_id]
            x, means = rd.outer(bank, c, members, panels[c.dataset])
            mass = rw.membership(x.mask_kind, 3, rw.depth(x, x.mask)).sum(axis=1)
            sparse = np.any((mass > 0) & (record.evidence.pixels < rw.MIN_PIXELS))
            pair = []
            for rule in RULES:
                w = np.asarray(ref["weights"][rule]["w"])
                p = predict(x, means, record, w)
                sd = checked_array(
                    calibrators[rule].predict(x, p), x, "std", sigma=True
                )
                values = evaluate(c.truth, c.holdout, p.mean, sd)
                if abs(values["nrmse"] - fit.held_loss(record, w)) > 1e-6:
                    raise ValueError("Different H2 inner prediction")
                pair.extend([values["nrmse"], values["crps"]])
            entries[c.case_id] = {"pair": pair, "sparse": bool(sparse)}
    if entries.keys() != cv["held"].keys():
        raise ValueError("Incomplete H2 scores")
    save_json(directory / "h2.json", entries)


def summarize(root, cases):
    by_id = {c.case_id: c for c in cases}
    pooled = {key: [] for key in by_id}
    output = {}

    def scope(entries):
        pairs = [(by_id[k], v["pair"]) for k, v in entries.items()]
        result = stats.subsets(pairs)
        for key, subset in (
            ("cutoff", [(c, v) for c, v in pairs if c.mask_kind == "cutoff"]),
            ("sparse", [(c, v) for c, v in pairs if entries[c.case_id]["sparse"]]),
            (
                "supported",
                [(c, v) for c, v in pairs if not entries[c.case_id]["sparse"]],
            ),
        ):
            if subset:
                result[key] = stats.paired(subset)
                other = [(c, v) for c, v in subset if c.dataset != "stem"]
                if other:
                    result[key + "_without_stem"] = stats.paired(other)
        return result

    for fold in range(5):
        rows = oof.read(fit.folder(root, "full", fold) / "h2.json")
        output[str(fold)] = scope(rows)
        for k, v in rows.items():
            pooled[k].append(v)
    table = {}
    for key, values in pooled.items():
        if len(values) != 3 or len({v["sparse"] for v in values}) != 1:
            raise ValueError("Different inner coverage")
        table[key] = {
            "sparse": values[0]["sparse"],
            "pair": np.mean([v["pair"] for v in values], axis=0).tolist(),
        }
    output["pooled"] = scope(table)
    save_json(root / "regionweight/h2.json", output)
    return output


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("root", "source", "bank"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--fold", choices=range(5), type=int)
    args = parser.parse_args()
    cases = oof.dataset(args.source, args.root)
    if args.fold is None:
        print(summarize(args.root, cases)["pooled"])
    else:
        compare(args.root, args.bank, cases, args.fold)
