"""Audit the frozen selector and compare matched #37 controls. Never used by fit."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from examples import lookup, selector
from research import lookup_fit, lookup_report
from research import lookup_oof as oof
from research import selector_fit as fit
from research.patch_report import _summary
from research.selector_bank import checked_index, index_dir
from trustfill import data
from trustfill.adapters import checked_array, make_input
from trustfill.api import Prediction
from trustfill.calibration import Calibrator
from trustfill.metrics import METRICS, evaluate
from trustfill.report import report
from trustfill.storage import checksum, digest, save_json

PAIR = ("selector", "axes")
METHODS = ("selector", *lookup_report.METHODS, "oracle")


def checked_model(root, bank, cases, mode, fold, index):
    """Independently reconstruct the nested partitions and the selected OOF loss."""
    training_mode = "quick" if mode == "quick" else "full"
    folder = root / "selector" / training_mode / str(fold)
    meta = oof.read(folder / "training.json")
    cv = oof.read(folder / "inner.json")
    rows = list(oof.inner_rows(bank, cases, mode, fold))
    membership = fit.membership(rows)
    splits = []
    for part in membership["folds"]:
        train = [r for r in rows if r[0].fold != part]
        held = [r for r in rows if r[0].fold == part]
        splits.append({"fit": fit.membership(train), "held": fit.membership(held)})
    winner = cv["winner"]
    if (
        meta["sha256"] != checksum(folder / "model.pt")
        or meta["inner_sha256"] != checksum(folder / "inner.json")
        or meta["config_sha256"] != digest(fit.settings())
        or meta["bank_sha256"] != digest(index)
        or meta["mode"] != training_mode
        or meta["outer_fold"] != fold
        or meta["manifest"] != index["manifest"]
        or meta["seed"] != index["seed"]
        or meta["train_images"] != sorted({c.image_id for c, _ in rows})
        or any(meta[f"train_{k}"] != v for k, v in membership.items())
        or cv["splits"] != splits
        or cv["decisions"].keys() != {c.case_id for c, _ in rows}
        or cv["options"] != fit.variants(fit.settings())
        or len(cv["nrmse"]) != len(cv["options"])
        or winner != int(np.argmin(cv["nrmse"]))
        or meta["winner"] != cv["options"][winner]
        or cv["nrmse"][winner] != fit.paired_loss(rows, cv["decisions"])
    ):
        raise ValueError(f"Inconsistent training or inner predictions for fold {fold}")
    return oof.read(folder / "model.pt")


def oracle_name(case, members):
    """Unattainable lower error bound for hard selection on this case only."""
    return min(lookup.candidates(case.dataset), key=lambda n: members[n]["nrmse"])


def decision(model, case, x, cache):
    if case.case_id not in cache:
        cache[case.case_id] = selector.features(x)
    return selector.choose(model, x.dataset, x.mask_kind, cache[case.case_id])


def calibrate(run, bank, cases, mode, fold, index, model, cache):
    """Check the selector's sigma and give the oracle its own Calibration-only fit."""
    calibration = data.select(cases, mode, fold, "calibration")
    part = (fold + 1) % data.FOLDS
    rows = oof.read(index_dir(bank) / f"{part}.json")
    selector_cal, oracle_cal = Calibrator("constant"), Calibrator("constant")
    for c in calibration:
        x = make_input(c, {}, index["seed"])
        members = rows[c.case_id]["members"]
        name = decision(model, c, x, cache)["selected"]
        for cal, selected in (
            (selector_cal, name),
            (oracle_cal, oracle_name(c, members)),
        ):
            pred = Prediction(oof.load_mean(bank, members[selected]))
            cal.update(x, pred, c.truth, c.holdout, c.image_id, c.group_id)
    saved = oof.read(run / "selector" / str(fold) / "calibration.json")
    if saved != dict(selector_cal.state(), failed_channels={}):
        raise ValueError(f"Selector calibration mismatch for fold {fold}")
    return selector_cal, oracle_cal


