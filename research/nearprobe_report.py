"""One paired #78 comparison, using the frozen #32 calibration protocol."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from examples import nearprobe as method
from examples.nearprobe_memo import Memo
from research import finalists, finalists_calibration, regionweight_report
from research import finalists_report as audit
from research import lookup_oof as oof
from research import nearprobe_fit as fit
from research import nearweight_report as previous
from research import regionweight_stats as stats
from research import strongweight_oof as bank
from research.lookup_fit import id_hash
from research.patch_report import _summary
from research.regionweight_data import SEED
from trustfill.adapters import make_input
from trustfill.api import MASKS
from trustfill.calibration import Calibrator
from trustfill.storage import atomic, checksum, digest, fingerprint, save_json

MAIN, CONTROL = method.VARIANTS
BASE = fit.BASE
STAGE1 = previous.MAIN
FOLDER = "nearprobe_report"


def verified(root, full, cases):
    fit.check(root, cases)
    path = root / "nearprobe"
    evidence = oof.read(path / "checked.json")
    pilot = oof.read(path / "pilot.json")
    info = oof.read(full / "run.json")
    finalists.checked_roles(info, full, cases)
    if (
        evidence["freeze"] != checksum(path / "freeze.json")
        or evidence["ids"] != pilot["ids"]
        or pilot["cases"] != 30
        or any(
            digest(sorted(r["id"] for r in evidence["records"] if r["method"] == name))
            != pilot["ids"]
            for name in method.VARIANTS
        )
        or info["config"] != fit.experiment(root, "full")
        or any(
            fingerprint(spec, info["folds"]) != info["models"][n]
            for n, spec in info["config"]["methods"].items()
        )
    ):
        raise ValueError("Mismatched pilot, sources or configuration")
    return info


def calibrate(root, full, cases, name):
    """No validation results here. One calibration per procedure and rotation."""
    info = verified(root, full, cases)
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
    for name in method.VARIANTS:
        record = oof.read(full / FOLDER / f"calibration-{name}.json")
        if record["run_sha256"] != checksum(full / "run.json"):
            raise ValueError("Different calibration source")
        for k in range(5):
            item = record["folds"][str(k)]
            if item["calibration_fold"] != (k + 1) % 5 or item[
                "selected"
            ] != finalists_calibration.choose(item["inner_crps"], finalists.settings()):
                raise ValueError("Different #32 calibration choice")
        selection[name] = record
    return selection


def placement(meta):
    paths = {m["path"] for m in meta["placement"]}
    if not paths or paths - {"control", "unchanged", "random", "copy", "mixed"}:
        raise ValueError("Unexpected placement")
    return next(iter(paths)) if len(paths) == 1 else "mixed"


def routes(c, meta, source):
    yield from previous.routes(c, meta, source)
    yield "placement/" + placement(meta), c.holdout
    yield f"mask/{c.mask_kind}/{placement(meta)}", c.holdout
    # These events can coincide. A case counts at most once per event.
    for key in (
        "edge",
        "edge_placed",
        "clipped",
        "area_limit",
        "no_space",
        "duplicate",
    ):
        if any(m.get(key) for m in meta["placement"]):
            yield "event/" + key, c.holdout


def evaluate_case(c, members, memo, model, pairs, config, models, full, standard):
    x = make_input(c, {}, SEED)
    choice = model["choice"]
    checks = method.Checks(x, method.GRID[choice][0], model["active"], memo=memo)
    source, outer_s = {}, 0.0
    for n in checks.names:
        if oof.mean_hash(checks.means[n]) != members[n]["sha256"]:
            raise ValueError("Different outer candidate")
        with np.load(memo.parent.bank / members[n]["path"], allow_pickle=False) as z:
            source[n] = json.loads(str(z["metadata"]))
            outer_s += float(z["inference_s"])
    rows = pairs[c.case_id]
    scores, paths, info = {}, defaultdict(list), {}
    for name in ("axes", MAIN, CONTROL):
        states, selected = config[name]
        payload = audit.load_arrays(full, c, x, name, rows[name], states["constant"])
        mu, _, meta = payload
        if name == "axes":
            if oof.mean_hash(mu) != members["axes"]["sha256"]:
                raise ValueError("Different axes mean")
        else:
            random = name == CONTROL
            expected = checks.prediction(choice, random=random)
            if meta != expected.metadata or not np.array_equal(
                mu, expected.mean.astype(np.float32)
            ):
                raise ValueError(f"{c.case_id}: different {name} mean or evidence")
            trial = checks.trial(choice, random=random)
            info[name] = {
                "route": meta["route"],
                "effective": meta["n_eff"],
                "placement": meta["placement"],
                "probe_s": sum(
                    p.record["seconds"][n] for p in trial.probes for n in checks.names
                ),
            }
        for label, kind, state, sd, metrics in audit.score_variants(
            c, x, name, rows[name], payload, models, states, standard, native=True
        ):
            scores[label] = {m: metrics[m] for m in previous.FIELDS}
            if name == "axes":
                axes = (mu, sd)
                continue
            if kind == selected:
                scores[name + "_chosen"] = scores[label]
            if c.fold == 0 and kind == "distance":
                # Retain this additional sigma beside the Standard comparison.
                # The runner keeps its original constant arrays untouched.
                target = full / FOLDER / "standard" / name / f"{c.case_id}.npz"
                with atomic(target) as tmp:
                    np.savez_compressed(tmp, mean=mu, std=payload[1], std_distance=sd)
            if kind in ("constant", "distance"):
                pair = [
                    r[m] for r in (metrics, rows["axes"]) for m in ("nrmse", "crps")
                ]
                audit.paired_paths(
                    paths,
                    c,
                    x,
                    state,
                    label,
                    (mu, sd),
                    axes,
                    pair,
                    routes(c, meta, source) if kind == "constant" else (),
                )
    if (
        placement(info[MAIN]) in ("unchanged", "random")
        and scores[MAIN]["nrmse"] != scores[CONTROL]["nrmse"]
    ):
        raise ValueError("Unchanged placement changed the mean")
    return {
        "scores": scores,
        "info": info,
        "outer_s": outer_s,
        "paths": [
            (k, pixels, v) for k, parts in paths.items() for _, pixels, v in parts
        ],
    }


def check_folds(root, full, standard, cases, shard, shards):
    verified(root, full, cases)
    selection = decisions(full)
    _, pairs = oof.checked_run(full, fit.experiment(root, "full"), cases)
    memo = Memo(root / "nearprobe/probes-rest.json")
    for k in range(shard, 5, shards):
        model = oof.read(fit.directory(root, "full", k) / "model.pt")
        config = {
            n: audit.load_states(full, n, selection, k) for n in ("axes", MAIN, CONTROL)
        }
        models = {
            (n, kind): Calibrator.from_state(s)
            for n, (states, _) in config.items()
            for kind, s in states.items()
        }
        block = {}
        for c, members in bank.evaluation_rows(
            memo.parent.bank, cases, "full", k, "validation"
        ):
            block[c.case_id] = evaluate_case(
                c, members, memo, model, pairs, config, models, full, standard
            )
            if len(block) % 150 == 0:
                print(k, len(block), flush=True)
        save_json(full / FOLDER / f"checked-{k}.json", block)


def references(cases, pairs, strong, stage1, strong_choice, finalmix):
    """Bind the existing #77 distance results to both native runs and #32."""
    refs = {
        n: regionweight_report.external(src, n, cases, pairs)
        for n, src in ((BASE, strong), (STAGE1, stage1))
    }
    previous.controls(cases, pairs, strong, finalmix)
    decisions = previous.choices(stage1, strong, strong_choice)
    folder = stage1 / "nearweight_report"
    proof = oof.read(folder / "comparison.json")
    prior = oof.read(folder / "case_scores.json")
    if (
        prior.keys() != pairs.keys()
        or proof["references"] != refs[BASE]
        or proof["runs"]["full"]["ids_sha256"] != id_hash(pairs)
        or proof["runs"]["full"]["results_sha256"] != refs[STAGE1]["results"]
    ):
        raise ValueError("Different #61 or #77 comparison")
    for c in cases:
        row, scores = pairs[c.case_id], prior[c.case_id]
        for name in (
            "axes",
            BASE,
            STAGE1,
            "harmonic",
            "patch_smooth",
            "biharmonic",
            "nlm",
        ):
            if any(row[name][v] != scores[name][v] for v in previous.FIELDS):
                raise ValueError(f"{name}: mismatched prior score")
        for name in (BASE, STAGE1):
            selected = decisions[name]["folds"][str(c.fold)]["selected"]
            if (
                scores[name + "_chosen"] != scores[finalists.variant(name, selected)]
                or scores[name + "_distance"]["nrmse"] != row[name]["nrmse"]
            ):
                raise ValueError("Different mean or #32 choice")
            for suffix in ("_distance", "_chosen"):
                row[name + suffix] = scores[name + suffix]
    return refs


