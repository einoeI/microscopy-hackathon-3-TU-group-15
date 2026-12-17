"""E10: whole-line Kalman-RTS smoother = separable GP (OU/exponential along the slow axis, i.e.
mean-reverting, x Matern-5/2 along the line), exact, fitted per image. CPU, parallel.
Compared with the tiled GP; std calibrated per kind (LOO) and per image (E1, cross-draw)."""
import json, os
from multiprocessing import Pool
import numpy as np
import torch
import harness as H  # noqa
import common as C
from kalman import KalmanRows, FixedHyper
from e09_biharmonic_lattice import report

HIDES = [(ds, s, d, h) for ds in C.DATASETS for s, d, h in H.hides(ds, 2)]
KM = KalmanRows(FixedHyper(os.path.join(H.LOG_DIR, "gp_hyper_v1.json")), device="cpu")

def work(i):
    torch.set_num_threads(1)
    ds, s, d, h = HIDES[i]
    z = np.nan_to_num(s.z)
    mu, sd = KM(s, z, ~s.mask & ~h, h)
    return dict(id=s.id, kind=s.kind, draw=d, y=z[h], mu=mu[h], sd=np.maximum(sd[h], 1e-9), R=s.vis_range_z), KM.chosen[s.id]

if __name__ == "__main__":
    with Pool(36) as pool:
        res = pool.map(work, range(len(HIDES)), chunksize=1)
    new, ly = {}, {}
    for (ds, s, *_), (r, l) in zip(HIDES, res):
        new.setdefault(ds, []).append(r)
        ly[s.id] = l
    for ds, rr in new.items():
        H.save(rr, os.path.join(H.CACHE, "kalman", f"{ds}_d2_s0.npz"))
    base = H.run("gp", None, C.DATASETS, n_draws=2)
    out, txt = report("kalman", base, new, C.DATASETS)
    txt += "\n\nchosen slow-axis length ly (rows, phi=exp(-1/ly)) per image: " + json.dumps(ly)
    print(txt)
    json.dump({"compare": out, "ly": ly}, open(os.path.join(H.LOG_DIR, "e10_kalman.json"), "w"), indent=1)
    open(os.path.join(H.LOG_DIR, "e10_kalman.md"), "w").write(txt)
