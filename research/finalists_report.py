"""One paired Full comparison after locking the Calibration-only decisions."""

import argparse
import json
from collections import defaultdict
from itertools import combinations
from pathlib import Path
from statistics import mean

import numpy as np

from research import finalists as catalog
from research import finalists_calibration as calibration
from research import fixedweight_metrics as diagnostics
from research.lookup_fit import id_hash
from research.lookup_oof import dataset, identity, mean_hash, read
from research.patch_report import _scores, _summary
from trustfill import report
from trustfill.adapters import checked_array, make_input
from trustfill.api import Prediction
from trustfill.calibration import _MIN_GROUPS, Calibrator, _distance_bins
from trustfill.metrics import METRICS, evaluate
from trustfill.storage import checksum, digest, save_json

FIELDS = ("nrmse", "crps", "coverage_90", "calib_error", "unc_err_corr", "ssim")


def summaries(rows):
    """Pool folds before reducing repetitions, images and equally weighted cells."""
    cells, buckets = defaultdict(list), defaultdict(list)
    for row in rows:
        scopes = ["all", f"fold/{row['fold']}"]
        if row["fold"] < 2:
            scopes.append("folds/01")
        for scope in scopes:
            cells[scope, row["method"], row["dataset"], row["mask_kind"]].append(row)
    for (scope, method, channel, mask), values in cells.items():
        images = report._image_fields(values, FIELDS)
        cell = report._aggregate(list(images.values()), FIELDS)
        cell["cases"] = len(values)
        for subset in diagnostics.subsets(channel, mask):
            buckets[f"{scope}/{subset}", method].append(cell)
    result = defaultdict(dict)
    for (scope, method), parts in buckets.items():
        result[scope][method] = dict(
            report._aggregate(parts, FIELDS),
            cells=len(parts),
            cases=sum(p["cases"] for p in parts),
        )
    return result


def common_depth(depths):
    """Match complete profiles across depths as in #31. Keep all cases in Full."""
    bands = (1, 5, 9, 17, 33)
    if depths.keys() != set(bands):
        raise ValueError("Incomplete cutoff bands")
    common = set.intersection(
        *({(r["case_id"], r["method"]) for r in depths[lo]} for lo in bands)
    )
    return {
        lo: summaries([r for r in depths[lo] if (r["case_id"], r["method"]) in common])
        for lo in bands
    }


def depth_metrics(c, mu, sd, profile):
    """Use the framework's depth ranges, including unobserved rows in the count."""
    first = np.nonzero(c.holdout)[0].min()
    depths = np.arange(len(c.truth))[:, None] - first + 1
    for part in profile:
        lo, hi = part["first"], part["last"]
        h = c.holdout & (depths >= lo) & (depths <= hi)
        values = evaluate(c.truth, h, mu, sd)
        if values["n_holdout"] != part["n"] or not np.isclose(
            values["nrmse"], part["nrmse"], rtol=1e-12, atol=1e-14
        ):
            raise ValueError(f"{c.case_id}: cutoff depth mismatch")
        yield lo, {k: values[k] for k in FIELDS if k != "ssim"}


def sigma_paths(c, x, state):
    """Partition target pixels by effective support, never by numerical sigma ties."""
    mask = state["datasets"][c.dataset]["masks"][c.mask_kind]
    if state["kind"] == "constant" or mask["groups"] < _MIN_GROUPS:
        yield "channel", c.holdout
    elif state["kind"] == "mask":
        yield "mask", c.holdout
    else:
        supported = np.array(
            [b["groups"] >= state["min_groups"] for b in mask["distance_bins"]]
        )
        by_distance = np.zeros_like(c.holdout)
        by_distance[c.holdout] = supported[_distance_bins(x.mask, c.holdout)]
        if by_distance.any():
            yield "distance", by_distance
        if not np.array_equal(by_distance, c.holdout):
            yield "mask", c.holdout & ~by_distance


def model_paths(name, meta):
    if name == "harmonic":
        yield meta["fallback_reason"] or "solved"
    elif name == "wavelet":
        yield meta["path"]
    elif name in ("fixedweight", "finalmix"):
        yield meta["route"]
        members = meta["candidates"]
        if "fourier" in members:
            yield "fourier/" + (members["fourier"]["fallback"] or "lattice")
        if "wavelet" in members:
            yield "wavelet/" + members["wavelet"]["path"]
        for solver in ("tv", "cs"):
            if solver in members:
                status = "converged" if members[solver]["converged"] else "limit"
                yield f"{solver}/{status}"
        if "harmonic" in members:
            yield "harmonic/" + (members["harmonic"]["fallback_reason"] or "solved")
        for solver in ("biharmonic", "gmrf_aniso"):
            if solver in members:
                b = members[solver]
                reasons = sorted(b["fallback_reasons"])
                if b["depth_fallback_pixels"]:
                    reasons.append("depth")
                yield f"{solver}/" + ("+".join(reasons) or "solved")


