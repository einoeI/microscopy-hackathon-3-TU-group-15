"""One offline evaluation of already locked #86 decisions, including paired controls."""

import hashlib
from pathlib import Path
from time import perf_counter

import numpy as np

from examples import equal, strongweight
from research import finalists_report as audit
from research import lookup_oof as oof
from research import spreadcal as sc
from research import strongweight_report
from research.spreadcal_source import PARAMS, SEED, Archive, arguments
from trustfill import data
from trustfill.api import Prediction
from trustfill.calibration import Calibrator, _distance_bins
from trustfill.metrics import METRICS, evaluate
from trustfill.storage import atomic, checksum, digest, encode, save_json

SW = (*sc.KINDS, *sc.VARIANTS, "permuted")
PAIRED = ("axes", *SW)
FIELDS = ("nrmse", "crps", "coverage_90", "calib_error", "unc_err_corr")


def permuted(case, x, spread):
    """#81 negative control. Only this offline diagnostic sees the true H partition."""
    seed = hashlib.sha256(f"{SEED}/{case.case_id}".encode()).digest()[:8]
    rng = np.random.default_rng(int.from_bytes(seed, "little"))
    bins = _distance_bins(x.mask, case.holdout)
    values = spread[case.holdout]
    for index in np.unique(bins):
        selected = bins == index
        values[selected] = rng.permutation(values[selected])
    result = spread.copy()
    result[case.holdout] = values
    return result


def predictions(c, x, p, members, controls, models, pairs):
    """Pair every SW sigma, including the diagnostic, with the very same frozen mean."""
    sigmas = {kind: sc.std(models[kind], x, p) for kind in sc.KINDS}
    base = sigmas["distance"]
    sigmas["factor"] = sc.combine(base, None, pairs["factor"])
    for key in ("A", "B"):
        pair = pairs[key]
        spread = None
        if pair[1]:
            spread = sc.disagreement(
                x, members, p.metadata["weights"] if key == "B" else None
            )
        sigmas[key] = sc.combine(base, spread, pair)
        if key == "A":
            shuffled = permuted(c, x, spread) if pair[1] else None
            sigmas["permuted"] = sc.combine(base, shuffled, pair)
    arrays = {key: (p.mean, sigmas[key]) for key in SW}
    for key, mu in (controls | members).items():
        arrays[key] = (mu, sc.std(models[key], x, Prediction(mu)))
    return arrays


def check_native(run, c, x, p, original, states, arrays, scores):
    """Compare with the native Validation archives only after the selection lock."""
    for name, label in (("axes", "axes"), ("strongweight", "constant")):
        row = original[name]
        state = dict(states[label], failed_channels={})
        mu, saved, meta = audit.load_arrays(run, c, x, name, row, state)
        if (
            mu.tobytes() != arrays[label][0].tobytes()
            or saved.tobytes() != arrays[label][1].tobytes()
            or (name == "strongweight" and p.metadata != meta)
            or int(c.holdout.sum()) != row["n_holdout"]
            or any(scores[label][m] != row[m] for m in METRICS)
        ):
            raise ValueError(f"{name}: native mismatch on {c.case_id}")
    if any(
        arrays[key][0] is not p.mean
        or scores[key]["nrmse"] != original["strongweight"]["nrmse"]
        for key in SW
    ):
        raise ValueError(f"Changed reconstruction on {c.case_id}")


def routes(c, x, meta, decision, profile):
    """Return exact pixel sets. Overlapping tags describe different questions."""
    h = c.holdout
    active, total = len(meta["candidates"]), len(meta["weights"])
    yield "weight/zero" if active < total else "weight/all", h
    yield "weight/one" if active == 1 else "weight/multi", h
    for key in ("A", "B"):
        b = decision["pairs"][key][1]
        yield f"{key}/" + ("spread" if b else "factor"), h
    yield from audit.route_masks(c, "strongweight", meta)
    for name, selected in audit.sigma_paths(c, x, decision["states"]["distance"]):
        yield "support/" + name, selected
        if name != "distance":
            yield "support/fallback", selected
    if c.mask_kind == "cutoff":
        depth = np.arange(len(h))[:, None] - np.nonzero(h)[0].min() + 1
        for part in profile:
            selected = h & (depth >= part["first"]) & (depth <= part["last"])
            if selected.sum() != part["n"]:
                raise ValueError("Cutoff band differs from the native profile")
            yield f"depth/{part['first']}", selected


def score_arrays(c, h, arrays, signatures, labels, fields):
    """Reuse exact duplicates within a case, e.g. b = 0, including in partial paths."""
    cache, scores = {}, {}
    for key in labels:
        signature = signatures[key]
        if signature not in cache:
            result = evaluate(c.truth, h, *arrays[key])
            cache[signature] = {m: result[m] for m in fields}
        scores[key] = cache[signature]
    return scores


