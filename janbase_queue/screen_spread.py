#!/usr/bin/env python3
"""Screen two self-calibration extensions on cached model parts (selection images only, no GPU):

  beta   sd' = alpha * sd * (sd / median(sd))^(beta - 1) * (1 + gamma * a); beta chosen on the hides by the
         v3.1 coverage objective (mean |coverage - level| at 0.5/0.8/0.9/0.95), alpha refitted per beta
  stemg  allow the activity factor gamma on STEM (v3.1 forces gamma = 0 there)

For every case: fit on the six hides exactly like v3.1 (choose_gamma, fit_scale), score on the target
holdout against truth. Prints per dataset the mean per-case calib_error, crps, cov90 and unc_err_corr for
v3.1 and each variant, and the paired difference with a bootstrap CI over images.

  python janbase_queue/screen_spread.py --images IDS [--max-cases N]
"""
import argparse
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
import harness as Hn  # noqa: E402

K = Hn.K
BETAS = (0.75, 1.0, 1.25, 1.5, 2.0)
LEV = np.array([0.5, 0.8, 0.9, 0.95])
Q = np.array([0.674490, 1.281552, 1.644854, 1.959964])


def calerr(e, s):
    return float(np.mean(np.abs((np.abs(e)[:, None] <= Q[None] * s[:, None]).mean(0) - LEV)))


def spread(sd, med, beta):
    return sd * (sd / med) ** (beta - 1)


def fit(recs, stem, betas, gammas, med):
    best = None
    for b in betas:
        r2 = [dict(q, sd=np.maximum(spread(q["sd"], med, b), 1e-9)) for q in recs]
        g = 0.0 if gammas == (0.0,) else min(gammas, key=lambda gg: _score(r2, gg))
        a = K.fit_scale(r2, g)
        ce = calerr(np.concatenate([q["y"] - q["mu"] for q in r2]),
                    np.concatenate([a * q["sd"] * (1 + g * q["a"]) for q in r2]))
        if best is None or ce < best[0] - 1e-12:
            best = (ce, b, g, a)
    return best[1:]


def _score(recs, g):
    a = K.fit_scale(recs, g)
    return np.mean([K.crps(q["y"][:4000], q["mu"][:4000], a * q["sd"][:4000] * (1 + g * q["a"][:4000])) for q in recs])


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--images", required=True)
    ap.add_argument("--max-cases", type=int, default=0)
    a = ap.parse_args()
    ids = [s.strip() for s in open(a.images) if s.strip()]
    cfg = json.loads((Path(__file__).resolve().parent / "base.json").read_text())
    cases = Hn.load_cases(ids)
    if a.max_cases:
        cases = cases[:a.max_cases]
    rows = []
    for i, c in enumerate(cases):
        P = Hn.get_parts(c, cfg)
        mask = P["mask"].astype(bool); z = P["z"].astype(np.float64)
        stem = c.dataset == "stem"
        recs = Hn.hide_records(P, c, False)
        if not recs:
            continue
        act_t = K.activity(z, ~mask)
        sd_t = np.maximum(P["t_sd"], 1e-9)
        med = float(np.median(np.concatenate([q["sd"] for q in recs])))
        h = c.holdout & np.isfinite(c.truth)
        dr = float(np.ptp(c.truth[~np.isnan(c.truth)])) or 1.0
        sc, ce = float(P["scale"]), float(P["center"])
        e = ((P["t_mu"] * sc + ce) - c.truth)[h] / dr
        out = {}
        variants = {"v31": ((1.0,), (0.0,) if stem else K.GAMMAS), "beta": (BETAS, (0.0,) if stem else K.GAMMAS)}
        if stem:
            ctxs = []
            for q, j in zip(recs, range(len(recs))):
                idx = P[f"h{j}_idx"]; hm = np.zeros(mask.size, bool); hm[idx] = True
                q["a_real"] = K.activity(z, ~mask & ~hm.reshape(mask.shape)).ravel()[idx]
            recs_g = [dict(q, a=q["a_real"]) for q in recs]
            variants["stemg"] = ((1.0,), K.GAMMAS)
            variants["stemg_beta"] = (BETAS, K.GAMMAS)
        for name, (betas, gammas) in variants.items():
            rr = recs_g if (stem and name.startswith("stemg")) else recs
            b, g, al = fit(rr, stem, betas, gammas, med)
            sd = al * spread(sd_t, med, b) * (1 + g * act_t)
            s = (sd * sc)[h] / dr
            out[name] = dict(calib_error=calerr(e, s), crps=float(np.mean(Hn.CE.gaussian_crps(e, s))),
                             cov90=float(np.mean(np.abs(e) <= Q[2] * s)),
                             uec=float(np.corrcoef(np.abs(e), s)[0, 1]) if s.std() > 0 else 0.0, beta=b, gamma=g)
        rows.append(dict(case=c.case_id, image=c.image_id, dataset=c.dataset, kind=c.mask_kind, **{
            f"{n}_{k}": v for n, d in out.items() for k, v in d.items()}))
        if (i + 1) % 50 == 0:
            print(f"{i + 1}/{len(cases)}", flush=True)
    import pandas as pd
    d = pd.DataFrame(rows)
    d.to_csv(Path(a.images).with_name("screen_spread_rows.csv"), index=False)
    rng = np.random.default_rng(0)
    for var in ["beta", "stemg", "stemg_beta"]:
        for ds in ["all"] + sorted(d.dataset.unique()):
            s = d if ds == "all" else d[d.dataset == ds]
            if f"{var}_crps" not in s or s[f"{var}_crps"].isna().all():
                continue
            s = s.dropna(subset=[f"{var}_crps"])
            line = [f"{var:10s} {ds:14s} n={len(s):3d}"]
            for m in ("calib_error", "crps", "cov90", "uec"):
                diff = (s[f"{var}_{m}"] - s[f"v31_{m}"]).groupby(s.image).mean()
                bs = [diff.sample(len(diff), replace=True, random_state=int(rng.integers(1e9))).mean() for _ in range(1000)]
                line.append(f"{m} {s[f'v31_{m}'].mean():.4f}->{s[f'{var}_{m}'].mean():.4f} "
                            f"[{np.percentile(bs, 2.5):+.4f},{np.percentile(bs, 97.5):+.4f}]")
            print("  ".join(line))
    for var in ["beta", "stemg_beta"]:
        if f"{var}_beta" in d:
            print(var, "chosen beta:", d[f"{var}_beta"].value_counts().to_dict())


if __name__ == "__main__":
    main()
