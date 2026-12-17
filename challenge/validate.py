"""
Further validation of the inpainting methodology (challenge 1.27).

gp_inpaint.py reports one local number per mask kind: one hide draw, std scales fitted and
scored on the same images, GP hyperparameters fitted with the hidden pixels still visible.
This script asks how far those numbers can be trusted, and whether the GP earns its keep:

  1. strict, repeated hides   n_draws hide masks per image; the GP hyperparameters are refitted
                              without the hidden pixels (no leak). --leak-check also runs the
                              gp_inpaint.py way and reports the difference.
  2. honest calibration       std scales fitted leave-one-image-out (all draws of an image stay
                              together) vs in-sample: the gap is the optimism of in-sample numbers.
  3. uncertainty on metrics   bootstrap over images -> 95 % interval of every OVERALL metric.
  4. baselines                the same hides, calibration and metrics for
                                mean   : visible mean, visible std           (knows nothing)
                                interp : linear interpolation, std ~ sqrt(distance to data)
                              The GP should beat both, in error AND in UncErr r.
  5. hide realism             do the hidden pixels sit as far from the data as the real missing
                              pixels? (distance to the nearest visible pixel, per mask kind)
  6. local vs server          local out-of-fold metrics against the server scores already in
                              results.csv for the same method (--server-tag).
  7. diagnostics              reliability curves, PIT histograms, error and std against distance.

Run from challenge/ (GPU recommended; ~20 min for all datasets with 3 draws):
    python validate.py --datasets kpfm --draws 2                 # quick
    python validate.py --datasets all --draws 3 --leak-check

Outputs (challenge/outputs/validation/<tag>/):
    report.md       all tables
    summary.json    the same numbers
    <dataset>_diagnostics.png
OVERALL out-of-fold rows are also appended to outputs/results.csv (stage validate_oof).
"""

import argparse
import csv
import os
import time

import numpy as np
from scipy import ndimage
from scipy.interpolate import griddata
from scipy.stats import norm, spearmanr

import common as C

KEY_METRICS = ["nrmse", "crps", "pearson", "calib_error", "coverage_90", "unc_err_corr"]
LOWER_BETTER = {"nrmse", "nmae", "crps", "calib_error"}


# ---------------------------------------------------------------------------
# Predictors: (sample, z, context mask, target mask, rng) -> (mu, sd) full arrays
# ---------------------------------------------------------------------------

def dist_to_data(context):
    """Distance of every pixel to the nearest context (visible) pixel."""
    return ndimage.distance_transform_edt(~context)


def predict_mean(s, z, ctx, tgt, rng):
    v = z[ctx]
    return np.full(z.shape, v.mean()), np.full(z.shape, v.std())


def predict_interp(s, z, ctx, tgt, rng):
    r, c = np.nonzero(ctx)
    tr, tc = np.nonzero(tgt)
    mu = np.zeros(z.shape)
    vals = griddata((r, c), z[ctx], (tr, tc), method="linear")
    bad = ~np.isfinite(vals)
    if bad.any():
        vals[bad] = griddata((r, c), z[ctx], (tr[bad], tc[bad]), method="nearest")
    mu[tr, tc] = vals
    # roughness of the data: std of neighbour differences, grows like sqrt(distance) (random walk)
    zz = np.where(ctx, z, np.nan)
    d = np.concatenate([np.diff(zz, axis=0).ravel(), np.diff(zz, axis=1).ravel()])
    s0 = np.nanstd(d) / np.sqrt(2)
    sd = s0 * np.sqrt(1 + dist_to_data(ctx))
    return mu, sd


class GPPredictor:
    """The GP of gp_inpaint.py. strict=True refits the hyperparameters on the context only."""

    def __init__(self, args, strict=True):
        import torch
        import gp_inpaint as G
        self.G, self.args, self.strict = G, args, strict
        self.device = torch.device(args.device)
        self._hp = {}

    def __call__(self, s, z, ctx, tgt, rng):
        a = self.args
        fit_on = ctx if self.strict else ~s.mask
        key = (s.id, fit_on.tobytes()) if self.strict else s.id
        if key not in self._hp:
            # seeded like gp_inpaint.py, so --no-strict reproduces its hyperparameters
            self._hp = {key: self.G.fit_hyper(z, fit_on, np.random.default_rng(a.seed), self.device)}
        return self.G.gp_predict(z, ctx, tgt, self._hp[key], self.device, a.tile, a.margin,
                                 rng=np.random.default_rng(a.seed))