def oracle_scores(c, x, bank, members, calibrator):
    name = oracle_name(c, members)
    pred = Prediction(oof.load_mean(bank, members[name]))
    std = checked_array(calibrator.predict(x, pred), x, "std", sigma=True)
    scores = evaluate(c.truth, c.holdout, pred.mean, std)
    if scores["nrmse"] != members[name]["nrmse"]:
        raise ValueError(f"Invalid oracle on {c.case_id}")
    return name, scores


def load_pair(run, c, rows, members, expected, x, calibrator):
    """Verify every selected mean against a held-out candidate and check sigma."""
    arrays = {}
    for name in PAIR:
        path = run / name / str(c.fold) / f"{c.case_id}.npz"
        with np.load(path, allow_pickle=False) as archive:
            if json.loads(str(archive["row"])) != rows[name]:
                raise ValueError(f"Unpaired prediction for {c.case_id}")
            arrays[name] = archive["mean"], archive["std"]
            if name == "selector":
                metadata = json.loads(str(archive["metadata"]))
        reference = members[expected["selected"] if name == "selector" else "axes"]
        if (
            oof.mean_hash(arrays[name][0]) != reference["sha256"]
            or rows[name]["nrmse"] != reference["nrmse"]
        ):
            raise ValueError(f"{name} differs from frozen candidate on {c.case_id}")
    mean, std = arrays["selector"]
    sigma = checked_array(calibrator.predict(x, Prediction(mean)), x, "std", sigma=True)
    if not np.array_equal(std, sigma) or any(
        metadata[k] != v for k, v in expected.items()
    ):
        raise ValueError(f"Inconsistent selector metadata or sigma on {c.case_id}")
    return arrays, metadata


def paired_paths(c, arrays, meta, rows):
    # #37's path scorer names the first array 'lookup'. Supply the selector
    # prediction and its *own* calibrated sigma in that slot, including on H.
    inputs = {"lookup": arrays["selector"], "axes": arrays["axes"]}
    values = lookup_report.scores(rows, PAIR)
    yield from lookup_report.paths(c, inputs, meta, values)
    # Record missing support for a statistic separately from any reconstruction fallback.
    visible = np.isfinite(c.truth) & ~c.holdout
    for axis, v in (("x", visible), ("y", visible.T)):
        for lag in (1, 4):
            if not (v[:, lag:] & v[:, :-lag]).any():
                yield f"feature/no_d{axis}{lag}", rows["selector"]["n_holdout"], values
        if not (v[:, :-2] & v[:, 1:-1] & v[:, 2:]).any():
            yield f"feature/no_noise_{axis}", rows["selector"]["n_holdout"], values
    estimates = meta.get("estimates")
    if estimates:
        if meta["clipped"]:
            yield "decision/clipped", rows["selector"]["n_holdout"], values
        if list(estimates.values()).count(min(estimates.values())) > 1:
            yield "decision/tied", rows["selector"]["n_holdout"], values


def summarize(rows, methods=METHODS):
    result = _summary(rows, methods)
    by_cell = defaultdict(list)
    for row in rows:
        c = row[0]
        by_cell[c.dataset, c.mask_kind].append(row)
    result["ids_sha256"] = lookup_fit.id_hash(c.case_id for c, _, _ in rows)
    result["images"] = len({c.image_id for c, _, _ in rows})
    result["origins"] = len({c.group_id for c, _, _ in rows})
    result["paired"] = {}
    cells = [_summary(items, methods) for items in by_cell.values()]
    for name in methods[1:]:
        diff = np.array([np.subtract(r["selector"], r[name]) for r in cells])
        result["paired"][name] = {
            "delta": np.subtract(result["selector"], result[name]).tolist(),
            "wins": (diff < 0).sum(axis=0).tolist(),
            "ties": (diff == 0).sum(axis=0).tolist(),
            "losses": (diff > 0).sum(axis=0).tolist(),
        }
    return result


def sensitivity(rows):
    """Range after dropping a whole group. Frozen models, all cells retained."""
    methods = ("lookup", "channel")
    groups = {c.group_id for c, _, _ in rows}
    estimates = []
    for group in sorted(groups):
        remaining = _summary([r for r in rows if r[0].group_id != group], METHODS)
        if remaining["groups"] == 30:
            estimates.append(
                [np.subtract(remaining["selector"], remaining[m]) for m in methods]
            )
    if not estimates:
        return {}
    return {
        method: {
            "min": values.min(axis=0).tolist(),
            "max": values.max(axis=0).tolist(),
            "groups": len(values),
        }
        for method, values in zip(
            methods, np.transpose(estimates, (1, 0, 2)), strict=True
        )
    }


