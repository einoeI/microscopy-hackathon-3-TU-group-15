#!/usr/bin/env python3
"""Single quilted realisations (before averaging) against the truth on selection cutoff cases.

  python janbase_queue/quilt_samples.py --images IDS --out DIR [--max-cases N] [--figures 6]

Re-quilts the target band of each cutoff case exactly as harness.get_quilt does (same inputs, seed 0,
QUILT_N realisations) but keeps every realisation. Checks that the stored ensemble mean is reproduced, then
writes per case and per sample (all in data-range units, holdout pixels of the band only):
  samples.csv   nrmse of the sample, nrmse of the quilt mean and of v3.1, Rq / Rdq (row-slope rms) /
                p95-p5 of the sample over truth, log-PSD distance to the truth band (dB, along rows),
                boundary step (first held-out row minus last visible row, rms) over the truth's step,
                level drift (mean of sample - truth in the deepest third)
  cases.csv     per case: ensemble CRPS (empirical, fair) vs v3.1 Gaussian CRPS, best-sample nrmse (oracle),
                share of truth pixels inside the ensemble 5-95 % range, rank histogram of the truth (5 bins)
  figures/      truth band, v3.1 mean, quilt mean and three single samples for a few cases
Selection images only.
"""
import argparse
import csv
import json
import sys
from pathlib import Path

import numpy as np
from scipy.stats import norm

sys.path.insert(0, str(Path(__file__).resolve().parent))
import harness as Hn  # noqa: E402


def rough(b):
    """b (..., rows, W) -> Rq, Rdq (slope along the fast axis), p95-p5 over the trailing two axes."""
    c = b - b.mean(axis=(-2, -1), keepdims=True)
    rq = np.sqrt(np.mean(c ** 2, axis=(-2, -1)))
    rdq = np.sqrt(np.mean(np.diff(b, axis=-1) ** 2, axis=(-2, -1)))
    p = np.percentile(b.reshape(*b.shape[:-2], -1), [95, 5], axis=-1)
    return rq, rdq, p[0] - p[1]


def logpsd(b):
    f = np.abs(np.fft.rfft(b - b.mean(-1, keepdims=True), axis=-1)) ** 2
    return 10 * np.log10(f.mean(-2)[..., 1:] + 1e-12)


def ens_crps(samples, y):
    """Fair empirical CRPS per pixel: E|X-y| - 1/2 E|X-X'| with the unbiased pair term. samples (n, m), y (m,)."""
    n = samples.shape[0]
    t1 = np.mean(np.abs(samples - y[None]), 0)
    s = np.sort(samples, 0)
    i = np.arange(1, n + 1)[:, None]
    t2 = 2 * np.sum((2 * i - n - 1) * s, 0) / (n * (n - 1))      # E|X-X'| without self pairs
    return t1 - 0.5 * t2


