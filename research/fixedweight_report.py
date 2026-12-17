"""Pair #39 with the frozen #61 means and the verified #35 and #37 runs."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from examples import fixedweight, lookup, selector
from research import fixedweight_check as check
from research import fixedweight_fit as fit
from research import fixedweight_metrics as diagnostics
from research import lookup_fit, selector_fit
from research import lookup_oof as oof
from research import strongweight_oof as bank
from trustfill import data, runner
from trustfill.adapters import checked_array, make_input
from trustfill.api import Prediction
from trustfill.calibration import Calibrator
from trustfill.metrics import METRICS, evaluate
from trustfill.report import report
from trustfill.storage import digest, save_json


def paired_run(run, controls, cases, index):
    mode = oof.read(run / "run.json")["config"]["mode"]
    info, rows = oof.checked_run(run, fit.experiment(run.parent, mode), cases)
    if info["software"] != index["software"]:
        raise ValueError("Incompatible #61 software")
    for name, experiment in (
        ("lookup", lookup_fit.experiment),
        ("selector", selector_fit.experiment),
    ):
        other = controls[name]
        prior, pairs = oof.checked_run(other, experiment(other.parent, mode), cases)
        if rows.keys() != pairs.keys() or info["software"] != prior["software"]:
            raise ValueError(f"{name}: different case IDs or software")
        for key, pair in rows.items():
            if any(pair["axes"][m] != pairs[key]["axes"][m] for m in METRICS):
                raise ValueError(f"{name}: inconsistent axes on {key}")
            pair[name] = pairs[key][name]
    return info, rows


def overlap(standard, full, cases, rows):
    _, earlier = oof.checked_run(
        standard, fit.experiment(standard.parent, "standard"), cases
    )
    if earlier.keys() != {k for k, v in rows.items() if v["axes"]["fold"] == 0}:
        raise ValueError("Mismatched Standard case IDs")
    for key, pair in earlier.items():
        for name, row in pair.items():
            path = Path(name) / "0" / f"{key}.npz"
            with (
                np.load(standard / path, allow_pickle=False) as a,
                np.load(full / path, allow_pickle=False) as b,
            ):
                if any(
                    row[k] != rows[key][name][k] for k in (*METRICS, "calibration_id")
                ) or any(
                    not np.array_equal(a[k], b[k]) for k in ("mean", "std", "metadata")
                ):
                    raise ValueError(f"Different {name} on Standard and Full {key}")
    return len(earlier)


def policy(path, name, cases, fold):
    """Use the framework's checkpoint and Train-image checks, read only."""
    config = oof.read(path / "run.json")["config"]
    train = data.select(cases, config["mode"], fold, "train")
    params, _ = runner.model_config(
        config["methods"][name], train, config["seed"] + fold, path, fold
    )
    return oof.read(params["checkpoint"])


def predictions(means, x, cell, policies):
    """Apply the exact same candidate eligibility to uniform and learned weights."""
    d, m = x.dataset, x.mask_kind
    w = cell["weights"]
    names = fixedweight.names(d, "tv" in w)
    active = [n for n in names if w[n] > 0]
    lookup_name, _ = lookup.choice(policies["lookup"], "lookup", d, m)
    decision = selector.choose(policies["selector"], d, m, selector.features(x))
    simple = ("harmonic", "fourier") if d == "stem" else ("harmonic",)

    def uniform(keys):
        return np.mean([means[n] for n in keys], axis=0, dtype=np.float64).astype(
            np.float32
        )

    return {
        **means,
        "fixedweight": check.mix(means, d, cell),
        "equal_eligible": uniform(names),
        "equal_active": uniform(active),
        "simple": uniform(simple),
        "lookup": means[lookup_name],
        "selector": means[decision["selected"]],
    }


def checked_archive(run, c, row, mean, std):
    path = run / row["method"] / str(c.fold) / f"{c.case_id}.npz"
    with np.load(path, allow_pickle=False) as archive:
        if (
            json.loads(str(archive["row"])) != row
            or not np.array_equal(mean, archive["mean"])
            or not np.array_equal(std, archive["std"])
        ):
            raise ValueError(
                f"{row['method']}: incompatible mean, sigma or row on {c.case_id}"
            )
        return json.loads(str(archive["metadata"]))


def active_metadata(source_bank, members, cell, actual):
    """Verify active members, including digests of the two pixel-fallback maps."""
    metadata = {}
    for n, weight in cell["weights"].items():
        if weight:
            with np.load(
                source_bank / members[n]["path"], allow_pickle=False
            ) as archive:
                metadata[n] = json.loads(str(archive["metadata"]))
    if actual != dict(
        cell, candidates={n: fixedweight.path_metadata(v) for n, v in metadata.items()}
    ):
        raise ValueError("Member routes or weights differ from the live adapter")
    return metadata


