"""#77. Audit the frozen comparison with the #32 calibration and #76 deletions."""

import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from examples import nearweight as nw
from examples.nearweight_memo import Memo
from research import (
    finalists,
    finalists_add,
    finalists_calibration,
    regionweight_data,
    regionweight_report,
)
from research import finalists_report as audit
from research import lookup_oof as oof
from research import nearweight_fit as fit
from research import nearweight_spatial as spatial
from research import regionweight_stats as stats
from research import strongweight_oof as bank
from research.lookup_fit import id_hash
from research.patch_report import _summary
from trustfill.adapters import checked_array, checked_prediction, make_input
from trustfill.api import MASKS
from trustfill.calibration import Calibrator
from trustfill.metrics import METRICS, evaluate
from trustfill.storage import atomic, checksum, digest, encode, fingerprint, save_json

MAIN, CONTROL = nw.VARIANTS
BASE = nw.BASE
SEED = regionweight_data.SEED
FIELDS = ("nrmse", "crps", "ssim", "coverage_90")


def verified(root, full, cases):
    path = root / "nearweight"
    fit.check(root, cases)
    proof = oof.read(path / "checked.json")
    info = oof.read(full / "run.json")
    finalists.checked_roles(info, full, cases)
    if (
        proof["freeze"] != checksum(path / "freeze.json")
        or proof["ids"] != oof.read(path / "parity.json")["ids"]
        or any(
            len({r["id"] for r in proof["records"] if r["method"] == n}) != 30
            for n in nw.VARIANTS
        )
        or info["config"] != fit.experiment(root, "full")
        or any(
            fingerprint(m, info["folds"]) != info["models"][n]
            for n, m in info["config"]["methods"].items()
        )
    ):
        raise ValueError("Unexpected Full source or parity gate")
    return info


def calibrate(root, full, cases, method):
    """Reuse #32 directly. The only arrays opened here are calibration predictions."""
    info = verified(root, full, cases)
    spec = finalists.settings()
    pooled = {k: Calibrator(k) for k in spec["calibrations"]}
    records = {}
    for k in info["folds"]:
        item = finalists_calibration.rotation(
            full, info, method, k, cases, spec, pooled
        )
        records[str(k)] = item
        print(method, k, item["selected"], item["inner_crps"], flush=True)
    save_json(
        full / "nearweight_report" / f"calibration-{method}.json",
        {
            "run_sha256": checksum(full / "run.json"),
            "folds": records,
            "pooled_calibration": {kind: cal.state() for kind, cal in pooled.items()},
        },
    )


def choices(full, strong, strong_choice):
    tables = finalists.read_choices(strong_choice, finalists_add.strongweight_spec())
    for method in nw.VARIANTS:
        tables[method] = oof.read(
            full / "nearweight_report" / f"calibration-{method}.json"
        )
    for method, decisions in tables.items():
        run = strong if method == BASE else full
        if decisions["run_sha256"] != checksum(run / "run.json"):
            raise ValueError("Calibration source changed")
        for fold in range(5):
            item = decisions["folds"][str(fold)]
            if item["calibration_fold"] != (fold + 1) % 5 or item[
                "selected"
            ] != finalists_calibration.choose(item["inner_crps"], finalists.settings()):
                raise ValueError("Different calibration choice")
    return tables


def native(root, run, mode, cases):
    info, rows = oof.checked_run(run, fit.experiment(root, mode), cases)
    if any(
        v["psnr"] > 100 or not np.isfinite([v["nrmse"], v["crps"]]).all()
        for pair in rows.values()
        for v in pair.values()
    ):
        raise ValueError("Invalid native rows")
    return rows, {
        "name": run.name,
        "cases": len(rows),
        "ids_sha256": id_hash(rows),
        "commit": info["environment"]["commit"],
        "results_sha256": checksum(run / "results.json"),
        "summary": audit.summaries(
            [r for pair in rows.values() for r in pair.values()]
        )["all/all"],
        "inference_s": {
            n: sum(pair[n]["inference_s"] for pair in rows.values())
            for n in info["config"]["methods"]
        },
    }


def routes(c, info, source):
    """Report only active members. Keep the #61 pixel paths on H, including NLM."""
    active = {n: source[n] for n, w in info["weights"].items() if w > 0}
    yield "choice/" + info["choice"], c.holdout
    yield "support/" + info["route"], c.holdout
    yield from audit.route_masks(c, BASE, dict(info, candidates=active))


