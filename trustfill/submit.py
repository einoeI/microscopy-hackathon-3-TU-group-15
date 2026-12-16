"""Predict the real masked images; send them to the challenge server only on request.

    python -m trustfill.submit                                   # build, validate and save predictions locally
    python -m trustfill.submit --method analog --calibration features_cov --send   # final submission

Methods and calibrations are chosen with baseline.py (our own held-out pixels),
never with server scores. By default this script does not contact the server.
With --send it submits once, without error maps (they show ground truth).

For each dataset separately:
1. Build the six held-out cases per image (as in baseline.py) and fit the
   calibrator on all of them. Fitting per dataset makes the calibration
   per dataset x mask type.
2. Run the method on every real masked image and rescale its sigma with the
   calibrator for that image's mask type.
3. Validate the predictions with scoring_client.pack_predictions and save them
   to results/predictions/; with --send, also submit them with scoring_client.check.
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
    ap.add_argument("--method", default="analog", choices=list(methods.METHODS))
    ap.add_argument("--calibration", default="features_cov", choices=list(calibrate.CALIBRATORS))
    ap.add_argument("--jobs", type=int, default=4)
    ap.add_argument("--send", action="store_true",
                    help="final submission to the server (no error maps). Not for choosing methods.")
    ap.add_argument("--out", default="results/predictions")
    a = ap.parse_args(argv)

    from . import scoring_client as ch
    out = Path(a.out) / f"{a.method}_{a.calibration}"
    out.mkdir(parents=True, exist_ok=True)
    summary = {}
    for ds in a.datasets:
        t = time.time()
        preds = predictions_for(ds, a.method, a.calibration, jobs=a.jobs)
        masked, _ = ch.load_data(ds, str(data.DATA_DIR))
        payload = ch.pack_predictions(preds, masked)    # same validation the server call does
        np.savez_compressed(out / f"{ds}.npz", **payload)
        print(f"{ds}: {len(preds)} predictions saved to {out / ds}.npz ({time.time() - t:.0f} s)")
        if not a.send:
            continue
        res = ch.check(preds, ds, data_dir=str(data.DATA_DIR), verbose=True, show_maps=False, maps_per_group=0)
        summary[ds] = {"overall": res["overall"], "by_group": res["by_group"]}
        print()
    if summary:
        (out / "server_scores.json").write_text(json.dumps(summary, indent=2))
        print(f"submitted; server scores recorded in {out}/server_scores.json (report only, don't tune on them)")
    elif not a.send:
        print("not sent. Compare methods with `python -m trustfill.baseline`; use --send only for the final submission.")


if __name__ == "__main__":
    main()