def diagnostics(cases, records):
    paths = defaultdict(list)
    support = {n: {} for n in method.VARIANTS}
    for c in cases:
        for label, pixels, values in records[c.case_id]["paths"]:
            paths[label].append((c, pixels, values))
    for name in method.VARIANTS:
        for kind in MASKS:
            rows = [
                records[c.case_id]["info"][name] for c in cases if c.mask_kind == kind
            ]
            if any((row["effective"] < 64) != (row["route"] == "few") for row in rows):
                raise ValueError("Inconsistent effective support")
            checks = [check for row in rows for check in row["placement"]]
            totals = Counter()
            for item in checks:
                totals.update({k: v for k, v in item.items() if k != "path"})
            support[name][kind] = {
                "cases": len(rows),
                "min": min(r["effective"] for r in rows),
                "routes": Counter(r["route"] for r in rows),
                "placements": Counter(placement(r) for r in rows),
                "checks": Counter(m["path"] for m in checks),
                "totals": totals,
            }
        for tag in ("placement/", "support/"):
            if sum(
                len(v)
                for key, v in paths.items()
                if key.startswith(f"{name}/model/{tag}")
            ) != len(cases):
                raise ValueError("Incomplete path counts")
    return support, {k: _summary(v, ("method", "axes")) for k, v in paths.items()}


