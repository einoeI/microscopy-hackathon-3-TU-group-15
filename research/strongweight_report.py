"""One paired evaluation after the Train decision. No code here is used in fit."""

import argparse
import json
from collections import defaultdict
from pathlib import Path
from time import perf_counter

import numpy as np
from scipy.ndimage import distance_transform_edt

from examples import biharmonic, selfweight, strongweight
from research import lookup_fit, lookup_report, selector_fit
from research import lookup_oof as oof
from research import strongweight_oof as bank
from research.patch_report import _summary
from trustfill import data
from trustfill.adapters import checked_array, checked_prediction, make_input
from trustfill.api import Prediction
from trustfill.calibration import Calibrator
from trustfill.metrics import METRICS, evaluate
from trustfill.report import report
from trustfill.storage import checksum, digest, save_json

METHODS = (
    "strongweight",
    "harmonic",
    "equal",
    "hard",
    "lookup",
    "selector",
    "axes",
    "patch_smooth",
    "nlm",
    "patch",
    "biharmonic",
    "tv",
)
DERIVED = ("equal", "hard", "biharmonic", "tv")
PAIR = ("strongweight", "axes")


def experiment(mode):
    return dict(oof.read("configs/strongweight.json"), mode=mode)


def check_overlap(standard, full, cases, primary):
    """The same fold, including both calibrated arrays, must be identical."""
    _, other = oof.checked_run(standard, experiment("standard"), cases)
    if other.keys() != {k for k, v in primary.items() if v["axes"]["fold"] == 0}:
        raise ValueError("Different Standard and Full fold 0 cases")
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


def checked_control(run, name, full, cases):
    """Require the original #35 / #37 experiment, checkpoint and Train groups."""
    fit = lookup_fit if name == "lookup" else selector_fit
    config = fit.experiment(run.parent, "full")
    info, rows = oof.checked_run(run, config, cases)
    if info["software"] != full["software"]:
        raise ValueError(f"{name}: incompatible software")
    for fold in info["folds"]:
        checkpoint = Path(config["methods"][name]["checkpoint"].format(fold=fold))
        meta = oof.read(checkpoint.with_name("training.json"))
        train = data.select(cases, "full", fold, "train")
        if (
            meta["sha256"] != checksum(checkpoint)
            or meta["manifest"] != full["manifest"]
            or meta["outer_fold"] != fold
            or meta["train_groups"] != sorted({c.group_id for c in train})
            or meta["train_images"] != sorted({c.image_id for c in train})
            or meta["train_ids_sha256"] != lookup_fit.id_hash(c.case_id for c in train)
        ):
            raise ValueError(f"{name}: inconsistent training for fold {fold}")
    return rows


def controls(root, case, members, params, mean, meta):
    """Derive both controls from the identical Gram matrix and raw member means."""
    names = list(strongweight.candidates(params["panel"], case.dataset == "stem"))
    raw = {
        n: bank.load_mean(root, members[n]) for n in set(names) | {"tv", "biharmonic"}
    }
    gram = np.asarray(meta["gram"])
    weights = selfweight.weights(gram, "mix", params["ridge"])
    active = {n for n, w in zip(names, weights, strict=True) if w > 0}
    expected = sum(
        w * raw[n].astype(float) for n, w in zip(names, weights, strict=True)
    )
    if (
        set(meta["weights"]) != set(names)
        or active != meta["candidates"].keys()
        or not np.allclose(
            [meta["weights"][n] for n in names], weights, atol=1e-10, rtol=0
        )
        or not np.array_equal(expected.astype(np.float32), mean)
        or len(meta["checks"]) > params["checks"]
    ):
        raise ValueError(f"Different fitted mixture on {case.case_id}")
    hard = names[int(np.argmin(gram.diagonal()))]
    equal = np.mean([raw[n] for n in names], axis=0, dtype=np.float64)
    return {
        "equal": equal.astype(np.float32),
        "hard": raw[hard],
        "biharmonic": raw["biharmonic"],
        "tv": raw["tv"],
    }, hard


def calibrate(root, run, cases, fold, params):
    """Reuse only stateless, uncalibrated outputs from the next fold."""
    seed = oof.settings()["seed"]
    cal = {n: Calibrator("constant") for n in (*DERIVED, "strongweight")}
    for case, members in bank.evaluation_rows(root, cases, "full", fold, "calibration"):
        x = make_input(case, {}, seed)
        path = run / "strongweight" / str(case.fold) / f"{case.case_id}.npz"
        with np.load(path, allow_pickle=False) as archive:
            mean = archive["mean"]
            meta = json.loads(str(archive["metadata"]))
        means, _ = controls(root, case, members, params, mean, meta)
        means["strongweight"] = mean
        for n, value in means.items():
            cal[n].update(
                x,
                Prediction(value),
                case.truth,
                case.holdout,
                case.image_id,
                case.group_id,
            )
    saved = oof.read(run / "strongweight" / str(fold) / "calibration.json")
    if saved != dict(cal["strongweight"].state(), failed_channels={}):
        raise ValueError(f"Different strongweight calibration for fold {fold}")
    return cal


