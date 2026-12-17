"""One paired evaluation for #93. Use #76 rows for both two-check controls."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from examples import nearprobe_masks, regionprobe, regionweight_probes
from examples import regionweight as rw
from research import (
    finalists,
    finalists_calibration,
    nearweight_report,
    regionweight_fit,
)
from research import finalists_report as audit
from research import lookup_oof as oof
from research import regionprobe_prepare as prep
from research import regionweight_diagnostics as diag
from research import regionweight_stats as stats
from research.lookup_fit import id_hash
from research.lookup_report import scores as pair_scores
from research.patch_report import _summary
from research.regionprobe_prepare import IMAGE, MAIN
from research.regionweight_data import SEED
from trustfill import data
from trustfill.adapters import make_input
from trustfill.api import MASKS
from trustfill.calibration import Calibrator
from trustfill.metrics import METRICS
from trustfill.storage import atomic, checksum, save_json

OLD, OLD_IMAGE = rw.VARIANTS[:2]
FOLDER = "regionprobe_report"
# #76 case_scores.json contains only fixed metrics (no timing or local paths).
REFERENCE = "950a0c6248d5e03dbdc00a3148e9ccd2fa4aca01a40c1696231a1c4a075a3b6d"
SIMPLE = ("harmonic", "wavelet", "fixedweight", "strongweight", OLD_IMAGE, OLD, IMAGE)


def catalog(commit):
    spec = finalists.settings()
    entry = dict(
        oof.read("configs/regionweight-finalist.json"),
        commit=commit,
        config="configs/regionprobe.json",
        experiment="research.regionprobe_prepare:experiment",
    )
    return dict(
        spec,
        methods={"axes": spec["methods"]["axes"], MAIN: entry, IMAGE: entry},
        controls=["axes"],
        pending={},
    )


def calibrate(full, cases, method):
    """Apply #32 on Calibration alone. Do not pool a model for deployment yet."""
    spec = catalog(oof.read(full / "run.json")["environment"]["commit"])
    _, info = finalists_calibration.full_inputs([full], cases, spec)[method]
    folds = {}
    for k in info["folds"]:
        item = finalists_calibration.rotation(full, info, method, k, cases, spec, {})
        folds[str(k)] = item
        print(method, k, item["selected"], item["inner_crps"], flush=True)
    save_json(
        full / FOLDER / f"calibration-{method}.json",
        {"run_sha256": checksum(full / "run.json"), "folds": folds},
    )


def choices(full):
    selection = {}
    for name in (MAIN, IMAGE):
        record = oof.read(full / FOLDER / f"calibration-{name}.json")
        if record["run_sha256"] != checksum(full / "run.json"):
            raise ValueError("Different calibration source")
        for k in range(data.FOLDS):
            item = record["folds"][str(k)]
            if item["calibration_fold"] != (k + 1) % data.FOLDS or item[
                "selected"
            ] != finalists_calibration.choose(item["inner_crps"], finalists.settings()):
                raise ValueError("Different Calibration-only choice")
        selection[name] = record
    return selection


def reference(region, cases, pairs):
    path = region / "regionweight_report/case_scores.json"
    if checksum(path) != REFERENCE:
        raise ValueError("Different #76 controls")
    scores = oof.read(path)
    _, original = oof.checked_run(
        region, regionweight_fit.experiment(region.parent, "full"), cases
    )
    if pairs.keys() != original.keys() or scores.keys() != original.keys():
        raise ValueError("Unpaired cases")
    for key, row in original.items():
        if any(
            row["axes"][m] != pairs[key]["axes"][m]
            for m in (*METRICS, "calibration_id")
        ) or any(
            row[n][m] != scores[key][n][m]
            for n in ("axes", OLD, OLD_IMAGE)
            for m in ("nrmse", "crps")
        ):
            raise ValueError("Unpaired axes or changed control")
    return original, scores


