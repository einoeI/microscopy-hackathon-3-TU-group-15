"""
E23: a second whole-line expert along the other axis.
kalman (E10) treats rows as time (OU along the slow axis, Matern-5/2 along the line). kalman_T runs the same exact
smoother on the transposed image (OU along x, Matern along y, line length = the GP's ly), phi by likelihood.
Hypothesis: it is as strong as kalman but with different errors (E18's 3rd experts were weaker -> hurt), so
fuse(gp, kalman, kalman_T) beats fuse(gp, kalman).  Decision: adopt if ΔCRPS CI < 0 and no dataset worse.
"""
import os
from multiprocessing import Pool
from types import SimpleNamespace
import numpy as np
import torch
import harness as H
import common as C
from kalman import KalmanRows, FixedHyper
from e18_fuse_variants import fuse_n
from e12_router import fuse

HIDES = [(ds, s, d, h) for ds in C.DATASETS for s, d, h in H.hides(ds, 2)]


class SwapHyper(FixedHyper):
    def hyper(self, s, z):
        hp = super().hyper(s, z)
        return SimpleNamespace(**(vars(hp) | {"lx": hp.ly, "ly": hp.lx}))


KM = KalmanRows(SwapHyper(os.path.join(H.LOG_DIR, "gp_hyper_v1.json")), device="cpu")


def work(i):
    torch.set_num_threads(1)
    ds, s, d, h = HIDES[i]
    z = np.nan_to_num(s.z)
    mu, sd = KM(s, z.T.copy(), (~s.mask & ~h).T.copy(), h.T.copy())
    mu, sd = mu.T, sd.T
    return dict(id=s.id, kind=s.kind, draw=d, y=z[h], mu=mu[h], sd=np.maximum(sd[h], 1e-9), R=s.vis_range_z)


if __name__ == "__main__":
    path = lambda ds: os.path.join(H.CACHE, "kalman_T", f"{ds}_d2_s0.npz")
    if not all(os.path.exists(path(ds)) for ds in C.DATASETS):
        with Pool(36) as p:
            res = p.map(work, range(len(HIDES)), chunksize=1)
        new = {}
        for (ds, *_), r in zip(HIDES, res):
            new.setdefault(ds, []).append(r)
        for ds, rr in new.items():
            H.save(rr, path(ds))
    L = {m: {ds: H.load(os.path.join(H.CACHE, m, f"{ds}_d2_s0.npz")) for ds in C.DATASETS} for m in ("gp", "kalman", "kalman_T")}
    cal = lambda r: H.calibrate(r, "image_xdraw")
    arms = {
        "kalman": [cal(L["kalman"][ds]) for ds in C.DATASETS],
        "kalman_T": [cal(L["kalman_T"][ds]) for ds in C.DATASETS],
        "fuse(gp,kalman)": [cal(fuse(L["gp"][ds], L["kalman"][ds])) for ds in C.DATASETS],
        "fuse(gp,kalman,kalman_T)": [cal(fuse_n([L["gp"][ds], L["kalman"][ds], L["kalman_T"][ds]], 0.25)) for ds in C.DATASETS],
        "fuse(kalman,kalman_T)": [cal(fuse(L["kalman"][ds], L["kalman_T"][ds])) for ds in C.DATASETS],
    }
    ref = sum(arms["fuse(gp,kalman)"], [])
    lines = []
    for n, per in arms.items():
        a = sum(per, [])
        r = H.compare(ref, a)
        lines.append(f"\n#### {n} vs fuse(gp,kalman)\n\n" + H.fmt_compare(r[0], "fuse", n) +
                     "\n\nper kind: " + str({k: {m: round(x, 4) for m, x in v.items()} for k, v in r[1].items()}))
        if n == "fuse(gp,kalman,kalman_T)":
            for ds, pa, pb in zip(C.DATASETS, arms["fuse(gp,kalman)"], per):
                rr = H.compare(pa, pb, metrics=("nrmse", "crps"))[0]
                lines.append(f"- {ds}: " + ", ".join(f"Δ{m} {v[2]:+.4f} [{v[3]:+.4f}, {v[4]:+.4f}]" for m, v in rr.items()))
    txt = "\n".join(lines)
    print(txt)
    open(os.path.join(H.LOG_DIR, "e23_kalman_cols.md"), "w").write(txt)