def score_case(c, x, means, calibrators, archives, saved):
    rows, arrays, actual = {}, {}, None
    for name, mean in means.items():
        sigma = checked_array(
            calibrators[name].predict(x, Prediction(mean)), x, "std", sigma=True
        )
        if name in saved:
            row = saved[name]
            meta = checked_archive(archives[name], c, row, mean, sigma)
            if name == "fixedweight":
                actual = meta
        else:
            metrics = evaluate(c.truth, c.holdout, mean, sigma)
            row = {
                "method": name,
                "case_id": c.case_id,
                "image_id": c.image_id,
                "dataset": c.dataset,
                "mask_kind": c.mask_kind,
                "replicate": c.replicate,
                "fold": c.fold,
                "mode": saved["axes"]["mode"],
                "status": "ok",
                "calibration": "constant",
                **metrics,
            }
        rows[name] = {**row, **diagnostics.edges(c, mean, row["data_range"])}
        if name in diagnostics.PAIR:
            arrays[name] = mean, sigma
    return rows, arrays, actual


def compare(run, source, source_bank, controls, standard=None):
    if any(
        run.resolve().is_relative_to(p.resolve())
        for p in (source_bank, *controls.values())
    ):
        raise ValueError("Use a separate output directory")
    cases = oof.dataset(source, run.parent)
    index = bank.read_index(source_bank)
    info, pairs = paired_run(run, controls, cases, index)
    mode = info["config"]["mode"]
    checked = overlap(standard, run, cases, pairs) if standard else None
    archives = {**controls, "axes": run, "fixedweight": run}
    out = run / "fixedweight_report"
    merged, paths, states, seconds = [], defaultdict(list), {}, defaultdict(Counter)
    paired_delta = []
    for fold in info["folds"]:
        model = check.checked_model(run.parent, cases, mode, fold, index)
        policies = {name: policy(p, name, cases, fold) for name, p in controls.items()}
        calibrators = defaultdict(lambda: Calibrator("constant"))
        for role in ("calibration", "validation"):
            for c, members in bank.evaluation_rows(
                source_bank, cases, mode, fold, role
            ):
                cell = model["cells"][c.dataset][c.mask_kind]
                x = make_input(c, {}, index["seed"])
                raw = {n: bank.load_mean(source_bank, r) for n, r in members.items()}
                means = predictions(raw, x, cell, policies)
                if role == "calibration":
                    for name, mean in means.items():
                        calibrators[name].update(
                            x,
                            Prediction(mean),
                            c.truth,
                            c.holdout,
                            c.image_id,
                            c.group_id,
                        )
                    continue
                rows, arrays, actual = score_case(
                    c, x, means, calibrators, archives, pairs[c.case_id]
                )
                meta = active_metadata(source_bank, members, cell, actual)
                merged.extend(rows.values())
                differences = [
                    rows["fixedweight"][k] - rows["harmonic"][k]
                    for k in ("nrmse", "crps")
                ]
                paired_delta.append((c, int(c.holdout.sum()), differences))
                with np.load(
                    source_bank / members["harmonic"]["path"], allow_pickle=False
                ) as archive:
                    harmonic_seconds = float(archive["inference_s"])
                for scope in ("all", f"fold/{fold}"):
                    seconds[scope]["harmonic"] += harmonic_seconds
                    for name in archives:
                        seconds[scope][name] += rows[name]["inference_s"]
                for key, count, scores in diagnostics.path_scores(
                    c, cell, meta, arrays, rows
                ):
                    for scope in ("all", f"fold/{fold}"):
                        paths[f"{scope}/{key}"].append((c, count, scores))
            if role == "calibration":
                states[fold] = {n: cal.state() for n, cal in calibrators.items()}
                for name, directory in archives.items():
                    state = oof.read(directory / name / str(fold) / "calibration.json")
                    if state != dict(states[fold][name], failed_channels={}):
                        raise ValueError(f"Calibration differs for {name} fold {fold}")
        print(f"Checked {mode} fold {fold}", flush=True)

    # Fourier has no predictions outside STEM. Keep it out of all-channel ranks.
    report(
        [r for r in merged if r["method"] != "fourier"],
        oof.read("configs/ranking.json"),
        out / "paired",
        calibration="constant",
    )
    result = {
        "manifest": info["manifest"],
        "bank_sha256": digest(index),
        "ids_sha256": lookup_fit.id_hash(pairs),
        "cases": len(pairs),
        "standard_overlap": checked,
        "inference_s": seconds,
        "summary": diagnostics.summaries(merged),
        "paths": diagnostics.reduce_paths(paths),
    }
    if mode == "full":
        result["leave_one_group_out"] = diagnostics.leave_one_out(paired_delta)
        result["stability"] = diagnostics.stability(run.parent / "fixedweight" / "full")
    case_scores = defaultdict(dict)
    for r in merged:
        case_scores[r["case_id"]][r["method"]] = {k: r[k] for k in diagnostics.FIELDS}
    save_json(out / "case_scores.json", case_scores)
    save_json(out / "calibration.json", states)
    save_json(out / "comparison.json", result)
    print(out / "comparison.json")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    for key in ("source", "bank", "lookup", "selector"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument(
        "--standard", type=Path, help="Check Full fold 0 against Standard"
    )
    args = parser.parse_args()
    compare(
        args.run,
        args.source,
        args.bank,
        {"lookup": args.lookup, "selector": args.selector},
        args.standard,
    )
