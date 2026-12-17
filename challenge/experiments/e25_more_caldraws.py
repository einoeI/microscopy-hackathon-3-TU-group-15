"""
E25: does fitting the per-image scale on more re-hide draws (2 -> 6) improve server calibration of final_v1?
E1 server: 4 draws CalErr 0.0310 vs 2 draws 0.0319 (gp_selfcal2). Hypothesis: final_v1 (fuse, 2 draws, 0.0327)
gains similarly. Mean unchanged (same test fill); only the scale per image changes.
Adds 4 hide draws (seed 1) for gp (GPU, gp_v1 hyperparameters) and kalman (CPU).
"""
import os
import sys
from multiprocessing import Pool
import numpy as np
import torch
import harness as H
import common as C
from kalman import KalmanRows, FixedHyper
from e12_router import fuse

FH = FixedHyper(os.path.join(H.LOG_DIR, "gp_hyper_v1.json"))
KM = KalmanRows(FH, device="cpu")
HIDES = [(ds, s, d, h) for ds in C.DATASETS for s, d, h in H.hides(ds, 4, seed=1)]


def kwork(i):
    torch.set_num_threads(1)
    ds, s, d, h = HIDES[i]
    z = np.nan_to_num(s.z)
    mu, sd = KM(s, z, ~s.mask & ~h, h)
    return dict(id=s.id, kind=s.kind, draw=d + 10, y=z[h], mu=mu[h], sd=np.maximum(sd[h], 1e-9), R=s.vis_range_z)


if __name__ == "__main__":
    kp = lambda ds: os.path.join(H.CACHE, "kalman", f"{ds}_d4_s1.npz")
    if not all(os.path.exists(kp(ds)) for ds in C.DATASETS):
        with Pool(36) as p:
            res = p.map(kwork, range(len(HIDES)), chunksize=1)
        by = {}
        for (ds, *_), r in zip(HIDES, res):
            by.setdefault(ds, []).append(r)
        for ds, rr in by.items():
            H.save(rr, kp(ds))
    gp = H.GP()
    gp.hyper = lambda s, z: FH.hyper(s, z)
    G4 = H.run("gp", gp, C.DATASETS, n_draws=4, seed=1)
    out = {}
    for ds in C.DATASETS:
        g = H.load(os.path.join(H.CACHE, "gp", f"{ds}_d2_s0.npz")) + [r | {"draw": r["draw"] + 10} for r in G4[ds]]
        k = H.load(os.path.join(H.CACHE, "kalman", f"{ds}_d2_s0.npz")) + H.load(kp(ds))
        f = fuse(g, k)
        P = C.load_predictions(os.path.join(C.DEFAULT_OUT_DIR, "final", "final_v1", f"predictions_{ds}.npz"))
        f2 = [r for r in f if r["draw"] < 10]
        a2 = {sid: C.fit_std_scale(np.concatenate([np.abs(r["y"] - r["mu"]) / r["sd"] for r in f2 if r["id"] == sid])) for sid in P}
        a6 = {sid: C.fit_std_scale(np.concatenate([np.abs(r["y"] - r["mu"]) / r["sd"] for r in f if r["id"] == sid])) for sid in P}
        new = {sid: {"mean": p["mean"].astype(np.float64), "std": p["std"].astype(np.float64) * a6[sid] / a2[sid]} for sid, p in P.items()}
        C.save_predictions(new, os.path.join(C.DEFAULT_OUT_DIR, "final", "final_v2", f"predictions_{ds}.npz"))
        out[ds] = H.server(new, ds, "final_v2", "final_v2")["overall"]
        print(ds, {m: round(v, 4) for m, v in out[ds].items()}, "scale ratio a6/a2 median",
              round(float(np.median([a6[s] / a2[s] for s in P])), 3), flush=True)
    print("MEAN", {m: round(float(np.mean([out[d][m] for d in out])), 4) for m in next(iter(out.values()))})
    import json
    json.dump(out, open(os.path.join(H.LOG_DIR, "e25_server.json"), "w"), indent=1)
