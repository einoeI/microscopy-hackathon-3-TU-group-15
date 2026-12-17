"""
final_v1: test predictions of the adopted method and server check.
  mean/std : fuse(gp, kalman) (E17)  — inverse-variance product with disagreement kept in the variance
  std scale: per-image self-calibration (E1/E13): alpha fitted on the image's own re-hidden visible pixels
             (both cached hide draws, shaped like its own mask)
Also scores the same pipeline with the GP alone (gp_selfcal2) so the server compares like with like.
"""
import json
import os
import sys
from multiprocessing import Pool

import numpy as np
import torch

import harness as H
import common as C
from kalman import KalmanRows, FixedHyper
from e12_router import fuse

KM = KalmanRows(FixedHyper(os.path.join(H.LOG_DIR, "gp_hyper_v1.json")), device="cpu")
ALL = [(ds, i) for ds in C.DATASETS for i in range(len(H.samples(ds)))]


def kwork(j):
    torch.set_num_threads(1)
    ds, i = ALL[j]
    s = H.samples(ds)[i]
    z = np.nan_to_num(s.z)
    mu, sd = KM(s, z, ~s.mask, s.mask)
    return s.id, mu, np.maximum(sd, 1e-9)


def scales(recs):
    out = {}
    for sid in {r["id"] for r in recs}:
        own = [r for r in recs if r["id"] == sid]
        out[sid] = C.fit_std_scale(np.concatenate([np.abs(r["y"] - r["mu"]) / r["sd"] for r in own]))
    return out


if __name__ == "__main__":
    tags = sys.argv[1:] or ["final_v1", "gp_selfcal2"]
    with Pool(36) as pool:
        K = {sid: (mu, sd) for sid, mu, sd in pool.map(kwork, range(len(ALL)), chunksize=1)}
    gp = H.GP()
    summary = {}
    for ds in C.DATASETS:
        g = H.load(os.path.join(H.CACHE, "gp", f"{ds}_d2_s0.npz"))
        k = H.load(os.path.join(H.CACHE, "kalman", f"{ds}_d2_s0.npz"))
        a_f, a_g = scales(fuse(g, k)), scales(g)
        pf, pg = {}, {}
        for s in H.samples(ds):
            z = np.nan_to_num(s.z)
            mg, sg = gp(s, z, ~s.mask, s.mask)
            mk, sk = K[s.id]
            r = fuse([dict(id=s.id, draw=0, mu=mg, sd=np.maximum(sg, 1e-9))], [dict(id=s.id, draw=0, mu=mk, sd=sk)])[0]
            pf[s.id] = C.to_prediction(s, r["mu"], r["sd"] * a_f[s.id])
            pg[s.id] = C.to_prediction(s, mg, sg * a_g[s.id])
        for tag, preds in (("final_v1", pf), ("gp_selfcal2", pg)):
            if tag not in tags:
                continue
            C.save_predictions(preds, os.path.join(C.DEFAULT_OUT_DIR, "final", tag, f"predictions_{ds}.npz"))
            res = H.server(preds, ds, tag, tag)
            summary.setdefault(tag, {})[ds] = res["overall"]
            print(tag, ds, {m: round(v, 4) for m, v in res["overall"].items()}, flush=True)
    json.dump(summary, open(os.path.join(H.LOG_DIR, "final_v1_server.json"), "w"), indent=1)
    for tag, d in summary.items():
        print(tag, "MEAN", {m: round(float(np.mean([d[x][m] for x in d])), 4) for m in next(iter(d.values()))})
