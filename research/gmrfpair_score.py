"""One paired Quick/Standard/Full pass over checked means and frozen calibration."""

import gzip
import json
from time import perf_counter

import numpy as np

from research import (
    finalists_report,
    finalmix_generate,
    finalmix_metrics,
    strongweight_report,
)
from research import gmrfpair as pair
from research import gmrfpair_replay as replay
from research import lookup_oof as oof
from research.gmrfpair import FIT, SW, G
from research.lookup_fit import id_hash
from trustfill import data
from trustfill.adapters import checked_array
from trustfill.api import Prediction
from trustfill.calibration import Calibrator
from trustfill.metrics import METRICS, evaluate
from trustfill.storage import atomic, checksum, encode, save_json

FIELDS = ("nrmse", "crps", "coverage_90")


def verify_native(c, sources, name, mean, std, scores):
    run, _, rows = sources[name]
    row = rows[c.case_id]
    path = run / name / str(c.fold) / f"{c.case_id}.npz"
    with np.load(path, allow_pickle=False) as z:
        if (
            json.loads(str(z["row"])) != row
            or not np.array_equal(mean, z["mean"])
            or not np.array_equal(std, z["std"])
            or any(scores[m] != row[m] for m in METRICS)
        ):
            raise ValueError(f"{c.case_id}: different native {name} prediction")


def paths(c, x, records, t, state, params):
    """Emit disjoint mixture routes plus overlapping diagnostics on actual H."""
    h = c.holdout
    for name in replay.ADDITIONS:
        yield name, "t/" + pair.route(c.dataset, c.mask_kind, t[name]), h
    if t[FIT] < 1:
        for label, pixels in finalists_report.route_masks(c, SW, records[SW]):
            yield FIT, "sw/" + label, pixels
    # The #69 mean adapter uses the #17 convention for rejected regions and
    # for depths >8 within solved regions. Count M+H in metadata, score H only.
    info = records[G]
    directions = list(finalmix_metrics.extra_routes(G, info))
    masks = list(strongweight_report.biharmonic_pixels(c, dict(info, params=params)))
    for name in (G, FIT, "half", "only_g"):
        if name != G and t[name] == 0:
            continue
        for label in directions:
            yield name, label, h
        for reason, pixels in masks:
            yield name, "gmrf_pixels/" + reason, pixels
    for partner, variant in (("wavelet", "pair_w"), ("harmonic", "pair_h")):
        for label in finalists_report.model_paths(partner, records[partner]):
            yield partner, label, h
            if t[variant] > 0:
                yield variant, partner + "/" + label, h
    for reason, pixels in strongweight_report.biharmonic_pixels(
        c, records["biharmonic"]
    ):
        yield "biharmonic", reason, pixels
        if t["pair_b"] > 0:
            yield "pair_b", "biharmonic/" + reason, pixels
    for level, pixels in finalists_report.sigma_paths(c, x, state):
        yield FIT, "sigma/" + level, pixels
    if c.mask_kind == "cutoff":
        depth = np.arange(len(h))[:, None] - np.nonzero(h)[0].min() + 1
        for lo, hi in ((1, 4), (5, 8), (9, 16), (17, 32), (33, len(h))):
            yield FIT, f"cutoff/{lo}", h & (depth >= lo) & (depth <= hi)


def paired_paths(c, routes, means, sigmas):
    total = int(c.holdout.sum())
    selected = {}
    cache = {}
    for name, label, mask in routes:
        count = int(mask.sum())
        if not count:
            continue
        if np.any(mask & ~c.holdout):
            raise ValueError("Path includes pixels outside H")
        key = name + "/" + label
        if key in selected:
            raise ValueError(f"Duplicate path {key}")
        # H-wide paths can refer to the case scores. Share axes on identical pixels.
        values = {"pixels": count}
        if count != total:
            bits = np.packbits(mask).tobytes()
            for kind in replay.KINDS:
                values[kind] = []
                for member in (name, "axes"):
                    cache_key = member, kind, bits
                    if cache_key not in cache:
                        result = evaluate(
                            c.truth, mask, means[member], sigmas[member][kind]
                        )
                        cache[cache_key] = [result[f] for f in FIELDS]
                    values[kind].extend(cache[cache_key])
        selected[key] = values
    return selected


def save_standard(root, c, name, mean, std, scores, weight):
    path = root / "standard" / name / "0" / f"{c.case_id}.npz"
    with atomic(path) as tmp:
        np.savez_compressed(
            tmp,
            mean=mean,
            std=std["constant"],
            std_distance=std["distance"],
            case_id=c.case_id,
            metadata=encode({"method": name, "t": weight}),
            scores=encode(scores),
        )
    return checksum(path)