def lattice_groups(bank, validation, part):
    """Classify tiles only for diagnostics, after the methods have been run."""
    states, reasons, detections = {}, {}, defaultdict(list)
    for c in validation:
        if c.dataset == "stem":
            path = part[c.case_id]["members"]["fourier"]["path"]
            with np.load(bank / path, allow_pickle=False) as archive:
                reason = json.loads(str(archive["metadata"]))["fallback"]
            fitted = reason is None
            reasons[c.case_id] = reason or "lattice"
            states[c.case_id] = "fit" if fitted else "no_fit"
            detections[c.image_id].append(fitted)
    tiles = {
        image: "always" if all(flags) else "mixed" if any(flags) else "never"
        for image, flags in detections.items()
    }
    return states, tiles, reasons


def scopes(c, selected, baseline, states, tiles):
    yield "all"
    yield f"dataset/{c.dataset}"
    yield f"cell/{c.dataset}/{c.mask_kind}"
    yield "same" if selected == baseline else "changed"
    if c.dataset == "stem":
        state = states[c.case_id]
        tile = tiles[c.image_id]
        yield f"detection/{state}"
        yield f"tile/{tile}"
        if selected != "fourier":
            yield f"detection/{state}/other"
            yield f"tile/{tile}/other"
            if baseline == "fourier":
                yield f"detection/{state}/left_fourier"
                yield f"tile/{tile}/left_fourier"
    else:
        yield "without_stem"
    if (c.dataset, c.mask_kind) != ("stem", "cutoff"):
        yield "without_stem_cutoff"


def check_overlap(standard, full, cases, primary):
    """Standard and Full fold 0 must match down to the actual stored arrays."""
    _, other = oof.checked_run(
        standard, fit.experiment(standard.parent, "standard"), cases
    )
    if other.keys() != {k for k, v in primary.items() if v["axes"]["fold"] == 0}:
        raise ValueError("Different Standard and Full fold 0 case sets")
    for key, rows in other.items():
        for name, row in rows.items():
            path = Path(name) / "0" / f"{key}.npz"
            with (
                np.load(standard / path, allow_pickle=False) as a,
                np.load(full / path, allow_pickle=False) as b,
            ):
                if any(
                    row[m] != primary[key][name][m]
                    for m in (*METRICS, "calibration_id")
                ) or any(
                    not np.array_equal(a[field], b[field])
                    for field in ("mean", "std", "metadata")
                ):
                    raise ValueError(
                        f"Different fold 0 predictions for {name} on {key}"
                    )
    return len(other)


