"""Reproduce the live gate from uncalibrated OOF means and compare fixed controls."""

import argparse
import json
import time
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np

from examples import pixel
from research import lookup_fit, selector_fit
from research import lookup_oof as oof
from research import pixel_diagnostics as diag
from research import pixel_fit as fit
from research.patch_report import _summary
from trustfill import data
from trustfill.adapters import checked_array, make_input
from trustfill.api import Prediction
from trustfill.calibration import Calibrator
from trustfill.metrics import METRICS, evaluate
from trustfill.report import report
from trustfill.storage import checksum, digest, save_json

COMPETITORS = (
    "pixel",
    "point",
    "cnn",
    "harmonic",
    "image",
    "equal",
    "selector",
    "lookup",
    "patch",
    "nlm",
    "patch_smooth",
    "axes",
)


def checked_models(root, bank, cases, mode, fold, device):
    """Rebuild the inner decisions and certify every checkpoint against its split."""
    folder = fit.directory(root, mode, fold)
    settings = pixel.settings()
    cv = oof.read(folder / "inner.json")
    pilot = oof.read(root / "pixel" / "pilot.json")
    allowed = [e for e in settings["check_at"] if e <= pilot["limit"]]
    rows, splits = fit.train_cases(cases, mode, fold)
    scores = {
        kind: {int(k): np.array(v) for k, v in losses.items()}
        for kind, losses in cv["losses"].items()
    }
    decision = fit.choose(scores, [c for c, _ in rows])
    if (
        set(scores) != set(settings["architectures"])
        or any(sorted(v) != allowed for v in scores.values())
        or any(digest(cv[k]) != digest(v) for k, v in decision.items())
        or len(cv["splits"]) != len(splits)
        or any(
            saved["fit"] != fit.membership(train)
            or saved["held"] != fit.membership(held)
            for saved, (train, held) in zip(cv["splits"], splits, strict=True)
        )
    ):
        raise ValueError(f"Incorrect inner model selection for fold {fold}")
    seeds = settings["seeds"] if mode != "quick" and fold < 2 else settings["seeds"][:1]
    models = {}
    for kind in settings["architectures"]:
        for seed in seeds:
            path = fit.model_path(folder, kind, seed)
            selected = kind == cv["winner"] and seed == seeds[0]
            meta = oof.read(path.with_name("training.json"))
            expected = {
                "train_images": sorted({c.image_id for c, _ in rows}),
                **{f"train_{k}": v for k, v in fit.membership(rows).items()},
                "manifest": oof.settings()["manifest"],
                "config_sha256": digest(settings),
                "bank_sha256": bank.sha256,
                "mode": "quick" if mode == "quick" else "full",
                "outer_fold": fold,
                "architecture": kind,
                "seed": seed,
                "selected": selected,
                "epochs": cv["epochs"][kind],
                "inner_sha256": checksum(folder / "inner.json"),
            }
            if any(meta.get(k) != v for k, v in expected.items()) or (
                selected
                and (
                    meta != oof.read(folder / "training.json")
                    or meta["sha256"] != checksum(folder / "model.pt")
                )
            ):
                raise ValueError(f"Unmatched training provenance for fold {fold}")
            name = kind if seed == seeds[0] else f"{kind}_{seed}"
            models[name] = pixel.load_model(path, device)
    return models, cv["winner"]


def oracle(case, means):
    """Diagnostic hard selection only. Common |H| and range cancel in argmin."""

    def error(name):
        return np.mean(
            (means[name][case.holdout].astype(float) - case.truth[case.holdout]) ** 2
        )

    return min(pixel.names(case.dataset), key=error)


def replay(x, means, models, winner):
    """Keep the per-image control blind to H. Time only the added computation."""
    if winner not in models:
        raise ValueError(f"Missing selected model {winner}")
    candidates = {k: means[k] for k in pixel.names(x.dataset)}
    start = time.perf_counter()
    means["equal"] = np.mean(list(candidates.values()), axis=0, dtype=float).astype(
        np.float32
    )
    times = {"equal": time.perf_counter() - start}
    start = time.perf_counter()
    base = pixel.planes(x.image, x.mask, x.dataset, candidates)[0]
    prep = time.perf_counter() - start
    routes = {}
    for name, model in models.items():
        start = time.perf_counter()
        means[name], maps, routes[name] = pixel.mix(model, x, candidates, base)
        times[name] = prep + time.perf_counter() - start
        if name == winner:
            chosen = maps
    average = chosen[:, x.mask].mean(axis=1, dtype=float)
    means["image"] = pixel.combine(x, candidates, average[:, None, None])
    means["pixel"] = means[winner]
    return chosen, routes, times


