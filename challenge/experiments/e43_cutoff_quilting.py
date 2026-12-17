"""
E43 = final_v3 plan, Phase 6 ("and more"): realistic cutoff realisations by stochastic patch quilting (quilting.py)
vs the Kalman FFBS joint samples (self-calibrated, as in science_report) and the mean fill. NOT part of the scored submission.

Validation on synthetic 77-row holdout bands with known truth: each NON-lockbox cutoff image's intact block (rows 0:r0),
context = first r0-77 rows, truth band = last 77 rows; both orientations (block flipped upside down) -> 2 cases per image.
Per case and method (64 realisations):
  metrology  Rq, Rdq, p95-p5 of the band: ensemble-mean error, raw 5-95 % coverage, conformal coverage
             (q = 90 % quantile of |t - m| / s over the OTHER images' cases, pooled over datasets) and interval width
  realism    radial log-PSD distance (dB) to the truth band and to the last 77 context rows; 1-D Wasserstein distance of the
             values to the truth band (/ context std); seam ratio = mean squared row step across the boundary / median row step
             in the context (truth band: the natural value)
    python e43_cutoff_quilting.py validate | science | figures
"""
import json
import math
import os
import sys

import numpy as np
import pandas as pd
import torch
from scipy.stats import wasserstein_distance

import harness as H
import common as C
import e14_science as E
from e15_science_cal import SCALE
from kalman import kalman_rows, kalman_sample
from quilting import quilt

DS = ["kpfm", "stem", "afm_height", "pfm_amplitude", "topography"]
LOCK = set(json.load(open(os.path.join(H.LOG_DIR, "lockbox.json")))["ids"])
QS = ["Rq", "Rdq", "p95-p5"]
BAND, N = 77, 64
OUT = os.path.join(H.LOG_DIR, "e43_cutoff_quilting")


def radial_logpsd(x, nb=32):
    x = (x - x.mean(axis=(-2, -1), keepdims=True)) * np.outer(np.hanning(x.shape[-2]), np.hanning(x.shape[-1]))
    P = np.abs(np.fft.fft2(x)) ** 2
    ky, kx = np.meshgrid(np.fft.fftfreq(x.shape[-2]), np.fft.fftfreq(x.shape[-1]), indexing="ij")
    k = np.sqrt(kx ** 2 + ky ** 2)
    b = np.minimum((k / 0.5 * nb).astype(int), nb)
    out = np.stack([P[..., (b == i)].mean(-1) for i in range(1, nb)], -1)
    return 10 * np.log10(np.maximum(out, 1e-30))


def seam_ratio(full, r0):
    """full (..., H, W): mean squared row step across r0-1 -> r0 / median of the context's mean squared row steps."""
    d = np.mean(np.diff(full[..., :r0, :], axis=-2) ** 2, axis=-1)
    return np.mean((full[..., r0, :] - full[..., r0 - 1, :]) ** 2, axis=-1) / np.median(d, axis=-1)


def models(z, r0, H_, s):
    """Kalman mean/std and c-scaled FFBS samples for rows r0:H_ of z (rows >= r0 unknown)."""
    vis = np.zeros(z.shape, bool); vis[:r0] = True
    hp = E.HP.hyper(s, np.nan_to_num(s.z))
    ly = E.LY.get(s.id, 8)
    phi, sf2, mean = math.exp(-1.0 / ly), hp.sf2 + hp.sc2, float(z[:r0].mean())
    mu, sd, _ = kalman_rows(z, vis, phi, sf2, hp.lx, hp.sn2, mean, "cuda")
    X = kalman_sample(z, vis, phi, sf2, hp.lx, hp.sn2, mean, n=N, device="cuda", seed=0)
    c = SCALE.get(s.id, 1.0)
    X = mu + c * (X - mu)
    Q = quilt(z, r0, H_, mu, sd * c, hp.sn2, n=N, seed=0, feather=float(ly))
    return mu, X[:, r0:H_], Q, hp.sn2


def cases():
    out = []
    for ds in DS:
        for s in H.samples(ds):
            if s.kind != "cutoff" or s.id in LOCK:
                continue
            r0 = C.cutoff_row(s.mask)
            block = np.nan_to_num(s.z)[:r0]
            out += [(ds, s, "down", block), (ds, s, "up", block[::-1].copy())]
    return out