def gauss_crps(e, s):
    w = e / s
    return s * (w * (2 * norm.cdf(w) - 1) + 2 * norm.pdf(w) - 1 / np.sqrt(np.pi))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--images", required=True)
    ap.add_argument("--out", required=True)
    ap.add_argument("--max-cases", type=int, default=0)
    ap.add_argument("--figures", type=int, default=6)
    a = ap.parse_args()
    ids = [s.strip() for s in open(a.images) if s.strip()]
    cfg = json.loads((Path(__file__).resolve().parent / "base.json").read_text())
    cases = [c for c in Hn.load_cases(ids) if c.mask_kind == "cutoff"]
    if a.max_cases:
        rng = np.random.default_rng(0)
        cases = [cases[i] for i in sorted(rng.choice(len(cases), min(a.max_cases, len(cases)), replace=False))]
    out = Path(a.out); (out / "figures").mkdir(parents=True, exist_ok=True)
    srows, crows, nfig = [], [], 0
    for k, c in enumerate(cases):
        P = Hn.get_parts(c, cfg)
        mask = P["mask"].astype(bool)
        z = P["z"].astype(np.float64)
        H, W = mask.shape
        r0 = Hn.K.cutoff_row(mask)
        if r0 < 24:
            continue
        hp = Hn.K.fit_hyper(z, ~mask, np.random.default_rng(0), Hn.K.DEV)
        zf = np.where(mask, P["t_mu"], z)
        S = Hn.QM.quilt(zf, r0, H, P["t_mu"], np.maximum(P["t_sd"], 1e-6), hp.sn2, n=Hn.QUILT_N, seed=0,
                        device=str(Hn.K.DEV), feather=float(P["ly"]))           # (n, H - r0, W)
        Q = Hn.get_quilt(c, P)
        repro = float(np.nanmax(np.abs(S.mean(0) - Q["t_qmu"][r0:])))
        sd_n = Hn.calibrate(P, c, cfg)[0]
        dr = float(np.ptp(c.truth[~np.isnan(c.truth)])) or 1.0
        sc, ce = float(P["scale"]), float(P["center"])
        to = lambda m: (m * sc + ce) / dr  # noqa: E731
        t = c.truth / dr
        hrows = np.nonzero(c.holdout.any(1))[0]
        a0, a1 = max(int(hrows.min()), r0), int(hrows.max()) + 1          # held-out rows inside the band
        if a1 - a0 < 3:
            continue
        hb = c.holdout[a0:a1] & np.isfinite(c.truth[a0:a1])
        tb = t[a0:a1]
        sb = to(S[:, a0 - r0:a1 - r0])                                    # (n, rows, W)
        vb = to(P["t_mu"][a0:a1]); qb = sb.mean(0); sdb = sd_n[a0:a1] * sc / dr
        full = hb.all()                                                    # band fully held out: texture stats valid
        nr = lambda m: float(np.sqrt(np.mean((m - tb)[hb] ** 2)))  # noqa: E731
        tq, tdq, tp = rough(np.where(hb, tb, np.nanmean(tb)))
        last_vis = t[a0 - 1]
        tstep = float(np.sqrt(np.nanmean((tb[0] - last_vis) ** 2)))
        tpsd = logpsd(np.where(hb, tb, np.nanmean(tb)))
        deep = slice(2 * (a1 - a0) // 3, None)
        n_v31, n_q = nr(vb), nr(qb)
        for j in range(sb.shape[0]):
            s = sb[j]
            rq, rdq, pp = rough(s)
            srows.append(dict(case_id=c.case_id, dataset=c.dataset, sample=j, rows=a1 - a0, band_fully_held_out=full,
                              nrmse_sample=nr(s), nrmse_quilt_mean=n_q, nrmse_v31=n_v31,
                              rq_ratio=float(rq / tq) if tq > 0 else np.nan, rdq_ratio=float(rdq / tdq) if tdq > 0 else np.nan,
                              p95p5_ratio=float(pp / tp) if tp > 0 else np.nan,
                              psd_dist_db=float(np.sqrt(np.mean((logpsd(s) - tpsd) ** 2))),
                              psd_dist_db_v31=float(np.sqrt(np.mean((logpsd(vb) - tpsd) ** 2))),
                              step_ratio=float(np.sqrt(np.mean((s[0] - last_vis) ** 2)) / tstep) if tstep > 0 else np.nan,
                              drift_deep=float(np.mean((s - tb)[deep][hb[deep]]))))
        y = tb[hb]; X = sb[:, hb]
        rank = (X < y[None]).sum(0)                                        # 0..n
        hist = np.histogram(rank, bins=5, range=(0, sb.shape[0] + 1))[0] / rank.size
        lo, hi = np.percentile(X, [5, 95], axis=0)
        crows.append(dict(case_id=c.case_id, dataset=c.dataset, rows=a1 - a0, repro_maxdiff=repro,
                          nrmse_v31=n_v31, nrmse_quilt_mean=n_q,
                          nrmse_best_sample=min(r["nrmse_sample"] for r in srows[-sb.shape[0]:]),
                          nrmse_median_sample=float(np.median([r["nrmse_sample"] for r in srows[-sb.shape[0]:]])),
                          crps_ensemble=float(np.mean(ens_crps(X, y))),
                          crps_v31_gauss=float(np.mean(gauss_crps(vb[hb] - y, np.maximum(sdb[hb], 1e-9)))),
                          cover_5_95=float(np.mean((y >= lo) & (y <= hi))),
                          **{f"rank_bin{i}": float(h) for i, h in enumerate(hist)}))
        print(f"{k + 1}/{len(cases)} {c.case_id}: v31 {n_v31:.4f} quilt mean {n_q:.4f} sample median "
              f"{crows[-1]['nrmse_median_sample']:.4f} crps ens {crows[-1]['crps_ensemble']:.4f} v31 "
              f"{crows[-1]['crps_v31_gauss']:.4f} repro {repro:.1e}", flush=True)
        if nfig < a.figures and full:
            import matplotlib
            matplotlib.use("Agg")
            import matplotlib.pyplot as plt
            lo_, hi_ = np.nanpercentile(tb, [1, 99])
            panels = [("truth", tb), ("v3.1 mean", vb), ("quilt mean", qb)] + [(f"sample {j}", sb[j]) for j in (0, 1, 2)]
            fig, ax = plt.subplots(len(panels), 1, figsize=(10, 1.1 * len(panels) * max(1, (a1 - a0) / 60)))
            for axi, (tt, im) in zip(ax, panels):
                axi.imshow(im, cmap="viridis", vmin=lo_, vmax=hi_, aspect="auto", interpolation="nearest")
                axi.set_ylabel(tt, rotation=0, ha="right", fontsize=9); axi.set_xticks([]); axi.set_yticks([])
            fig.suptitle(f"{c.case_id}: held-out band rows {a0}-{a1 - 1}", fontsize=10)
            fig.tight_layout()
            fig.savefig(out / "figures" / (c.case_id.replace("/", "__") + ".png"), dpi=80)
            plt.close(fig); nfig += 1
    for name, rows in (("samples.csv", srows), ("cases.csv", crows)):
        with open(out / name, "w", newline="") as fh:
            w = csv.DictWriter(fh, list(rows[0])); w.writeheader(); w.writerows(rows)
    print(f"{len(crows)} cases, {len(srows)} samples -> {out}")


if __name__ == "__main__":
    main()