def score_case(c, x, p, arrays, decision, original, run):
    signatures = {
        k: (oof.mean_hash(mu), oof.mean_hash(sd)) for k, (mu, sd) in arrays.items()
    }
    scores = score_arrays(c, c.holdout, arrays, signatures, arrays, METRICS)
    check_native(run, c, x, p, original, decision["states"], arrays, scores)
    profile = original["strongweight"]["cutoff"]
    paths = {}
    for tag, h in routes(c, x, p.metadata, decision, profile):
        if not h.any() or (h & ~c.holdout).any():
            raise ValueError(f"Invalid route {tag}")
        key = np.packbits(h).tobytes()
        if key not in paths:
            entry = {"pixels": int(h.sum()), "tags": []}
            if not np.array_equal(h, c.holdout):
                entry["scores"] = score_arrays(c, h, arrays, signatures, PAIRED, FIELDS)
            paths[key] = entry
        paths[key]["tags"].append(tag)
    return {
        "case_id": c.case_id,
        "scores": scores,
        "paths": list(paths.values()),
        "signatures": signatures,
        "metadata": digest(p.metadata),
        "zero": [n for n, w in p.metadata["weights"].items() if w == 0],
        "members": len(p.metadata["weights"]),
        "inference_s": {k: row["inference_s"] for k, row in original.items()},
    }


def measure(x, members, weights, distance):
    """Time real final-mask calls. Active outputs are shared with the reconstruction."""
    candidates = equal.load_candidates(
        strongweight.candidates(PARAMS["panel"], x.dataset == "stem")
    )
    times, live = {}, {}
    for key, active in (("active", True), ("extra", False)):
        subset = {n: v for n, v in candidates.items() if (weights[n] > 0) == active}
        start = perf_counter()
        predictions_ = equal.run_candidates(subset, x) if subset else {}
        times[key + "_s"] = perf_counter() - start
        times[key + "_calls"] = len(predictions_)
        for name, pred in predictions_.items():
            if pred.mean.tobytes() != members[name].tobytes():
                raise ValueError(f"Different live output for {name}")
            live[name] = pred.mean
    # Fixed workload even if the chosen b is zero. No probe runs, fitting or scoring.
    for key in ("A", "B"):
        start = perf_counter()
        spread = sc.disagreement(x, live, weights if key == "B" else None)
        sc.combine(distance, spread, (1.0, 1.0))
        times[key + "_s"] = perf_counter() - start
    return times


def retain(path, arrays, p):
    """A single lossless SW mean and named sigma maps, with axes alongside."""
    values = {
        "mean": p.mean,
        "metadata": encode(p.metadata),
        "axes_mean": arrays["axes"][0],
    }
    values.update(
        {"std_" + name: arrays[name][1] for name in PAIRED if name != "permuted"}
    )
    with atomic(path) as tmp:
        np.savez_compressed(tmp, **values)
        with np.load(tmp, allow_pickle=False) as saved:
            for name, value in values.items():
                if saved[name].tobytes() != np.asarray(value).tobytes():
                    raise ValueError(f"Standard round trip failed for {name}")
    return checksum(path)


def run(archive, root, choice):
    decisions = sc.locked(choice, archive.checked(root))
    folder = root / "comparison"
    folder.mkdir()
    save_json(
        folder / "run.json",
        {
            "choice": choice.name,
            "inputs": archive.inputs,
            "code": checksum(Path(__file__)),
        },
    )
    for mode in ("quick", "full"):
        run = archive.runs[mode]
        _, native = oof.checked_run(
            run, strongweight_report.experiment(mode), archive.cases
        )
        if mode == "full":
            strongweight_report.check_overlap(
                archive.runs["standard"], run, archive.cases, native
            )
        for k in range(1 if mode == "quick" else data.FOLDS):
            start = perf_counter()
            decision = decisions["quick" if mode == "quick" else str(k)]
            models = {
                n: Calibrator.from_state(s) for n, s in decision["states"].items()
            }
            hashes, metadata = {}, {}
            for c, x, p, members, extra in archive.rows(mode, k, "validation"):
                arrays = predictions(c, x, p, members, extra, models, decision["pairs"])
                row = score_case(c, x, p, arrays, decision, native[c.case_id], run)
                hashes[c.case_id] = row["signatures"]["constant"][0]
                metadata[c.case_id] = row["metadata"]
                if mode == "quick":
                    row["timing"] = measure(
                        x, members, p.metadata["weights"], arrays["distance"][1]
                    )
                elif k == 0:
                    row["standard"] = retain(
                        folder / "standard" / f"{c.case_id}.npz", arrays, p
                    )
                save_json(folder / mode / f"{c.case_id}.json", row)
            if mode == "full" and decisions[str((k - 1) % data.FOLDS)]["input"] != {
                "means": digest(hashes),
                "metadata": digest(metadata),
                "cases": len(hashes),
            }:
                raise ValueError("Changed cache since Calibration")
            print(mode, k, len(hashes), perf_counter() - start, flush=True)


if __name__ == "__main__":
    parser = arguments(__doc__)
    parser.add_argument("--choice", type=Path, required=True)
    args = parser.parse_args()
    run(Archive(args.source, args.root, args.bank), args.root, args.choice)
