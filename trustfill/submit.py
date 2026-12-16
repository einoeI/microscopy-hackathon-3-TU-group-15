"""Predict the real masked images and score them on the challenge server.

    python -m trustfill.submit                                   # biharmonic + per_kind, all datasets
    python -m trustfill.submit --datasets kpfm --method kalman_level --calibration binned
    python -m trustfill.submit --dry-run                         # everything except the server call

For each dataset separately:
1. Build the six held-out cases per image (as in baseline.py) and fit the
   calibrator on all of them. Fitting per dataset makes the calibration
   per dataset x mask type.
2. Run the method on every real masked image and rescale its sigma with the
   calibrator for that image's mask type.
3. Send the predictions with scoring_client.check (our unchanged copy of
   challenge/scoring_client.py) and save the metrics and error maps in results/.
"""

import argparse
import json
import time
from pathlib import Path

import numpy as np

from . import baseline, calibrate, data, methods


def predictions_for(dataset, method, calibration, seed=0, jobs=4):
    images = data.load([dataset])
    cases = baseline.run_method(method, images, {im.id: 0 for im in images}, seed, jobs)
    cal = calibrate.CALIBRATORS[calibration]().fit(cases)
    preds = {}
    for im in images:
        mean, sigma, feats, scale = methods.predict(method, im.masked, im.mask, with_features=True)
        sigma = cal.apply(sigma, f"{dataset}/{im.kind}", feats, scale)
        preds[im.id] = {"mean": mean, "std": np.maximum(sigma, 1e-12)}
    return preds


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--datasets", nargs="+", default=list(data.DATASETS))
    ap.add_argument("--method", default="biharmonic", choices=list(methods.METHODS))
    ap.add_argument("--calibration", default="per_kind", choices=list(calibrate.CALIBRATORS))
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--dry-run", action="store_true", help="build and validate predictions, don't contact the server")
    ap.add_argument("--out", default="results/server")
    a = ap.parse_args(argv)

    from . import scoring_client as ch
    out = Path(a.out) / f"{a.method}_{a.calibration}"
    out.mkdir(parents=True, exist_ok=True)
    summary = {}
    for ds in a.datasets:
        t = time.time()
        preds = predictions_for(ds, a.method, a.calibration, jobs=a.jobs)
        masked, _ = ch.load_data(ds, str(data.DATA_DIR))
        ch.pack_predictions(preds, masked)              # same validation the server call does
        print(f"{ds}: {len(preds)} predictions ready ({time.time() - t:.0f} s)")
        if a.dry_run:
            continue
        ch._show_png = lambda *args, **kw: None         # no display in a terminal; maps are saved below
        res = ch.check(preds, ds, data_dir=str(data.DATA_DIR), verbose=True, show_maps=True, maps_per_group=1)
        ch.save_error_maps(res, folder=str(out / ds))
        summary[ds] = {"overall": res["overall"], "by_group": res["by_group"]}
        print()
    if summary:
        (out / "scores.json").write_text(json.dumps(summary, indent=2))
        print(f"scores and error maps -> {out}/")


if __name__ == "__main__":
    main()
