"""One paired offline comparison of #69 with #39, individual means and controls."""

import argparse
import hashlib
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from examples import finalmix as mix
from examples import fixedweight
from research import finalmix_check as check
from research import finalmix_fit as fit
from research import finalmix_metrics as diagnostics
from research import finalmix_oof as extended
from research import fixedweight_fit as prior
from research import fixedweight_metrics, lookup_fit
from research import fixedweight_report as previous
from research import lookup_oof as oof
from research import strongweight_oof as bank
from trustfill.adapters import checked_array, make_input
from trustfill.api import Prediction
from trustfill.calibration import Calibrator
from trustfill.metrics import METRICS, evaluate
from trustfill.report import report
from trustfill.storage import digest, save_json


def pair_runs(run, fixed, cases, index):
    mode = oof.read(run / "run.json")["config"]["mode"]
    info, rows = oof.checked_run(run, fit.experiment(run.parent, mode), cases)
    old, controls = oof.checked_run(fixed, prior.experiment(fixed.parent, mode), cases)
    if old["software"] != index["software"] or rows.keys() != controls.keys():
        raise ValueError("Incompatible #39 controls")
    for key, pair in rows.items():
        if any(
            pair["axes"][k] != controls[key]["axes"][k]
            for k in (*METRICS, "calibration_id")
        ):
            raise ValueError(f"{key}: unmatched axes")
        pair["fixedweight"] = controls[key]["fixedweight"]
    return info, rows


def overlap(standard, full, cases, rows):
    """Match the complete Standard payloads, including model-specific paths."""
    _, earlier = oof.checked_run(
        standard, fit.experiment(standard.parent, "standard"), cases
    )
    if earlier.keys() != {k for k, v in rows.items() if v["axes"]["fold"] == 0}:
        raise ValueError("Different Standard case IDs")
    for key, pair in earlier.items():
        for name, row in pair.items():
            path = Path(name) / "0" / f"{key}.npz"
            with (
                np.load(standard / path, allow_pickle=False) as a,
                np.load(full / path, allow_pickle=False) as b,
            ):
                if (
                    json.loads(str(a["row"])) != row
                    or any(
                        row[k] != rows[key][name][k]
                        for k in (*METRICS, "calibration_id")
                    )
                    or any(
                        not np.array_equal(a[k], b[k])
                        for k in ("mean", "std", "metadata")
                    )
                ):
                    raise ValueError(f"{key}: Standard differs from Full for {name}")
    return len(earlier)


def predictions(means, x, model):
    d, m = x.dataset, x.mask_kind
    dense = mix.cell_for(model, "finalmix", d, m)
    keys = mix.names(d, model["finalmix"]["tv"], model["cs"])

    def uniform(names):
        return np.mean([means[n] for n in names], axis=0, dtype=np.float64).astype(
            np.float32
        )

    result = {
        **means,
        "equal_eligible": uniform(keys),
        "equal_active": uniform(mix.active(d, dense)),
    }
    for name in ("fixedweight", "finalmix", "finalmix4"):
        result[name] = check.replay(means, d, mix.cell_for(model, name, d, m))
    start = model["start"]
    result["finalmix_start"] = (
        check.replay(means, d, mix.cell_for(model, start, d, m))
        if start == "half"
        else result[start]
    )
    return result


def verify_paths(case, model, records, outputs, first):
    for name in mix.VARIANTS:
        meta = outputs[name]
        cell = mix.cell_for(model, name, case.dataset, case.mask_kind)
        members = {
            k: fixedweight.path_metadata(records[k])
            for k in mix.active(case.dataset, cell)
        }
        if meta["route"] != cell["route"] or meta["candidates"] != members:
            raise ValueError(f"{case.case_id}: different {name} members or fallbacks")
    refined = outputs["finalmix_refine"]
    if (
        refined["kind"] != "refine"
        or refined["stage"]["start"] != model["start"]
        or refined["start_sha256"] != hashlib.sha256(first.tobytes()).hexdigest()
    ):
        raise ValueError(f"{case.case_id}: different refine input")