def compare(run, lookup_run, source, standard=None):
    root, bank = run.parent, lookup_run.parent
    if root.resolve().is_relative_to(bank.resolve()):
        raise ValueError("Write the comparison outside the read-only bank")
    cases = oof.dataset(source, root)
    index = checked_index(root, bank)
    mode = oof.read(run / "run.json")["config"]["mode"]
    info, primary = oof.checked_run(run, fit.experiment(root, mode), cases)
    if standard and mode != "full":
        raise ValueError("The Standard overlap is only defined for Full")
    overlap = check_overlap(standard, run, cases, primary) if standard else None
    prior, policies = oof.checked_run(
        lookup_run, lookup_fit.experiment(bank, mode), cases
    )
    if info["software"] != prior["software"] or primary.keys() != policies.keys():
        raise ValueError("Mismatched selector and lookup runs")
    universal, specialist = [
        oof.checked_run(bank / name, config, cases)[1]
        for name, config in zip(index["runs"], oof.experiments(), strict=True)
    ]
    summaries, paths = defaultdict(list), defaultdict(list)
    counts, seconds = defaultdict(Counter), defaultdict(Counter)
    cache, choices, oracle_states, merged = {}, {}, {}, []
    for fold in info["folds"]:
        model = checked_model(root, bank, cases, mode, fold, index)
        table, _, part = lookup_report.checked_fold(bank, cases, mode, fold, index)
        lookup_report.check_calibration(lookup_run, cases, mode, fold, index, table)
        fitted, oracle = calibrate(run, bank, cases, mode, fold, index, model, cache)
        oracle_states[fold] = oracle.state()
        validation = data.select(cases, mode, fold, "validation")
        states, tiles, reasons = lattice_groups(bank, validation, part)
        for c in validation:
            key = c.case_id
            x = make_input(c, {}, index["seed"])
            members = part[key]["members"]
            expected = decision(model, c, x, cache)
            arrays, metadata = load_pair(
                run, c, primary[key], members, expected, x, fitted
            )
            base = universal[key].copy()
            if key in specialist:
                base["fourier"] = specialist[key]["fourier"]
            rows = lookup_report.controls(policies[key], base, table, c, mode)
            baseline = lookup.choice(table, "lookup", c.dataset, c.mask_kind)[0]
            if rows["lookup"]["nrmse"] != members[baseline]["nrmse"] or any(
                rows["axes"][m] != primary[key]["axes"][m] for m in METRICS
            ):
                raise ValueError(f"Unmatched reference on {key}")
            rows.update(primary[key])
            merged.extend(rows.values())
            best, rows["oracle"] = oracle_scores(c, x, bank, members, oracle)
            selected = metadata["selected"]
            choices[key] = {
                "fold": fold,
                "selector": selected,
                "lookup": baseline,
                "oracle": best,
                "oracle_nrmse": rows["oracle"]["nrmse"],
                "oracle_crps": rows["oracle"]["crps"],
                "detection": states.get(key),
                "tile": tiles.get(c.image_id),
            }
            summary = (
                c,
                rows["axes"]["n_holdout"],
                lookup_report.scores(rows, METHODS),
            )
            routes = list(paired_paths(c, arrays, metadata, rows))
            if key in reasons:
                if bool(cache[key][-2]) != (states[key] == "fit"):
                    raise ValueError(f"Fourier detector disagrees on {key}")
                routes.append(
                    (
                        f"detector/{reasons[key]}",
                        summary[1],
                        lookup_report.scores(rows, PAIR),
                    )
                )
            for scope in (
                "all",
                f"fold/{fold}",
                "folds/01" if fold < 2 else "folds/234",
            ):
                for m in METHODS[:-1]:
                    seconds[scope][m] += rows[m]["inference_s"]
                    if c.dataset == "stem":
                        seconds[f"{scope}/stem"][m] += rows[m]["inference_s"]
                for name in scopes(c, selected, baseline, states, tiles):
                    label = f"{scope}/{name}"
                    summaries[label].append(summary)
                    counts[label][selected] += 1
                for route, n, scores in routes:
                    paths[f"{scope}/{route}"].append((c, n, scores))
        print(f"Checked fold {fold} with {len(validation)} cases", flush=True)

    out = run / "selector"
    # Oracle knows H. Keep it out of the competitive rankings.
    report(
        merged, oof.read("configs/ranking.json"), out / "paired", calibration="constant"
    )
    results = {
        "manifest": info["manifest"],
        "ids_sha256": lookup_fit.id_hash(primary),
        "lookup_run": lookup_run.name,
        "standard_overlap_cases": overlap,
        "inference_s": seconds,
        "summary": {
            k: dict(summarize(v), selected=counts[k]) for k, v in summaries.items()
        },
        "paths": {k: _summary(v, PAIR) for k, v in paths.items()},
        "leave_one_group_out": {
            k: sensitivity(summaries[k]) for k in ("all/all", "folds/01/all")
        }
        if mode == "full"
        else {},
    }
    save_json(out / "choices.json", choices)
    save_json(out / "oracle_calibration.json", oracle_states)
    save_json(out / "comparison.json", results)
    print(out / "comparison.json")
    print(results["summary"]["all/all"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("--lookup", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument(
        "--standard", type=Path, help="Check Full fold 0 against this Standard run"
    )
    args = parser.parse_args()
    compare(args.run, args.lookup, args.source, args.standard)