def validate():
    os.makedirs(OUT, exist_ok=True)
    rows = []
    for ds, s, ori, block in cases():
        r0 = block.shape[0] - BAND
        truth = block[r0:]
        mu, X, Q, _ = models(block.copy(), r0, block.shape[0], s)
        ctx_last = block[r0 - BAND:r0]
        t = E.quantities(truth, np.ones_like(truth, bool))
        psd_t, psd_c = radial_logpsd(truth), radial_logpsd(ctx_last)
        sd_ctx = block[:r0].std()
        row = {"ds": ds, "id": s.id, "ori": ori, "seam_truth": float(seam_ratio(block, r0))}
        for m, S in (("mean", mu[None, r0:]), ("ffbs", X), ("quilt", Q)):
            q = E.quantities(S, np.ones(S.shape[-2:], bool))
            for k in QS:
                row[f"{k}|t"] = float(t[k])
                row[f"{k}|{m}|m"] = float(q[k].mean())
                row[f"{k}|{m}|s"] = float(q[k].std())
                row[f"{k}|{m}|lo"], row[f"{k}|{m}|hi"] = (float(np.percentile(q[k], 5)), float(np.percentile(q[k], 95)))
            ps = radial_logpsd(S)
            row[f"psd_truth|{m}"] = float(np.mean(np.sqrt(np.mean((ps - psd_t) ** 2, -1))))
            row[f"psd_ctx|{m}"] = float(np.mean(np.sqrt(np.mean((ps - psd_c) ** 2, -1))))
            row[f"w1|{m}"] = float(np.mean([wasserstein_distance(x.ravel(), truth.ravel()) for x in S[:16]]) / sd_ctx)
            full = np.concatenate([np.broadcast_to(block[:r0], (S.shape[0],) + block[:r0].shape), S], 1)
            row[f"seam|{m}"] = float(np.mean(seam_ratio(full, r0)))
        rows.append(row)
        print(s.id, ori, {m: round(row[f"psd_truth|{m}"], 1) for m in ("mean", "ffbs", "quilt")}, flush=True)
    df = pd.DataFrame(rows)
    df.to_csv(os.path.join(OUT, "rows.csv"), index=False)
    report(df)


def conformal_q(df, m, k, exclude_id):
    o = df[df.id != exclude_id]
    a = ((o[f"{k}|t"] - o[f"{k}|{m}|m"]).abs() / o[f"{k}|{m}|s"].clip(lower=1e-12)).values
    n = len(a)
    return float(np.quantile(a, min(1.0, math.ceil(0.9 * (n + 1)) / n)))


def report(df):
    L = [f"E43 / Phase 6 — cutoff realisations on {len(df)} synthetic 77-row holdout bands ({df.id.nunique()} non-lockbox cutoff images × 2 "
         "orientations). 64 realisations per method; mean = Kalman mean fill (plug-in).\n",
         "### Metrology of the band\n",
         "| quantity | method | rel. error of estimate | ensemble / truth (median) | raw 5–95 % coverage | conformal 90 % coverage | conformal rel. width |",
         "|---|---|---|---|---|---|---|"]
    for k in QS:
        for m in ("mean", "ffbs", "quilt"):
            rel = ((df[f"{k}|{m}|m"] - df[f"{k}|t"]).abs() / df[f"{k}|t"].abs()).median()
            ratio = (df[f"{k}|{m}|m"] / df[f"{k}|t"]).median()
            if m == "mean":
                L.append(f"| {k} | mean fill | {rel:.2f} | {ratio:.2f} | – | – | – |")
                continue
            raw = ((df[f"{k}|{m}|lo"] <= df[f"{k}|t"]) & (df[f"{k}|t"] <= df[f"{k}|{m}|hi"])).mean()
            qs = np.array([conformal_q(df, m, k, i) for i in df.id])
            lo, hi = df[f"{k}|{m}|m"] - qs * df[f"{k}|{m}|s"], df[f"{k}|{m}|m"] + qs * df[f"{k}|{m}|s"]
            conf = ((lo <= df[f"{k}|t"]) & (df[f"{k}|t"] <= hi)).mean()
            wid = ((hi - lo) / df[f"{k}|t"].abs()).median()
            L.append(f"| {k} | {m} | {rel:.2f} | {ratio:.2f} | {raw:.2f} | {conf:.2f} | {wid:.2f} |")
    L += ["\n### Realism of the band (median over cases; lower is better except seam ratio → truth value)\n",
          "| method | log-PSD dist. to truth band (dB) | log-PSD dist. to context (dB) | Wasserstein / context std | seam ratio |",
          "|---|---|---|---|---|"]
    for m in ("mean", "ffbs", "quilt"):
        L.append(f"| {m} | {df[f'psd_truth|{m}'].median():.1f} | {df[f'psd_ctx|{m}'].median():.1f} | "
                 f"{df[f'w1|{m}'].median():.3f} | {df[f'seam|{m}'].median():.2f} |")
    L.append(f"| truth band (reference) | 0 | – | 0 | {df['seam_truth'].median():.2f} |")
    L.append("\n### Per dataset: log-PSD distance to truth (dB) mean / ffbs / quilt; Rdq ensemble/truth ffbs / quilt\n")
    for ds, g in df.groupby("ds"):
        L.append(f"- {ds} ({len(g)} cases): " + " / ".join(f"{g[f'psd_truth|{m}'].median():.1f}" for m in ("mean", "ffbs", "quilt"))
                 + "; Rdq " + " / ".join(f"{(g[f'Rdq|{m}|m'] / g['Rdq|t']).median():.2f}" for m in ("ffbs", "quilt")))
    txt = "\n".join(L)
    print(txt)
    open(os.path.join(H.LOG_DIR, "e43_cutoff_quilting.md"), "w").write(txt)


