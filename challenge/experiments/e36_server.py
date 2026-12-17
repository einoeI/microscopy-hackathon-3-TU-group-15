"""
E36 server A/B: final_v2 with data-dependent std (γ per image) vs final_v2.
Mean identical to final_v2 (fuse of the saved expert test predictions). Per image, γ ∈ {0,.25,.5,1,2} by CRPS on all 6 cached
hide draws (seed 0 x2, seed 1 x4), α refitted for that γ on the same draws; activity a(x,y) from the observed pixels of the real mask.
"""
import json
import os
from multiprocessing import Pool
import numpy as np
import harness as H
import common as C
from e12_router import fuse
from e36_activity_std import activity, crps_g, GAMMAS

E = np.load(os.path.join(C.DEFAULT_OUT_DIR, "final", "experts", "experts_test.npz"))


def recs6(ds):
    g = H.load(os.path.join(H.CACHE, "gp", f"{ds}_d2_s0.npz")) + H.load(os.path.join(H.CACHE, "gp", f"{ds}_d4_s1.npz"))
    k = H.load(os.path.join(H.CACHE, "kalman", f"{ds}_d2_s0.npz")) + H.load(os.path.join(H.CACHE, "kalman", f"{ds}_d4_s1.npz"))
    hz = H.hides(ds, 2) + [(s, d + 10, h) for s, d, h in H.hides(ds, 4, seed=1)]
    for i, r in enumerate(k):
        r["draw"] = hz[i][1]
    for i, r in enumerate(g):
        r["draw"] = hz[i][1]
    f = fuse(g, k)
    for r, (s, d, h) in zip(f, hz):
        assert r["id"] == s.id
        r["a"] = activity(np.nan_to_num(s.z), ~s.mask & ~h)[h]
    return f


def one(ds):
    f = recs6(ds)
    preds, gam = {}, {}
    for s in H.samples(ds):
        own = [q for q in f if q["id"] == s.id]
        def fit(gm):
            zs = np.concatenate([np.abs(q["y"] - q["mu"]) / (q["sd"] * (1 + gm * q["a"])) for q in own])
            if zs.size > 8000:
                zs = np.random.default_rng(0).choice(zs, 8000, replace=False)
            return C.fit_std_scale(zs)
        def score(gm):
            a = fit(gm)
            return np.mean([crps_g(q["y"][:4000], q["mu"][:4000], a * q["sd"][:4000] * (1 + gm * q["a"][:4000])) for q in own])
        gm = min(GAMMAS, key=score)
        al = fit(gm)
        r = fuse([dict(id=s.id, draw=0, mu=E[f"{s.id}__gp_mu"], sd=E[f"{s.id}__gp_sd"])],
                 [dict(id=s.id, draw=0, mu=E[f"{s.id}__km_mu"], sd=E[f"{s.id}__km_sd"])])[0]
        a_map = activity(np.nan_to_num(s.z), ~s.mask)
        preds[s.id] = C.to_prediction(s, r["mu"], r["sd"] * al * (1 + gm * a_map))
        gam[s.id] = gm
    return ds, preds, gam


if __name__ == "__main__":
    with Pool(5) as p:
        res = p.map(one, C.DATASETS)
    out, gams = {}, {}
    for ds, preds, gam in res:
        C.save_predictions(preds, os.path.join(C.DEFAULT_OUT_DIR, "final", "e36_actstd", f"predictions_{ds}.npz"))
        out[ds] = H.server(preds, ds, "e36_actstd", "e36_actstd")["overall"]
        gams.update(gam)
        print(ds, {m: round(v, 4) for m, v in out[ds].items()}, flush=True)
    print("MEAN", {m: round(float(np.mean([out[d][m] for d in out])), 4) for m in next(iter(out.values()))})
    json.dump({"server": out, "gamma": gams}, open(os.path.join(H.LOG_DIR, "e36_server.json"), "w"), indent=1)