# ---------------------------------------------------------------------------
# Running the hides
# ---------------------------------------------------------------------------

def run_hides(samples, hides, methods):
    """-> {method: [record]}; record = dict(id, kind, draw, y, mu, sd, dist, R)."""
    out = {m: [] for m in methods}
    t0 = time.time()
    for i, (s, draw, hide) in enumerate(hides):
        z = np.nan_to_num(s.z)
        ctx = ~s.mask & ~hide
        dist = dist_to_data(ctx)[hide]
        for name, f in methods.items():
            mu, sd = f(s, z, ctx, hide, np.random.default_rng(draw))
            out[name].append(dict(id=s.id, kind=s.kind, draw=draw, y=z[hide], mu=mu[hide],
                                  sd=np.maximum(sd[hide], 1e-9), dist=dist, R=s.vis_range_z))
        if (i + 1) % 10 == 0 or i + 1 == len(hides):
            print(f"  {i + 1}/{len(hides)} hides  ({time.time() - t0:.0f}s)", flush=True)
    return out


# ---------------------------------------------------------------------------
# Calibration: in-sample vs leave-one-image-out
# ---------------------------------------------------------------------------

def fit_cal(recs, how):
    val = [(r["kind"], r["y"], r["mu"], r["sd"]) for r in recs]
    return C.fit_scales(val) if how == "scale" else C.fit_affines(val)


def calibrated_sds(recs, how, mode):
    """Calibrated std per record. mode 'none' | 'insample' | 'loo' (leave one image out)."""
    if mode == "none":
        return [r["sd"] for r in recs], None
    if mode == "insample":
        cal = fit_cal(recs, how)
        return [C.apply_cal(r["sd"], cal.get(r["kind"], 1.0)) for r in recs], cal
    out = [None] * len(recs)
    for sid in sorted({r["id"] for r in recs}):
        kind = next(r["kind"] for r in recs if r["id"] == sid)
        train = [r for r in recs if r["id"] != sid and r["kind"] == kind]
        cal = fit_cal(train, how).get(kind, 1.0) if train else 1.0
        for j, r in enumerate(recs):
            if r["id"] == sid:
                out[j] = C.apply_cal(r["sd"], cal)
    return out, None


def per_image_metrics(recs, sds):
    """Metrics per image, averaged over its draws -> {id: (kind, {metric: value})}."""
    acc = {}
    for r, sd in zip(recs, sds):
        m = C.image_metrics(r["y"], r["mu"], sd, r["R"])
        acc.setdefault(r["id"], (r["kind"], []))[1].append(m)
    return {sid: (k, {m: float(np.mean([d[m] for d in ms])) for m in C.LOCAL_METRICS})
            for sid, (k, ms) in acc.items()}


def overall(per_img, idx=None):
    """Server-style OVERALL: mean over images per kind, then over kinds."""
    by_kind = {}
    for sid in (idx if idx is not None else per_img):
        k, m = per_img[sid]
        by_kind.setdefault(k, []).append(m)
    kinds = [k for k in C.KINDS if k in by_kind]
    table = {k: {m: float(np.mean([d[m] for d in by_kind[k]])) for m in C.LOCAL_METRICS}
             | {"n": len(by_kind[k])} for k in kinds}
    return {m: float(np.mean([table[k][m] for k in kinds])) for m in C.LOCAL_METRICS}, table


def bootstrap_ci(per_img, n_boot=1000, seed=0):
    """95 % interval of OVERALL metrics, resampling images within each mask kind."""
    rng = np.random.default_rng(seed)
    groups = {}
    for sid, (k, _) in per_img.items():
        groups.setdefault(k, []).append(sid)
    vals = {m: [] for m in C.LOCAL_METRICS}
    for _ in range(n_boot):
        idx = [g[i] for g in groups.values() for i in rng.integers(len(g), size=len(g))]
        # ids repeat in a bootstrap sample: expand by hand
        by_kind = {}
        for sid in idx:
            k, m = per_img[sid]
            by_kind.setdefault(k, []).append(m)
        for m in C.LOCAL_METRICS:
            vals[m].append(np.mean([np.mean([d[m] for d in v]) for v in by_kind.values()]))
    return {m: (float(np.percentile(v, 2.5)), float(np.percentile(v, 97.5))) for m, v in vals.items()}