def science():
    """Add cutoff-band columns (all cutoff images, real 77-row band) to outputs/final/science_report.csv."""
    df_v = pd.read_csv(os.path.join(OUT, "rows.csv"))
    path = os.path.join(C.DEFAULT_OUT_DIR, "final", "science_report.csv")
    sr = pd.read_csv(path)
    for ds in DS:
        fin = C.load_predictions(os.path.join(C.DEFAULT_OUT_DIR, "final", "final_v3", f"predictions_{ds}.npz"))
        for s in H.samples(ds):
            if s.kind != "cutoff":
                continue
            r0 = C.cutoff_row(s.mask)
            z = np.nan_to_num(s.z)
            mu, X, Q, _ = models(z, r0, z.shape[0], s)
            np.savez_compressed(os.path.join(OUT, f"{s.id}_quilt.npz"), quilt=Q[:8].astype(np.float32), ffbs=X[:8].astype(np.float32))
            plug = E.quantities((fin[s.id]["mean"][r0:] - s.center) / s.scale, np.ones((z.shape[0] - r0, z.shape[1]), bool))
            i = sr.index[sr.id == s.id][0]
            for m, S in (("ffbs", X), ("quilt", Q)):
                q = E.quantities(S, np.ones(S.shape[-2:], bool))
                for k in QS:
                    qq = conformal_q(df_v, m, k, s.id)
                    mm, sd = float(q[k].mean()), float(q[k].std())
                    sr.loc[i, f"band_{k}_{m}"] = mm * s.scale
                    sr.loc[i, f"band_{k}_{m}_lo90"] = (mm - qq * sd) * s.scale
                    sr.loc[i, f"band_{k}_{m}_hi90"] = (mm + qq * sd) * s.scale
            for k in QS:
                sr.loc[i, f"band_{k}_meanfill"] = float(plug[k]) * s.scale
            print(s.id, "done", flush=True)
    sr.to_csv(path, index=False)
    print("->", path)


def figures():
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    od = os.path.join(C.DEFAULT_OUT_DIR, "final", "view", "cutoff_quilting")
    os.makedirs(od, exist_ok=True)
    for ds in DS:
        fin = C.load_predictions(os.path.join(C.DEFAULT_OUT_DIR, "final", "final_v3", f"predictions_{ds}.npz"))
        for s in H.samples(ds):
            p = os.path.join(OUT, f"{s.id}_quilt.npz")
            if s.kind != "cutoff" or not os.path.exists(p):
                continue
            q = np.load(p)
            r0 = C.cutoff_row(s.mask)
            top = np.nan_to_num(s.z[:r0]) * s.scale + s.center
            panels = [("final_v3 mean", fin[s.id]["mean"])] + [
                (f"quilted sample {j + 1}", np.vstack([top, q["quilt"][j] * s.scale + s.center])) for j in range(3)] + [
                ("Kalman FFBS sample", np.vstack([top, q["ffbs"][0] * s.scale + s.center]))]
            vmin, vmax = np.percentile(top, [1, 99])
            fig, ax = plt.subplots(1, 5, figsize=(20, 4.4))
            for a, (t, im) in zip(ax, panels):
                a.imshow(im, cmap="afmhot" if ds != "stem" else "gray", vmin=vmin, vmax=vmax)
                a.axhline(r0 - 0.5, color="cyan", lw=0.8, ls="--")
                a.set_title(t); a.axis("off")
            fig.suptitle(f"{s.id} — intact rows above the dashed line; below: fills (quilted samples are for analysis, not the scored mean)")
            fig.tight_layout()
            fig.savefig(os.path.join(od, f"{s.id}.png"), dpi=90)
            plt.close(fig)
    print("->", od)


if __name__ == "__main__":
    torch.set_num_threads(4)
    {"validate": validate, "science": science, "figures": figures}[sys.argv[1]]()
