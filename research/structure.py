"""Read the frozen Full archives once and measure observable structure on H (#30)."""

import argparse
from pathlib import Path
from time import perf_counter

import numpy as np

from research import lookup_oof as oof
from research import midterm
from research import strongweight_oof as bank
from research.equal_train import case_hash
from research.lookup_report import pixel_routes
from research.structure_metrics import measurements
from research.wavelet_report import _load
from trustfill import data, runner
from trustfill.api import Prediction
from trustfill.metrics import evaluate
from trustfill.storage import checksum, digest, encode, save_json

METHODS = ("axes", "harmonic", "wavelet", "nlm", "strongweight", "fourier")
SCORES = ("nrmse", "crps", "coverage_90", "data_range", "inference_s")


def inputs(source, root, store, wavelet):
    """Reuse #31's role, seed, calibration and exact Full run checks."""
    cases = oof.dataset(source, root)
    spec = oof.read("configs/midterm.json")
    methods = {m: spec[m] for m in METHODS}
    roots = [store / bank.SOURCES / name for name in ("lookup", "harmonic")]
    runs, scores, sources = midterm.collect(cases, methods, [*roots, store, wavelet])
    quick = data.select(cases, "quick", 0, "validation")
    standard = data.select(cases, "standard", 0, "validation")
    if (len(quick), len(standard), len(cases)) != (30, 720, 3660):
        raise ValueError("Unexpected v3 coverage")
    provenance = {
        "sources": sources,
        "manifest": oof.settings()["manifest"],
        "index": digest(bank.read_index(store)),
        "methods": methods,
        "cases": {
            k: case_hash(v)
            for k, v in (("quick", quick), ("standard", standard), ("full", cases))
        },
    }
    return cases, {c.case_id for c in quick}, runs, scores, provenance


def saved_mean(row, name, runs):
    """Reopen only a requested surface, bound to the original measurement."""
    path = runs[name] / name / str(row.fold) / (row.case_id + ".npz")
    with np.load(path, allow_pickle=False) as archive:
        mean = archive["mean"]
    if mean.dtype != np.float32 or oof.mean_hash(mean) != row.scores[name]["sha256"]:
        raise ValueError(f"Different mean for {name} {row.case_id}")
    return mean


def route(case, name, meta):
    """One disjoint route per method and case. NLM can mix support and fallback."""
    if name == "axes":
        return "median" if case.mask_kind == "cutoff" else "interpolation"
    if name == "harmonic":
        return meta["fallback_reason"] or "solved"
    if name == "wavelet":
        return (
            meta["path"] if meta["path"] != "solver_axes" else "axes/" + meta["reason"]
        )
    if name == "fourier":
        return meta["fallback"] or "lattice"
    if name == "nlm":
        supported = next(
            p for k, p in pixel_routes(case, name, meta) if k == "nlm/supported"
        )
        if not supported.any():
            return "fallback"
        return "supported" if supported.sum() == case.holdout.sum() else "mixed"
    if name == "strongweight":
        if not meta["checks"]:
            return "no_checks"
        if not np.any(meta["gram"]):
            return "zero_gram"
        return "single" if len(meta["candidates"]) == 1 else "mixture"
    raise ValueError(f"Unknown method {name}")


def load_case(case, members, runs, scores):
    """Verify each payload, including sigma, against its own calibrated result."""
    means, sigma, stats = {}, {}, {}
    cid, h = case.case_id, case.holdout
    for name in METHODS:
        if name == "fourier" and case.dataset != "stem":
            continue
        row = scores[name][cid]
        mean, std, meta = _load(runs[name], case, row)
        sha = oof.mean_hash(mean)
        if name not in ("wavelet", "strongweight") and members[name]["sha256"] != sha:
            raise ValueError(f"OOF mean mismatch: {name} {cid}")
        check = evaluate(case.truth, h, mean, std)
        if (
            any(check[k] != row[k] for k in (*midterm.FIELDS, "data_range"))
            or np.ptp(std[h]) != 0
            or not np.isfinite(row["inference_s"])
        ):
            raise ValueError(f"Invalid constant prediction: {name} {cid}")
        span = row["data_range"]
        if case.mask_kind == "cutoff" and (
            runner.cutoff_profile(case, Prediction(mean), std, span) != row["cutoff"]
        ):
            raise ValueError(f"Unpaired depth profile: {name} {cid}")
        means[name] = mean
        sigma[name] = max(float(std[h][0]), span * 1e-6)
        stats[name] = {k: row[k] for k in SCORES}
        stats[name].update(
            sha256=sha,
            sigma=sigma[name],
            path=route(case, name, meta),
            cutoff=row["cutoff"],
        )
        if name == "strongweight":
            stats[name]["active"] = "+".join(sorted(meta["candidates"]))
    return means, sigma, stats


def evaluate_full(source, root, store, wavelet):
    start = perf_counter()
    if any(root.resolve().is_relative_to(x.resolve()) for x in (store, wavelet)):
        raise ValueError("Use a separate output root")
    out = root / "structure"
    cases, quick, runs, scores, provenance = inputs(source, root, store, wavelet)
    out.mkdir(exist_ok=False)
    details = out / "details"
    details.mkdir()
    target = out / "cases.jsonl"
    seen = set()
    with target.open("x", encoding="utf-8") as file:
        for fold in midterm.FOLDS:
            rows = bank.evaluation_rows(store, cases, "full", fold, "validation")
            for case, members in sorted(
                rows, key=lambda row: row[0].case_id not in quick
            ):
                cid = case.case_id
                if cid in seen or case.fold != fold:
                    raise ValueError(f"Duplicate or misassigned case: {cid}")
                seen.add(cid)
                means, sigma, stats = load_case(case, members, runs, scores)
                diag = measurements(case, means, sigma)
                for result in diag.values():
                    if "detail" in result:
                        # Keep coordinates for local plots, out of the summary and repository.
                        save_json(details / (cid + ".json"), result.pop("detail"))
                item = {
                    key: getattr(case, key)
                    for key in (
                        "case_id",
                        "fold",
                        "dataset",
                        "image_id",
                        "mask_kind",
                        "replicate",
                    )
                }
                item.update(quick=cid in quick, scores=stats, diagnostics=diag)
                file.write(encode(item) + "\n")
                if len(seen) == 30 or len(seen) % 300 == 0:
                    file.flush()
                    print(
                        f"{len(seen)}/{len(cases)} cases, {perf_counter() - start:.1f} s",
                        flush=True,
                    )
    if seen != {c.case_id for c in cases}:
        raise ValueError("Missing validation cases")
    provenance.update(records=checksum(target), elapsed_s=perf_counter() - start)
    save_json(out / "sources.json", provenance)
    print(f"Verified {len(seen)} held-out cases")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("source", "root", "store", "wavelet"):
        parser.add_argument("--" + arg, required=True, type=Path)
    evaluate_full(**vars(parser.parse_args()))