def scopes(case):
    stem, cutoff = case.dataset == "stem", case.mask_kind == "cutoff"
    yield "all"
    yield "stem" if stem else "without_stem"
    yield "cutoff" if cutoff else "without_cutoff"
    yield "stem_cutoff" if stem and cutoff else "without_stem_cutoff"
    if not stem and not cutoff:
        yield "without_either"
    yield "mask/" + case.mask_kind
    yield "cell/" + case.dataset + "/" + case.mask_kind


def paths(case, meta, hard):
    """These paths are conditional, not disjoint global subsets."""
    h = case.holdout
    yield "active/" + "+".join(sorted(meta["candidates"])), h
    yield "hard/" + hard, h
    yield f"checks/{len(meta['checks'])}", h
    if not np.any(meta["gram"]):
        yield "uniform/zero_gram", h
    if case.dataset == "stem":
        fits = sum(d["fourier_fallback"] is None for d in meta["checks"])
        yield f"inner_fourier/{fits}_fits", h
    for name, member in meta["candidates"].items():
        if name == "harmonic":
            yield "harmonic/" + (member["fallback_reason"] or "solved"), h
        elif name == "biharmonic":
            yield "biharmonic/" + biharmonic_path(member), h
        else:
            yield from lookup_report.pixel_routes(case, name, member)


def biharmonic_path(meta):
    reasons = sorted(meta["fallback_reasons"])
    if meta["depth_fallback_pixels"]:
        reasons.append("depth")
    return "+".join(reasons) or "solved"


def biharmonic_pixels(case, meta):
    """Localize the frozen #17 routes on H without re-solving or guessing by value."""
    h = case.holdout
    missing = h | np.isnan(case.truth)
    rejected = np.zeros_like(h)
    if meta["fallback_regions"]:
        # #17 counts rejected pixels separately from the depth limit on solved
        # regions. A single rejected component of unique size is identifiable.
        n = meta["fallback_pixels"] - meta["depth_fallback_pixels"]
        labels, _ = biharmonic.regions(missing)
        choices = 1 + np.flatnonzero(np.bincount(labels.ravel())[1:] == n)
        if meta["fallback_regions"] != 1 or len(choices) != 1:
            raise ValueError(f"Ambiguous biharmonic region on {case.case_id}")
        rejected = labels == choices[0]
        (reason,) = meta["fallback_reasons"]
        yield reason, h & rejected
    deep = np.zeros_like(h)
    if meta["depth_fallback_pixels"]:
        deep = (
            distance_transform_edt(missing) > meta["params"]["max_depth"]
        ) & ~rejected
    if (
        deep.sum() != meta["depth_fallback_pixels"]
        or (deep | rejected).sum() != meta["fallback_pixels"]
    ):
        raise ValueError(f"Inconsistent biharmonic depth on {case.case_id}")
    yield "depth", h & deep
    yield "solved", h & ~(deep | rejected)