def extra_case(
    c, x, key, raw, means, states, selected, models, source, axes, rows, folder
):
    """Evaluate the predeclared spatial contrast in the same pass over H."""
    outputs, info, scores, paths = {}, {}, {}, defaultdict(list)
    for shuffle, name in enumerate(spatial.NAMES):
        estimate = nw.fits(x, raw, (key,), shuffle=bool(shuffle))[key]
        p = checked_prediction(
            x, nw.mixture(x, means, estimate, raw[1], key, bool(shuffle))
        )
        info[name] = p.metadata
        arrays = {"mean": p.mean, "metadata": encode(p.metadata)}
        for kind in ("constant", "mask", "distance"):
            label = finalists.variant(name, kind)
            sigma = checked_array(
                models[name, kind].predict(x, p), x, "std", sigma=True
            )
            result = evaluate(c.truth, c.holdout, p.mean, sigma)
            scores[label] = {m: result[m] for m in FIELDS}
            if kind == selected[name]:
                scores[name + "_chosen"] = scores[label]
            if kind in ("constant", "distance"):
                arrays["std" if kind == "constant" else "std_distance"] = sigma
                pair = [r[m] for r in (result, rows["axes"]) for m in ("nrmse", "crps")]
                audit.paired_paths(
                    paths,
                    c,
                    x,
                    states[name][kind],
                    label,
                    (p.mean, sigma),
                    axes,
                    pair,
                    routes(c, p.metadata, source) if kind == "constant" else (),
                )
        if c.fold == 0:
            with atomic(folder / name / f"{c.case_id}.npz") as tmp:
                np.savez_compressed(tmp, **arrays)
        outputs[name] = oof.mean_hash(p.mean)
    return scores, info, paths, outputs


def check_fold(
    root, full, standard, strong, strong_standard, strong_choice, cases, fold
):
    """Pair by case and check the same frozen means for every calibration."""
    verified(root, full, cases)
    decisions = choices(full, strong, strong_choice)
    _, pairs = oof.checked_run(full, fit.experiment(root, "full"), cases)
    regionweight_report.external(strong, BASE, cases, pairs)
    memo = Memo(root / "nearweight/memo.json")
    choice = oof.read(fit.folder(root, "full", fold) / "model.pt")["choice"]
    contrast = spatial.decision(root, fold)
    states, selected, models = {}, {}, {}
    for name in ("axes", BASE, *nw.VARIANTS):
        run = strong if name == BASE else full
        states[name], selected[name] = audit.load_states(run, name, decisions, fold)
        for k, state in states[name].items():
            models[name, k] = Calibrator.from_state(state)
    if contrast:
        for name in spatial.NAMES:
            states[name], selected[name] = spatial.states(root, fold, name)
            for kind, state in states[name].items():
                models[name, kind] = Calibrator.from_state(state)
    values = {}
    for c, members in bank.evaluation_rows(
        memo.bank, cases, "full", fold, "validation"
    ):
        x = make_input(c, {}, SEED)
        rows = pairs[c.case_id]
        raw, means = memo(x)
        names = nw.panel(x)
        source_meta, outer_time = {}, 0.0
        for n in names:
            if oof.mean_hash(means[n]) != members[n]["sha256"]:
                raise ValueError(f"{c.case_id}: wrong outer {n}")
            with np.load(memo.bank / members[n]["path"], allow_pickle=False) as z:
                source_meta[n] = json.loads(str(z["metadata"]))
                outer_time += float(z["inference_s"])
        inner_time = sum(t["seconds"][n] for t in raw[1] for n in names)
        scores, paths, info = {}, defaultdict(list), {}
        fitted = nw.fits(x, raw, (BASE, choice))
        for name in ("axes", BASE, *nw.VARIANTS):
            run = strong if name == BASE else full
            comparison = strong_standard if name == BASE else standard
            payload = audit.load_arrays(
                run, c, x, name, rows[name], states[name]["constant"]
            )
            mu, _, meta = payload
            if name == "axes":
                if oof.mean_hash(mu) != members["axes"]["sha256"]:
                    raise ValueError(f"{c.case_id}: different axes")
            else:
                key = BASE if name == BASE else choice
                shuffle = name == CONTROL
                fit_row = (
                    nw.fits(x, raw, (key,), shuffle=True)[key]
                    if shuffle
                    else fitted[key]
                )
                expected = nw.mixture(x, means, fit_row, raw[1], key, shuffle)
                if (
                    not np.array_equal(expected.mean.astype(np.float32), mu)
                    or not np.array_equal(meta["gram"], fit_row.gram)
                    or meta["weights"] != expected.metadata["weights"]
                    or (name != BASE and meta != expected.metadata)
                ):
                    raise ValueError(f"{c.case_id}: different {name} mean or evidence")
                info[name] = meta
            for label, kind, state, sigma, metrics in audit.score_variants(
                c,
                x,
                name,
                rows[name],
                payload,
                models,
                states[name],
                comparison,
                native=True,
            ):
                scores[label] = {m: metrics[m] for m in FIELDS}
                if name == "axes":
                    axes = (mu, sigma)
                    continue
                if kind == selected[name]:
                    scores[name + "_chosen"] = scores[label]
                if name in nw.VARIANTS and kind in ("constant", "distance"):
                    pair = [
                        r[m] for r in (metrics, rows["axes"]) for m in ("nrmse", "crps")
                    ]
                    audit.paired_paths(
                        paths,
                        c,
                        x,
                        state,
                        label,
                        (mu, sigma),
                        axes,
                        pair,
                        routes(c, meta, source_meta) if kind == "constant" else (),
                    )
        if info[MAIN]["n_eff"] != info[CONTROL]["n_eff"]:
            raise ValueError("The shuffle changed effective support")
        fingerprints = {}
        if contrast:
            extra, diagnostics, additional, fingerprints = extra_case(
                c,
                x,
                contrast,
                raw,
                means,
                states,
                selected,
                models,
                source_meta,
                axes,
                rows,
                full / "nearweight_report" / "standard",
            )
            scores.update(extra)
            info.update(diagnostics)
            paths.update(additional)
        else:
            for n, alias in zip(nw.VARIANTS, spatial.NAMES, strict=True):
                info[alias] = info[n]
                for suffix in ("", "_mask", "_distance", "_chosen"):
                    scores[alias + suffix] = scores[n + suffix]
                for label in list(paths):
                    if label.startswith((n + "/", n + "_distance/")):
                        paths[alias + label[len(n) :]] = paths[label]
        if info[spatial.NAMES[0]]["n_eff"] != info[spatial.NAMES[1]]["n_eff"]:
            raise ValueError("The spatial shuffle changed effective support")
        values[c.case_id] = {
            "scores": scores,
            "paths": [
                (label, pixels, v)
                for label, entries in paths.items()
                for _, pixels, v in entries
            ],
            "support": {
                n: [info[n]["n_eff"], info[n]["route"]]
                for n in (*nw.VARIANTS, *spatial.NAMES)
            },
            "spatial_means": fingerprints,
            "checks": len(raw[1]),
            "probe_s": inner_time,
            "outer_s": outer_time,
        }
        if len(values) % 150 == 0:
            print(fold, len(values), flush=True)
    save_json(full / "nearweight_report" / f"checked-{fold}.json", values)