def route_masks(c, name, meta):
    """Reuse the frozen adapter's diagnostics, including partial paths on H."""
    if name != "strongweight":
        for tag in model_paths(name, meta):
            yield tag, c.holdout
        return
    from research import strongweight_report

    for tag, h in strongweight_report.paths(c, meta, "unused"):
        if not tag.startswith("hard/") and h.any():
            yield tag, h
    member = meta["candidates"].get("biharmonic")
    if member:
        for reason, h in strongweight_report.biharmonic_pixels(c, member):
            if h.any():
                yield "biharmonic/pixels/" + reason, h


def paired_paths(paths, c, x, state, name, candidate, axes, pair, routes):
    n = int(c.holdout.sum())
    for category, parts in (("model", routes), ("sigma", sigma_paths(c, x, state))):
        for label, h in parts:
            count = int(h.sum())
            values = pair if count == n else _scores(c, h, [candidate, axes])
            paths[f"{name}/{category}/{label}"].append((c, count, values))


def indexed_rows(run, name, cases, seed):
    rows = {}
    for row in read(run / "results.json"):
        if row["method"] == name:
            key = row["case_id"]
            if (
                key in rows
                or row["status"] != "ok"
                or row["mode"] != "full"
                or row["calibration"] != "constant"
            ):
                raise ValueError(f"{name}: invalid or duplicate result for {key}")
            rows[key] = row
    if rows.keys() != {c.case_id for c in cases}:
        raise ValueError(f"{name}: incomplete Full set")
    for c in cases:
        row = rows[c.case_id]
        if any(row[key] != value for key, value in identity(c, seed).items()):
            raise ValueError(f"{name}: unpaired case {c.case_id}")
    return rows


def compare_standard(run, c, name, mu, sd, metrics):
    path = run / name / "0" / f"{c.case_id}.npz"
    with np.load(path, allow_pickle=False) as archive:
        row = json.loads(str(archive["row"]))
        if (
            row["case_id"] != c.case_id
            or row["method"] != name
            or not np.array_equal(archive["mean"], mu)
            or not np.array_equal(archive["std"], sd)
            or any(metrics[key] != row[key] for key in METRICS)
        ):
            raise ValueError(f"Different Standard prediction: {name}/{c.case_id}")


def load_states(run, name, selection, fold):
    state = read(run / name / str(fold) / "calibration.json")
    if state["kind"] != "constant" or state["failed_channels"]:
        raise ValueError(f"Incomplete calibration for {name}/{fold}")
    if name in selection:
        record = selection[name]["folds"][str(fold)]
        states = record["states"]
        if states["constant"] != state:
            raise ValueError(f"Changed calibration in {name}/{fold}")
        return states, record["selected"]
    return {"constant": state}, "constant"


def inventory_for(cases, sources, selection, spec):
    inventory = {}
    original = {}
    for name in spec["methods"]:
        run, info = sources[name]
        if (
            name in selection
            and checksum(run / "run.json") != selection[name]["run_sha256"]
        ):
            raise ValueError(f"{name}: different calibration source")
        original[name] = indexed_rows(run, name, cases, spec["seed"])
        inventory[name] = {
            "commit": spec["methods"][name]["commit"],
            "run_commit": info["environment"]["commit"],
            "method": info["config"]["methods"][name],
            "model": info["models"][name],
            "run_sha256": checksum(run / "run.json"),
            "results_sha256": checksum(run / "results.json"),
            "inference_s_per_image": mean(
                r["inference_s"] for r in original[name].values()
            ),
            "run_peak_rss_bytes": catalog.timing(run),
            "means": {},
        }
    return inventory, original


def load_arrays(run, c, x, name, row, state):
    path = run / name / str(c.fold) / f"{c.case_id}.npz"
    with np.load(path, allow_pickle=False) as archive:
        mu, saved = archive["mean"], archive["std"]
        meta = json.loads(str(archive["metadata"]))
        if (
            json.loads(str(archive["row"])) != row
            or row["calibration_id"] != digest(state)
            or mu.dtype != np.float32
            or not np.array_equal(mu[~x.mask], x.image[~x.mask].astype(np.float32))
        ):
            raise ValueError(f"{name}: archive mismatch on {c.case_id}")
    return mu, saved, meta


def score_variants(c, x, name, row, arrays, models, states, standard, native=False):
    mu, saved, _ = arrays
    for kind, state in states.items():
        label = catalog.variant(name, kind)
        sd = checked_array(
            models[name, kind].predict(x, Prediction(mu)), x, "std", sigma=True
        )
        metrics = evaluate(c.truth, c.holdout, mu, sd)
        if metrics["nrmse"] != row["nrmse"] or (
            kind == "constant"
            and (
                not np.array_equal(sd, saved)
                or any(row[m] != metrics[m] for m in METRICS)
            )
        ):
            raise ValueError(
                f"{label}: different mean, sigma or metrics on {c.case_id}"
            )
        # A previous issue supplies only its constant Standard. The remaining
        # variants get exactly the same mu, with sigma fitted inside Calibration.
        if c.fold == 0 and (not native or kind == "constant"):
            compare_standard(standard, c, label, mu, sd, metrics)
        yield label, kind, state, sd, metrics


