"""
E8: self-supervised U-Net ensemble (unet_inpaint.py) vs the GP.

1. train with unet_inpaint.py (3 seeds, default settings) -> outputs/unet/e08_unet/ (also --check:
   server scores land in results.csv with tag e08_unet)
2. paired local comparison on the HOLDOUT images only (never trained on), same hides as the GP
   baseline (harness, 2 draws), per-kind LOO std calibration for both.
"""
import glob
import json
import os
import sys

import numpy as np
import torch

import harness as H  # noqa: puts challenge/ on the path
import common as C
import unet_inpaint as U

TAG = "e08_unet"
OUT = os.path.join(C.DEFAULT_OUT_DIR, "unet", TAG)

if not glob.glob(os.path.join(OUT, "model_seed*.pt")):
    U.main(["--datasets", "all", "--tag", TAG, "--check", "--maps-per-group", "0"])

dev = torch.device("cuda")
models = []
for f in sorted(glob.glob(os.path.join(OUT, "model_seed*.pt"))):
    m = U.UNetFFC().to(dev)
    m.load_state_dict(torch.load(f, map_location=dev))
    m.eval()
    models.append(m)
holdout = set(json.load(open(os.path.join(OUT, "calibration.json")))["holdout"])


def unet_pred(s, z, ctx, tgt):
    (mu, sd), = U.predict(models, [(s, ~ctx)], dev)
    return mu, sd


base = H.run("gp", H.GP(), C.DATASETS, n_draws=2)
new = H.run(TAG, unet_pred, C.DATASETS, n_draws=2)
lines, out = [], {}
for ds in C.DATASETS + ["ALL"]:
    sel = None if ds == "ALL" else [ds]
    a = [r for r in H.concat(base, sel) if r["id"] in holdout]
    b = [r for r in H.concat(new, sel) if r["id"] in holdout]
    a, b = H.calibrate(a, "kind_loo"), H.calibrate(b, "kind_loo")
    res, pk = H.compare(a, b)
    out[ds] = {"overall": res, "per_kind": pk, "n_images": len({r["id"] for r in a})}
    lines += [f"\n#### {ds} (holdout images: {out[ds]['n_images']})\n", H.fmt_compare(res, "gp", "unet"),
              "\nper kind Δnrmse (unet - gp): " + ", ".join(f"{k} {v['nrmse']:+.4f}" for k, v in pk.items())]
txt = "\n".join(lines)
print(txt)
json.dump(out, open(os.path.join(H.LOG_DIR, "e08_unet.json"), "w"), indent=1)
open(os.path.join(H.LOG_DIR, "e08_unet.md"), "w").write(txt)