def check_case(c, model, memo, full, standard, region, row, old, train, config, models):
    x = make_input(c, {}, SEED)
    key, panel = c.case_id, model["panels"][c.dataset]
    cell = model["cells"][c.dataset][c.mask_kind]
    masks = nearprobe_masks.random_masks(x, 4)
    outer, failed, arrays, records = memo.inputs(x, panel, 4)
    source, outer_s = {}, 0.0
    for n, member in memo.outer[regionweight_probes.identity(x)].items():
        with np.load(memo.bank / member["path"], allow_pickle=False) as z:
            source[n] = json.loads(str(z["metadata"]))
            outer_s += float(z["inference_s"])
    # Both two-mask reconstructions must reproduce the archived #76 controls.
    for name, level in ((OLD, 3), (OLD_IMAGE, 1)):
        expected = regionprobe.mix(
            x, panel, cell, level, masks[:2], (outer, failed, arrays, records[:2])
        )
        with np.load(
            region / name / str(c.fold) / f"{key}.npz", allow_pickle=False
        ) as z:
            meta = json.loads(str(z["metadata"]))
            if (
                not np.array_equal(expected.mean.astype(np.float32), z["mean"])
                or any(meta[k] != v for k, v in expected.metadata.items())
                or json.loads(str(z["row"])) != old[name]
                or (name == OLD and oof.mean_hash(z["mean"]) != train["sha2"])
            ):
                raise ValueError(f"{name}/{key}: two-check limit differs")
        if name == OLD:
            previous = expected.metadata

    scores, paths, support = {}, defaultdict(list), {OLD: previous}
    for name in ("axes", MAIN, IMAGE):
        states, chosen = config[name]
        payload = audit.load_arrays(full, c, x, name, row[name], states["constant"])
        mu, _, meta = payload
        if name != "axes":
            expected = regionprobe.mix(
                x,
                panel,
                cell,
                3 if name == MAIN else 1,
                masks,
                (outer, failed, arrays, records),
            )
            if (
                not np.array_equal(mu, expected.mean.astype(np.float32))
                or meta != expected.metadata
                or (name == MAIN and oof.mean_hash(mu) != train["sha4"])
            ):
                raise ValueError(f"{name}/{key}: different mean or evidence")
            support[name] = meta
            if name == MAIN:
                native = (mu, payload[1])
        for label, kind, state, sd, metrics in audit.score_variants(
            c, x, name, row[name], payload, models, states, standard, native=True
        ):
            scores[label] = {m: metrics[m] for m in METRICS}
            if name == "axes":
                axes = (mu, sd)
                continue
            if kind == chosen:
                scores[name + "_chosen"] = scores[label]
            if kind == "distance" and c.fold == 0:
                target = full / FOLDER / "standard" / name / f"{key}.npz"
                with atomic(target) as tmp:
                    np.savez_compressed(tmp, std_distance=sd)
            if kind != "mask":
                pair = (
                    pair_scores(row, (name, "axes"))
                    if kind == "constant"
                    else [
                        r[m] for r in (metrics, row["axes"]) for m in ("nrmse", "crps")
                    ]
                )
                audit.paired_paths(paths, c, x, state, label, (mu, sd), axes, pair, ())
    current = support[MAIN]
    pi_h = rw.membership(c.mask_kind, 3, rw.depth(x, c.holdout))
    routes = list(
        diag.paths(
            c,
            {OLD: native, "axes": axes},
            {OLD: row[MAIN], "axes": row["axes"]},
            {OLD: current},
            source,
            pi_h,
            model["choice"],
        )
    )
    return {
        "scores": scores,
        "support": support,
        "outer_s": outer_s,
        "probe_s": sum(sum(r["seconds"].values()) for r in records),
        "computed": sum(len(r.get("computed", ())) for r in records),
        "paths": routes
        + [(k, pixels, v) for k, parts in paths.items() for _, pixels, v in parts],
    }