def subsets(rows):
    """Report the same complete-case contrasts before and after removing STEM."""
    out = stats.subsets(rows)
    for mask in MASKS:
        matched = [(c, v) for c, v in rows if c.mask_kind == mask]
        if matched:
            out["mask/" + mask] = stats.paired(matched)
            other = [(c, v) for c, v in matched if c.dataset != "stem"]
            if other:
                out["without_stem/" + mask] = stats.paired(other)
    return out


def compare(cases, scores, left, right, *, detail=True):
    rows = [
        (c, [scores[c.case_id][n][m] for n in (left, right) for m in ("nrmse", "crps")])
        for c in cases
    ]
    if not detail:
        return {"all": stats.subsets(rows)}
    checks = {
        "all": subsets(rows),
        "folds01": stats.subsets([(c, v) for c, v in rows if c.fold < 2]),
    }
    for k in range(5):
        checks[str(k)] = subsets([(c, v) for c, v in rows if c.fold == k])
    return checks


def support(cases, values):
    out = {}
    paths = defaultdict(list)
    for c in cases:
        for label, n, metrics in values[c.case_id]["paths"]:
            paths[label].append((c, n, metrics))
    for method in (*nw.VARIANTS, *spatial.NAMES):
        out[method] = {}
        for mask in MASKS:
            records = [values[c.case_id] for c in cases if c.mask_kind == mask]
            effective, route = zip(
                *(r["support"][method] for r in records), strict=True
            )
            out[method][mask] = {
                "count": len(records),
                "few": route.count("few"),
                "zero": route.count("zero"),
                "min": min(effective),
                "median": float(np.median(effective)),
                "incomplete": sum(r["checks"] != 2 for r in records),
            }
            if any(
                (n < 64) != (r == "few") for n, r in zip(effective, route, strict=True)
            ):
                raise ValueError("Inconsistent fallback route")
        if sum(
            len(paths[method + "/model/support/" + r]) for r in ("few", "fit", "zero")
        ) != len(cases):
            raise ValueError("Incomplete support paths")
    return out, {
        label: _summary(rows, ("method", "axes"))
        for label, rows in paths.items()
        if rows
    }