# ---------------------------------------------------------------------------
# Hide realism and diagnostics
# ---------------------------------------------------------------------------

def realism(samples, hides):
    """Per kind: distance to the nearest visible pixel of real missing pixels vs hidden pixels."""
    real, hid, frac_r, frac_h = {}, {}, {}, {}
    for s in samples:
        real.setdefault(s.kind, []).append(dist_to_data(~s.mask)[s.mask])
        frac_r.setdefault(s.kind, []).append(s.mask.mean())
    for s, _, h in hides:
        hid.setdefault(s.kind, []).append(dist_to_data(~s.mask & ~h)[h])
        frac_h.setdefault(s.kind, []).append(h.mean())
    rows = {}
    for k in [k for k in C.KINDS if k in real]:
        a, b = np.concatenate(real[k]), np.concatenate(hid[k])
        rows[k] = dict(real_frac=float(np.mean(frac_r[k])), hide_frac=float(np.mean(frac_h[k])),
                       real_d50=float(np.median(a)), hide_d50=float(np.median(b)),
                       real_d90=float(np.percentile(a, 90)), hide_d90=float(np.percentile(b, 90)),
                       real_dmax=float(a.max()), hide_dmax=float(b.max()))
        rows[k]["flag"] = not (0.5 <= rows[k]["hide_d90"] / max(rows[k]["real_d90"], 1) <= 2)
    return rows


def hide_variety(samples, n_draws, pool):
    """Distinct hide masks per image over n_draws (shape-borrowing kinds only)."""
    out = {}
    for s, h in C.validation_hides(samples, pool, n_draws=n_draws):
        out.setdefault(s.id, (s.kind, set()))[1].add(h.tobytes())
    by_kind = {}
    for sid, (k, hs) in out.items():
        by_kind.setdefault(k, []).append(len(hs))
    return {k: float(np.mean(v)) for k, v in by_kind.items()}


def reliability(recs, sds, levels=np.linspace(0.05, 0.99, 20)):
    az = np.concatenate([np.abs(r["y"] - r["mu"]) / sd for r, sd in zip(recs, sds)])
    q = norm.ppf(0.5 + levels / 2)
    return levels, (az[:, None] <= q[None, :]).mean(0)


def pit(recs, sds):
    return np.concatenate([norm.cdf((r["y"] - r["mu"]) / sd) for r, sd in zip(recs, sds)])


def distance_profile(recs, sds, bins=(0, 1, 2, 3, 5, 8, 13, 21, 34, 55, 1e9)):
    d = np.concatenate([r["dist"] for r in recs])
    e = np.concatenate([np.abs(r["y"] - r["mu"]) for r in recs])
    s = np.concatenate(sds)
    out = []
    for lo, hi in zip(bins[:-1], bins[1:]):
        m = (d > lo) & (d <= hi)
        if m.sum() >= 30:
            out.append((float(np.median(d[m])), float(np.sqrt(np.mean(e[m] ** 2))),
                        float(np.sqrt(np.mean(s[m] ** 2))), int(m.sum())))
    return out


