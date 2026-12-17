"""Audit lookup choices and compare paired predictions, including nested fallbacks."""

import argparse
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean

import numpy as np

from examples.lookup import candidates, choice
from research import lookup_fit as fit
from research import lookup_oof as oof
from research.nlm_paths import _routes as nlm_routes
from research.patch_report import _summary, fallback_map
from trustfill import data
from trustfill.adapters import make_input
from trustfill.api import Prediction
from trustfill.calibration import Calibrator
from trustfill.metrics import METRICS, evaluate
from trustfill.report import report
from trustfill.storage import checksum, save_json

METHODS = ("lookup", "fixed", "channel", "patch_smooth", "axes")
PAIR = ("lookup", "axes")


def scores(rows, names=METHODS):
    return [rows[n][metric] for n in names for metric in ("nrmse", "crps")]


def pixel_routes(case, selected, metadata):
    """Disjoint paths on H, never on the original gaps."""
    h = case.holdout
    missing = h | np.isnan(case.truth)
    if selected == "fourier":
        yield "fourier/" + (metadata["fallback"] or "lattice"), h
        return
    if selected == "patch_smooth":
        yield "patch_smooth", h
        return
    if selected == "patch":
        fallback = h & fallback_map(missing, metadata)
    elif selected == "nlm":
        fallback = dict(nlm_routes(case, metadata))["fallback"]
    elif selected == "axes":
        fallback = h
    else:
        raise ValueError(f"Unknown member {selected}")
    prefix = selected + "/"
    if selected != "axes":
        yield prefix + "supported", h & ~fallback
        prefix += "fallback/"
    if case.mask_kind == "cutoff":
        yield prefix + "cutoff_median", fallback
    else:
        row = (~missing).any(axis=1, keepdims=True)
        col = (~missing).any(axis=0, keepdims=True)
        yield prefix + "both_axes", fallback & row & col
        yield prefix + "one_axis", fallback & (row ^ col)
        yield prefix + "no_axis_median", fallback & ~row & ~col


def load_pair(run, case, rows):
    arrays = {}
    for name in PAIR:
        path = run / name / str(case.fold) / f"{case.case_id}.npz"
        with np.load(path, allow_pickle=False) as archive:
            if json.loads(str(archive["row"])) != rows[name]:
                raise ValueError(f"{name}: unpaired archive for {case.case_id}")
            arrays[name] = archive["mean"], archive["std"]
            if name == "lookup":
                metadata = json.loads(str(archive["metadata"]))
    return arrays, metadata


def paths(case, arrays, meta, pair):
    n = int(case.holdout.sum())
    selected = meta["selected"]
    yield "choice/" + meta["route"], n, pair
    yield "member/" + selected, n, pair
    yield f"{meta['route']}/{selected}", n, pair
    count, back = 0, np.zeros_like(case.holdout)
    fallback_scores = []
    for route, pixels in pixel_routes(case, selected, meta["member"]):
        size = int(pixels.sum())
        if not size:
            continue
        count += size
        if "/fallback/" in route:
            back |= pixels
            if not np.array_equal(
                arrays["lookup"][0][pixels], arrays["axes"][0][pixels]
            ):
                raise ValueError(f"Fallback differs from axes for {case.case_id}")
        values = pair
        if size != n:
            values = scores(
                {name: evaluate(case.truth, pixels, *arrays[name]) for name in PAIR},
                PAIR,
            )
        yield "pixels/" + route, size, values
        if "/fallback/" in route:
            fallback_scores.append(values)
    if count != n:
        raise ValueError(f"Incomplete pixel paths for {case.case_id}")
    if selected in ("patch", "nlm"):
        size = int(back.sum())
        kind = "supported" if not size else "fallback" if size == n else "mixed"
        yield f"cases/{selected}/{kind}", n, pair
        if size:
            values = (
                fallback_scores[0]
                if len(fallback_scores) == 1
                else scores(
                    {name: evaluate(case.truth, back, *arrays[name]) for name in PAIR},
                    PAIR,
                )
            )
            yield f"pixels/{selected}/fallback", size, values


def controls(pair, members, model, case, mode):
    """Fixed policies keep one method for all six masks of a channel.

    Thus constant calibration equals that member's channel calibration. Use
    this identity in Full only, after checking all nine metrics in Standard.
    """
    result = pair.copy()
    for policy in METHODS[1:]:
        name = (
            choice(model, policy, case.dataset, case.mask_kind)[0]
            if policy in ("fixed", "channel")
            else policy
        )
        reference = members[name]
        if policy not in result and mode == "full":
            result[policy] = dict(reference, method=policy, member=name)
        if mode != "quick" and any(result[policy][k] != reference[k] for k in METRICS):
            raise ValueError(f"Unmatched {policy} and {name} for {case.case_id}")
    return result


