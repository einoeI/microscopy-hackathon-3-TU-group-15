"""
E6: cutoff extrapolation = GP + depth-dependent pull toward column means of the last rows.

Pseudo-cutoff band on every image (77 rows ending at the cutoff row, or at row 256), context =
visible rows above the band only (as in a real cutoff). Per pixel at depth d below the last row:
    mu  = gp_mu + a_bin(d) * (colmean_k - gp_mu)
    sd  = gp_sd * s_bin(d)
a and s fitted per dataset and depth bin, leave-one-image-out (all draws/bands of the image out).
Scored: NRMSE / CRPS / coverage on the band, real cutoff images reported separately.
"""
import json
import os

import numpy as np

import harness as H  # noqa: puts challenge/ on the path
import common as C

DEPTH = 77
BINS = [0, 4, 10, 20, 40, 78]
KS = [4, 16]
gp = H.GP()


def bands(ds):
    out = []
    for s in H.samples(ds):
        c = C.cutoff_row(s.mask)
        top = c - DEPTH
        if top < 60:
            continue
        z = np.nan_to_num(s.z)
        ctx = ~s.mask.copy()
        ctx[top:] = False
        tgt = np.zeros_like(ctx)
        tgt[top:c] = ~s.mask[top:c]
        if tgt.sum() < 500:
            continue
        mu, sd = gp(s, z, ctx, tgt)
        rr, cc = np.nonzero(tgt)
        feats = {}
        for k in KS:
            blk = np.where(ctx[top - k:top], z[top - k:top], np.nan)
            cm = np.nanmean(blk, 0)
            cm = np.where(np.isfinite(cm), cm, np.nanmean(np.where(ctx, z, np.nan)))
            feats[k] = cm[cc]
        out.append(dict(id=s.id, kind=s.kind, real=s.kind == "cutoff", y=z[rr, cc], gp=mu[rr, cc],
                        sd=np.maximum(sd[rr, cc], 1e-6), d=rr - top, cm=feats, R=s.vis_range_z))
    return out


def fit(train, k):
    a, s = [], []
    for lo, hi in zip(BINS[:-1], BINS[1:]):
        x = np.concatenate([(b["cm"][k] - b["gp"])[(b["d"] >= lo) & (b["d"] < hi)] for b in train])
        r = np.concatenate([(b["y"] - b["gp"])[(b["d"] >= lo) & (b["d"] < hi)] for b in train])
        ai = float(np.clip((x @ r) / max(x @ x, 1e-9), 0, 1))
        a.append(ai)
        e = []
        for b in train:
            m = (b["d"] >= lo) & (b["d"] < hi)
            e.append(np.abs(b["y"] - b["gp"] - ai * (b["cm"][k] - b["gp"]))[m] / b["sd"][m])
        e = np.concatenate(e)
        s.append(C.fit_std_scale(e))
    return np.array(a), np.array(s)


def apply(b, k, a, s):
    i = np.clip(np.searchsorted(BINS, b["d"], side="right") - 1, 0, len(a) - 1)
    return b["gp"] + a[i] * (b["cm"][k] - b["gp"]), b["sd"] * s[i]


def gp_cal(train):
    """baseline: GP with one std scale per depth bin (same calibration freedom, no mean change)."""
    s = []
    for lo, hi in zip(BINS[:-1], BINS[1:]):
        e = np.concatenate([np.abs(b["y"] - b["gp"])[(b["d"] >= lo) & (b["d"] < hi)] /
                            b["sd"][(b["d"] >= lo) & (b["d"] < hi)] for b in train])
        s.append(C.fit_std_scale(e))
    return np.array(s)


def main():
    res, lines = {}, []
    allrows = []
    for ds in C.DATASETS:
        B = bands(ds)
        rows = []
        for j, b in enumerate(B):
            train = [x for i, x in enumerate(B) if i != j]
            sg = gp_cal(train)
            i = np.clip(np.searchsorted(BINS, b["d"], side="right") - 1, 0, len(sg) - 1)
            row = {"id": b["id"], "real": b["real"],
                   "gp": C.image_metrics(b["y"], b["gp"], b["sd"] * sg[i], b["R"])}
            for k in KS:
                a, s = fit(train, k)
                mu, sd = apply(b, k, a, s)
                row[f"col{k}"] = C.image_metrics(b["y"], mu, sd, b["R"])
            rows.append(row)
        # final fit on all bands (for the record)
        fits = {k: [v.tolist() for v in fit(B, k)] for k in KS}
        res[ds] = {"n": len(rows), "n_real": sum(r["real"] for r in rows), "fit_all": fits}
        for subset, sel in (("all bands", rows), ("real cutoff images", [r for r in rows if r["real"]])):
            if not sel:
                continue
            line = f"{ds:14s} {subset:19s} n={len(sel):2d} "
            for m in ("gp", "col4", "col16"):
                v = {k: np.mean([r[m][k] for r in sel]) for k in ("nrmse", "crps", "coverage_90", "calib_error")}
                res[ds][f"{subset}|{m}"] = v
                line += f"| {m}: nrmse {v['nrmse']:.4f} crps {v['crps']:.4f} cov90 {v['coverage_90']:.3f} "
            # paired bootstrap col4 - gp on nrmse
            for m in ("col4", "col16"):
                d = np.array([r[m]["nrmse"] - r["gp"]["nrmse"] for r in sel])
                bs = [np.mean(np.random.default_rng(i).choice(d, d.size)) for i in range(2000)]
                res[ds][f"{subset}|{m}-gp nrmse CI"] = [float(np.mean(d)), float(np.percentile(bs, 2.5)), float(np.percentile(bs, 97.5))]
                line += f"| Δ{m} {np.mean(d):+.4f} [{np.percentile(bs, 2.5):+.4f},{np.percentile(bs, 97.5):+.4f}] "
            print(line, flush=True)
            lines.append(line)
        print(f"   fitted pull a(depth) k=4: {np.round(fits[4][0], 2)}  k=16: {np.round(fits[16][0], 2)}   depth bins {BINS}")
        lines.append(f"   pull a(depth) k=4 {np.round(fits[4][0], 2).tolist()} k=16 {np.round(fits[16][0], 2).tolist()}")
        allrows += rows
    json.dump(res, open(os.path.join(H.LOG_DIR, "e06_cutoff_colgp.json"), "w"), indent=1)
    open(os.path.join(H.LOG_DIR, "e06_cutoff_colgp.txt"), "w").write("\n".join(lines))


if __name__ == "__main__":
    main()
