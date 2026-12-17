"""
Score a directory of cached predictions (predictions_<dataset>.npz for all 5 datasets) on the server and write one CSV.

    python score_all.py <pred_dir> <tag>       -> outputs/scores/<tag>_all.csv  (+ <tag>_all.json)
Rows: one per (dataset, group) with group = OVERALL or a mask kind, plus MEAN_5 (mean of the 5 dataset OVERALL rows).
5 server calls (one per dataset); also appended to outputs/results.csv by common.server_check.
"""
import csv
import json
import os
import sys

import numpy as np

import harness as H  # noqa: F401  (path setup)
import common as C

DS = ["afm_height", "pfm_amplitude", "topography", "kpfm", "stem"]
MET = ["nrmse", "nmae", "psnr", "ssim", "pearson", "crps", "calib_error", "coverage_90", "unc_err_corr"]


def main(pred_dir, tag):
    out_dir = os.path.join(C.DEFAULT_OUT_DIR, "scores")
    os.makedirs(out_dir, exist_ok=True)
    rows, allres = [], {}
    for ds in DS:
        preds = C.load_predictions(os.path.join(pred_dir, f"predictions_{ds}.npz"))
        r = C.server_check(preds, ds, maps_per_group=0, method=tag, tag=tag)
        res = {k: v for k, v in r.items() if k != "maps"}
        allres[ds] = res
        rows.append(dict(dataset=ds, group="OVERALL", **{m: res["overall"][m] for m in MET}, n=res["overall"]["n"]))
        for g, v in sorted(res["by_group"].items()):
            rows.append(dict(dataset=ds, group=g, **{m: v[m] for m in MET}, n=v["n"]))
        print(f"{ds:15s} " + "  ".join(f"{m} {res['overall'][m]:.4f}" for m in MET), flush=True)
    ov = [r for r in rows if r["group"] == "OVERALL"]
    rows.append(dict(dataset="MEAN_5", group="OVERALL", **{m: float(np.mean([r[m] for r in ov])) for m in MET},
                     n=sum(r["n"] for r in ov)))
    print("MEAN_5          " + "  ".join(f"{m} {rows[-1][m]:.4f}" for m in MET))
    p = os.path.join(out_dir, f"{tag}_all.csv")
    with open(p, "w", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=["dataset", "group"] + MET + ["n"])
        w.writeheader()
        w.writerows(rows)
    json.dump(allres, open(os.path.join(out_dir, f"{tag}_all.json"), "w"), indent=1)
    print(f"-> {p}")


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
