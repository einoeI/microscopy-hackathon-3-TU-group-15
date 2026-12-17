"""
E36 (proposal 1): data-dependent uncertainty.  sigma = alpha * sigma_fused * (1 + gamma * a(x, y))
The GP/Kalman posterior std depends only on mask geometry. a(x, y) = local activity of the OBSERVED context around
each hidden pixel: std of the context pixels in a 9x9 window (normalised by its median over the image's context;
missing window pixels ignored; empty windows -> nearest available value via a wider window).
Per image: gamma in {0, .25, .5, 1, 2} chosen on the OTHER hide draw by CRPS, alpha refitted for that gamma
(image_xdraw protocol, as E1). gamma = 0 reproduces final_v2. Also a per-dataset gamma (chosen on the other images).
Decision: adopt if UncErr r rises and CRPS / CalErr do not get worse (CI).
"""
import os
from multiprocessing import Pool
import numpy as np
from scipy.ndimage import uniform_filter
import harness as H
import common as C
from e12_router import fuse

GAMMAS = (0.0, 0.25, 0.5, 1.0, 2.0)


def activity(z, ctx):
    out = None
    for w in (9, 21, 61):
        n = uniform_filter(ctx.astype(float), w)
        m1 = uniform_filter(np.where(ctx, z, 0), w) / np.maximum(n, 1e-9)
        m2 = uniform_filter(np.where(ctx, z * z, 0), w) / np.maximum(n, 1e-9)
        s = np.sqrt(np.clip(m2 - m1 ** 2, 0, None))
        ok = n * w * w >= 10
        out = np.where(ok, s, np.nan) if out is None else np.where(np.isnan(out) & ok, s, out)
    out = np.where(np.isnan(out), np.nanmedian(out), out)
    return out / max(np.median(out[ctx]), 1e-12)


def one(ds):
    g = H.load(os.path.join(H.CACHE, "gp", f"{ds}_d2_s0.npz"))
    k = H.load(os.path.join(H.CACHE, "kalman", f"{ds}_d2_s0.npz"))
    f = fuse(g, k)
    hides = H.hides(ds, 2)
    assert len(hides) == len(f)
    for r, (s, d, h) in zip(f, hides):
        assert r["id"] == s.id and r["draw"] == d
        z = np.nan_to_num(s.z)
        r["a"] = activity(z, ~s.mask & ~h)[h]
    return ds, f


def crps_g(y, mu, sd):
    from scipy.stats import norm
    w = (y - mu) / sd
    return float(np.mean(sd * (w * (2 * norm.cdf(w) - 1) + 2 * norm.pdf(w) - 1 / np.sqrt(np.pi))))


def apply(recs, mode):
    """mode 'image': gamma per image from its other draw; 'dataset': gamma per dataset from the other images."""
    out = []
    by = {}
    for r in recs:
        by.setdefault(r["id"], []).append(r)

    def fit(cal, gamma):
        zs = np.concatenate([np.abs(q["y"] - q["mu"]) / (q["sd"] * (1 + gamma * q["a"])) for q in cal])
        if zs.size > 8000:
            zs = np.random.default_rng(0).choice(zs, 8000, replace=False)
        return C.fit_std_scale(zs)

    def score(cal, gamma):
        a = fit(cal, gamma)
        return np.mean([crps_g(q["y"][:4000], q["mu"][:4000], a * q["sd"][:4000] * (1 + gamma * q["a"][:4000])) / q["R"] for q in cal])

    for r in recs:
        own = [q for q in by[r["id"]] if q["draw"] != r["draw"] and not np.array_equal(q["y"], r["y"])] or \
              [q for q in recs if q["id"] != r["id"] and q["kind"] == r["kind"]] or by[r["id"]]
        if mode == "none":
            gamma = 0.0
        elif mode == "image":
            gamma = min(GAMMAS, key=lambda gm: score(own, gm))
        else:
            others = [q for q in recs if q["id"] != r["id"]]
            gamma = min(GAMMAS, key=lambda gm: score(others, gm))
        a = fit(own, gamma)
        out.append(r | {"sd": a * r["sd"] * (1 + gamma * r["a"]), "gamma": gamma})
    return out


def arms(ds_recs):
    ds, f = ds_recs
    return ds, {m: apply(f, m) for m in ("none", "image")}


if __name__ == "__main__":
    with Pool(5) as p:
        F = p.map(one, C.DATASETS)
    with Pool(5) as p:
        R = dict(p.map(arms, F))
    lines = []
    allr = {m: sum((R[ds][m] for ds in C.DATASETS), []) for m in ("none", "image")}
    for m in ("image",):
        r = H.compare(allr["none"], allr[m])[0]
        lines.append(f"\n#### gamma per {m} vs final_v2 (gamma = 0), all datasets\n\n" + H.fmt_compare(r, "final_v2", f"γ/{m}"))
        g = [q["gamma"] for q in allr[m]]
        lines.append(f"\nchosen gamma: " + str({x: g.count(x) for x in GAMMAS}))
        for ds in C.DATASETS:
            rr = H.compare(R[ds]["none"], R[ds][m], metrics=("crps", "calib_error", "unc_err_corr"))[0]
            lines.append(f"- {ds}: " + ", ".join(f"Δ{k} {v[2]:+.4f} [{v[3]:+.4f}, {v[4]:+.4f}]" for k, v in rr.items()))
    txt = "\n".join(lines)
    print(txt)
    open(os.path.join(H.LOG_DIR, "e36_activity_std.md"), "w").write(txt)