def evaluate_full(cases, sources, selection, standard, spec, *, native=False):
    inventory, original = inventory_for(cases, sources, selection, spec)
    paths, depths = defaultdict(list), defaultdict(list)
    rows, selected = [], defaultdict(dict)
    order = ["axes", *(n for n in spec["methods"] if n != "axes")]
    for k in range(5):
        configs = {
            n: load_states(run, n, selection, k) for n, (run, _) in sources.items()
        }
        models = {
            (n, kind): Calibrator.from_state(state)
            for n, (states, _) in configs.items()
            for kind, state in states.items()
        }
        for c in (case for case in cases if case.fold == k):
            x = make_input(c, {}, spec["seed"])
            key = c.case_id
            base = {
                "case_id": key,
                "dataset": c.dataset,
                "mask_kind": c.mask_kind,
                "image_id": c.image_id,
                "fold": k,
                "group_id": c.group_id,
                "replicate": c.replicate,
                "status": "ok",
                "mode": "full",
            }
            for name in order:
                run, _ = sources[name]
                row = original[name][key]
                states, chosen = configs[name]
                arrays = load_arrays(run, c, x, name, row, states["constant"])
                mu, _, meta = arrays
                inventory[name]["means"][key] = mean_hash(mu)
                for label, kind, state, sd, metrics in score_variants(
                    c, x, name, row, arrays, models, states, standard, native
                ):
                    labels = [label]
                    if name in selection and kind == chosen:
                        labels.append(name + "_selected")
                        selected[key][name] = metrics
                    for alias in labels:
                        rows.append(
                            dict(base, method=alias, calibration=kind, **metrics)
                        )
                    if c.mask_kind == "cutoff":
                        for first, values in depth_metrics(c, mu, sd, row["cutoff"]):
                            for alias in labels:
                                depths[first].append(dict(base, method=alias, **values))
                    if name == "axes":
                        axes, reference = (mu, sd), metrics
                    elif name in selection:
                        pair = [
                            m[v]
                            for m in (metrics, reference)
                            for v in ("nrmse", "crps")
                        ]
                        for alias in labels:
                            paired_paths(
                                paths,
                                c,
                                x,
                                state,
                                alias,
                                (mu, sd),
                                axes,
                                pair,
                                route_masks(c, name, meta),
                            )
        print(
            f"Verified fold {k}, {len(rows)} rows including the inner rule", flush=True
        )
    for entry in inventory.values():
        entry["means_sha256"] = digest(entry.pop("means"))
    return rows, inventory, selected, paths, depths


def compare(root, source, runs, standard, choice):
    spec = catalog.settings()
    cases = dataset(source, root)
    sources = calibration.full_inputs(runs, cases)
    decisions = catalog.read_choices(choice)
    snapshot = catalog.record(standard, cases)
    if snapshot["mode"] != "standard":
        raise ValueError("Expected the matching Standard comparison")
    rows, inventory, selected, paths, depths = evaluate_full(
        cases, sources, decisions, standard, spec
    )
    sensitivity = {}
    names = [name for name in spec["methods"] if name in decisions]
    for a, b in combinations(names, 2):
        pairs = [
            (
                c,
                1,
                [
                    selected[c.case_id][a][metric] - selected[c.case_id][b][metric]
                    for metric in ("nrmse", "crps")
                ],
            )
            for c in cases
        ]
        sensitivity[f"{a}-{b}"] = diagnostics.leave_one_out(pairs)
    save_comparison(
        root / "comparison",
        cases,
        spec,
        choice,
        snapshot["files"],
        rows,
        inventory,
        paths,
        depths,
        sensitivity,
    )


def save_comparison(
    folder, cases, spec, choice, files, rows, inventory, paths, depths, sensitivity
):
    ids = sorted(c.case_id for c in cases)
    summary = {
        "manifest": spec["manifest"],
        "ranking_sha256": spec["ranking_sha256"],
        "case_ids": ids,
        "case_ids_sha256": id_hash(ids),
        "models": inventory,
        "standard_files": files,
        "ranking": read(spec["ranking"]),
        "choice_sha256": checksum(choice),
        "study": summaries(rows),
        "depth": {lo: summaries(values) for lo, values in depths.items()},
        "common_depth": common_depth(depths),
        "sensitivity": sensitivity,
        "paths": {
            label: _summary(parts, ("method", "axes")) for label, parts in paths.items()
        },
    }
    save_json(folder / "summary.json", summary)
    save_json(folder / "cases.json", rows)
    report.report(rows, read(spec["ranking"]), folder / "rank")
    print(folder)
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("root", "source", "standard", "choice"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--runs", nargs="+", type=Path, required=True)
    compare(**vars(parser.parse_args()))
