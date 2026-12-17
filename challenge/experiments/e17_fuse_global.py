"""
E17: is a single global fusion fuse(gp, kalman) (no selection at all) better than the GP?

E12: the per-(dataset, kind) router gains are within noise on a 1-2-image lockbox, but fuse(gp,kalman) is
its most frequent pick (11 / 30 cells). A fixed rule has no selection bias, so all 122 images x 2 draws
can be used. Both arms are per-image self-calibrated (image_xdraw). Paired bootstrap over images.
Decision: adopt if ALL ΔCRPS < 0 with CI excluding 0 and no dataset significantly worse.
"""
import os
import numpy as np
from multiprocessing import Pool
import harness as H
import common as C
from e12_router import fuse


def one(ds):
    g = H.load(os.path.join(H.CACHE, "gp", f"{ds}_d2_s0.npz"))
    k = H.load(os.path.join(H.CACHE, "kalman", f"{ds}_d2_s0.npz"))
    f = fuse(g, k)
    return ds, H.calibrate(g, "image_xdraw"), H.calibrate(f, "image_xdraw")


if __name__ == "__main__":
    with Pool(5) as p:
        res = p.map(one, C.DATASETS)
    lines = []
    G, F = [], []
    for ds, g, f in res:
        G += g; F += f
        r = H.compare(g, f)
        lines.append(f"\n#### {ds}\n\n" + H.fmt_compare(r[0] if isinstance(r, tuple) else r, "gp", "fuse"))
    r = H.compare(G, F)
    lines.insert(0, "#### ALL\n\n" + H.fmt_compare(r[0] if isinstance(r, tuple) else r, "gp", "fuse"))
    txt = "\n".join(lines)
    print(txt)
    open(os.path.join(H.LOG_DIR, "e17_fuse_global.md"), "w").write(txt)
