"""
Look at submitted predictions.
  python view_predictions.py                       # one example per dataset -> outputs/final/view/
  python view_predictions.py stem_0005 kpfm_0001   # chosen images
  python view_predictions.py --pred final_v3_1 --out view_v3_1 --all   # every image -> outputs/final/view_v3_1/<dataset>/
Each PNG: masked input | filled mean | predicted std (uncertainty) | missing-pixel mask.
"""
import json
import os
import sys
import numpy as np
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PRED = os.path.join(ROOT, "outputs", "final", "final_v2")
DATA = os.path.join(ROOT, "data")
OUT = os.path.join(ROOT, "outputs", "final", "view")


def show(sid, pred=None, out=None, subdir=False):
    ds = sid.rsplit("_", 1)[0]
    pred, out = pred or PRED, out or OUT
    P = np.load(os.path.join(pred, f"predictions_{ds}.npz"))
    D = np.load(os.path.join(DATA, f"{ds}.npz"))
    masked, mask = D[f"{sid}__masked"], D[f"{sid}__mask"].astype(bool)
    mean, std = P[f"{sid}__mean"], P[f"{sid}__std"]
    vmin, vmax = np.nanpercentile(mean, [1, 99])
    fig, ax = plt.subplots(1, 4, figsize=(17, 4.4))
    for a, img, t, kw in [(ax[0], masked, "masked input", dict(vmin=vmin, vmax=vmax)),
                          (ax[1], mean, "filled (mean)", dict(vmin=vmin, vmax=vmax)),
                          (ax[2], np.where(mask, std, np.nan), "predicted std (missing pixels)", dict(cmap="magma")),
                          (ax[3], mask.astype(float), f"mask: red = missing ({mask.mean():.0%})", dict(cmap=matplotlib.colors.ListedColormap(["lightgray", "crimson"]), vmin=0, vmax=1))]:
        im = a.imshow(img, **kw); a.set_title(t); a.axis("off")
        if a is not ax[3]:
            fig.colorbar(im, ax=a, fraction=0.046)
    kind = {e["id"]: e["mask_kind"] for e in json.load(open(os.path.join(DATA, f"{ds}_manifest.json")))}.get(sid, "")
    fig.suptitle(f"{sid}  ({kind})  —  {os.path.basename(pred.rstrip('/'))}")
    out = os.path.join(out, ds) if subdir else out
    os.makedirs(out, exist_ok=True)
    path = os.path.join(out, f"{sid}.png")
    fig.savefig(path, dpi=90, bbox_inches="tight"); plt.close(fig)
    return path


def _opt(args, name):
    if name in args:
        i = args.index(name)
        v = args[i + 1]
        del args[i:i + 2]
        return v
    return None


if __name__ == "__main__":
    args = sys.argv[1:]
    pred, out = _opt(args, "--pred"), _opt(args, "--out")
    pred = pred and (pred if os.path.isabs(pred) else os.path.join(ROOT, "outputs", "final", pred))
    out = out and (out if os.path.isabs(out) else os.path.join(ROOT, "outputs", "final", out))
    if "--all" in args:
        ids = sorted(e["id"] for ds in ("afm_height", "pfm_amplitude", "topography", "kpfm", "stem")
                     for e in json.load(open(os.path.join(DATA, f"{ds}_manifest.json"))))
        for j, sid in enumerate(ids):
            show(sid, pred, out, subdir=True)
        print(f"{len(ids)} images -> {out or OUT}/<dataset>/")
    else:
        ids = args or ["afm_height_0005", "pfm_amplitude_0002", "topography_0003", "kpfm_0001", "stem_0004"]
        for sid in ids:
            print(show(sid, pred, out))
