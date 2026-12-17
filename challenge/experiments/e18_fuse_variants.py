"""
E18: can the fusion be improved?  (all per-image self-calibrated at the end; local, 122 img x 2 draws)
  lam    : disagreement weight in sd^2 = 1/sum(w) + lam * var_between(mu)   (E17 used 0.25 for 2 experts)
  precal : self-calibrate each expert (image_xdraw) BEFORE fusing so weights reflect true accuracy
  3-way  : add biharmonic or utk_m01 as third expert
Server-style aggregate (mean per kind, then datasets). Paired vs E17 fusion (gp,kalman, lam .25).
Decision: adopt a variant only if ΔCRPS vs E17 has CI < 0.
"""
import os
from multiprocessing import Pool
import numpy as np
import harness as H
import common as C

LAMS = [0.0, 0.25, 1.0]


def fuse_n(experts, lam):
    out = []
    idx = [{(r["id"], r["draw"]): r for r in e} for e in experts]
    for r in experts[0]:
        rs = [d[(r["id"], r["draw"])] for d in idx]
        w = np.stack([1 / q["sd"] ** 2 for q in rs])
        m = np.stack([q["mu"] for q in rs])
        mu = (w * m).sum(0) / w.sum(0)
        var_b = ((m - m.mean(0)) ** 2).mean(0)          # = 1/4 (a-b)^2 for two experts
        out.append(r | {"mu": mu, "sd": np.sqrt(1 / w.sum(0) + lam * 4 * var_b / len(rs) * (len(rs) / 2))})
    return out


def one(ds):
    L = {m: H.load(os.path.join(H.CACHE, m, f"{ds}_d2_s0.npz")) for m in ("gp", "kalman", "biharmonic", "utk_m01")}
    Lc = {m: H.calibrate(r, "image_xdraw") for m, r in L.items()}
    V = {}
    for lam in LAMS:
        V[f"gk lam={lam}"] = fuse_n([L["gp"], L["kalman"]], lam)
        V[f"gk precal lam={lam}"] = fuse_n([Lc["gp"], Lc["kalman"]], lam)
    V["gkb lam=0.25"] = fuse_n([L["gp"], L["kalman"], L["biharmonic"]], 0.25)
    V["gku lam=0.25"] = fuse_n([L["gp"], L["kalman"], L["utk_m01"]], 0.25)
    V["gku precal lam=0.25"] = fuse_n([Lc["gp"], Lc["kalman"], Lc["utk_m01"]], 0.25)
    return ds, {k: H.calibrate(v, "image_xdraw") for k, v in V.items()}


if __name__ == "__main__":
    with Pool(5) as p:
        res = dict(p.map(one, C.DATASETS))
    names = list(next(iter(res.values())))
    allr = {n: sum((res[ds][n] for ds in res), []) for n in names}
    ref = "gk lam=0.25"
    lines = ["| variant | NRMSE | CRPS | CalErr | Cov90 | UncErr r | ΔCRPS vs E17 (95% CI) |", "|---|---|---|---|---|---|---|"]
    for n in names:
        o, _ = H.overall(H.per_image(allr[n]))
        r = H.compare(allr[ref], allr[n], metrics=("crps",))[0]["crps"]
        lines.append(f"| {n} | {o['nrmse']:.4f} | {o['crps']:.4f} | {o['calib_error']:.4f} | {o['coverage_90']:.3f} | "
                     f"{o['unc_err_corr']:.3f} | {r[2]:+.5f} [{r[3]:+.5f}, {r[4]:+.5f}] |")
    txt = "\n".join(lines)
    print(txt)
    open(os.path.join(H.LOG_DIR, "e18_fuse_variants.md"), "w").write(txt)
