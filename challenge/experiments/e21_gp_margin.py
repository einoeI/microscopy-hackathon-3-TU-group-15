"""
E21: does the GP expert gain from more context per tile (margin 12 -> 24, max_ctx 2500 -> 5000)?
Hypothesis: large holes (lakes, blobs, cutoff) are filled from a ring of only 12 px; longer-range
structure (the AFM ly up to 128 rows in E10) is cut off. Larger margin -> lower NRMSE on those kinds,
and a better fused model. Cost ~8x per tile.
Decision: adopt for the GP expert if fuse(gp_m24, kalman) beats fuse(gp, kalman) on CRPS (CI < 0).
"""
import os, sys
import numpy as np
import harness as H
import common as C
from e12_router import fuse


class GPWide(H.GP):
    def __call__(self, s, z, ctx, tgt):
        return self.G.gp_predict(z, ctx, tgt, self.hyper(s, z), self.dev, 24, 24, max_ctx=5000,
                                 rng=np.random.default_rng(0))


if __name__ == "__main__":
    from kalman import FixedHyper
    fh = FixedHyper(os.path.join(H.LOG_DIR, "gp_hyper_v1.json"))
    gp = GPWide()
    gp.hyper = lambda s, z: fh.hyper(s, z)          # same hyperparameters as gp_v1: isolates the margin
    new = H.run("gp_m24", gp, C.DATASETS, n_draws=2)
    G = {ds: H.load(os.path.join(H.CACHE, "gp", f"{ds}_d2_s0.npz")) for ds in C.DATASETS}
    K = {ds: H.load(os.path.join(H.CACHE, "kalman", f"{ds}_d2_s0.npz")) for ds in C.DATASETS}
    cal = lambda r: H.calibrate(r, "image_xdraw")
    a = sum((cal(G[ds]) for ds in C.DATASETS), [])
    b = sum((cal(new[ds]) for ds in C.DATASETS), [])
    fa = sum((cal(fuse(G[ds], K[ds])) for ds in C.DATASETS), [])
    fb = sum((cal(fuse(new[ds], K[ds])) for ds in C.DATASETS), [])
    r1 = H.compare(a, b)
    r2 = H.compare(fa, fb)
    txt = ("#### GP margin 24 vs 12 (self-cal)\n\n" + H.fmt_compare(r1[0], "gp", "gp_m24")
           + "\n\nper kind ΔNRMSE: " + str({k: round(v["nrmse"], 4) if isinstance(v, dict) else v for k, v in r1[1].items()})
           + "\n\n#### fuse(gp_m24,kalman) vs fuse(gp,kalman)\n\n" + H.fmt_compare(r2[0], "fuse", "fuse_m24")
           + "\n\nper kind ΔNRMSE: " + str({k: round(v["nrmse"], 4) if isinstance(v, dict) else v for k, v in r2[1].items()}))
    print(txt)
    open(os.path.join(H.LOG_DIR, "e21_gp_margin.md"), "w").write(txt)