def plot_diagnostics(ds, results, path):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    methods = list(results)
    fig, ax = plt.subplots(2, 3, figsize=(15, 8.5))
    # reliability per kind (GP or first method)
    main = "gp" if "gp" in results else methods[0]
    recs, sds = results[main]["recs"], results[main]["sds_loo"]
    for k in C.KINDS:
        sel = [i for i, r in enumerate(recs) if r["kind"] == k]
        if sel:
            lv, cv = reliability([recs[i] for i in sel], [sds[i] for i in sel])
            ax[0, 0].plot(lv, cv, ".-", label=k)
    ax[0, 0].plot([0, 1], [0, 1], "k--", lw=1)
    ax[0, 0].set(title=f"{main}: reliability per mask kind (LOO-calibrated)",
                 xlabel="nominal coverage", ylabel="observed coverage")
    ax[0, 0].legend(fontsize=8)
    # reliability per method
    for m in methods:
        lv, cv = reliability(results[m]["recs"], results[m]["sds_loo"])
        ax[0, 1].plot(lv, cv, ".-", label=m)
    ax[0, 1].plot([0, 1], [0, 1], "k--", lw=1)
    ax[0, 1].set(title="reliability per method (LOO-calibrated)", xlabel="nominal", ylabel="observed")
    ax[0, 1].legend(fontsize=8)
    # PIT
    for m in methods:
        ax[0, 2].hist(pit(results[m]["recs"], results[m]["sds_loo"]), bins=20, range=(0, 1),
                      histtype="step", density=True, label=m, lw=1.5)
    ax[0, 2].axhline(1, color="k", ls="--", lw=1)
    ax[0, 2].set(title="PIT histogram (flat = calibrated; U = overconfident)", xlabel="PIT")
    ax[0, 2].legend(fontsize=8)
    # error and std vs distance
    for m in methods:
        prof = np.array(distance_profile(results[m]["recs"], results[m]["sds_loo"]))
        if len(prof):
            l, = ax[1, 0].plot(prof[:, 0], prof[:, 1], "o-", label=f"{m} RMSE")
            ax[1, 0].plot(prof[:, 0], prof[:, 2], "s--", color=l.get_color(), label=f"{m} RMS std")
    ax[1, 0].set(xscale="log", title="error and predicted std vs distance to data",
                 xlabel="distance to nearest visible pixel (px)", ylabel="normalised units")
    ax[1, 0].legend(fontsize=7)
    # per-kind CRPS per method
    w = 0.8 / len(methods)
    for i, m in enumerate(methods):
        tab = results[m]["table_loo"]
        ks = [k for k in C.KINDS if k in tab]
        ax[1, 1].bar(np.arange(len(ks)) + i * w, [tab[k]["crps"] for k in ks], w, label=m)
    ax[1, 1].set_xticks(np.arange(len(ks)) + 0.4 - w / 2, ks, rotation=30, fontsize=8)
    ax[1, 1].set(title="CRPS per mask kind (LOO-calibrated, lower is better)")
    ax[1, 1].legend(fontsize=8)
    # UncErr r per kind
    for i, m in enumerate(methods):
        tab = results[m]["table_loo"]
        ax[1, 2].bar(np.arange(len(ks)) + i * w, [tab[k]["unc_err_corr"] for k in ks], w, label=m)
    ax[1, 2].set_xticks(np.arange(len(ks)) + 0.4 - w / 2, ks, rotation=30, fontsize=8)
    ax[1, 2].set(title="UncErr r per mask kind (higher is better)")
    ax[1, 2].legend(fontsize=8)
    fig.suptitle(f"{ds}: validation diagnostics", fontsize=13)
    fig.tight_layout()
    fig.savefig(path, dpi=110)
    plt.close(fig)


# ---------------------------------------------------------------------------
# Server comparison
# ---------------------------------------------------------------------------

def server_rows(method, tag, csv_path=C.RESULTS_CSV):
    """{(dataset, kind): {metric: value}} of the latest server rows for method/tag."""
    if not os.path.exists(csv_path):
        return {}
    out = {}
    with open(csv_path) as f:
        for r in csv.DictReader(f):
            if r["method"] == method and r["stage"] == "server" and (tag is None or r["tag"] == tag):
                out[(r["dataset"], r["mask_kind"])] = {m: float(r[m]) for m in C.LOCAL_METRICS if r[m]}
    return out


# ---------------------------------------------------------------------------
# Report
# ---------------------------------------------------------------------------

def fmt(v, m):
    return f"{v:.2f}" if m == "psnr" else f"{v:.4f}"


