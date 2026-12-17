"""
Does per-image self-calibration work? For every image: 4 hide draws (shaped like its own mask).
Draw 0 is the test; draws 1-3 are the image's own calibration set.
Compares, on draw 0:  raw GP std | per-kind scale (other images, LOO) | per-image scale (draws 1-3)
| oracle per-image scale (fitted on draw 0 itself: the ceiling).
Also writes per-image-calibrated test predictions (alpha from all 4 draws) for a server check.
"""
import os
import sys
import time

import numpy as np
import torch

sys.path.insert(0, "/home/jovyan/microscopy-hackathon-3-TU-group-15/challenge")
import common as C
import gp_inpaint as G

DEV = torch.device("cuda")
ND = 4
OUT = os.path.join(C.DEFAULT_OUT_DIR, "gp", "gp_selfcal")
rows = []
for ds in C.DATASETS:
    S = C.load_samples([ds])
    pool = C.build_pool(S)
    hides = C.validation_hides(S, pool, seed=0, n_draws=ND)
    recs = {}   # id -> list of (y, mu, sd) per draw
    test_raw = {}
    t0 = time.time()
    for s in S:
        z, vis = np.nan_to_num(s.z), ~s.mask
        hp = G.fit_hyper(z, vis, np.random.default_rng(0), DEV)   # leak shown negligible
        recs[s.id] = []
        for _, h in [x for x in hides if x[0].id == s.id]:
            mu, sd = G.gp_predict(z, vis & ~h, h, hp, DEV, rng=np.random.default_rng(0))
            recs[s.id].append((z[h], mu[h], sd[h], h.tobytes()))
        test_raw[s.id] = G.gp_predict(z, vis, s.mask, hp, DEV, rng=np.random.default_rng(0))
    print(f"{ds}: {time.time() - t0:.0f}s", flush=True)

    kind = {s.id: s.kind for s in S}
    R = {s.id: s.vis_range_z for s in S}
    az = lambda r: np.abs(r[0] - r[1]) / np.maximum(r[2], 1e-12)
    preds = {}
    for s in S:
        y, mu, sd, key0 = recs[s.id][0]
        others = [r for r in recs[s.id][1:] if r[3] != key0]     # draws with a different mask
        a_kind = C.fit_std_scale(np.concatenate([az(r) for sid, rr in recs.items()
                                                 if sid != s.id and kind[sid] == s.kind for r in rr])) \
            if any(kind[sid] == s.kind and sid != s.id for sid in recs) else 1.0
        a_img = C.fit_std_scale(np.concatenate([az(r) for r in others])) if others else np.nan
        a_orc = C.fit_std_scale(az(recs[s.id][0]))
        a_all = C.fit_std_scale(np.concatenate([az(r) for r in recs[s.id]]))
        row = dict(ds=ds, id=s.id, kind=s.kind, n_other=len(others), a_kind=a_kind, a_img=a_img, a_orc=a_orc)
        for name, a in [("raw", 1.0), ("kind", a_kind), ("img", a_img), ("orc", a_orc),
                        ("half", np.sqrt(a_img * a_kind) if others else np.nan)]:
            if np.isfinite(a):
                m = C.image_metrics(y, mu, a * sd, R[s.id])
                row.update({f"{name}_{k}": m[k] for k in ("crps", "calib_error", "coverage_90")})
        rows.append(row)
        mu_t, sd_t = test_raw[s.id]
        preds[s.id] = C.to_prediction(s, mu_t, sd_t * a_all)
    C.save_predictions(preds, os.path.join(OUT, f"predictions_{ds}.npz"))

import pandas as pd
df = pd.DataFrame(rows)
df.to_csv("/tmp/claude-1000/s/198006922379/scratchpad/selfcal_rows.csv", index=False)
ok = df[df.n_other > 0]
print(f"\nimages with >=1 different calibration hide: {len(ok)}/{len(df)} "
      f"(none for: {df[df.n_other == 0].kind.value_counts().to_dict()})")
cols = [f"{n}_{k}" for k in ("crps", "calib_error", "coverage_90") for n in ("raw", "kind", "img", "half", "orc")]
# server-style: mean per kind, then over kinds
by = ok.groupby(["ds", "kind"])[cols].mean().groupby("ds").mean()
pd.set_option("display.width", 250)
print("\nper dataset (mean over kinds):\n", by.round(4).to_string())
print("\nper mask kind (mean over datasets):\n", ok.groupby(["ds", "kind"])[cols].mean().groupby("kind").mean().round(4).to_string())
print("\nall:\n", by.mean().round(4).to_string())
print("\nimages where per-image beats per-kind on calib_error:",
      f"{(ok.img_calib_error < ok.kind_calib_error).mean():.0%};  on crps: {(ok.img_crps < ok.kind_crps).mean():.0%}")
print("spread of per-image alpha (draws 1-3) / oracle alpha:",
      np.percentile(ok.a_img / ok.a_orc, [10, 50, 90]).round(2))