def summarize(rows):
    result = _summary(rows, METHODS)
    groups = defaultdict(list)
    for row in rows:
        c = row[0]
        groups[c.dataset, c.mask_kind].append(row)
    cells = [_summary(v, METHODS) for v in groups.values()]
    result["paired"] = {}
    for name in METHODS[1:]:
        diffs = np.array([np.subtract(cell["lookup"], cell[name]) for cell in cells])
        result["paired"][name] = {
            "delta": np.subtract(result["lookup"], result[name]).tolist(),
            "wins": (diffs < 0).sum(axis=0).tolist(),
            "ties": (diffs == 0).sum(axis=0).tolist(),
            "losses": (diffs > 0).sum(axis=0).tolist(),
        }
    return result


def sensitivity(rows):
    """Delete one entire provenance group at a time, keeping all 30 cells."""
    estimates = []
    for group in sorted({c.group_id for c, _, _ in rows}):
        rest = _summary([r for r in rows if r[0].group_id != group], METHODS)
        if rest["groups"] == 30:
            estimates.append(
                [np.subtract(rest["lookup"], rest[n]) for n in METHODS[1:]]
            )
    if not estimates:
        return {}
    return {
        name: {
            "min": np.min(values, axis=0).tolist(),
            "max": np.max(values, axis=0).tolist(),
        }
        for name, values in zip(
            METHODS[1:], np.transpose(estimates, (1, 0, 2)), strict=True
        )
    }


def ranks(cases, bank, table):
    """Descriptive outer ranks only. No path from these results back to fit."""
    images = defaultdict(lambda: defaultdict(list))
    for c in cases:
        images[c.dataset, c.mask_kind][c.image_id].append(bank[c.case_id])
    result = {}
    for (dataset, mask), grouped in images.items():
        cell = table["cells"][dataset][mask]
        losses = {
            n: mean(
                mean(row["members"][n]["nrmse"] for row in repeats)
                for repeats in grouped.values()
            )
            for n in candidates(dataset)
        }
        result[f"{dataset}/{mask}"] = {
            "train_rank": cell["rank"],
            "selected": cell["selected"],
            "route": cell["route"],
            "channel": table["channels"][dataset],
            "fixed": table["fixed"],
            "outer_rank": fit.rank(losses),
            "outer_nrmse": losses,
        }
    return result


def checked_fold(root, cases, mode, fold, index):
    model_dir = root / "lookup" / mode / str(fold)
    model = oof.read(model_dir / "model.pt")
    table = oof.read(model_dir / "selection.json")
    training = oof.read(model_dir / "training.json")
    train = data.select(cases, mode, fold, "train")
    minimum = oof.settings()["minimum_groups"]
    if (
        checksum(model_dir / "model.pt") != training["sha256"]
        or training["minimum_groups"] != minimum
        or training["train_groups"] != sorted({c.group_id for c in train})
        or fit.id_hash(c.case_id for c in train) != training["train_ids_sha256"]
        or table != fit.fit(oof.inner_rows(root, cases, mode, fold), minimum)
        or model != fit.model_from_table(table, index["catalog"])
    ):
        raise ValueError(f"Invalid Fold {fold} artifacts")
    part = root / "lookup" / "oof" / f"{fold}.json"
    if checksum(part) != index["parts"][str(fold)]:
        raise ValueError(f"Changed validation predictions for fold {fold}")
    return model, table, oof.read(part)


def check_calibration(run, cases, mode, fold, index, model):
    """Rebuild the runner's sigma from the selected raw means on Calibration alone."""
    cal_fold = (fold + 1) % data.FOLDS
    part = run.parent / "lookup" / "oof" / f"{cal_fold}.json"
    if checksum(part) != index["parts"][str(cal_fold)]:
        raise ValueError(f"Changed calibration data for fold {fold}")
    bank = oof.read(part)
    calibrator = Calibrator("constant")
    for c in data.select(cases, mode, fold, "calibration"):
        name, _ = choice(model, "lookup", c.dataset, c.mask_kind)
        member = bank[c.case_id]["members"][name]
        x = make_input(c, {}, index["seed"])
        p = Prediction(oof.load_mean(run.parent, member))
        calibrator.update(x, p, c.truth, c.holdout, c.image_id, c.group_id)
    saved = oof.read(run / "lookup" / str(fold) / "calibration.json")
    if saved != dict(calibrator.state(), failed_channels={}):
        raise ValueError(f"Lookup calibration mismatch in fold {fold}")