def check(root, cases, full, standard, region, shard, shards):
    _, pairs = oof.checked_run(full, prep.experiment(root, "full"), cases)
    old, _ = reference(region, cases, pairs)
    selection = choices(full)
    method = prep.experiment(root, "full")["methods"][MAIN]
    memo = regionprobe.Memo(method["params"]["memo"], method["params"]["candidates"])
    train = oof.read(root / MAIN / "train.json")["losses"]
    for k in range(shard, data.FOLDS, shards):
        model = oof.read(method["checkpoint"].format(fold=k))
        config = {
            n: audit.load_states(full, n, selection, k) for n in ("axes", MAIN, IMAGE)
        }
        models = {
            (n, kind): Calibrator.from_state(s)
            for n, (states, _) in config.items()
            for kind, s in states.items()
        }
        block = {}
        for c in data.select(cases, "full", k, "validation"):
            key = c.case_id
            block[key] = check_case(
                c,
                model,
                memo,
                full,
                standard,
                region,
                pairs[key],
                old[key],
                train[key],
                config,
                models,
            )
            if len(block) % 150 == 0:
                print(k, len(block), flush=True)
        save_json(full / FOLDER / f"checked-{k}.json", block)


def decision(paired):
    """No switch to a control or to another calibration after seeing Validation."""
    wins = {}
    for other in SIMPLE:
        a = paired[other]["all"]["all"]
        if a["cases"] != 3660 or a["omissions"] != a["groups"] or a["groups"] != 94:
            raise ValueError("Incomplete Full comparison")
        wins[other] = stats.wins(a)
    subset = paired[OLD]["all"]["without_stem"]
    if subset["cases"] != 3090 or subset["groups"] != 75:
        raise ValueError("Incomplete comparison without STEM")
    stable = stats.stable_without_stem(subset)
    return {
        "wins": wins,
        "stable_without_stem": stable,
        "eligible": all(wins.values()) and stable,
    }


def diagnostics(cases, records, scores):
    support, paths, changed = {}, defaultdict(list), defaultdict(list)
    for name in (OLD, MAIN):
        rows = [(c, records[c.case_id]["support"][name]) for c in cases]
        support[name] = {
            m: diag.anchor_counts(
                [(c, r) for c, r in rows if m in ("all", c.mask_kind)]
            )
            for m in ("all", *MASKS)
        }
        support[name]["checks"] = Counter(r["checks"] for _, r in rows)
    for c in cases:
        key = c.case_id
        for tag, pixels, values in records[key]["paths"]:
            paths[tag].append((c, pixels, values))
        before, after = [records[key]["support"][n] for n in (OLD, MAIN)]
        if before["mass"] != after["mass"]:
            raise ValueError("Changed outer geometry")
        active = np.array(after["mass"]) > 0
        fallback = [np.array(r["routes"]) != "fit" for r in (before, after)]
        added = (active & ~fallback[0] & fallback[1]).any()
        freed = (active & fallback[0] & ~fallback[1]).any()
        route = (
            ("both" if freed else "added")
            if added
            else ("released" if freed else "unchanged")
        )
        count = int(c.holdout.sum())
        changed[route].append((c, count, pair_scores(scores[key], (MAIN, OLD, "axes"))))
        for name in (IMAGE, MAIN):
            meta = records[key]["support"][name]
            pair = pair_scores(scores[key], (name, "axes"))
            paths[f"{name}/checks/{meta['checks']}"].append((c, count, pair))
            if name == IMAGE:
                paths[f"{name}/{meta['routes'][0]}"].append((c, count, pair))
    return {
        "regions": support,
        "paths": {k: _summary(v, ("method", "axes")) for k, v in paths.items()},
        "change": {k: _summary(v, (MAIN, OLD, "axes")) for k, v in changed.items()},
    }


