"""#79. Calibrate on the next fold, verify native predictions, score fixed variants."""

import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from examples import holeweight as hw
from examples.holeweight_inputs import Memo
from research import finalists, finalists_calibration, holeweight_check
from research import finalists_report as audit
from research import holeweight_diagnostics as diag
from research import holeweight_fit as fit
from research import lookup_oof as oof
from research import regionweight_data as rd
from research.lookup_fit import id_hash
from research.lookup_report import scores as pair_scores
from trustfill.adapters import make_input
from trustfill.calibration import Calibrator
from trustfill.metrics import METRICS
from trustfill.storage import atomic, checksum, fingerprint, save_json

MAIN, SHUFFLED = hw.VARIANTS
METHODS = ("axes", *hw.VARIANTS)
FOLDER = "holeweight_report"


def verified(root, full, cases):
    gate = holeweight_check.verified(root, cases)
    info = oof.read(full / "run.json")
    finalists.checked_roles(info, full, cases)
    if info["config"] != fit.experiment(root, "full") or any(
        fingerprint(method, info["folds"]) != info["models"][n]
        for n, method in info["config"]["methods"].items()
    ):
        raise ValueError("Unexpected #79 configuration or checkpoint")
    return info, gate


def calibrate(root, full, cases, name):
    """Reuse the frozen #32 rule, including the 0.1% tolerance, before scoring."""
    info, _ = verified(root, full, cases)
    spec = finalists.settings()
    pooled = {k: Calibrator(k) for k in spec["calibrations"]}
    records = {}
    for k in info["folds"]:
        item = finalists_calibration.rotation(full, info, name, k, cases, spec, pooled)
        records[str(k)] = item
        print(name, k, item["selected"], item["inner_crps"], flush=True)
    save_json(
        full / FOLDER / f"calibration-{name}.json",
        {
            "run_sha256": checksum(full / "run.json"),
            "folds": records,
            "pooled_calibration": {k: v.state() for k, v in pooled.items()},
        },
    )


def decisions(full):
    selection = {}
    for name in METHODS:
        table = oof.read(full / FOLDER / f"calibration-{name}.json")
        if table["run_sha256"] != checksum(full / "run.json"):
            raise ValueError("Different calibration source")
        for k in range(5):
            item = table["folds"][str(k)]
            if item["calibration_fold"] != (k + 1) % 5 or item[
                "selected"
            ] != finalists_calibration.choose(item["inner_crps"], finalists.settings()):
                raise ValueError("Different #32 calibration decision")
        selection[name] = table
    return selection


def replay(c, members, memo, model, pairs, config, models, full, standard):
    x = make_input(c, {}, rd.SEED)
    names = model["panels"][c.dataset]
    sample = memo.read(x, names)
    if sample.failed or len(sample.children) != model["count"]:
        raise ValueError(f"{c.case_id}: incomplete panel")
    source = {}
    for n in names:
        if oof.mean_hash(sample.means[n]) != members[n]["sha256"]:
            raise ValueError("Different #69 member")
        with np.load(memo.bank / members[n]["path"], allow_pickle=False) as z:
            source[n] = json.loads(str(z["metadata"]))
    view = hw.Image(x, sample)
    level = hw.GRID[model["choice"]][0]
    control = view.control(level).astype(np.float32)
    rows = pairs[c.case_id]
    scores, paths, info, native, axes = {}, defaultdict(list), {}, {}, {}
    member_paths = []
    for name in METHODS:
        states, chosen = config[name]
        payload = audit.load_arrays(full, c, x, name, rows[name], states["constant"])
        mu, constant, meta = payload
        native[name] = mu, constant
        if name == "axes":
            if oof.mean_hash(mu) != members["axes"]["sha256"]:
                raise ValueError("Different axes mean")
        else:
            expected = view.predict(model["choice"], shuffle=name == SHUFFLED)
            if meta != expected.metadata or not np.array_equal(
                mu, expected.mean.astype(np.float32)
            ):
                raise ValueError(f"{name}/{c.case_id}: different replay")
            info[name] = diag.stats(meta)
            if view.count == 1 and not np.array_equal(mu, control):
                raise ValueError("A single group changed the image anchor")
            member_paths.extend(diag.member_paths(c, name, meta, source, native, rows))
        for label, kind, state, sd, metrics in audit.score_variants(
            c, x, name, rows[name], payload, models, states, standard, native=True
        ):
            scores[label] = {m: metrics[m] for m in METRICS}
            if kind == chosen:
                scores[name + "_chosen"] = scores[label]
            if name == "axes":
                axes[kind] = mu, sd
            elif kind in ("constant", "distance"):
                pair = pair_scores(scores, (label, finalists.variant("axes", kind)))
                audit.paired_paths(
                    paths,
                    c,
                    x,
                    state,
                    label,
                    (mu, sd),
                    axes[kind],
                    pair,
                    diag.routes(c, meta, info[name]) if kind == "constant" else (),
                )
                if kind == "distance" and c.fold == 0:
                    target = full / FOLDER / "standard" / name / f"{c.case_id}.npz"
                    with atomic(target) as tmp:
                        np.savez_compressed(tmp, std_distance=sd)
    return {
        "scores": scores,
        "info": info,
        "level": level,
        "control": oof.mean_hash(control),
        "paths": member_paths
        + [(key, n, pair) for key, values in paths.items() for _, n, pair in values],
    }