def train_decisions(logs):
    """Test the matched control against #61, never search among controls."""
    free = {MAIN: [], CONTROL: []}
    for log in logs:
        free[MAIN].append(log["free"])
        control = method.CONTROL[log["choice"]]
        scores = log["scores"]
        tied = scores[BASE] <= 1.001 * scores[control]
        free[CONTROL].append(BASE if tied else control)
    return free


def decision(contrasts, free):
    """#32, with the matched random control simpler than copying components."""
    simpler = ("harmonic", "wavelet", "fixedweight", BASE)
    result = {"free": free, "proposal": None}
    for candidate in (CONTROL, MAIN):
        wins = {
            n: stats.wins(contrasts[f"{candidate}-{n}"]["all"]["all"]) for n in simpler
        }
        stable = stats.stable_without_stem(
            contrasts[f"{candidate}-{BASE}"]["all"]["without_stem"]
        )
        eligible = all(wins.values()) and stable and BASE not in free[candidate]
        result[candidate] = {
            "wins": wins,
            "stable_without_stem": stable,
            "eligible": eligible,
        }
        if eligible:
            result["proposal"] = candidate
        simpler += (candidate,)
    return result


def combine(
    root, cases, quick, standard, full, strong, stage1, strong_choice, finalmix
):
    verified(root, full, cases)
    selection = decisions(full)
    folder = full / FOLDER
    runs, records = {}, {}
    for mode, run in (("quick", quick), ("standard", standard), ("full", full)):
        info, pairs = oof.checked_run(run, fit.experiment(root, mode), cases)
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
                n: sum(pair[n]["inference_s"] for pair in pairs.values())
                for n in info["config"]["methods"]
            },
        }
    refs = references(cases, pairs, strong, stage1, strong_choice, finalmix)
    for k in range(5):
        block = oof.read(folder / f"checked-{k}.json")
        if block.keys() != {c.case_id for c in cases if c.fold == k}:
            raise ValueError("Incomplete paired set")
        records.update(block)
    scores, table = {}, []
    for c in cases:
        key = c.case_id
        checked = records[key]["scores"]
        for n in ("axes", MAIN, CONTROL):
            if any(pairs[key][n][m] != checked[n][m] for m in previous.FIELDS):
                raise ValueError("Different native scores")
        row = pairs[key] | checked
        scores[key] = {n: {m: r[m] for m in previous.FIELDS} for n, r in row.items()}
        for name, metrics in scores[key].items():
            table.append(
                dict(
                    method=name,
                    fold=c.fold,
                    image_id=c.image_id,
                    dataset=c.dataset,
                    mask_kind=c.mask_kind,
                    **metrics,
                )
            )
    summary = audit.summaries(table)
    for scope, methods in summary.items():
        if not scope.endswith(("/dataset/stem", "/stem_cutoff")):
            methods.pop("fourier", None)
    contrasts = {}
    for a, b in (
        (MAIN, CONTROL),
        (MAIN, BASE),
        (CONTROL, BASE),
        (MAIN, STAGE1),
        (CONTROL, STAGE1),
    ):
        for suffix in ("", "_distance", "_chosen"):
            left, right = a + suffix, b + suffix
            contrasts[left + "-" + right] = previous.compare(
                cases, scores, left, right, detail=suffix != "_chosen"
            )
    for n in (
        "axes",
        "harmonic",
        "wavelet",
        "fixedweight",
        "equal",
        "hard",
        "patch_smooth",
    ):
        for candidate in method.VARIANTS:
            contrasts[f"{candidate}-{n}"] = previous.compare(
                cases, scores, candidate, n, detail=False
            )
    free = train_decisions(
        oof.read(fit.directory(root, "full", k) / "training.json") for k in range(5)
    )
    support, paths = diagnostics(cases, records)
    report = {
        "manifest": oof.settings()["manifest"],
        "references": refs,
        "runs": runs,
        "summary": summary,
        "paired": contrasts,
        "paths": paths,
        "support": support,
        "decision": decision(contrasts, free),
        "calibration": {
            n: [d["folds"][str(k)]["selected"] for k in range(5)]
            for n, d in selection.items()
        },
        "calibration_sha256": {
            name: checksum(folder / f"calibration-{name}.json") for name in selection
        },
        "outer_s": sum(v["outer_s"] for v in records.values()),
        "probes_s": {
            n: sum(v["info"][n]["probe_s"] for v in records.values())
            for n in method.VARIANTS
        },
    }
    save_json(folder / "case_scores.json", scores)
    save_json(folder / "comparison.json", report)
    print(summary["all/all"][MAIN], report["decision"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("calibrate", "check", "combine"))
    for name in (
        "root",
        "source",
        "full",
        "quick",
        "standard",
        "strong",
        "strong-choice",
        "stage1",
        "finalmix",
    ):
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
        for name in method.VARIANTS[args.shard :: args.shards]:
            calibrate(args.root, args.full, cases, name)
    elif args.action == "check":
        check_folds(args.root, args.full, args.standard, cases, args.shard, args.shards)
    else:
        combine(
            args.root,
            cases,
            args.quick,
            args.standard,
            args.full,
            args.strong,
            args.stage1,
            args.strong_choice,
            args.finalmix,
        )
