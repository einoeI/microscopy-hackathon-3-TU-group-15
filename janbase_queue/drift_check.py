#!/usr/bin/env python3
"""Row-drift check on cached v3.1 residuals (SELECT images only, offline, nothing is changed).

Question: is part of v3.1's error a constant offset shared by a whole scan line (thermal drift / piezo creep /
line offsets)? Only that part could be removed by an extra row-offset (drift) state in the Kalman expert.

Per case: residual r = truth - v3.1 mean on the holdout pixels (z-units). For every row with hidden pixels in both
the left part (cols < W/2 - W/8) and the right part (cols >= W/2 + W/8), at least W/8 each:
  mL, mR      mean residual of the two parts (separated by W/4, so only a row-wide component links them)
  b           mean residual over all hidden pixels of the case (image-wide bias)
  row_share   = mean_r[(mL-b)(mR-b)] / mean(r^2)    upper bound of the MSE share a row-offset state can remove
  bias_share  = b^2 / mean(r^2)
  row_ac1     = corr of (mL_r - b, mR_{r+1} - b) over consecutive qualifying rows (persistence of the offset)
  depth_trend (cutoff only) = Spearman of the row offset (mL+mR)/2 with depth below the last visible row
Outputs runs/drift_check/drift_cases.csv and drift_summary.csv.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy import stats

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import harness as H  # noqa: E402

OUT = HERE.parent / "runs" / "drift_check"
BASE = json.loads((HERE / "base.json").read_text())


def case_stats(c):
    P = H.get_parts(c, BASE)
    mask = P["mask"].astype(bool)
    h = c.holdout
    R = np.full(mask.shape, np.nan)
    R[h] = (np.asarray(c.truth, np.float64)[h] - float(P["center"])) / float(P["scale"]) - P["t_mu"][h]
    H_, W = R.shape
    g, mn = W // 8, max(W // 8, 4)
    L, Rt = R[:, : W // 2 - g], R[:, W // 2 + g:]
    nL, nR = np.isfinite(L).sum(1), np.isfinite(Rt).sum(1)
    ok = (nL >= mn) & (nR >= mn)
    rows = np.flatnonzero(ok)
    e2 = np.nanmean(R ** 2)
    b = np.nanmean(R)
    res = dict(image_id=c.image_id, dataset=c.dataset, mask_kind=c.mask_kind, n_rows=int(rows.size),
               mse=float(e2), bias_share=float(b * b / e2))
    if rows.size < 3:
        return res
    mL = np.nanmean(L[rows], 1) - b
    mR = np.nanmean(Rt[rows], 1) - b
    res["row_share"] = float(np.mean(mL * mR) / e2)
    res["row_offset_rms"] = float(np.sqrt(max(np.mean(mL * mR), 0)))
    res["resid_rms"] = float(np.sqrt(e2))
    cons = np.flatnonzero(np.diff(rows) == 1)
    if cons.size >= 3:
        res["row_ac1"] = float(np.mean(mL[cons] * mR[cons + 1]) / max(np.mean(mL * mR), 1e-30)) if np.mean(mL * mR) > 0 else np.nan
    if c.mask_kind == "cutoff":
        vis_rows = np.flatnonzero((~mask).any(1))
        last = vis_rows.max() if vis_rows.size else -1
        depth = rows - last
        sel = depth > 0
        if sel.sum() >= 5:
            res["depth_trend"] = float(stats.spearmanr(depth[sel], (mL + mR)[sel] / 2)[0])
            o = (mL + mR) / 2 + b
            res["offset_sign_consistency"] = float(abs(np.mean(np.sign(o[sel]))))
    return res


def main():
    sel = [tuple(x) for x in json.loads((HERE / "split.json").read_text())["select"]]
    cases = H.load_cases([i for i, _ in sel])
    rows = []
    for k, c in enumerate(cases):
        rows.append(case_stats(c))
        if (k + 1) % 100 == 0:
            print(f"{k + 1}/{len(cases)}", flush=True)
    d = pd.DataFrame(rows)
    OUT.mkdir(parents=True, exist_ok=True)
    d.to_csv(OUT / "drift_cases.csv", index=False)
    q = d[d.n_rows >= 3]
    agg = q.groupby(["dataset", "mask_kind"]).agg(
        cases=("row_share", "size"), rows_med=("n_rows", "median"),
        row_share_med=("row_share", "median"), row_share_p90=("row_share", lambda x: x.quantile(.9)),
        row_share_pooled=("row_share", lambda x: np.nan), bias_share_med=("bias_share", "median"),
        row_ac1_med=("row_ac1", "median"), depth_trend_med=("depth_trend", "median") if "depth_trend" in q else ("n_rows", "size"),
        sign_consist_med=("offset_sign_consistency", "median") if "offset_sign_consistency" in q else ("n_rows", "size"))
    # pooled share: MSE-weighted, i.e. the share of the cell's total squared error
    pooled = q.assign(w=q.row_share * q.mse).groupby(["dataset", "mask_kind"]).apply(lambda g: g.w.sum() / g.mse.sum())
    agg["row_share_pooled"] = pooled
    agg.to_csv(OUT / "drift_summary.csv")
    pd.set_option("display.width", 200)
    print(agg.round(3).to_string())
    skipped = d[d.n_rows < 3].groupby(["dataset", "mask_kind"]).size()
    print("\ncases without enough qualifying rows:\n", skipped.to_string())


if __name__ == "__main__":
    main()
