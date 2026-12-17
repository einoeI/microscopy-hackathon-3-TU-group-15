"""E13: does per-image self-calibration (E1) fix the UTK model's coverage? raw vs per-kind vs per-image."""
import json, os
import numpy as np
import harness as H  # noqa
import common as C

out, lines = {}, ["| method | dataset | std | Cov90 | CalErr | CRPS |", "|---|---|---|---|---|---|"]
for m in ("utk_m01", "gp"):
    rd = H.run(m, None, C.DATASETS, n_draws=2)
    for ds in C.DATASETS + ["ALL"]:
        recs = H.concat(rd, None if ds == "ALL" else [ds])
        for how in ("none", "kind_loo", "image_xdraw"):
            if ds == "ALL":
                o = {k: np.mean([out[(m, d, how)][k] for d in C.DATASETS]) for k in ("coverage_90", "calib_error", "crps")}
            else:
                o, _ = H.overall(H.per_image(H.calibrate(recs, how)))
            out[(m, ds, how)] = o
            lines.append(f"| {m} | {ds} | {how} | {o['coverage_90']:.3f} | {o['calib_error']:.4f} | {o['crps']:.4f} |")
txt = "\n".join(lines); print(txt)
json.dump({"|".join(k): v for k, v in out.items()}, open(os.path.join(H.LOG_DIR, "e13_selfcal_utk.json"), "w"), indent=1)
open(os.path.join(H.LOG_DIR, "e13_selfcal_utk.md"), "w").write(txt)