def controls(cases, pairs, strong, finalmix):
    """Verify #69's single-method comparisons against #61 and our own axes."""
    src = finalmix / "finalmix_report"
    proof = oof.read(src / "comparison.json")
    table = oof.read(src / "case_scores.json")
    if (
        proof["bank_sha256"] != digest(regionweight_data.index_for(finalmix.parent))
        or proof["ids_sha256"] != id_hash(pairs)
        or proof["manifest"] != oof.settings()["manifest"]
        or table.keys() != pairs.keys()
    ):
        raise ValueError("Incompatible single-member reference set")
    derived = {}
    for k in range(5):
        block = oof.read(strong.parent / "strongweight/results" / f"metrics-{k}.json")
        if block.keys() != {c.case_id for c in cases if c.fold == k}:
            raise ValueError("Mismatched #61 controls")
        derived.update(block)
    for c in cases:
        key = c.case_id
        for n in ("axes", BASE):
            if any(pairs[key][n][m] != derived[key][n][m] for m in METRICS):
                raise ValueError(f"{n}: changed #61 scores")
        for n in ("axes", "patch_smooth", "harmonic", "nlm", "biharmonic"):
            if any(table[key][n][m] != derived[key][n][m] for m in FIELDS):
                raise ValueError(f"{n}: different single-method score")
        for n in ("equal", "hard", "harmonic", "biharmonic", "nlm", "patch_smooth"):
            pairs[key][n] = derived[key][n]
        for n in ("wavelet", "fixedweight", "finalmix"):
            pairs[key][n] = table[key][n]
        if c.dataset == "stem":
            pairs[key]["fourier"] = table[key]["fourier"]


def decision(comparisons, free):
    simpler = ("harmonic", "wavelet", "fixedweight", BASE)
    wins = {n: stats.wins(comparisons[MAIN + "-" + n]["all"]["all"]) for n in simpler}
    no_stem = comparisons[MAIN + "-" + BASE]["all"]["without_stem"]
    stable = stats.stable_without_stem(no_stem)
    return {
        "wins": wins,
        "stable_without_stem": stable,
        "free": free,
        "eligible": all(wins.values()) and stable and BASE not in free,
    }


def combine(root, cases, quick, standard, full, strong, finalmix):
    verified(root, full, cases)
    folder = full / "nearweight_report"
    runs, values, paths = {}, {}, {}
    for mode, run in (("quick", quick), ("standard", standard), ("full", full)):
        pairs, runs[mode] = native(root, run, mode, cases)
    references = regionweight_report.external(strong, BASE, cases, pairs)
    controls(cases, pairs, strong, finalmix)
    for k in range(5):
        block = oof.read(folder / f"checked-{k}.json")
        if block.keys() != {c.case_id for c in cases if c.fold == k}:
            raise ValueError(f"Incomplete fold {k}")
        values.update(block)
    scores, table = {}, []
    for c in cases:
        key = c.case_id
        extra = values[key]["scores"]
        for name in (*nw.VARIANTS, BASE, "axes"):
            if any(extra[name][m] != pairs[key][name][m] for m in FIELDS):
                raise ValueError("Inconsistent calibrated metrics")
        row = pairs[key] | extra
        scores[key] = {n: {k: vals[k] for k in FIELDS} for n, vals in row.items()}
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
    for main, permuted in (nw.VARIANTS, spatial.NAMES):
        for suffix in ("", "_distance", "_chosen"):
            for ref in (BASE, permuted):
                a, b = main + suffix, ref + suffix
                contrasts[a + "-" + b] = compare(
                    cases, scores, a, b, detail=suffix != "_chosen"
                )
        contrasts[permuted + "-" + BASE] = compare(
            cases, scores, permuted, BASE, detail=False
        )
    for other in (
        "axes",
        "harmonic",
        "wavelet",
        "fixedweight",
        "finalmix",
        "equal",
        "hard",
        spatial.NAMES[0],
    ):
        contrasts[MAIN + "-" + other] = compare(
            cases, scores, MAIN, other, detail=False
        )
    free = [
        oof.read(fit.folder(root, "full", k) / "training.json")["free"]
        for k in range(5)
    ]
    counts, paths = support(cases, values)
    report = {
        "runs": runs,
        "summary": summary,
        "references": references,
        "decision": decision(contrasts, free),
        "support": counts,
        "paths": paths,
        "paired": contrasts,
        "parity": len(values),
        "time": {
            key: sum(row[key] for row in values.values())
            for key in ("probe_s", "outer_s")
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
        "quick",
        "standard",
        "full",
        "strong",
        "strong-standard",
        "strong-choice",
        "finalmix",
    ):
        parser.add_argument(
            "--" + name, type=Path, required=name in ("root", "source", "full")
        )
    parser.add_argument("--method", choices=nw.VARIANTS)
    parser.add_argument("--fold", type=int, choices=range(5))
    a = parser.parse_args()
    cases = oof.dataset(a.source, a.root)
    if a.action == "calibrate":
        calibrate(a.root, a.full, cases, a.method)
    elif a.action == "check":
        check_fold(
            a.root,
            a.full,
            a.standard,
            a.strong,
            a.strong_standard,
            a.strong_choice,
            cases,
            a.fold,
        )
    else:
        combine(a.root, cases, a.quick, a.standard, a.full, a.strong, a.finalmix)