def md_table(header, rows):
    s = "| " + " | ".join(header) + " |\n|" + "---|" * len(header) + "\n"
    return s + "".join("| " + " | ".join(str(c) for c in r) + " |\n" for r in rows)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--datasets", nargs="+", default=["kpfm"], help=f"some of {C.DATASETS}, or 'all'")
    p.add_argument("--methods", nargs="+", default=["gp", "interp", "mean"])
    p.add_argument("--draws", type=int, default=3, help="hide masks per image")
    p.add_argument("--cal", choices=["scale", "affine"], default="scale",
                   help="std calibration: scale (as gp_inpaint.py) or alpha*std+beta")
    p.add_argument("--leak-check", action="store_true",
                   help="also run the GP with hyperparameters fitted on all visible pixels (as gp_inpaint.py)")
    p.add_argument("--server-tag", default="gp_v1", help="results.csv tag of the GP server scores")
    p.add_argument("--tile", type=int, default=24)
    p.add_argument("--margin", type=int, default=12)
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--device", default=None)
    p.add_argument("--data-dir", default=C.DEFAULT_DATA_DIR)
    p.add_argument("--out-dir", default=os.path.join(C.DEFAULT_OUT_DIR, "validation"))
    p.add_argument("--tag", default=None)
    p.add_argument("--no-record", action="store_true", help="do not append to results.csv")
    args = p.parse_args(argv)
    if args.device is None:
        import torch
        args.device = "cuda" if torch.cuda.is_available() else "cpu"
    args.tag = args.tag or C.default_tag()
    out_dir = os.path.join(args.out_dir, args.tag)
    os.makedirs(out_dir, exist_ok=True)
    datasets = C.DATASETS if args.datasets == ["all"] else args.datasets

    makers = {"gp": lambda: GPPredictor(args, strict=True), "interp": lambda: predict_interp,
              "mean": lambda: predict_mean}
    methods = {m: makers[m]() for m in args.methods}
    if args.leak_check and "gp" in methods:
        methods["gp_leaky"] = GPPredictor(args, strict=False)

    server = server_rows("gp", args.server_tag)
    report = [f"# Validation report `{args.tag}`\n",
              f"datasets: {', '.join(datasets)} · draws per image: {args.draws} · calibration: {args.cal}"
              f" · methods: {', '.join(methods)}\n",
              "All local metrics are on hidden visible pixels, normalised units, averaged per image, "
              "then per mask kind, then over kinds (like the server). **LOO** = std calibration fitted "
              "on the other images of the dataset (honest); **in-sample** = fitted on the same images "
              "(what gp_inpaint.py reports). 95 % intervals: bootstrap over images.\n"]
    summary = {"args": vars(args), "datasets": {}}
    all_cells = []   # (dataset, kind, local, server) for the cross-dataset comparison

    for ds in datasets:
        print(f"\n=== {ds} ===")
        samples = C.load_samples([ds], args.data_dir)
        pool = C.build_pool(samples)
        hides = []
        for d in range(args.draws):
            for s, h in C.validation_hides(samples, pool, seed=args.seed, n_draws=args.draws)[d::args.draws]:
                hides.append((s, d, h))
        raw = run_hides(samples, hides, methods)

        res = {}
        for m, recs in raw.items():
            sds_none, _ = calibrated_sds(recs, args.cal, "none")
            sds_in, cal_in = calibrated_sds(recs, args.cal, "insample")
            sds_loo, _ = calibrated_sds(recs, args.cal, "loo")
            pi_none, pi_in, pi_loo = (per_image_metrics(recs, x) for x in (sds_none, sds_in, sds_loo))
            o_none, _ = overall(pi_none)
            o_in, _ = overall(pi_in)
            o_loo, t_loo = overall(pi_loo)
            res[m] = dict(recs=recs, sds_loo=sds_loo, table_loo=t_loo, cal=cal_in,
                          raw=o_none, insample=o_in, loo=o_loo, ci=bootstrap_ci(pi_loo, seed=args.seed),
                          per_image=pi_loo)
            if not args.no_record:
                C.record({"by_kind": t_loo, "overall": o_loo}, f"validate_{m}", args.tag, ds,
                         f"validate_oof_{args.draws}draws_{args.cal}")

        # ---- tables ----
        report.append(f"\n## {ds} ({len(samples)} images)\n")
        report.append("### Methods, OVERALL (LOO-calibrated, 95 % interval)\n")
        rows = []
        for m in res:
            rows.append([m] + [f"{fmt(res[m]['loo'][k], k)} [{fmt(res[m]['ci'][k][0], k)}, "
                               f"{fmt(res[m]['ci'][k][1], k)}]" for k in KEY_METRICS])
        report.append(md_table(["method"] + KEY_METRICS, rows))

        report.append("\n### Calibration optimism: raw vs in-sample vs LOO\n")
        rows = []
        for m in res:
            for stage in ("raw", "insample", "loo"):
                rows.append([m, stage] + [fmt(res[m][stage][k], k) for k in ("crps", "calib_error", "coverage_90")])
        report.append(md_table(["method", "std", "crps", "calib_error", "coverage_90"], rows))

        if "gp" in res:
            report.append("\n### GP per mask kind (LOO) vs server (`" + str(args.server_tag) + "`)\n")
            rows = []
            for k, v in res["gp"]["table_loo"].items():
                sv = server.get((ds, k), {})
                cells = []
                for mt in ("nrmse", "crps", "coverage_90", "unc_err_corr"):
                    cells.append(fmt(v[mt], mt) + (f" / {fmt(sv[mt], mt)}" if mt in sv else ""))
                rows.append([k, v["n"]] + cells)
                if sv:
                    all_cells.append((ds, k, v, sv))
            report.append("local / server\n\n" + md_table(
                ["mask kind", "n", "nrmse", "crps", "coverage_90", "unc_err_corr"], rows))
            if "gp_leaky" in res:
                a, b = res["gp"]["loo"], res["gp_leaky"]["loo"]
                report.append("\n**Leak check** (hyperparameters fitted with the hidden pixels visible, as in "
                              "gp_inpaint.py), OVERALL LOO: " + ", ".join(
                                  f"{k} {fmt(b[k], k)} vs strict {fmt(a[k], k)}" for k in ("nrmse", "crps", "coverage_90")) + "\n")
            prof = distance_profile(res["gp"]["recs"], res["gp"]["sds_loo"])
            report.append("\n### GP error and std vs distance to data (LOO)\n")
            report.append(md_table(["distance (px)", "RMSE", "RMS std", "ratio", "pixels"],
                                   [[f"{d:.1f}", f"{e:.3f}", f"{s:.3f}", f"{e / s:.2f}", n] for d, e, s, n in prof]))

        rl = realism(samples, hides)
        var = hide_variety(samples, max(args.draws, 6), pool)
        report.append("\n### Hide realism: distance to the nearest visible pixel (px)\n")
        report.append(md_table(
            ["mask kind", "missing frac (real)", "hidden frac", "d50 real / hide", "d90 real / hide",
             "max real / hide", "distinct hides in 6 draws", "flag"],
            [[k, f"{r['real_frac']:.2f}", f"{r['hide_frac']:.2f}",
              f"{r['real_d50']:.1f} / {r['hide_d50']:.1f}", f"{r['real_d90']:.1f} / {r['hide_d90']:.1f}",
              f"{r['real_dmax']:.0f} / {r['hide_dmax']:.0f}", f"{var.get(k, 0):.1f}",
              "**MISMATCH**" if r["flag"] else ""] for k, r in rl.items()]))

        plot_diagnostics(ds, res, os.path.join(out_dir, f"{ds}_diagnostics.png"))
        report.append(f"\n![{ds} diagnostics]({ds}_diagnostics.png)\n")
        summary["datasets"][ds] = {
            "methods": {m: {k: res[m][k] for k in ("raw", "insample", "loo", "ci", "table_loo", "cal")}
                        for m in res},
            "realism": rl, "hide_variety": var}
        with open(os.path.join(out_dir, "report.md"), "w") as f:
            f.write("\n".join(report))

    # ---- local vs server across all cells ----
    if len(all_cells) >= 4:
        report.append("\n## Does local validation predict the server?\n")
        rows = []
        for mt in ("nrmse", "crps", "pearson", "coverage_90", "calib_error", "unc_err_corr"):
            a = np.array([c[2][mt] for c in all_cells])
            b = np.array([c[3][mt] for c in all_cells if mt in c[3]])
            if len(a) != len(b):
                continue
            rho = spearmanr(a, b).statistic
            rows.append([mt, f"{np.mean(a):.4f}", f"{np.mean(b):.4f}", f"{np.mean(a - b):+.4f}", f"{rho:.2f}"])
        report.append(f"{len(all_cells)} (dataset, mask kind) cells. Spearman rho: does the local number rank "
                      "the cells like the server does?\n\n")
        report.append(md_table(["metric", "local mean", "server mean", "local - server", "Spearman rho"], rows))
        summary["local_vs_server"] = rows

    with open(os.path.join(out_dir, "report.md"), "w") as f:
        f.write("\n".join(report))
    C.save_json(summary, os.path.join(out_dir, "summary.json"))
    print(f"\nreport -> {os.path.join(out_dir, 'report.md')}")


if __name__ == "__main__":
    main()
