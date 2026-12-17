"""
E32: variance-stabilising sqrt transform for HAADF-STEM (counting noise).
Diagnostic: noise variance ~ intensity^b with median b = 1.02 over the 19 STEM images (Poisson-like).
Hypothesis: modelling t = sqrt(x) (homoscedastic) with the same GP and Kalman models, then back-transforming exactly
(t ~ N(m, s^2) -> E[x] = m^2 + s^2, Var[x] = 4 m^2 s^2 + 2 s^4, reported as Gaussian), improves STEM CRPS / CalErr and
UncErr r (the std now follows the intensity). Same hides as the caches; hyperparameters refitted on sqrt data.
Decision: adopt for STEM if fuse_sqrt beats fuse on CRPS (CI < 0) without worse CalErr.
"""
import dataclasses
import os
import numpy as np
import harness as H
import common as C
from kalman import KalmanRows
from e12_router import fuse


def tsample(s):
    v = ~s.mask
    t = np.sqrt(np.clip(s.image, 0, None))
    c, sc = float(np.median(t[v])), float(t[v].std()) or 1.0
    return dataclasses.replace(s, image=t, center=c, scale=sc)


def back(s, st, mu_t, sd_t):
    """normalised sqrt-space mean/std -> normalised original-space mean/std."""
    m = mu_t * st.scale + st.center
    sd = sd_t * st.scale
    ex = m ** 2 + sd ** 2
    vx = 4 * m ** 2 * sd ** 2 + 2 * sd ** 4
    return (ex - s.center) / s.scale, np.sqrt(vx) / s.scale


if __name__ == "__main__":
    gp = H.GP()
    km = KalmanRows(gp, device="cuda")
    recs = {"gp_sqrt": [], "kalman_sqrt": []}
    for s, d, h in H.hides("stem", 2):
        st = tsample(s)
        zt = np.nan_to_num(st.z)
        ctx = ~s.mask & ~h
        z = np.nan_to_num(s.z)
        for name, pred in (("gp_sqrt", gp), ("kalman_sqrt", km)):
            mu_t, sd_t = pred(st, zt, ctx, h)
            mu, sd = back(s, st, mu_t, sd_t)
            recs[name].append(dict(id=s.id, kind=s.kind, draw=d, y=z[h], mu=mu[h], sd=np.maximum(sd[h], 1e-9), R=s.vis_range_z))
    for n, r in recs.items():
        H.save(r, os.path.join(H.CACHE, n, "stem_d2_s0.npz"))
    L = lambda m: H.load(os.path.join(H.CACHE, m, "stem_d2_s0.npz"))
    cal = lambda r: H.calibrate(r, "image_xdraw")
    pairs = [("gp", "gp_sqrt", L("gp"), recs["gp_sqrt"]), ("kalman", "kalman_sqrt", L("kalman"), recs["kalman_sqrt"]),
             ("fuse", "fuse_sqrt", fuse(L("gp"), L("kalman")), fuse(recs["gp_sqrt"], recs["kalman_sqrt"]))]
    lines = []
    for a, b, ra, rb in pairs:
        r, pk = H.compare(cal(ra), cal(rb))
        lines.append(f"\n#### STEM {b} vs {a} (both self-calibrated)\n\n" + H.fmt_compare(r, a, b)
                     + "\n\nper kind ΔNRMSE/ΔCRPS: " + str({k: (round(v['nrmse'], 4), round(v['crps'], 4)) for k, v in pk.items()}))
    txt = "\n".join(lines)
    print(txt)
    open(os.path.join(H.LOG_DIR, "e32_stem_sqrt.md"), "w").write(txt)