def analyze(run, source):
    root = run.parent
    mode = oof.read(run / "run.json")["config"]["mode"]
    cases = oof.dataset(source, root)
    info, primary = oof.checked_run(run, fit.experiment(root, mode), cases)
    folder = root / "lookup" / "oof"
    index = oof.read(folder / "index.json")
    common, fourier = (root / name for name in index["runs"])
    common_cfg, stem_cfg = oof.experiments()
    _, universal = oof.checked_run(common, common_cfg, cases)
    _, specialist = oof.checked_run(fourier, stem_cfg, cases)
    summaries, routes, times = defaultdict(list), defaultdict(list), defaultdict(float)
    rotations, merged = {}, []
    tuning = {c.image_id for c in data.select(cases, "full", 0, "train")}
    for fold in info["folds"]:
        model, table, bank = checked_fold(root, cases, mode, fold, index)
        check_calibration(run, cases, mode, fold, index, model)
        validation = data.select(cases, mode, fold, "validation")
        images = {c.image_id for c in validation}
        stem = {c.image_id for c in validation if c.dataset == "stem"}
        rotations[fold] = {
            "cases": len(validation),
            "ids_sha256": fit.id_hash(c.case_id for c in validation),
            "images": len(images),
            "tuning_overlap": len(images & tuning),
            "stem": len(stem),
            "stem_tuning_overlap": len(stem & tuning),
            "stem_lattice": 0,
            "stem_cases": 0,
            "ranks": ranks(validation, bank, table),
        }
        for case in validation:
            key = case.case_id
            base = universal[key].copy()
            if key in specialist:
                base["fourier"] = specialist[key]["fourier"]
                with np.load(
                    root / bank[key]["members"]["fourier"]["path"], allow_pickle=False
                ) as archive:
                    lattice = json.loads(str(archive["metadata"]))["fallback"] is None
                rotations[fold]["stem_lattice"] += int(lattice)
                rotations[fold]["stem_cases"] += 1
            rows = controls(primary[key], base, model, case, mode)
            arrays, metadata = load_pair(run, case, primary[key])
            selected, route = choice(model, "lookup", case.dataset, case.mask_kind)
            member = bank[key]["members"][selected]
            cell = table["cells"][case.dataset][case.mask_kind]
            if (
                (selected, route) != (cell["selected"], cell["route"])
                or (metadata["selected"], metadata["route"]) != (selected, route)
                or oof.mean_hash(arrays["lookup"][0]) != member["sha256"]
                or rows["lookup"]["nrmse"] != member["nrmse"]
            ):
                raise ValueError(f"Prediction does not match frozen choice for {key}")
            merged.extend(rows.values())
            for name in METHODS:
                times[name] += rows[name]["inference_s"]
            scopes = [
                "all",
                f"fold/{fold}",
                f"dataset/{case.dataset}",
                f"mask/{case.mask_kind}",
                f"fold/{fold}/{case.dataset}",
                f"fold/{fold}/mask/{case.mask_kind}",
                f"cell/{case.dataset}/{case.mask_kind}",
                "tuning_overlap" if case.image_id in tuning else "outside_tuning",
            ]
            if case.dataset != "stem":
                scopes.append("without_stem")
            if case.mask_kind != "cutoff":
                scopes.append("without_cutoff")
            for scope in scopes:
                summaries[scope].append(
                    (case, rows["lookup"]["n_holdout"], scores(rows))
                )
            for path, pixels, values in paths(
                case, arrays, metadata, scores(rows, PAIR)
            ):
                for scope in ("all", f"fold/{fold}"):
                    routes[scope + "/" + path].append((case, pixels, values))

    out = run / "lookup"
    report(
        merged, oof.read("configs/ranking.json"), out / "paired", calibration="constant"
    )
    results = {
        "manifest": info["manifest"],
        "ids_sha256": fit.id_hash(primary),
        "rotations": rotations,
        "inference_s": dict(times),
        "summary": {k: summarize(v) for k, v in summaries.items()},
        "paths": {k: _summary(v, PAIR) for k, v in routes.items()},
        "leave_one_group_out": sensitivity(summaries["all"]) if mode == "full" else {},
    }
    save_json(out / "comparison.json", results)
    print(out / "comparison.json")
    print(results["summary"]["all"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("--source", type=Path, required=True)
    args = parser.parse_args()
    analyze(args.run, args.source)
