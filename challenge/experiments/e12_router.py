"""
E12: router. For every (dataset, mask kind) pick the mean/std predictor with the lowest CRPS after
per-image self-calibration (E1), from the cached hide predictions of all methods.

  * candidates: every cache in logs/validation/cache/<method>/ that covers the dataset, plus
    inverse-variance fusions of pairs (product of Gaussian experts)
  * selection uses NON-lockbox images only; its honesty is checked with nested leave-one-image-out
    (pick on the other images, score the held one)
  * final check on the LOCKBOX images (never used for any choice) vs the GP baseline, paired

Writes logs/validation/e12_router.{json,md} and router_choice.json ({dataset: {kind: method}}).
"""
import itertools
import json
import os
import sys

import numpy as np

import harness as H  # noqa
import common as C

FUSE = [("gp", "kalman"), ("gp", "utk_m01"), ("kalman", "utk_m01"), ("gp", "biharmonic")]
METRIC = "crps"
# e08_unet: trained on most of these images (leaky) -> E8 rejected it on its holdout anyway
EXCLUDE = {"e08_unet"}


def load_all(ds):
    out = {}
    for m in sorted(os.listdir(H.CACHE)):
        if m in EXCLUDE:
            continue
        f = os.path.join(H.CACHE, m, f"{ds}_d2_s0.npz")
        if os.path.exists(f):
            recs = H.load(f)
            if len({r["id"] for r in recs}) == len(H.samples(ds)) or m == "lattice":
                out[m] = recs
    for a, b in FUSE:
        if a in out and b in out:
            out[f"fuse({a},{b})"] = fuse(out[a], out[b])
    return out


def fuse(ra, rb):
    ib = {(r["id"], r["draw"]): r for r in rb}
    out = []
    for r in ra:
        q = ib[(r["id"], r["draw"])]
        wa, wb = 1 / r["sd"] ** 2, 1 / q["sd"] ** 2
        mu = (wa * r["mu"] + wb * q["mu"]) / (wa + wb)
        # keep the disagreement in the variance (mixture-style), so fusion cannot become overconfident
        sd = np.sqrt(1 / (wa + wb) + 0.25 * (r["mu"] - q["mu"]) ** 2)
        out.append(r | {"mu": mu, "sd": sd})
    return out


def scores(recs):
    """per image -> metric dict, after per-image self-calibration."""
    return H.per_image(H.calibrate(recs, "image_xdraw"))


def main():
    lock = set(json.load(open(os.path.join(H.LOG_DIR, "lockbox.json")))["ids"])
    choice, report, summary = {}, [], {}
    for ds in C.DATASETS:
        M = load_all(ds)
        if "gp" not in M:
            continue
        # the lattice cache only exists for stem; keep only methods covering all images
        from multiprocessing import Pool
        with Pool(min(len(M), 16)) as pool:
            P = dict(zip(M, pool.map(scores, list(M.values()))))
        ids = sorted(P["gp"])
        kind = {i: P["gp"][i][0] for i in ids}
        methods = [m for m in P if set(P[m]) >= set(ids)]
        choice[ds], summary[ds] = {}, {}
        for k in C.KINDS:
            dev = [i for i in ids if kind[i] == k and i not in lock]
            tst = [i for i in ids if kind[i] == k and i in lock]
            if not dev:
                continue
            mean = lambda m, sel: float(np.mean([P[m][i][1][METRIC] for i in sel]))
            best = min(methods, key=lambda m: mean(m, dev))
            choice[ds][k] = best
            # nested LOO on dev images: does picking on n-1 images generalise?
            nested = []
            for i in dev:
                rest = [j for j in dev if j != i] or dev
                b = min(methods, key=lambda m: mean(m, rest))
                nested.append(P[b][i][1][METRIC] - P["gp"][i][1][METRIC])
            row = {"best": best, "dev_n": len(dev), "lock_n": len(tst),
                   "dev_" + METRIC: {m: mean(m, dev) for m in methods},
                   "nested_loo_delta_vs_gp": float(np.mean(nested))}
            if tst:
                row["lock_delta_vs_gp"] = {mt: float(np.mean([P[best][i][1][mt] - P["gp"][i][1][mt] for i in tst]))
                                           for mt in ("nrmse", "crps", "calib_error")}
            summary[ds][k] = row
        # dataset-level: routed vs gp on lockbox and nested
        def agg(sel_fn, mt):
            vals = []
            for k, row in summary[ds].items():
                xs = sel_fn(k)
                if xs:
                    vals.append(np.mean(xs))
            return float(np.mean(vals)) if vals else float("nan")
        lock_r = {mt: agg(lambda k: [P[choice[ds][k]][i][1][mt] for i in ids if kind[i] == k and i in lock], mt)
                  for mt in ("nrmse", "crps", "calib_error", "coverage_90")}
        lock_g = {mt: agg(lambda k: [P["gp"][i][1][mt] for i in ids if kind[i] == k and i in lock], mt)
                  for mt in ("nrmse", "crps", "calib_error", "coverage_90")}
        PK = H.per_image(H.calibrate(M["gp"], "kind_loo"))
        lock_gk = {mt: float(np.mean([np.mean([q[1][mt] for i, q in PK.items()
                                               if kind[i] == k and i in lock]) for k in summary[ds] if summary[ds][k]["lock_n"]]))
                   for mt in ("nrmse", "crps", "calib_error", "coverage_90")}
        summary[ds]["LOCKBOX"] = {"router+selfcal": lock_r, "gp+selfcal": lock_g, "gp+kindcal (baseline)": lock_gk}
        report.append(f"\n### {ds}\n")
        report.append("| mask kind | chosen | dev CRPS chosen / gp | nested-LOO ΔCRPS vs gp | lockbox ΔNRMSE / ΔCRPS vs gp (n) |")
        report.append("|---|---|---|---|---|")
        for k, row in summary[ds].items():
            if k == "LOCKBOX":
                continue
            ld = row.get("lock_delta_vs_gp")
            report.append(f"| {k} | {row['best']} | {row['dev_' + METRIC][row['best']]:.4f} / {row['dev_' + METRIC]['gp']:.4f} | "
                          f"{row['nested_loo_delta_vs_gp']:+.4f} | "
                          + (f"{ld['nrmse']:+.4f} / {ld['crps']:+.4f} ({row['lock_n']})" if ld else "–") + " |")
        L = summary[ds]["LOCKBOX"]
        report.append("\nLOCKBOX OVERALL: " + " · ".join(
            f"**{n}** nrmse {v['nrmse']:.4f} crps {v['crps']:.4f} calerr {v['calib_error']:.4f} cov90 {v['coverage_90']:.3f}"
            for n, v in L.items()))
        report.append("\ncandidates: " + ", ".join(methods))
    txt = "\n".join(report)
    print(txt)
    json.dump(summary, open(os.path.join(H.LOG_DIR, "e12_router.json"), "w"), indent=1)
    json.dump(choice, open(os.path.join(H.LOG_DIR, "router_choice.json"), "w"), indent=1)
    open(os.path.join(H.LOG_DIR, "e12_router.md"), "w").write(txt)


if __name__ == "__main__":
    main()
