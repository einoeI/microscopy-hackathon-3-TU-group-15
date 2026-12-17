"""Score paired means, individual draws and contrast on identical STEM cases."""

import json
import time
from collections import Counter
from pathlib import Path

import numpy as np

from research.fd42_metrics import structure
from research.fd42_run import (
    CFG,
    jobs,
    key,
    parser,
    raw_path,
    read_cases,
    rotations,
    verified_checkpoint,
)
from trustfill.adapters import make_input
from trustfill.api import Prediction
from trustfill.calibration import Calibrator
from trustfill.metrics import evaluate
from trustfill.reference import axes, median
from trustfill.storage import checksum, save_json

STARTS = {s: "ddim_" + s for s in CFG["starts"]}
METHODS = ["median", "axes", "fourier", "harmonic", "regionprobe", *STARTS.values()]


def read(path):
    return json.loads(path.read_text())


def predictions(args, fold, role, c, x, token, panel):
    def restore(values):
        mean = x.image.copy()
        mean[x.mask] = values
        return mean

    means, times, draws = {}, {}, {}
    for name, method in [("median", median), ("axes", axes)]:
        started = time.monotonic()
        means[name] = method(x).mean.astype(np.float32)
        times[name] = time.monotonic() - started
    with np.load(args.panel / "panel" / (c.case_id + ".npz"), allow_pickle=False) as z:
        info = json.loads(str(z["metadata"]))
        if (info["case_id"], info["seed"], info["code"]) != (
            c.case_id,
            x.seed,
            panel["script"],
        ):
            raise ValueError("Panel mismatch")
        for name in ("fourier", "harmonic", "regionprobe"):
            means[name] = restore(z[name])
    with np.load(raw_path(args.out, fold, c), allow_pickle=False) as z:
        if json.loads(str(z["identity"])) != {
            "case_id": c.case_id,
            "role": role,
            "seed": x.seed,
            "token": token,
        }:
            raise ValueError("Wrong diffusion prediction")
        metadata = json.loads(str(z["metadata"]))
        for start, name in STARTS.items():
            means[name] = restore(z[start])
            times[name] = metadata[start]["seconds"]
            if start in ("fourier", "harmonic"):
                times[start] = metadata[start]["init_s"]
            if role == "validation":
                draws[name] = [restore(a) for a in z[start + "_samples"]]
                np.testing.assert_allclose(
                    np.mean(draws[name], axis=0, dtype=float),
                    means[name],
                    rtol=1e-6,
                    atol=1e-5,
                )
    return means, times, draws, metadata


def summary(rows):
    by_mask = {}
    for mask in CFG["masks"]:
        by_mask[mask] = {}
        for name in METHODS:
            subset = [r for r in rows if r["mask"] == mask and r["name"] == name]
            metrics = [r["metrics"] for r in subset]
            samples = [v for r in subset for v in r["draws"]]
            result = {"n": len(metrics), "draws": len(samples)}
            for group, prefix in ((metrics, ""), (samples, "sample_")):
                if not group:
                    continue
                for field in group[0]:
                    if not field.endswith("_reason"):
                        vals = [r[field] for r in group if r[field] is not None]
                        result[prefix + field] = float(np.mean(vals)) if vals else None
                        result[prefix + field + "_n"] = len(vals)
            by_mask[mask][name] = result
    return by_mask


def evaluate_scope(args):
    cases = read_cases(args.base)
    panel = read(args.panel / "raw-570.json")
    if panel["manifest"] != CFG["manifest"]:
        raise ValueError("Wrong reference panel")
    archive = args.base / "runs/issue-93/full-c73363086071e9a5"
    if checksum(archive / "run.json") != panel["sources"]["regionprobe"]:
        raise ValueError("Wrong #93 archive")
    cached_times = {
        row["case_id"]: row["inference_s"]
        for row in read(archive / "results.json")
        if row["method"] == "regionprobe" and row["dataset"] == "stem"
    }
    records, states, ids, hashes = [], {}, {}, {}
    for fold in rotations(args.mode):
        _, hashes[fold] = verified_checkpoint(args.weights, cases, fold)
        token = key(fold, hashes[fold])
        cals = {name: Calibrator(CFG["calibration"]) for name in METHODS}
        ids[fold] = {}
        for role in ("calibration", "validation"):
            selected = jobs(cases, args.mode, fold, role)
            ids[fold][role] = [c.case_id for c in selected]
            if not set(ids[fold][role]).issubset(panel["cases"]):
                raise ValueError("Cases absent from panel")
            for c in selected:
                x = make_input(c, {}, CFG["seed"])
                means, times, draws, metadata = predictions(
                    args, fold, role, c, x, token, panel
                )
                # Archived #93 timings exclude the precomputed panel and probes.
                times["regionprobe"] = cached_times[c.case_id]
                for name, mu in means.items():
                    p = Prediction(mu)
                    if role == "calibration":
                        cals[name].update(
                            x, p, c.truth, c.holdout, c.image_id, c.group_id
                        )
                        continue
                    sd = cals[name].predict(x, p)
                    values = evaluate(c.truth, c.holdout, mu, sd)
                    values.update(
                        structure(c.truth, c.holdout, mu), seconds=times.get(name)
                    )
                    samples = []
                    for draw in draws.get(name, []):
                        diag = structure(c.truth, c.holdout, draw)
                        err = draw[c.holdout].astype(float) - c.truth[c.holdout]
                        diag["nrmse"] = np.sqrt(np.mean(err**2)) / values["data_range"]
                        samples.append(diag)
                    records.append(
                        {
                            "name": name,
                            "mask": c.mask_kind,
                            "case": c.case_id,
                            "fold": fold,
                            "metrics": values,
                            "draws": samples,
                            "seed": x.seed,
                            "fallback": metadata["fourier"]["init"]["fallback"],
                            "harmonic_ok": metadata["harmonic"]["init"]["solver_ok"],
                        }
                    )
        states[fold] = {n: cal.state() for n, cal in cals.items()}
        print(args.mode, fold, len(records), flush=True)
    stats = summary(records)
    for mask in CFG["masks"]:
        print(
            mask,
            Counter(
                r["fallback"]
                for r in records
                if r["name"] == "fourier" and r["mask"] == mask
            ),
        )
        for name, r in stats[mask].items():
            print(
                name,
                *[
                    round(r[f], 5) if r.get(f) is not None else "-"
                    for f in (
                        "nrmse",
                        "ssim",
                        "crps",
                        "coverage_90",
                        "grad_error",
                        "grad4_error",
                        "grad16_error",
                        "mid_error",
                        "mid_ratio",
                        "mid_cos",
                        "sample_mid_error",
                        "seconds",
                    )
                ],
            )
    save_json(
        args.out / (args.mode + "-report.json"),
        {
            "config": CFG,
            "checkpoints": hashes,
            "ids": ids,
            "states": states,
            "summary": stats,
            "records": records,
            "panel": panel["sources"],
        },
    )


if __name__ == "__main__":
    p = parser()
    p.add_argument("panel", type=Path)
    evaluate_scope(p.parse_args())