def score_case(stream, mode, c, x, means, records, times, states, calibrators, params):
    model = stream.models[c.fold]
    weights = {
        n: pair.contribution(model, n, c.dataset, c.mask_kind) for n in replay.ADDITIONS
    }
    native = stream.quick if mode == "quick" else stream.runs
    for name, t in weights.items():
        partner = pair.PARTNERS.get(name, G)
        times[name] = (times[SW] if t < 1 else 0) + (times[partner] if t > 0 else 0)
    if mode == "quick":
        for name in native:
            times[name] = native[name][2][c.case_id]["inference_s"]
    if means.keys() != states.keys() or not np.isfinite(list(times.values())).all():
        raise ValueError(f"{c.case_id}: incomplete or invalid method set")
    scores, sigmas, saved = {}, {}, {}
    for name, mu in means.items():
        scores[name], sigmas[name] = {}, {}
        p = Prediction(mu)
        for kind in replay.KINDS:
            sigma = checked_array(
                calibrators[name][kind].predict(x, p), x, "std", sigma=True
            )
            result = evaluate(c.truth, c.holdout, mu, sigma)
            if (
                result["psnr"] > 100
                or not np.isfinite([result[k] for k in FIELDS]).all()
            ):
                raise ValueError(f"{name}: invalid evaluation on {c.case_id}")
            if kind == "constant" and name in native:
                verify_native(c, native, name, mu, sigma, result)
            scores[name][kind] = {m: result[m] for m in METRICS}
            sigmas[name][kind] = sigma
        if mode == "full" and c.fold == 0 and name in (*replay.ADDITIONS, "axes"):
            saved[name] = save_standard(
                stream.args.root,
                c,
                name,
                mu,
                sigmas[name],
                scores[name],
                weights.get(name),
            )
    routes = paths(c, x, records, weights, states[FIT]["distance"], params)
    return {
        "case_id": c.case_id,
        "fold": c.fold,
        "pixels": int(c.holdout.sum()),
        "seconds": times,
        "weights": weights,
        "scores": scores,
        "standard": saved,
        "paths": paired_paths(c, routes, means, sigmas),
        "means": {n: oof.mean_hash(mu) for n, mu in means.items()},
    }


def score(args):
    if checksum(args.root / "calibration.json") != args.calibration:
        raise ValueError("Changed calibration file")
    calibration = oof.read(args.root / "calibration.json")
    if (
        calibration["freeze"] != args.freeze
        or checksum(args.quick / "results.json") != calibration["quick"]
    ):
        raise ValueError("Changed freeze or Quick run")
    stream = replay.Replay(args)
    out = args.root / "scores"
    out.mkdir(exist_ok=True)
    params = finalmix_generate.method(G)["params"]
    receipt_path = out / "receipt.json"
    provenance = {
        "calibration": args.calibration,
        "freeze": args.freeze,
        "scorer": checksum(__file__),
        "replay": checksum(replay.__file__),
    }
    receipt = dict(provenance, parts={})
    if receipt_path.exists():
        receipt = oof.read(receipt_path)
        if any(receipt[k] != v for k, v in provenance.items()) or "seconds" in receipt:
            raise ValueError("Completed comparison or different provenance")
    for mode, fold in replay.STAGES:
        key = f"{mode}-{fold}"
        path = out / (key + ".jsonl.gz")
        if key in receipt["parts"]:
            if checksum(path) != receipt["parts"][key]["sha256"]:
                raise ValueError(f"{key}: changed completed scores")
            continue
        subset = calibration["states"][f"{mode}/{fold}"]
        expected = data.select(stream.cases, mode, fold, "calibration")
        if id_hash(c.case_id for c in expected) != subset["cases"]:
            raise ValueError(f"{key}: wrong calibration roles")
        states = subset["models"]
        calibrators = {
            n: {kind: Calibrator.from_state(s) for kind, s in group.items()}
            for n, group in states.items()
        }
        begin = perf_counter()
        if path.exists():
            raise ValueError(f"{key} already scored")
        with atomic(path) as tmp, gzip.open(tmp, "wt", compresslevel=1) as output:
            rows = stream.rows(mode, fold, "validation")
            for i, row in enumerate(rows, 1):
                record = score_case(stream, mode, *row, states, calibrators, params)
                output.write(encode(record) + "\n")
                if i % 100 == 0:
                    print(key, i, round(perf_counter() - begin, 2), flush=True)
        receipt["parts"][key] = {
            "sha256": checksum(path),
            "seconds": perf_counter() - begin,
            "cases": i,
        }
        save_json(receipt_path, receipt)
        print("Completed", key, receipt["parts"][key], flush=True)
    receipt["seconds"] = sum(part["seconds"] for part in receipt["parts"].values())
    save_json(out / "receipt.json", receipt)


if __name__ == "__main__":
    parser = replay.arguments(__doc__)
    parser.add_argument("--calibration", required=True)
    score(parser.parse_args())