def predict(case, bank, models, winner):
    x = make_input(case, {}, oof.settings()["seed"])
    means, metadata, seconds = bank.read(case)
    maps, routes, extra = replay(x, means, models, winner)
    selected = oracle(case, means)
    means["oracle"] = means[selected]
    return x, means, maps, routes, selected, metadata, seconds, extra


def calibrate(run, bank, cases, mode, fold, models, winner):
    calibrators = defaultdict(lambda: Calibrator("constant"))
    for c in data.select(cases, mode, fold, "calibration"):
        x, means, *_ = predict(c, bank, models, winner)
        for name, mu in means.items():
            calibrators[name].update(
                x, Prediction(mu), c.truth, c.holdout, c.image_id, c.group_id
            )
    for name in ("pixel", "axes"):
        state = oof.read(run / name / str(fold) / "calibration.json")
        if state != dict(calibrators[name].state(), failed_channels={}):
            raise ValueError(
                f"Calibration differs from the runner for {name} fold {fold}"
            )
    return dict(calibrators)


def load(run, row):
    path = run / row["method"] / str(row["fold"]) / f"{row['case_id']}.npz"
    with np.load(path, allow_pickle=False) as archive:
        if json.loads(str(archive["row"])) != row:
            raise ValueError(f"Result and prediction do not match for {row['case_id']}")
        return archive["mean"], archive["std"], json.loads(str(archive["metadata"]))


def check_overlap(standard, full, cases, primary):
    _, other = oof.checked_run(
        standard, fit.experiment(standard.parent, "standard"), cases
    )
    if other.keys() != {k for k, p in primary.items() if p["axes"]["fold"] == 0}:
        raise ValueError("Standard and Full have different cases in fold 0")
    for key, pair in other.items():
        for name, row in pair.items():
            current = primary[key][name]
            left, right = load(standard, row), load(full, current)
            if (
                any(row[k] != current[k] for k in (*METRICS, "calibration_id"))
                or any(not np.array_equal(left[i], right[i]) for i in (0, 1))
                or left[2] != right[2]
            ):
                raise ValueError(f"Standard/Full mismatch for {name} on {key}")
    return len(other)


def baseline_runs(cases, mode, primary, lookup_run, selector_run):
    pairs = {}
    for method, run, module in (
        ("lookup", lookup_run, lookup_fit),
        ("selector", selector_run, selector_fit),
    ):
        _, matched = oof.checked_run(run, module.experiment(run.parent, mode), cases)
        if matched.keys() != primary.keys() or any(
            row["axes"][m] != primary[k]["axes"][m]
            for k, row in matched.items()
            for m in METRICS
        ):
            raise ValueError(f"Unmatched reference or cases for {method}")
        pairs[method] = (run, {key: pair[method] for key, pair in matched.items()})
    return pairs


def check_scores(c, x, run, pair, controls, means, calibrators, winner, routes):
    """Replay the selected output and recompute every mixture's own calibrated errors."""
    arrays, rows = {}, {}
    for name, mu in means.items():
        sigma = checked_array(
            calibrators[name].predict(x, Prediction(mu)), x, "std", sigma=True
        )
        arrays[name] = mu, sigma
        if name == winner:
            # The selected model is recorded by the live adapter under 'pixel'.
            continue
        scores = evaluate(c.truth, c.holdout, mu, sigma)
        if name in pair:
            row = pair[name]
            live, std, meta = load(run, row)
            if (
                not np.array_equal(live, mu)
                or not np.array_equal(std, sigma)
                or any(scores[m] != row[m] for m in METRICS)
                or (name == "pixel" and meta["route"] != routes[winner])
            ):
                raise ValueError(f"{name} live replay mismatch for {c.case_id}")
            rows[name] = row
        else:
            rows[name] = dict(
                oof.identity(c, oof.settings()["seed"]),
                **scores,
                case_id=c.case_id,
                method=name,
                status="ok",
                calibration="constant",
                mode=pair["axes"]["mode"],
            )
    rows[winner] = dict(rows["pixel"], method=winner)
    for name, (directory, records) in controls.items():
        row = records[c.case_id]
        mu, std, meta = load(directory, row)
        if not np.array_equal(mu, means[meta["selected"]]):
            raise ValueError(f"{name} chose a different candidate on {c.case_id}")
        rows[name] = row
        arrays[name] = mu, std
    return rows, arrays


