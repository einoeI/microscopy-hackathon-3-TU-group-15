"""Report for the gp adapter (#12) from a finished trustfill run: hyperparameters per dataset and the
behaviour far from measured pixels.

  python -m examples.gp_report RUN_DIR [--method gp] [--source DATA] [--out DIR]

Reads the validation cases of RUN_DIR, their raw predictions from the shared cache (same key as the run) and
the method's frozen `scale` calibration factor. Writes
  gp_hyper.csv     per dataset: median and range of ly, lx, sf2, sn2, noise share, tile, margin, max_ctx,
                   prior fallback share, GPU peak memory, inference seconds
  gp_distance.csv  per dataset and distance bin (pixels to the nearest measured pixel): pooled RMSE, mean
                   calibrated std (both / data range), coverage of the 90 % interval, number of pixels
Distances use the input mask (all missing pixels, original gaps included); only holdout pixels are scored.
No prediction is recomputed: a case missing from the cache is skipped and counted.
"""
from __future__ import annotations

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
from scipy.ndimage import distance_transform_edt

from trustfill import data
from trustfill import runner as R
from trustfill.adapters import make_input
from trustfill.storage import digest, load_prediction, read_json

EDGES = (1, 2, 4, 8, 16, 32)
HYPER = ("ly", "lx", "sf2", "sn2", "noise_share", "tile", "margin", "max_ctx", "prior_fallback_share",
         "gpu_peak_mb")
Z90 = 1.6448536269514722


def bin_label(i):
    lo = EDGES[i]
    return f"{lo}-{EDGES[i + 1] - 1}" if i + 1 < len(EDGES) else f"{lo}+"


def cache_dir(root, manifest, method, seed):
    env = R.environment()
    software = {k: env[k] for k in ("python", "packages", "platform")}
    key = digest([manifest, software, R.fingerprint(method, [0]),
                  {k: v for k, v in method.items() if k != "calibration"}, seed,
                  method.get("checkpoint", "").format(fold=0)])
    return root / "cache" / key


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("run", type=Path)
    ap.add_argument("--method", default="gp")
    ap.add_argument("--source", type=Path, default=Path("challenge/data"))
    ap.add_argument("--out", type=Path)
    a = ap.parse_args(argv)
    run = json.loads(read_json(a.run / "run.json"))
    cfg = run["config"]
    method = cfg["methods"][a.method]
    root = a.run.parent
    manifest, cases = data.load(a.source, root / "dataset")
    cache = cache_dir(root, manifest, method, cfg["seed"])
    factor = json.loads(read_json(a.run / a.method / "0" / "calibration.json"))["factor"]
    params = method.get("params", {}).copy()
    val = [c for c in data.select(cases, cfg["mode"], 0, "validation")
           if c.dataset in cfg["datasets"] and c.mask_kind in cfg["masks"]]

    hyper = defaultdict(lambda: defaultdict(list))
    acc = defaultdict(lambda: np.zeros(4))          # sse/range^2, sd/range, inside90, n
    missing = 0
    for c in val:
        path = cache / f"{c.case_id}.npz"
        if not path.exists():
            missing += 1
            continue
        p, seconds = load_prediction(path)
        for k in HYPER:
            if k in p.metadata and p.metadata[k] is not None:
                hyper[c.dataset][k].append(float(p.metadata[k]))
        hyper[c.dataset]["inference_s"].append(float(seconds))
        x = make_input(c, params, cfg["seed"])
        vis = x.image[~x.mask]
        rng = float(vis.max() - vis.min()) or 1.0
        dist = distance_transform_edt(x.mask)
        score = c.holdout & np.isfinite(c.truth)
        e = (p.mean - c.truth)[score]
        sd = factor * np.maximum(p.std_raw[score], rng * 1e-6)
        b = np.clip(np.searchsorted(EDGES, dist[score], side="right") - 1, 0, len(EDGES) - 1)
        for i in np.unique(b):
            s = b == i
            acc[(c.dataset, i)] += [np.sum((e[s] / rng) ** 2), np.sum(sd[s] / rng),
                                    np.sum(np.abs(e[s]) <= Z90 * sd[s]), s.sum()]
            acc[("all", i)] += [np.sum((e[s] / rng) ** 2), np.sum(sd[s] / rng),
                                np.sum(np.abs(e[s]) <= Z90 * sd[s]), s.sum()]

    out = a.out or a.run
    out.mkdir(parents=True, exist_ok=True)
    with open(out / "gp_hyper.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["dataset", "cases", "quantity", "median", "min", "max"])
        for ds in sorted(hyper):
            for k, v in hyper[ds].items():
                v = np.asarray(v)
                w.writerow([ds, len(hyper[ds]["inference_s"]), k, f"{np.median(v):.6g}", f"{v.min():.6g}",
                            f"{v.max():.6g}"])
    with open(out / "gp_distance.csv", "w", newline="") as fh:
        w = csv.writer(fh)
        w.writerow(["dataset", "distance_px", "n_pixels", "rmse_rel", "mean_std_rel", "coverage_90"])
        for (ds, i), (sse, ssd, inside, n) in sorted(acc.items(), key=lambda kv: (kv[0][0], kv[0][1])):
            w.writerow([ds, bin_label(i), int(n), f"{np.sqrt(sse / n):.5f}", f"{ssd / n:.5f}", f"{inside / n:.4f}"])
    print(f"{len(val) - missing} cases ({missing} not in cache), scale factor {factor:.4f} -> {out}")


if __name__ == "__main__":
    main()
