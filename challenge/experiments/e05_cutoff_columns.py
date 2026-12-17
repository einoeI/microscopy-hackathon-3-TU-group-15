"""E5: for the band below a cut, do column statistics of the rows above beat a flat mean?
Pseudo-cutoff on every image: target = 77-row band ending at row c (c = cutoff row, else 256),
context = all visible rows above the band. Only visible target pixels are scored."""
import json, os
import numpy as np
import harness as H, common as C

DEPTH = 77
res = {}
for ds in C.DATASETS:
    rows = []
    for s in H.samples(ds):
        c = C.cutoff_row(s.mask)
        top = c - DEPTH
        if top < 60:
            continue
        z = s.z
        ctx = z[:top].copy()
        band = z[top:c]
        v = np.isfinite(band)
        if v.sum() < 500:
            continue
        gmean = np.nanmean(ctx)
        preds = {"flat_mean": np.full(band.shape, gmean),
                 "flat_median": np.full(band.shape, np.nanmedian(ctx))}
        for k in (4, 16, 48):
            cm = np.nanmean(ctx[-k:], axis=0)
            cm = np.where(np.isfinite(cm), cm, gmean)
            preds[f"colmean_last{k}"] = np.broadcast_to(cm, band.shape)
            # shrink the column effect toward the flat mean as depth grows (length L)
            for L in (10, 30):
                w = np.exp(-np.arange(1, band.shape[0] + 1) / L)[:, None]
                preds[f"colmean_last{k}_decay{L}"] = w * cm + (1 - w) * gmean
        cm_all = np.nanmean(ctx, axis=0)
        preds["colmean_all"] = np.broadcast_to(np.where(np.isfinite(cm_all), cm_all, gmean), band.shape)
        R = s.vis_range_z
        # depth profile: rmse in first 10 rows, rows 10-40, rows 40+
        row = {"id": s.id, "kind": s.kind}
        for n, p in preds.items():
            e = (p - band)[v]
            row[n] = float(np.sqrt(np.mean(e ** 2)) / R)
            dd = np.broadcast_to(np.arange(band.shape[0])[:, None], band.shape)[v]
            for lo, hi in ((0, 10), (10, 40), (40, 99)):
                m = (dd >= lo) & (dd < hi)
                row[f"{n}@{lo}-{hi}"] = float(np.sqrt(np.mean(e[m] ** 2)) / R) if m.any() else np.nan
        rows.append(row)
    keys = [k for k in rows[0] if k not in ("id", "kind") and "@" not in k]
    res[ds] = {k: float(np.mean([r[k] for r in rows])) for k in rows[0] if k not in ("id", "kind")}
    res[ds]["n"] = len(rows)
    best = min(keys, key=lambda k: res[ds][k])
    print(f"\n{ds} (n={len(rows)}): " + "  ".join(f"{k} {res[ds][k]:.4f}" for k in keys) + f"\n  BEST {best}")
    for k in ("flat_mean", "colmean_last16", "colmean_last16_decay30", best):
        print(f"  {k:28s} by depth: " + "  ".join(f"{lo}: {res[ds][f'{k}@{lo}']:.4f}" for lo in ("0-10", "10-40", "40-99")))
json.dump(res, open(os.path.join(H.LOG_DIR, "e05_cutoff_columns.json"), "w"), indent=1)