def score_case(c, x, means, calibrators, archives, saved):
    """Check all paired means and sigmas. Stage two comes from the live runner."""
    rows, arrays, outputs = {}, {}, {}
    refine = "finalmix_refine"
    with np.load(
        archives[refine] / refine / str(c.fold) / f"{c.case_id}.npz", allow_pickle=False
    ) as z:
        means[refine] = z["mean"]
    for name, mean in means.items():
        std = checked_array(
            calibrators[name].predict(x, Prediction(mean)), x, "std", sigma=True
        )
        if name in saved:
            row = saved[name]
            outputs[name] = previous.checked_archive(archives[name], c, row, mean, std)
        else:
            row = {
                "method": name,
                "case_id": c.case_id,
                "image_id": c.image_id,
                "group_id": c.group_id,
                "dataset": c.dataset,
                "mask_kind": c.mask_kind,
                "replicate": c.replicate,
                "fold": c.fold,
                "mode": saved["axes"]["mode"],
                "status": "ok",
                "calibration": "constant",
                **evaluate(c.truth, c.holdout, mean, std),
            }
        rows[name] = {**row, **fixedweight_metrics.edges(c, mean, row["data_range"])}
        if name in (*mix.VARIANTS, "axes"):
            arrays[name] = mean, std
    return rows, arrays, outputs


def compare(run, fixed, source, standard=None):
    root = run.parent
    if run.resolve().is_relative_to(fixed.parent.resolve()):
        raise ValueError("Use separate output directory")
    cases = oof.dataset(source, root)
    index = extended.read_index(root)
    info, pairs = pair_runs(run, fixed, cases, index)
    mode = info["config"]["mode"]
    if mode == "full" and standard is None:
        raise ValueError("Full requires the paired Standard run")
    matched = overlap(standard, run, cases, pairs) if standard else None
    archives = {name: run for name in info["config"]["methods"]} | {
        "fixedweight": fixed
    }
    out = run / "finalmix_report"
    merged, paired = [], []
    paths, seconds = defaultdict(list), defaultdict(Counter)
    states = {}
    for fold in info["folds"]:
        model = check.checked_model(root, cases, mode, fold)
        calibrators = defaultdict(lambda: Calibrator("constant"))
        for role in ("calibration", "validation"):
            for c, members in extended.evaluation_rows(root, cases, mode, fold, role):
                x = make_input(c, {}, index["seed"])
                raw = {n: bank.load_mean(root, m) for n, m in members.items()}
                means = predictions(raw, x, model)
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
                rows, arrays, outputs = score_case(
                    c, x, means, calibrators, archives, pairs[c.case_id]
                )
                records = {}
                times = {n: rows[n]["inference_s"] for n in archives}
                for n, m in members.items():
                    with np.load(root / m["path"], allow_pickle=False) as z:
                        records[n] = json.loads(str(z["metadata"]))
                        if n not in times:
                            times[n] = float(z["inference_s"])
                verify_paths(c, model, records, outputs, means["finalmix_start"])
                merged.extend(rows.values())
                paired.append((c, rows))
                for scope in ("all", f"fold/{fold}"):
                    seconds[scope].update(times)
                for key, entry in diagnostics.pooled_paths(
                    c, model, records, outputs, arrays, rows
                ):
                    for scope in ("all", f"fold/{fold}"):
                        paths[f"{scope}/{key}"].append(entry)
            if role == "calibration":
                for name, directory in archives.items():
                    state = oof.read(directory / name / str(fold) / "calibration.json")
                    if name == "finalmix_refine":
                        # Only the selected chain ran. Preserve its own calibration,
                        # never borrow the spread of its input or a base member.
                        calibrators[name] = Calibrator.from_state(state)
                    elif state != dict(calibrators[name].state(), failed_channels={}):
                        raise ValueError(
                            f"{name}: inconsistent calibration on fold {fold}"
                        )
                states[fold] = {n: v.state() for n, v in calibrators.items()}
        print("Checked", mode, fold, len(paired), flush=True)
    if len(paired) != len(pairs) or {c.case_id for c, _ in paired} != pairs.keys():
        raise ValueError("Unpaired cases")
    report(
        [r for r in merged if r["method"] not in diagnostics.SPECIALISTS],
        oof.read("configs/ranking.json"),
        out / "paired",
        calibration="constant",
    )
    result = {
        "manifest": info["manifest"],
        "bank_sha256": digest(index),
        "ids_sha256": lookup_fit.id_hash(pairs),
        "cases": len(pairs),
        "standard_overlap": matched,
        "inference_s": seconds,
        "summary": diagnostics.summaries(merged),
        "paths": diagnostics.reduce_paths(paths),
    }
    if mode == "full":
        result["leave_one_group_out"] = diagnostics.sensitivity(paired)
        result["stability"] = diagnostics.stability(root)
    save_json(out / "calibration.json", states)
    save_json(out / "comparison.json", result)
    save_json(
        out / "case_scores.json",
        {
            c.case_id: {
                n: {k: row[k] for k in fixedweight_metrics.FIELDS}
                for n, row in rows.items()
            }
            for c, rows in paired
        },
    )
    print(out / "comparison.json")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--fixed", type=Path, required=True)
    parser.add_argument("--standard", type=Path)
    args = parser.parse_args()
    compare(args.run, args.fixed, args.source, args.standard)