def subsets(c):
    yield "all"
    if c.dataset != "stem":
        yield "without_stem"
        if c.mask_kind != "cutoff":
            yield "without_stem_or_cutoff"
    else:
        yield "stem"
        if c.mask_kind == "cutoff":
            yield "stem_cutoff"
    if c.mask_kind != "cutoff":
        yield "without_cutoff"
    if (c.dataset, c.mask_kind) != ("stem", "cutoff"):
        yield "without_stem_cutoff"


def group_sensitivity(records):
    """Drop one whole origin at a time, keeping predictions and cell support fixed."""
    peers = ("harmonic", "selector", "image")
    cases = [c for c, _ in records]
    deltas = np.array(
        [
            [np.subtract(r["scores"]["pixel"], r["scores"][name]) for name in peers]
            for _, r in records
        ]
    )
    cells = {(c.dataset, c.mask_kind) for c in cases}
    groups = sorted({c.group_id for c in cases})
    reduced = []
    for group in groups:
        keep = [i for i, c in enumerate(cases) if c.group_id != group]
        other = [cases[i] for i in keep]
        if {(c.dataset, c.mask_kind) for c in other} == cells:
            reduced.append(
                np.average(deltas[keep], axis=0, weights=fit.case_weights(other))
            )
    return {
        "origins": len(groups),
        "comparable": len(reduced),
        "ranges": {
            name: {
                "min": values.min(axis=0).tolist(),
                "max": values.max(axis=0).tolist(),
            }
            for name, values in zip(peers, np.swapaxes(reduced, 0, 1), strict=True)
        }
        if reduced
        else {},
    }


def summarize(records):
    """The same row contributes to every comparison, including the seed replicates."""
    methods = [*COMPETITORS, "oracle"]
    if all(c.dataset == "stem" for c, _ in records):
        methods.append("fourier")
    additional = set.intersection(*(set(r["scores"]) for _, r in records)) - set(
        methods
    )
    methods.extend(sorted(additional))
    parts = [
        (c, r["pixels"], [v for k in methods for v in r["scores"][k]])
        for c, r in records
    ]
    result = _summary(parts, methods)
    result["ids_sha256"] = lookup_fit.id_hash(c.case_id for c, _ in records)
    for architecture in ("point", "cnn", "pixel"):
        if f"{architecture}_152027" in methods:
            trials = np.array(
                [
                    result[architecture],
                    *(
                        result[f"{architecture}_{s}"]
                        for s in pixel.settings()["seeds"][1:]
                    ),
                ]
            )
            result[architecture + "_mean"] = trials.mean(axis=0).tolist()
            result[architecture + "_sd"] = trials.std(axis=0, ddof=1).tolist()
    result["inference_s"] = {
        name: sum(r["inference_s"][name] for _, r in records)
        for name in records[0][1]["inference_s"]
        if all(name in r["inference_s"] for _, r in records)
    }
    weights = fit.case_weights([c for c, _ in records])
    result["weights"] = np.average(
        [r["weights"] for _, r in records], axis=0, weights=weights
    ).tolist()
    return result


