#!/usr/bin/env python3
"""
fake_harness.py - a stand-in for your offline harness, for dry-running the queue.

It writes the CSV contract that adaptive_queue.py expects, from simulated errors
whose behaviour depends on the config switches (built-in "truths": C1 helps
everywhere, C2 helps lakes on AFM height only, C3 sharpens the std ranking,
C4 does nothing, C5 helps coverage but the 2-expert mixture is too slow,
C7 helps AFM-height cutoff). Real pixels are never touched.

  python fake_harness.py --config cfg.json --images ids.txt --out rows.csv
"""
import argparse
import csv
import hashlib
import json

import numpy as np
from scipy import stats

LEVELS = (0.5, 0.8, 0.9, 0.95)
KINDS = {"dropped_pixels": (0.6, 0.95, 1500), "random_lines": (0.6, 0.95, 1200), "scan_lines": (0.75, 0.95, 1200),
         "blobs": (0.9, 0.92, 600), "lakes": (1.1, 0.80, 900), "cutoff": (1.8, 0.90, 3000)}


def seed_of(*parts):
    return int(hashlib.sha1("|".join(map(str, parts)).encode()).hexdigest()[:12], 16)


def g(cfg, dotted, default=None):
    cur = cfg
    for p in dotted.split("."):
        if not isinstance(cur, dict) or p not in cur:
            return default
        cur = cur[p]
    return cur


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--config")
    ap.add_argument("--images")
    ap.add_argument("--out")
    a = ap.parse_args()
    cfg = json.load(open(a.config))
    ids = [l.strip() for l in open(a.images) if l.strip()]

    obj = g(cfg, "selfcal.objective", "coverage")
    weighting = g(cfg, "selfcal.weighting")
    sigma_model = g(cfg, "selfcal.sigma_model")
    feats = g(cfg, "selfcal.features", [])
    mix = g(cfg, "fit.hyper_mixture", 0)
    mix_experts = g(cfg, "fit.mixture_experts", [])
    reversion = g(cfg, "kalman.reversion")
    shrink = g(cfg, "selfcal.alpha_shrink")

    rows = []
    for img in ids:
        ds = img.rsplit("_", 1)[0]
        s_img = np.exp(np.random.default_rng(seed_of(img)).normal(0, 0.3))
        rng_img = np.random.default_rng(seed_of(img, "cal"))
        for kind, (scale, k, n) in KINDS.items():
            for draw in range(2):
                r = np.random.default_rng(seed_of(img, kind, draw))
                h = np.exp(r.normal(0, 0.4, n))          # hidden local difficulty
                eps = r.normal(0, 1, n)
                s_true = s_img * scale * h
                e = s_true * eps
                if reversion == "column_shrunk" and ds == "afm_height" and kind == "cutoff":
                    e = e * 0.88
                kk = k
                if obj == "crps_cal":
                    kk = kk + (1 - kk) * 0.5
                if weighting and kind == "lakes":
                    kk = kk + (1 - kk) * (0.7 if ds == "afm_height" else 0.1)
                rho = 0.35
                if sigma_model == "hetero":
                    rho = 0.60 if "loo" in feats else 0.45
                if mix and kind in ("lakes", "cutoff"):
                    kk = kk * 1.06
                cal_sd = 0.05 if kind != "cutoff" else (0.08 if shrink else 0.15)
                img_noise = np.exp(rng_img.normal(0, cal_sd))
                sigma = s_img * scale * kk * h ** rho * np.exp(-0.5 * (rho * 0.4) ** 2 + 0.5 * 0.4 ** 2 * 0) * img_noise
                sigma = sigma * np.exp(0.5 * 0.4 ** 2 * (1 - rho ** 2) * 0)  # keep scale comparable
                ae = np.abs(e)
                crps = sigma * ((e / sigma) * (2 * stats.norm.cdf(e / sigma) - 1)
                                + 2 * stats.norm.pdf(e / sigma) - 1 / np.sqrt(np.pi))
                row = {"image_id": img, "dataset": ds, "mask_kind": kind, "n": n,
                       "sse": float(np.sum(e ** 2)), "sum_crps": float(np.sum(crps)),
                       "s_sig": float(sigma.sum()), "s_abs": float(ae.sum()), "s_sig2": float(np.sum(sigma ** 2)),
                       "s_abs2": float(np.sum(ae ** 2)), "s_sig_abs": float(np.sum(sigma * ae))}
                for lv in LEVELS:
                    q = stats.norm.ppf(0.5 + lv / 2)
                    row[f"in_{int(round(lv * 100))}"] = int(np.sum(ae <= q * sigma))
                row["nrmse"] = float(np.sqrt(np.mean(e ** 2)) / (8 * s_img))
                row["ssim"] = float(0.85 - 0.1 * scale)
                row["pearson"] = float(0.95 - 0.3 * scale + (0.02 if reversion and ds == "afm_height" and kind == "cutoff" else 0))
                rt = 15.0
                if mix:
                    rt *= 2.2 if "gp" in mix_experts else 1.3
                row["runtime_s"] = rt
                row["spearman"] = float(stats.spearmanr(sigma, ae)[0])
                rows.append(row)
    with open(a.out, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


if __name__ == "__main__":
    main()
