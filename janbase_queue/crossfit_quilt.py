#!/usr/bin/env python3
"""Cross-fitted (2-fold by image group, repeated) blend weight of the quilted mean, per dataset x depth band.
Input: pixels.pkl from explore_quilt.py. Per case and band, precomputes sum eb^2, eb.d, d^2 (exact NRMSE for
any w) and the CRPS sum on a weight grid (step 0.05, v3.1 std unchanged); weights are fitted by least squares on
the fit half, snapped to the grid, and scored on the other half (relative change in mean per-case NRMSE / CRPS)."""
import pickle
import sys
from collections import defaultdict

import numpy as np
from scipy.stats import norm

BINS = ((1, 4), (5, 8), (9, 16), (17, 32), (33, 10 ** 6))
GRID = np.round(np.arange(0, 1.0001, 0.05), 2)


def crps(e, s):
    w = e / s
    return s * (w * (2 * norm.cdf(w) - 1) + 2 * norm.pdf(w) - 1 / np.sqrt(np.pi))


def prep(c):
    b = np.searchsorted([x[1] for x in BINS], c["d"], side="left")
    d = c["eq"] - c["eb"]
    st = np.zeros((len(BINS), 4)); cr = np.zeros((len(BINS), len(GRID)))
    for i in range(len(BINS)):
        s = b == i
        if s.any():
            st[i] = [np.sum(c["eb"][s] ** 2), np.sum(c["eb"][s] * d[s]), np.sum(d[s] ** 2), s.sum()]
            cr[i] = [np.sum(crps(c["eb"][s] + w * d[s], c["sd"][s])) for w in GRID]
    return dict(dataset=c["dataset"], image=c["image"], st=st, cr=cr, n=len(c["eb"]))


def fit_w(cases, key):
    num, den = defaultdict(float), defaultdict(float)
    for c in cases:
        for i in range(len(BINS)):
            k = key(c, i); num[k] += -c["st"][i, 1]; den[k] += c["st"][i, 2]
    return {k: float(GRID[np.argmin(np.abs(GRID - np.clip(num[k] / den[k], 0, 1)))]) if den[k] > 0 else 0.0 for k in num}


def evaluate(cases, w, key):
    n0, n1, c0, c1 = [], [], [], []
    for c in cases:
        wk = np.array([w.get(key(c, i), 0.0) for i in range(len(BINS))])
        st = c["st"]
        n0.append(np.sqrt(st[:, 0].sum() / c["n"]))
        n1.append(np.sqrt((st[:, 0] + 2 * wk * st[:, 1] + wk ** 2 * st[:, 2]).sum() / c["n"]))
        gi = np.searchsorted(GRID, wk)
        c0.append(c["cr"][:, 0].sum() / c["n"]); c1.append(c["cr"][np.arange(len(BINS)), gi].sum() / c["n"])
    return np.mean(n1) / np.mean(n0) - 1, np.mean(c1) / np.mean(c0) - 1


def main():
    cases = [prep(c) for c in pickle.load(open(sys.argv[1], "rb")).values()]
    group = lambda c: c["image"].split("_")[-1] if c["dataset"] in ("afm_height", "pfm_amplitude") else c["image"]  # noqa: E731
    groups = sorted({group(c) for c in cases})
    policies = {"dataset x depth": lambda c, i: (c["dataset"], i), "dataset only": lambda c, i: c["dataset"],
                "depth only": lambda c, i: i}
    rng = np.random.default_rng(0)
    for name, key in policies.items():
        res = defaultdict(list)
        for _ in range(200):
            half = set(rng.permutation(groups)[: len(groups) // 2])
            A = [c for c in cases if group(c) in half]; B = [c for c in cases if group(c) not in half]
            for fit, test in ((A, B), (B, A)):
                w = fit_w(fit, key)
                for ds in ["all", "afm_height", "pfm_amplitude", "stem", "topography", "kpfm"]:
                    t = test if ds == "all" else [c for c in test if c["dataset"] == ds]
                    if t:
                        res[ds].append(evaluate(t, w, key))
        print(f"== {name}  (relative change on held-out half; negative = better; 5-95 % over 400 half-splits)")
        for ds, v in res.items():
            v = np.array(v)
            print(f"  {ds:14s} NRMSE {v[:,0].mean():+.4f} [{np.percentile(v[:,0],5):+.4f}, {np.percentile(v[:,0],95):+.4f}]"
                  f"   CRPS {v[:,1].mean():+.4f} [{np.percentile(v[:,1],5):+.4f}, {np.percentile(v[:,1],95):+.4f}]")
    w = fit_w(cases, policies["dataset x depth"])
    print("weights on all selection cases:", {f"{k[0]}:{BINS[k[1]][0]}": v for k, v in sorted(w.items())})


if __name__ == "__main__":
    main()