def compare(run, bank, cases, lookup_run, selector_run, standard=None):
    root, out = run.parent, run / "pixel_report"
    mode = oof.read(run / "run.json")["config"]["mode"]
    info, primary = oof.checked_run(run, fit.experiment(root, mode), cases)
    if (mode == "full") != bool(standard):
        raise ValueError("Only Full requires a Standard overlap check")
    overlap = check_overlap(standard, run, cases, primary) if standard else None
    controls = baseline_runs(cases, mode, primary, lookup_run, selector_run)
    device = pixel.settings()["method"]["params"]["device"]
    merged, records, calibration = [], {}, {}
    summaries, paths, transitions = (
        defaultdict(list),
        defaultdict(list),
        defaultdict(list),
    )
    plotted = set()
    for fold in info["folds"]:
        models, winner = checked_models(root, bank, cases, mode, fold, device)
        calibrators = calibrate(
            run,
            bank.partition(mode, fold, "calibration"),
            cases,
            mode,
            fold,
            models,
            winner,
        )
        calibration[fold] = {n: v.state() for n, v in calibrators.items()}
        validation = bank.partition(mode, fold, "validation")
        for c in data.select(cases, mode, fold, "validation"):
            x, means, maps, routes, selected, meta, base_times, extra = predict(
                c, validation, models, winner
            )
            rows, arrays = check_scores(
                c,
                x,
                run,
                primary[c.case_id],
                controls,
                means,
                calibrators,
                winner,
                routes,
            )
            merged.extend(rows[k] for k in COMPETITORS)
            means["selector"] = arrays["selector"][0]
            edges = diag.edges(c, means, maps)
            scores = {n: [v["nrmse"], v["crps"]] for n, v in rows.items()}
            for seed in pixel.settings()["seeds"][1:]:
                if f"{winner}_{seed}" in scores:
                    scores[f"pixel_{seed}"] = scores[f"{winner}_{seed}"]
            elapsed = {
                n: rows[n]["inference_s"]
                for n in ("pixel", "axes", "selector", "lookup")
            }
            elapsed.update({n: t for n, t in base_times.items() if n != "axes"})
            elapsed.update({f"added_{n}": s for n, s in extra.items()})
            record = {
                "scores": scores,
                "pixels": int(c.holdout.sum()),
                "routes": routes,
                "weights": maps[:, x.mask].mean(axis=1, dtype=float).tolist(),
                "edges": edges,
                "winner": winner,
                "oracle": selected,
                "inference_s": elapsed,
            }
            records[c.case_id] = record
            comparisons = list(
                diag.paths(
                    c,
                    arrays,
                    meta,
                    routes[winner],
                    winner,
                    scores["pixel"] + scores["axes"],
                )
            )
            for label in ("all", f"fold{fold}"):
                for subset in subsets(c):
                    summaries[label + "/" + subset].append((c, record))
                for path, n, pair in comparisons:
                    paths[label + "/" + path].append((c, n, pair))
                transitions[label].append((c, edges))
                if c.dataset != "stem":
                    transitions[label + "/without_stem"].append((c, edges))
            if mode == "full" and c.replicate == 0:
                diag.save_maps(out, c, x.mask, maps)
                cell = (c.dataset, c.mask_kind)
                if (
                    fold == 1
                    and c.mask_kind in ("cutoff", "lakes")
                    and cell not in plotted
                ):
                    diag.plot_maps(out, c, x, means, maps)
                    plotted.add(cell)
        print(f"Verified {mode} fold {fold}, {len(records)} cases", flush=True)
    if records.keys() != primary.keys():
        raise ValueError("Incomplete paired evaluation")
    save_json(out / "cases.json", records)
    save_json(out / "calibration.json", calibration)
    results = {
        "manifest": info["manifest"],
        "standard_overlap": overlap,
        "bank_sha256": bank.sha256,
        "lookup_run": lookup_run.name,
        "selector_run": selector_run.name,
        "summary": {k: summarize(v) for k, v in summaries.items()},
        "leave_one_group_out": {
            label: group_sensitivity(summaries[label])
            for label in (
                "fold1/all",
                "fold1/without_stem",
                "all/all",
                "all/without_stem",
            )
            if label in summaries and mode == "full"
        },
        "paths": diag.path_summary(paths),
        "edges": {k: diag.edge_summary(v) for k, v in transitions.items()},
        "routes": {
            name: Counter(
                row["routes"][name] for row in records.values() if name in row["routes"]
            )
            for name in sorted({k for row in records.values() for k in row["routes"]})
        },
    }
    save_json(out / "comparison.json", results)
    # No oracle, seed replicates or partial-channel methods in the ranking.
    report(
        merged, oof.read("configs/ranking.json"), out / "paired", calibration="constant"
    )
    print(out / "comparison.json")
    print(results["summary"]["all/all"])


if __name__ == "__main__":
    from research.pixel_bank import Bank

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run", type=Path)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--bank", type=Path, required=True)
    parser.add_argument("--lookup", type=Path, required=True)
    parser.add_argument("--selector", type=Path, required=True)
    parser.add_argument("--standard", type=Path)
    args = parser.parse_args()
    dataset = oof.dataset(args.source, args.run.parent)
    store = Bank(args.run.parent, args.bank, dataset)
    compare(args.run, store, dataset, args.lookup, args.selector, args.standard)