def combine(root, cases, quick, standard, full, region):
    path = full / FOLDER
    runs, records = {}, {}
    for mode, run in (("quick", quick), ("standard", standard), ("full", full)):
        info, pairs = oof.checked_run(run, prep.experiment(root, mode), cases)
        rows = [r for pair in pairs.values() for r in pair.values()]
        if any(
            r["psnr"] > 100 or not np.isfinite([r["nrmse"], r["crps"]]).all()
            for r in rows
        ):
            raise ValueError("Invalid native metric")
        runs[mode] = {
            "name": run.name,
            "cases": len(pairs),
            "ids_sha256": id_hash(pairs),
            "commit": info["environment"]["commit"],
            "results_sha256": checksum(run / "results.json"),
            "summary": audit.summaries(rows)["all/all"],
            "inference_s": {
                n: sum(r[n]["inference_s"] for r in pairs.values())
                for n in info["config"]["methods"]
            },
        }
    _, base = reference(region, cases, pairs)
    selection = choices(full)
    for k in range(data.FOLDS):
        part = oof.read(path / f"checked-{k}.json")
        if part.keys() != {c.case_id for c in cases if c.fold == k}:
            raise ValueError("Incomplete verified cases")
        records.update(part)
    scores, table = {}, []
    for c in cases:
        key = c.case_id
        new = records[key]["scores"]
        if any(new[n][m] != r[m] for n, r in pairs[key].items() for m in METRICS):
            raise ValueError("Changed native result")
        scores[key] = base[key] | new
        for name, row in scores[key].items():
            table.append(
                dict(
                    method=name,
                    fold=c.fold,
                    image_id=c.image_id,
                    dataset=c.dataset,
                    mask_kind=c.mask_kind,
                    **row,
                )
            )
    summary = audit.summaries(table)
    for scope, methods in summary.items():
        if not scope.endswith(("/dataset/stem", "/stem_cutoff")):
            methods.pop("fourier", None)
    paired = {}
    for other in SIMPLE:
        detail = other in (OLD, IMAGE, "strongweight")
        paired[other] = nearweight_report.compare(
            cases, scores, MAIN, other, detail=detail
        )
        if detail:
            paired[other + "_distance"] = nearweight_report.compare(
                cases, scores, MAIN + "_distance", other + "_distance"
            )
    result = {
        "runs": runs,
        "manifest": info["manifest"],
        "reference": REFERENCE,
        "train_sha256": checksum(root / MAIN / "train.json"),
        "calibration": {
            n: [s["folds"][str(k)]["selected"] for k in range(5)]
            for n, s in selection.items()
        },
        "calibration_sha256": {
            n: checksum(path / f"calibration-{n}.json") for n in selection
        },
        "summary": summary,
        "paired": paired,
        "decision": decision(paired),
        "diagnostics": diagnostics(cases, records, scores),
        "seconds": {
            mode: {
                key: sum(
                    records[c.case_id][key]
                    for c in data.select(cases, mode, 0, "validation")
                )
                for key in ("probe_s", "outer_s")
            }
            for mode in ("quick", "standard")
        },
        "computed": sum(r["computed"] for r in records.values()),
    }
    result["seconds"]["full"] = {
        key: sum(r[key] for r in records.values()) for key in ("probe_s", "outer_s")
    }
    save_json(path / "case_scores.json", scores)
    save_json(path / "comparison.json", result)
    print(summary["all/all"][MAIN], paired[OLD]["all"]["all"], result["decision"])


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("calibrate", "check", "combine"))
    for name in ("root", "source", "quick", "standard", "full", "region"):
        parser.add_argument(
            "--" + name, type=Path, required=name in ("root", "source", "full")
        )
    parser.add_argument("--method", choices=(MAIN, IMAGE))
    parser.add_argument("--shard", type=int, default=0)
    parser.add_argument("--shards", type=int, default=1)
    args = parser.parse_args()
    dataset = oof.dataset(args.source, args.root)
    if args.action == "calibrate":
        for variant in [args.method] if args.method else [MAIN, IMAGE]:
            calibrate(args.full, dataset, variant)
    elif args.action == "check":
        if not 0 <= args.shard < args.shards <= 5:
            parser.error("Expected 1–5 disjoint shards")
        check(
            args.root,
            dataset,
            args.full,
            args.standard,
            args.region,
            args.shard,
            args.shards,
        )
    else:
        combine(args.root, dataset, args.quick, args.standard, args.full, args.region)
