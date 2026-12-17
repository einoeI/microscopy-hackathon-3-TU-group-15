"""
E27 (server A/B): disagreement weight lambda = 1 instead of 0.25 in the fused variance.
E18 locally: CRPS equal, CalErr 0.0410 -> 0.0387, UncErr r 0.294 -> 0.304 (n.s.). Hypothesis: lower server CalErr.
Also saves the raw expert test predictions (outputs/final/experts/) so later fusions need no recomputation.
Scales: per-image, fitted on the 6 cached hide draws of the lambda=1 fusion (same as final_v2).
"""
import json
import os
from multiprocessing import Pool
import numpy as np
import harness as H
import common as C
from final_v1 import kwork, ALL
from e18_fuse_variants import fuse_n

EXPERTS = os.path.join(C.DEFAULT_OUT_DIR, "final", "experts")

if __name__ == "__main__":
    path = os.path.join(EXPERTS, "experts_test.npz")
    if not os.path.exists(path):
        with Pool(36) as pool:
            K = {sid: (mu, sd) for sid, mu, sd in pool.map(kwork, range(len(ALL)), chunksize=1)}
        gp = H.GP()
        arr = {}
        for ds in C.DATASETS:
            for s in H.samples(ds):
                z = np.nan_to_num(s.z)
                mg, sg = gp(s, z, ~s.mask, s.mask)
                arr[f"{s.id}__gp_mu"], arr[f"{s.id}__gp_sd"] = mg, np.maximum(sg, 1e-9)
                arr[f"{s.id}__km_mu"], arr[f"{s.id}__km_sd"] = K[s.id]
        os.makedirs(EXPERTS, exist_ok=True)
        np.savez_compressed(path, **arr)
    E = np.load(path)
    out = {}
    for ds in C.DATASETS:
        g = H.load(os.path.join(H.CACHE, "gp", f"{ds}_d2_s0.npz")) + [r | {"draw": r["draw"] + 10} for r in H.load(os.path.join(H.CACHE, "gp", f"{ds}_d4_s1.npz"))]
        k = H.load(os.path.join(H.CACHE, "kalman", f"{ds}_d2_s0.npz")) + H.load(os.path.join(H.CACHE, "kalman", f"{ds}_d4_s1.npz"))
        f = fuse_n([g, k], 1.0)
        preds = {}
        for s in H.samples(ds):
            a = C.fit_std_scale(np.concatenate([np.abs(r["y"] - r["mu"]) / r["sd"] for r in f if r["id"] == s.id]))
            r = fuse_n([[dict(id=s.id, draw=0, mu=E[f"{s.id}__gp_mu"], sd=E[f"{s.id}__gp_sd"])],
                        [dict(id=s.id, draw=0, mu=E[f"{s.id}__km_mu"], sd=E[f"{s.id}__km_sd"])]], 1.0)[0]
            preds[s.id] = C.to_prediction(s, r["mu"], r["sd"] * a)
        C.save_predictions(preds, os.path.join(C.DEFAULT_OUT_DIR, "final", "e27_lam1", f"predictions_{ds}.npz"))
        out[ds] = H.server(preds, ds, "e27_lam1", "e27_lam1")["overall"]
        print(ds, {m: round(v, 4) for m, v in out[ds].items()}, flush=True)
    print("MEAN", {m: round(float(np.mean([out[d][m] for d in out])), 4) for m in next(iter(out.values()))})
    json.dump(out, open(os.path.join(H.LOG_DIR, "e27_server.json"), "w"), indent=1)
