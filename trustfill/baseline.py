"""Run fill methods + calibrators on our own held-out pixels and report the server's metrics.

    python -m trustfill.baseline                                  # everything
    python -m trustfill.baseline --methods kalman biharmonic --datasets kpfm

Protocol
--------
* Every challenge image gets one extra mask of each of the six kinds (masks.holdout),
  restricted to pixels that are visible, so their true value is known. That gives
  6 cases per image. The method sees the original mask plus the extra mask and is
  scored only on the extra pixels.
* Images (with all six of their cases) are split into two folds per dataset.
  Calibrators are fitted on one fold and evaluated on the other, then the other
  way round, so every number below is out-of-fold.
* Metrics are averaged over cases per held-out mask type, then over the six types.
"""

import argparse
import time
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from . import calibrate, data, masks, methods, metrics


@dataclass
class Case:
    image_id: str
    dataset: str
    original_kind: str
    kind: str                # held-out mask type
    fold: int
    data_range: float
    truth: np.ndarray        # held-out pixels only
    mean: np.ndarray
    err: np.ndarray
    sigma: np.ndarray
    feats: np.ndarray        # (n, F), see features.py
    scale: float             # normalisation scale of the image (data units per normalised unit)

    @property
    def group(self):
        """Calibration group: dataset x mask type (both known at test time)."""
        return f"{self.dataset}/{self.kind}"


def make_folds(images, seed):
    rng = np.random.default_rng(seed)
    fold = {}
    for ds in sorted({im.dataset for im in images}):
        ids = [im.id for im in images if im.dataset == ds]
        for j, i in enumerate(rng.permutation(ids)):
            fold[i] = j % 2
    return fold


def _run_image(args):
    method, im, fold, seed, index, kinds = args
    out = []
    vis = ~im.mask
    data_range = float(im.masked[vis].max() - im.masked[vis].min())
    for k_i, kind in enumerate(masks.KINDS):
        if kind not in kinds:
            continue
        rng = np.random.default_rng([seed, index, k_i])
        h = masks.holdout(kind, im.mask, rng)
        if h.sum() == 0:
            continue
        mean, sigma, feats, scale = methods.predict(method, im.masked, im.mask | h, with_features=True)
        truth = im.masked[h]
        f32 = lambda a: a.astype(np.float32)
        out.append(Case(im.id, im.dataset, im.kind, kind, fold, data_range,
                        f32(truth), f32(mean[h]), f32(mean[h] - truth), f32(sigma[h]), f32(feats[h]), scale))
    return out


def run_method(method, images, folds, seed, jobs, kinds=masks.KINDS):
    tasks = [(method, im, folds[im.id], seed, i, tuple(kinds)) for i, im in enumerate(images)]
    if jobs > 1:
        with ProcessPoolExecutor(jobs) as ex:
            res = list(ex.map(_run_image, tasks))
    else:
        res = [_run_image(t) for t in tasks]
    return [c for r in res for c in r]


def evaluate(cases, calibrator_cls):
    """Out-of-fold metrics for every case."""
    rows = []
    for f in (0, 1):
        cal = calibrator_cls().fit([c for c in cases if c.fold != f])
        for c in cases:
            if c.fold != f:
                continue
            s = cal.apply(c.sigma.astype(np.float64), c.group, c.feats.astype(np.float64), c.scale)
            m = metrics.case_metrics(c.err.astype(np.float64), s, c.truth.astype(np.float64),
                                     c.mean.astype(np.float64), c.data_range)
            rows.append(dict(image_id=c.image_id, dataset=c.dataset, original_kind=c.original_kind,
                             kind=c.kind, **m))
    return rows


def summarise(rows, key):
    """Mean over cases per held-out kind, then over kinds."""
    per_kind = {k: np.mean([r[key] for r in rows if r["kind"] == k]) for k in masks.KINDS
                if any(r["kind"] == k for r in rows)}
    return per_kind, float(np.mean(list(per_kind.values())))


SHOW = ("nrmse", "crps", "cov_90", "calib_error", "width_90", "unc_err_corr", "spearman")


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--datasets", nargs="+", default=list(data.DATASETS))
    ap.add_argument("--methods", nargs="+", default=["constant", "biharmonic", "kalman", "kalman_level", "kalman_2d"])
    ap.add_argument("--calibrators", nargs="+", default=list(calibrate.CALIBRATORS))
    ap.add_argument("--kinds", nargs="+", default=list(masks.KINDS), help="held-out mask types to score")
    ap.add_argument("--seed", type=int, default=0)
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--out", default="results/baseline.csv")
    a = ap.parse_args(argv)

    images = data.load(a.datasets)
    folds = make_folds(images, a.seed)
    print(f"{len(images)} images x {len(a.kinds)} held-out mask types, 2 image-level folds\n")

    all_rows = []
    for method in a.methods:
        t = time.time()
        cases = run_method(method, images, folds, a.seed, a.jobs, a.kinds)
        print(f"── {method}: {len(cases)} cases in {time.time() - t:.0f} s")
        print(f"   {'calibration':<12}" + "".join(f"{k:>13}" for k in SHOW))
        for cname in a.calibrators:
            rows = evaluate(cases, calibrate.CALIBRATORS[cname])
            for r in rows:
                r.update(method=method, calibration=cname)
            all_rows += rows
            print(f"   {cname:<12}" + "".join(f"{summarise(rows, k)[1]:>13.4f}" for k in SHOW))
        print()

    print("Per held-out mask type, per_kind calibration (if run): nrmse | cov_90 | spearman")
    kinds = [k for k in masks.KINDS if k in a.kinds]
    print(f"   {'method':<14}" + "".join(f"{k:>24}" for k in kinds))
    cal_shown = "per_kind" if "per_kind" in a.calibrators else a.calibrators[-1]
    for method in a.methods:
        rows = [r for r in all_rows if r["method"] == method and r["calibration"] == cal_shown]
        cells = []
        for k in kinds:
            sel = [r for r in rows if r["kind"] == k]
            cells.append(f"{np.mean([r['nrmse'] for r in sel]):.3f} | {np.mean([r['cov_90'] for r in sel]):.2f} | "
                         f"{np.mean([r['spearman'] for r in sel]):+.2f}")
        print(f"   {method:<14}" + "".join(f"{c:>24}" for c in cells))

    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    cols = list(all_rows[0])
    with out.open("w") as f:
        f.write(",".join(cols) + "\n")
        for r in all_rows:
            f.write(",".join(str(r[c]) for c in cols) + "\n")
    print(f"\nper-case results -> {out}")
    print("lower is better: nrmse, crps, calib_error, width_90 · cov_90: closest to 0.90 · "
          "higher: unc_err_corr, spearman")


if __name__ == "__main__":
    main()
