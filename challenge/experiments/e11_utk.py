"""E11: UTK per-column Kalman/RTS (M01, mask as quality map) vs our GP, paired on the same hides.
Also: the raw coverage of their std (their paper reports overconfidence)."""
import json, os
from multiprocessing import Pool
import numpy as np
import harness as H  # noqa
import common as C
from utk_adapter import utk_predict
from e09_biharmonic_lattice import report

HIDES = [(ds, s, d, h) for ds in C.DATASETS for s, d, h in H.hides(ds, 2)]

def work(i):
    ds, s, d, h = HIDES[i]
    z = np.nan_to_num(s.z)
    mu, sd = utk_predict(z, ~s.mask & ~h, "M01")
    return dict(id=s.id, kind=s.kind, draw=d, y=z[h], mu=mu[h], sd=np.maximum(sd[h], 1e-9), R=s.vis_range_z)

if __name__ == "__main__":
    with Pool(36) as pool:
        recs = pool.map(work, range(len(HIDES)))
    new = {}
    for (ds, *_), r in zip(HIDES, recs):
        new.setdefault(ds, []).append(r)
    for ds, rr in new.items():
        H.save(rr, os.path.join(H.CACHE, "utk_m01", f"{ds}_d2_s0.npz"))
    base = H.run("gp", None, C.DATASETS, n_draws=2)
    out, txt = report("utk_m01", base, new, C.DATASETS)
    raw = {}
    for ds in C.DATASETS:
        o, t = H.overall(H.per_image(new[ds]))
        og, _ = H.overall(H.per_image(base[ds]))
        raw[ds] = {"utk_raw_cov90": o["coverage_90"], "gp_raw_cov90": og["coverage_90"],
                   "utk_raw_per_kind_cov90": {k: v["coverage_90"] for k, v in t.items()}}
    txt += "\n\nRAW (uncalibrated) Cov90 — utk vs gp: " + ", ".join(
        f"{ds} {v['utk_raw_cov90']:.3f} vs {v['gp_raw_cov90']:.3f}" for ds, v in raw.items())
    print(txt)
    json.dump({"compare": out, "raw": raw}, open(os.path.join(H.LOG_DIR, "e11_utk.json"), "w"), indent=1)
    open(os.path.join(H.LOG_DIR, "e11_utk.md"), "w").write(txt)