def validation(root, run, case, members, rows, params, cal, refs, live=None):
    """Match the live adapter to the index and evaluate the frozen controls."""
    key = case.case_id
    x = make_input(case, {}, oof.settings()["seed"])
    arrays, details, scores = {}, {}, rows.copy()
    for name in PAIR:
        path = run / name / str(case.fold) / f"{key}.npz"
        with np.load(path, allow_pickle=False) as archive:
            if json.loads(str(archive["row"])) != rows[name]:
                raise ValueError(f"{name}: mismatched result for {key}")
            arrays[name] = archive["mean"], archive["std"]
            details[name] = json.loads(str(archive["metadata"]))
    if oof.mean_hash(arrays["axes"][0]) != members["axes"]["sha256"]:
        raise ValueError(f"Different axes in bank for {key}")
    meta = details["strongweight"]
    means, hard = controls(root, case, members, params, arrays["strongweight"][0], meta)
    rebuilt_std = cal["strongweight"].predict(x, Prediction(arrays["strongweight"][0]))
    if not np.array_equal(rebuilt_std.astype(np.float32), arrays["strongweight"][1]):
        raise ValueError(f"Different strongweight spread on {key}")
    if live:
        for name, (predict, timings) in live.items():
            start = perf_counter()
            direct = checked_prediction(x, predict(x))
            timings.append(perf_counter() - start)
            if not np.array_equal(direct.mean, means[name]):
                raise ValueError(f"{name}: replay differs from live inference on {key}")
    identity = oof.identity(case, oof.settings()["seed"])
    for name, mean in means.items():
        std = checked_array(
            cal[name].predict(x, Prediction(mean)), x, "std", sigma=True
        )
        scores[name] = dict(
            evaluate(case.truth, case.holdout, mean, std),
            **identity,
            method=name,
            case_id=key,
            status="ok",
            mode="full",
            calibration="constant",
        )
        if name == "biharmonic":
            arrays[name] = mean, std
    for name, member in members.items():
        with np.load(root / member["path"], allow_pickle=False) as archive:
            if name in DERIVED:
                details[name] = json.loads(str(archive["metadata"]))
                scores[name]["inference_s"] = float(archive["inference_s"])
            elif name != "axes":
                row = json.loads(str(archive["row"]))
                if (
                    row["case_id"] != key
                    or row["method"] != name
                    or row["seed"] != x.seed
                    or row["calibration"] != "constant"
                    or row["fold"] != case.fold
                    or row["status"] != "ok"
                ):
                    raise ValueError(f"Unpaired control {name} for {key}")
                scores[name] = row
    for name, pairs in refs.items():
        if any(
            rows["axes"][k] != pairs[key]["axes"][k]
            for k in (*METRICS, "calibration_id")
        ):
            raise ValueError(f"{name}: different axes for {key}")
        scores[name] = pairs[key][name]
    if any(
        r["psnr"] > 100 or not np.isfinite([r["nrmse"], r["crps"]]).all()
        for r in scores.values()
    ):
        raise ValueError(f"Invalid scores for {key}")
    return scores, arrays, details, hard


def summarize(rows, methods):
    values = [(c, n, lookup_report.scores(scores, methods)) for c, n, scores in rows]
    result = _summary(values, methods)
    result["ids_sha256"] = lookup_fit.id_hash(c.case_id for c, _, _ in rows)
    result["images"] = len({c.image_id for c, _, _ in rows})
    result["seconds"] = {
        name: sum(scores[name]["inference_s"] for _, _, scores in rows)
        for name in methods
        if name not in ("hard", "equal")
    }
    return result


def path_pair(name):
    if name.startswith("control/"):
        return (name.split("/")[1], "axes")
    if name.startswith("hard/"):
        return ("hard", "axes")
    return PAIR


def path_rows(case, scores, arrays, details, hard):
    size = int(case.holdout.sum())
    for name, pixels in paths(case, details["strongweight"], hard):
        count = int(pixels.sum())
        if not count:
            continue
        subset = scores
        if count != size:
            subset = {n: evaluate(case.truth, pixels, *arrays[n]) for n in PAIR}
        yield name, count, lookup_report.scores(subset, path_pair(name))
    # A fallback somewhere in the original gaps M need not touch H. Separate
    # the exact target subsets for the standalone candidate and the mixture.
    member = details["strongweight"]["candidates"].get("biharmonic")
    meta = details["biharmonic"]
    if member and any(
        member[k] != meta[k]
        for k in (
            "fallback_pixels",
            "depth_fallback_pixels",
            "fallback_reasons",
            "params",
        )
    ):
        raise ValueError(f"Different biharmonic fallback on {case.case_id}")
    for route, pixels in biharmonic_pixels(case, meta):
        count = int(pixels.sum())
        if not count:
            continue
        subset = scores
        if count != size:
            subset = {
                n: evaluate(case.truth, pixels, *arrays[n])
                for n in (
                    ("axes", "biharmonic", "strongweight")
                    if member
                    else ("axes", "biharmonic")
                )
            }
        name = "biharmonic/pixels/" + route
        yield (
            "control/" + name,
            count,
            lookup_report.scores(subset, ("biharmonic", "axes")),
        )
        if member:
            yield name, count, lookup_report.scores(subset, PAIR)
    for name in ("biharmonic", "tv"):
        path = (
            biharmonic_path(details[name])
            if name == "biharmonic"
            else ("converged" if details[name]["converged"] else "limit")
        )
        yield (
            f"control/{name}/{path}",
            size,
            lookup_report.scores(scores, (name, "axes")),
        )


