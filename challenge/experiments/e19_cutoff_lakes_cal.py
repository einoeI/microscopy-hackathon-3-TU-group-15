"""
E19 (server A/B, one submission): calibration of the two worst-calibrated kinds of final_v1.
  cutoff: final_v1 CalErr 0.062 (GP 0.046), Cov90 0.91. Per-image hides for cutoff are near-identical draws
          and the hidden band is a single block -> few effective samples. H: pool the scale over the OTHER
          cutoff images of the same dataset (per-kind, leave-image-out) -> lower CalErr.
  lakes : Cov90 0.85 (under-covers). H: shrink per-image scale toward per-kind (geometric mean) -> closer to 0.90.
Other kinds unchanged -> the per-kind server groups are a clean A/B vs final_v1.
"""
import json
import os
import numpy as np
import harness as H
import common as C
from e12_router import fuse

az = lambda r: np.abs(r["y"] - r["mu"]) / r["sd"]
out = {}
for ds in C.DATASETS:
    f = fuse(H.load(os.path.join(H.CACHE, "gp", f"{ds}_d2_s0.npz")),
             H.load(os.path.join(H.CACHE, "kalman", f"{ds}_d2_s0.npz")))
    kind = {r["id"]: r["kind"] for r in f}
    a_img = {sid: C.fit_std_scale(np.concatenate([az(r) for r in f if r["id"] == sid])) for sid in kind}
    a_kind = {sid: C.fit_std_scale(np.concatenate([az(r) for r in f if r["id"] != sid and kind[r["id"]] == kind[sid]]
                                                  or [az(r) for r in f if r["id"] == sid])) for sid in kind}
    P = C.load_predictions(os.path.join(C.DEFAULT_OUT_DIR, "final", "final_v1", f"predictions_{ds}.npz"))
    new = {}
    for sid, p in P.items():
        a = a_img[sid]
        if kind[sid] == "cutoff":
            a = a_kind[sid]
        elif kind[sid] == "lakes":
            a = np.sqrt(a_img[sid] * a_kind[sid])
        new[sid] = {"mean": p["mean"].astype(np.float64), "std": p["std"].astype(np.float64) * a / a_img[sid]}
        out.setdefault("scales", {})[sid] = (kind[sid], a_img[sid], a_kind[sid])
    C.save_predictions(new, os.path.join(C.DEFAULT_OUT_DIR, "final", "e19", f"predictions_{ds}.npz"))
    res = H.server(new, ds, "e19_cal", "e19_cal")
    out[ds] = res
json.dump(out, open(os.path.join(H.LOG_DIR, "e19_server.json"), "w"), indent=1, default=float)