def check(root, cases, full, standard, bank, shard, shards):
    info, gate = verified(root, full, cases)
    selection = decisions(full)
    _, pairs = oof.checked_run(full, info["config"], cases)
    params = info["config"]["methods"][MAIN]["params"]
    memo = Memo(params["memo"], params["candidates"], gate["count"])
    if memo.bank != bank.resolve():
        raise ValueError("Different bank")
    for k in range(shard, 5, shards):
        model = oof.read(fit.folder(root, "full", k) / "model.pt")
        config = {n: audit.load_states(full, n, selection, k) for n in METHODS}
        models = {
            (name, kind): Calibrator.from_state(state)
            for name, (states, _) in config.items()
            for kind, state in states.items()
        }
        block = {}
        for c, members in rd.rows_for(bank, cases, "full", k, "validation"):
            block[c.case_id] = replay(
                c, members, memo, model, pairs, config, models, full, standard
            )
            if len(block) % 200 == 0:
                print(k, len(block), flush=True)
        save_json(full / FOLDER / f"checked-{k}.json", block)


def native(root, cases, quick, standard, full):
    runs = {}
    for mode, run in (("quick", quick), ("standard", standard), ("full", full)):
        info, pairs = oof.checked_run(run, fit.experiment(root, mode), cases)
        rows = [r for pair in pairs.values() for r in pair.values()]
        if any(
            r["psnr"] > 100 or not np.isfinite([r["nrmse"], r["crps"]]).all()
            for r in rows
        ):
            raise ValueError("Invalid native metrics")
        runs[mode] = {
            "name": run.name,
            "cases": len(pairs),
            "ids_sha256": id_hash(pairs),
            "commit": info["environment"]["commit"],
            "results_sha256": checksum(run / "results.json"),
            "summary": audit.summaries(rows)["all/all"],
            "inference_s": {
                n: sum(pair[n]["inference_s"] for pair in pairs.values())
                for n in METHODS
            },
        }
    return runs, pairs


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("calibrate", "check"))
    for name in ("root", "source", "bank", "full", "standard"):
        parser.add_argument(
            "--" + name, type=Path, required=name in ("root", "source", "full")
        )
    parser.add_argument("--shard", type=int, default=0)
    parser.add_argument("--shards", type=int, default=1)
    args = parser.parse_args()
    if not 0 <= args.shard < args.shards <= 4:
        parser.error("Expected 1 to 4 disjoint shards")
    cases = oof.dataset(args.source, args.root)
    if args.action == "calibrate":
        for name in METHODS[args.shard :: args.shards]:
            calibrate(args.root, args.full, cases, name)
    else:
        check(
            args.root,
            cases,
            args.full,
            args.standard,
            args.bank,
            args.shard,
            args.shards,
        )