def sensitivity(rows):
    """Leave out each entire origin once, keeping the rule and calibration fixed."""
    methods = ("strongweight", "harmonic", "equal")
    values = [(c, n, lookup_report.scores(scores, methods)) for c, n, scores in rows]
    groups = {c.group_id for c, _, _ in rows}
    expected = len({(c.dataset, c.mask_kind) for c, _, _ in rows})
    changes = defaultdict(list)
    for group in sorted(groups):
        kept = _summary([v for v in values if v[0].group_id != group], methods)
        if kept["groups"] == expected:
            for n in methods[1:]:
                changes[n].append(np.subtract(kept["strongweight"], kept[n]))
    return {
        n: {
            "groups": len(ds),
            "min": np.min(ds, axis=0).tolist(),
            "max": np.max(ds, axis=0).tolist(),
        }
        for n, ds in changes.items()
    }


def compare(root, cases, quick, standard, full, lookup, selector):
    selection = oof.read(root / "strongweight/selection.json")
    params = experiment("full")["methods"]["strongweight"]["params"]
    if any(params[k] != selection["selected"][k] for k in ("panel", "checks", "ridge")):
        raise ValueError("Experiment differs from the frozen decision")
    info, primary = oof.checked_run(full, experiment("full"), cases)
    if info["software"] != bank.read_index(root)["software"]:
        raise ValueError("Different software for the candidate bank")
    overlap = check_overlap(standard, full, cases, primary)
    _, smoke = oof.checked_run(quick, experiment("quick"), cases)
    refs = {
        n: checked_control(r, n, info, cases)
        for n, r in (("lookup", lookup), ("selector", selector))
    }
    # Check hard and equal with live adapters on the Quick cases. Full scores
    # then need only the already verified means and the common probe matrices.
    live = {
        rule: (strongweight.build(dict(params, rule=rule)), [])
        for rule in ("equal", "hard")
    }
    groups, routes = defaultdict(list), defaultdict(list)
    folder = root / "strongweight/results"
    for fold in info["folds"]:
        cal = calibrate(root, full, cases, fold, params)
        save_json(
            folder / f"calibration-{fold}.json", {n: c.state() for n, c in cal.items()}
        )
        raw = {}
        for case, members in bank.evaluation_rows(
            root, cases, "full", fold, "validation"
        ):
            key = case.case_id
            scores, arrays, details, hard = validation(
                root,
                full,
                case,
                members,
                primary[key],
                params,
                cal,
                refs,
                live if key in smoke else None,
            )
            raw[key] = {n: {k: row[k] for k in METRICS} for n, row in scores.items()}
            entry = (case, int(case.holdout.sum()), scores)
            for scope in scopes(case):
                groups[f"full/{scope}"].append(entry)
                groups[f"{fold}/{scope}"].append(entry)
                groups[f"{'0-1' if fold < 2 else '2-4'}/{scope}"].append(entry)
            for path, count, values in path_rows(case, scores, arrays, details, hard):
                routes[path].append((case, count, values))
        save_json(folder / f"metrics-{fold}.json", raw)
        print(f"Fold {fold}: {len(raw)} matched cases", flush=True)

    ranking = oof.read("configs/ranking.json")
    for run_name, scope in (("standard", "0/all"), ("full", "full/all")):
        out = folder / run_name
        # The STEM-only specialist has no complete 30-cell ranking.
        report(
            [scores[n] for _, _, scores in groups[scope] for n in METHODS],
            ranking,
            out,
            calibration="constant",
        )
        save_json(out / "ranking.json", ranking)
    quick_rows = [
        (c, int(c.holdout.sum()), smoke[c.case_id])
        for c in data.select(cases, "quick", 0, "validation")
    ]
    result = {
        "manifest": info["manifest"],
        "ranking_sha256": digest(ranking),
        "overlap": overlap,
        "quick": summarize(quick_rows, PAIR),
        "live_controls": {
            name: {"cases": len(times), "seconds": sum(times)}
            for name, (_, times) in live.items()
        },
        "sensitivity": {
            scope: sensitivity(groups[scope])
            for scope in (
                "full/all",
                "full/without_stem",
                "0-1/all",
                "0-1/without_stem",
            )
        },
        "comparisons": {
            name: summarize(
                rows,
                (*METHODS, "fourier")
                if all(c.dataset == "stem" for c, _, _ in rows)
                else METHODS,
            )
            for name, rows in groups.items()
        },
        "paths": {
            name: _summary(rows, path_pair(name)) for name, rows in routes.items()
        },
    }
    save_json(folder / "summary.json", result)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("root", "source", "quick", "standard", "full", "lookup", "selector"):
        parser.add_argument("--" + arg, type=Path, required=True)
    args = parser.parse_args()
    compare(
        args.root,
        oof.dataset(args.source, args.root),
        args.quick,
        args.standard,
        args.full,
        args.lookup,
        args.selector,
    )
