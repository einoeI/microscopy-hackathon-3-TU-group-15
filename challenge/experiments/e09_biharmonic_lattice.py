"""
E9a (P0): biharmonic inpainting baseline (skimage), std = s0 * sqrt(1 + distance to data).
E9b (P3/G): STEM unit-cell averaging: lattice vectors from the masked autocorrelation; a missing
            pixel = mean of its visible copies p + i*a + j*b (|i|,|j| <= 3); std = spread of copies
            (+ the GP where fewer than 4 copies are visible).
Both compared paired with the cached GP baseline on the same hides (per-kind LOO std calibration).
"""
import json
import os

import numpy as np
from scipy import ndimage
from skimage.restoration import inpaint_biharmonic

import harness as H  # noqa: puts challenge/ on the path
import common as C


def roughness(z, ctx):
    zz = np.where(ctx, z, np.nan)
    d = np.concatenate([np.diff(zz, axis=0).ravel(), np.diff(zz, axis=1).ravel()])
    return np.nanstd(d) / np.sqrt(2)


def biharmonic(s, z, ctx, tgt):
    unk = ~ctx
    mu = inpaint_biharmonic(np.where(unk, 0.0, z), unk, split_into_regions=True)
    sd = roughness(z, ctx) * np.sqrt(1 + ndimage.distance_transform_edt(unk))
    return mu, sd


def lattice_vectors(z, ctx, rmin=2.5, rmax=40):
    """Two shortest non-collinear peaks of the masked autocorrelation."""
    v = ctx.astype(float)
    x = np.where(ctx, z - z[ctx].mean(), 0.0)
    F, Fv = np.fft.fft2(x), np.fft.fft2(v)
    ac = np.real(np.fft.ifft2(F * np.conj(F))) / np.maximum(np.real(np.fft.ifft2(Fv * np.conj(Fv))), 1)
    ac = np.fft.fftshift(ac) / ac[0, 0]
    H_, W_ = ac.shape
    cy, cx = H_ // 2, W_ // 2
    yy, xx = np.mgrid[:H_, :W_]
    r = np.hypot(yy - cy, xx - cx)
    loc = (ac == ndimage.maximum_filter(ac, 5)) & (r > rmin) & (r < rmax) & (yy >= cy)
    pk = np.argwhere(loc)
    if len(pk) < 2:
        return None, 0.0
    vals = ac[pk[:, 0], pk[:, 1]]
    order = np.argsort(-vals)[:12]
    cand = [(pk[i] - [cy, cx], vals[i]) for i in order if vals[i] > 0.08]
    if len(cand) < 2:
        return None, 0.0
    cand.sort(key=lambda t: np.hypot(*t[0]))
    a = cand[0][0]
    for b, vb in cand[1:]:
        cosang = abs(a @ b) / (np.hypot(*a) * np.hypot(*b))
        if cosang < 0.9:
            return (a.astype(float), b.astype(float)), float(min(cand[0][1], vb))
    return None, 0.0


class Lattice:
    def __init__(self, fallback, n=3, min_copies=4, min_strength=0.08):
        self.fb, self.n, self.minc, self.mins = fallback, n, min_copies, min_strength
        self.log = {}

    def __call__(self, s, z, ctx, tgt):
        mu_f, sd_f = self.fb(s, z, ctx, tgt)
        vec, strength = lattice_vectors(z, ctx)
        self.log[s.id] = (None if vec is None else [vec[0].tolist(), vec[1].tolist()], strength)
        if vec is None or strength < self.mins:
            return mu_f, sd_f
        a, b = vec
        H_, W_ = z.shape
        ty, tx = np.nonzero(tgt)
        vals, ok = [], []
        for i in range(-self.n, self.n + 1):
            for j in range(-self.n, self.n + 1):
                if i == 0 and j == 0:
                    continue
                y = np.rint(ty + i * a[0] + j * b[0]).astype(int)
                x = np.rint(tx + i * a[1] + j * b[1]).astype(int)
                inb = (y >= 0) & (y < H_) & (x >= 0) & (x < W_)
                yc, xc = np.clip(y, 0, H_ - 1), np.clip(x, 0, W_ - 1)
                good = inb & ctx[yc, xc]
                vals.append(np.where(good, z[yc, xc], 0.0))
                ok.append(good)
        vals, ok = np.array(vals), np.array(ok)
        n = ok.sum(0)
        m = vals.sum(0) / np.maximum(n, 1)
        var = ((vals - m) ** 2 * ok).sum(0) / np.maximum(n - 1, 1)
        use = n >= self.minc
        mu, sd = mu_f.copy(), sd_f.copy()
        mu[ty[use], tx[use]] = m[use]
        sd[ty[use], tx[use]] = np.sqrt(var[use] * (1 + 1 / n[use]))   # predictive: copy spread + mean error
        return mu, sd


def report(name, base, new, datasets):
    lines, out = [], {}
    for ds in datasets + (["ALL"] if len(datasets) > 1 else []):
        sel = None if ds == "ALL" else [ds]
        a, b = H.calibrate(H.concat(base, sel), "kind_loo"), H.calibrate(H.concat(new, sel), "kind_loo")
        res, pk = H.compare(a, b)
        out[ds] = {"overall": res, "per_kind": pk}
        lines += [f"\n#### {name}: {ds}\n", H.fmt_compare(res, "gp", name),
                  f"\nper kind Δnrmse ({name} - gp): " + ", ".join(f"{k} {v['nrmse']:+.4f}" for k, v in pk.items())]
    return out, "\n".join(lines)


if __name__ == "__main__":
    gp = H.GP()
    base = H.run("gp", gp, C.DATASETS, n_draws=2)
    bh = H.run("biharmonic", biharmonic, C.DATASETS, n_draws=2)
    o1, t1 = report("biharmonic", base, bh, C.DATASETS)
    lat = Lattice(gp)
    lt = H.run("lattice", lat, ["stem"], n_draws=2, force=True)
    o2, t2 = report("lattice", {"stem": base["stem"]}, lt, ["stem"])
    t2 += "\n\nlattice vectors / strength per image: " + json.dumps(
        {k: (v[0], round(v[1], 2)) for k, v in lat.log.items()})
    print(t1 + "\n" + t2)
    json.dump({"biharmonic": o1, "lattice": o2, "lattice_vectors": lat.log},
              open(os.path.join(H.LOG_DIR, "e09_biharmonic_lattice.json"), "w"), indent=1)
    open(os.path.join(H.LOG_DIR, "e09_biharmonic_lattice.md"), "w").write(t1 + "\n" + t2)
