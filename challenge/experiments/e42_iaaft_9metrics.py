"""
E42 (requested as "E40_iaaft"; E40 is taken by the slow-kernel Kalman) — rapid feasibility screen:
frequency-budget conditioned IAAFT surrogate ensembles vs final_v2 on all 9 official metrics.

Deviations from the requested plan, forced by the data we have:
  * The 5 "complete example images" exist only as a server-rendered PNG (colour-mapped, 8 bit, and fetching it is a server
    call), so no raw complete images are available. Ground truth comes instead from the standard local protocol: non-lockbox
    images, hides with the REAL mask geometry of each kind (H.hides: the same hides as every E-experiment, incl. E24).
    One image per (dataset, mask kind), 2 hide draws each (needed for per-image cross-draw self-calibration) -> 60 hides.
  * Step 1 uses the intact rows of each dataset's (non-lockbox) cutoff image as the "complete" region.
  * SSIM is computed locally (skimage, gaussian window, data range = visible range) and averaged over the hidden pixels.
Zero server calls, zero lockbox images. Outputs -> outputs/feasibility/e42_iaaft/, logs/validation/e42_iaaft.md.
"""
import json
import os
import sys
import time

import numpy as np
import torch
from skimage.metrics import structural_similarity

import harness as H
import common as C
from kalman import kalman_rows, FixedHyper

DS = ["kpfm", "stem", "afm_height", "pfm_amplitude", "topography"]
KINDS = ["scan_lines", "random_lines", "lakes", "blobs", "dropped_pixels", "cutoff"]
LOCK = set(json.load(open(os.path.join(H.LOG_DIR, "lockbox.json")))["ids"])
FH = FixedHyper(os.path.join(H.LOG_DIR, "gp_hyper_v1.json"))
OUT = os.path.join(H.CH, "outputs", "feasibility", "e42_iaaft")
METRICS = ["nrmse", "nmae", "psnr", "ssim", "pearson", "crps", "calib_error", "coverage_90", "unc_err_corr"]
METHODS = ["final_v2", "iaaft_peaks", "iaaft_full", "fused_v2_iaaft"]
K, ITERS, PAD = 24, 25, 128
dev = torch.device("cuda" if torch.cuda.is_available() else "cpu")


# ----------------------------------------------------------------------------- spectra
def hann2(h, w):
    return np.outer(np.hanning(h), np.hanning(w))


def radial_k(h, w):
    ky, kx = np.meshgrid(np.fft.fftfreq(h), np.fft.fftfreq(w), indexing="ij")
    return np.sqrt(kx ** 2 + ky ** 2) / 0.5            # in units of the Nyquist frequency


def psd_direct(x):
    x = (x - x.mean()) * hann2(*x.shape)
    return np.abs(np.fft.fft2(x)) ** 2 / (hann2(*x.shape) ** 2).sum()


def psd_deconv(z, vis, shape=None):
    """Mask-deconvolved PSD: autocovariance of zero-filled data / autocorrelation of the mask (linear, zero padded),
    Hann-tapered in lag, FFT on the grid `shape` (default: the data's own)."""
    h, w = z.shape
    H2, W2 = 2 * h, 2 * w
    zc = np.where(vis, z - z[vis].mean(), 0.0)
    Fz, Fm = np.fft.fft2(zc, (H2, W2)), np.fft.fft2(vis.astype(float), (H2, W2))
    num, den = np.real(np.fft.ifft2(np.abs(Fz) ** 2)), np.real(np.fft.ifft2(np.abs(Fm) ** 2))
    R = num / np.maximum(den, 0.05 * den.max())          # pair-count floor: lags with < 5 % support are unreliable
    gh, gw = shape or (h, w)
    ly, lx = np.fft.fftfreq(gh) * gh, np.fft.fftfreq(gw) * gw
    LY, LX = np.meshgrid(ly.astype(int), lx.astype(int), indexing="ij")
    ok = (np.abs(LY) < h) & (np.abs(LX) < w)
    taper = np.cos(np.pi * np.clip(np.abs(LY) / h, 0, 1) / 2) ** 2 * np.cos(np.pi * np.clip(np.abs(LX) / w, 0, 1) / 2) ** 2
    Rg = np.where(ok, R[LY % H2, LX % W2], 0.0) * taper
    return np.clip(np.real(np.fft.fft2(Rg)), 0, None)


def radial_median(P, nb=64):
    k = radial_k(*P.shape)
    b = np.minimum((k / k.max() * nb).astype(int), nb - 1)
    med = np.array([np.median(P[b == i]) if (b == i).any() else 0 for i in range(nb)])
    return med[b], b


def local_median(P, size=9):
    from scipy.ndimage import median_filter
    sh = np.fft.fftshift(np.log(np.maximum(P, 1e-30)))
    return np.exp(np.fft.ifftshift(median_filter(sh, size=size, mode="wrap")))


def peak_set(P, n_low=2, prom=14.4):
    """Characteristic peaks = bins whose power exceeds `prom` x the radial median at the same |k|
    (background = 9x9 local median of the log spectrum, robust to the strong scan-direction anisotropy; periodogram bins are
    ~exponential, P/median > 14.4 = P/mean > 10 has p = 4.5e-5 per bin), plus the n_low lowest modes.
    (The literal 'floor + 3 MAD' rule flags thousands of low-k bins on these red spectra - see Step 1.)"""
    rm = local_median(P)
    k = radial_k(*P.shape)
    m = (P > prom * np.maximum(rm, 1e-30)) & (k > 0.02)
    ky, kx = np.meshgrid(np.fft.fftfreq(P.shape[0]) * P.shape[0], np.fft.fftfreq(P.shape[1]) * P.shape[1], indexing="ij")
    m |= np.maximum(np.abs(ky), np.abs(kx)) <= n_low
    m[0, 0] = False
    return m


def literal_peaks(P):
    k = radial_k(*P.shape)
    fl = P[k > 0.35]
    return (P > np.median(fl) + 3 * 1.4826 * np.median(np.abs(fl - np.median(fl)))) & (k > 0)


def radial_profile(P, nb=64):
    _, b = radial_median(P, nb)
    return np.array([P[b == i].mean() if (b == i).any() else np.nan for i in range(nb)])


def step1():
    lines = ["### Step 1 — spectral identifiability screen (intact rows of each dataset's non-lockbox cutoff image)\n",
             "| dataset | image | intact block | PNR literal (max non-DC / HF floor) | top-1 % energy share | bins flagged by literal floor+3MAD rule "
             "| prominent peaks (P > 14.4× local 9×9 median) | max prominence | masked vs unmasked deconv PSD, radial RMS dB (scan_lines / lakes) "
             "| peaks only in deconv (leakage) |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    S = {ds: H.samples(ds) for ds in DS}
    out = {}
    for ds in DS:
        s = next(s for s in S[ds] if s.kind == "cutoff" and s.id not in LOCK)
        r0 = C.cutoff_row(s.mask)
        block = np.nan_to_num(s.z)[:r0]
        P = psd_direct(block)
        k = radial_k(*P.shape)
        nd = P.copy(); nd[0, 0] = 0
        pnr = nd.max() / np.median(P[k > 0.35])
        flat = np.sort(nd.ravel())[::-1]
        top1 = flat[: max(1, flat.size // 100)].sum() / flat.sum()
        pk = peak_set(P, n_low=0)
        rm = local_median(P)
        prom = float((P / np.maximum(rm, 1e-30))[k > 0.02].max())
        Pi = psd_deconv(block, np.ones_like(block, bool))      # same estimator, nothing missing
        pki = peak_set(Pi, n_low=0)
        res = []
        for kind in ("scan_lines", "lakes"):
            donor = next(x for x in S[ds] if x.kind == kind)
            vis = ~donor.mask[:r0]
            Pd = psd_deconv(block, vis)
            a, b = radial_profile(Pd), radial_profile(Pi)
            sel = np.arange(64) >= 1
            d = 10 * np.log10(np.maximum(a[sel], 1e-30) / b[sel])
            pkd = peak_set(Pd, n_low=0)
            res.append((float(np.sqrt(np.nanmean(d ** 2))), int((pkd & ~pki).sum())))
        out[ds] = dict(id=s.id, rows=int(r0), pnr=float(pnr), top1=float(top1), n_peaks=int(pk.sum()), prom=prom, leak=res)
        lines.append(f"| {ds} | {s.id} | {r0}×256 | {pnr:.2g} | {top1:.2f} | {int(literal_peaks(P).sum())} | {int(pk.sum())} | {prom:.0f} | "
                     f"{res[0][0]:.1f} / {res[1][0]:.1f} | {res[0][1]} / {res[1][1]} |")
    return "\n".join(lines), out


# ----------------------------------------------------------------------------- IAAFT ensembles
def mirror(x):
    return np.pad(x, PAD, mode="symmetric")


def iaaft(z, known, x0, A, constrain, q_vals=None, seed=0):
    """K conditioned surrogates on the mirror-padded grid. z/known/x0 are padded arrays; A the target amplitude;
    constrain: boolean mask of frequency bins whose amplitude is imposed. q_vals: sorted visible values for
    quantile matching of the unknown pixels (iaaft_full). -> (K, H, W) numpy"""
    g = torch.Generator(device=dev).manual_seed(seed)
    Z, KN = torch.tensor(z, device=dev), torch.tensor(known, device=dev)
    At, Ct = torch.tensor(A, device=dev), torch.tensor(constrain, device=dev)
    X0 = torch.tensor(x0, device=dev)
    theta = torch.rand((K,) + A.shape, generator=g, device=dev, dtype=torch.float64) * 2 * np.pi
    G = torch.real(torch.fft.ifft2(At * Ct * torch.exp(1j * theta)))
    X = torch.where(KN, Z, X0 + G)
    Q = None if q_vals is None else torch.tensor(q_vals, device=dev)
    unk = ~KN
    for _ in range(ITERS):
        F = torch.fft.fft2(X)
        amp = torch.abs(F)
        F = torch.where(Ct, At * F / torch.clamp(amp, min=1e-12), F)
        X = torch.real(torch.fft.ifft2(F))
        if Q is not None:                                     # rank-order the unknown pixels onto the visible quantiles
            v = X[:, unk]
            ranks = torch.argsort(torch.argsort(v, dim=1), dim=1).double() / max(v.shape[1] - 1, 1)
            idx = (ranks * (Q.numel() - 1)).round().long()
            X[:, unk] = Q[idx]
        X = torch.where(KN, Z, X)
    return X.cpu().numpy()


def case(s, d, h, base):
    """One hide -> dict method -> (mu, sd) at h, plus full-image means for SSIM."""
    z = np.nan_to_num(s.z)
    ctx = ~s.mask & ~h
    hp = FH.hyper(s, z)
    mk, _, _ = kalman_rows(z, ctx, np.exp(-1 / 8), hp.sf2 + hp.sc2, hp.lx, hp.sn2, float(z[ctx].mean()), dev.type)
    x0 = np.where(ctx, z, mk)
    x0[h] = base["mu"]                                        # final_v2 (fused) mean inside the hide
    zp, kp, x0p = mirror(np.where(ctx, z, 0.0)), mirror(ctx), mirror(x0)
    shape = zp.shape
    if s.kind == "cutoff":                                    # intact rows only
        r0 = min(C.cutoff_row(s.mask), int(np.argmax(h.any(1))))
        P = psd_deconv(z[:r0], ctx[:r0], shape)
    else:
        P = psd_deconv(z, ctx, shape)
    P = P * (shape[0] * shape[1])                             # expected |FFT|^2 on the padded grid
    A = np.sqrt(P)
    pk = peak_set(P)
    mean_vis = z[ctx].mean()
    res = {}
    for name, cons, q in (("iaaft_peaks", pk, None), ("iaaft_full", np.ones_like(pk), np.sort(z[ctx]))):
        cons = cons.copy(); cons[0, 0] = False
        Xs = iaaft(zp - mean_vis * kp, kp, x0p - mean_vis, A, cons, None if q is None else q - mean_vis, seed=d)
        Xs = Xs[:, PAD:-PAD, PAD:-PAD] + mean_vis
        res[name] = (Xs.mean(0), Xs.std(0))
    return x0, res


def ssim_hidden(truth_full, pred_full, h, R):
    _, smap = structural_similarity(truth_full, pred_full, data_range=R if R > 0 else 1.0, gaussian_weights=True,
                                    sigma=1.5, use_sample_covariance=False, full=True)
    return float(smap[h].mean())


def step2(budget):
    os.makedirs(OUT, exist_ok=True)
    t0 = time.time()
    for ds in DS:
        p = os.path.join(OUT, f"{ds}.npz")
        if os.path.exists(p):
            continue
        if time.time() - t0 > budget:
            print("budget spent; rerun to continue", flush=True)
            return False
        g = {(r["id"], r["draw"]): r for r in H.load(os.path.join(H.CACHE, "gp", f"{ds}_d2_s0.npz"))}
        kk = {(r["id"], r["draw"]): r for r in H.load(os.path.join(H.CACHE, "kalman", f"{ds}_d2_s0.npz"))}
        hd = [(s, d, h) for s, d, h in H.hides(ds, 2) if s.id not in LOCK]
        pick = {}
        for s, d, h in hd:
            pick.setdefault(s.kind, s.id)
        recs = {m: [] for m in METHODS}
        ssim = {m: {} for m in METHODS}
        for s, d, h in hd:
            if pick[s.kind] != s.id:
                continue
            a, b = g[(s.id, d)], kk[(s.id, d)]
            wa, wb = 1 / a["sd"] ** 2, 1 / b["sd"] ** 2
            base = dict(mu=(wa * a["mu"] + wb * b["mu"]) / (wa + wb),
                        sd=np.sqrt(1 / (wa + wb) + 0.25 * (a["mu"] - b["mu"]) ** 2))
            x0, res = case(s, d, h, base)
            z = np.nan_to_num(s.z)
            mus = {"final_v2": (base["mu"], base["sd"])}
            for n in ("iaaft_peaks", "iaaft_full"):
                mus[n] = (res[n][0][h], np.maximum(res[n][1][h], 1e-6))
            m1, s1 = mus["final_v2"]
            m2, s2 = mus["iaaft_peaks"]
            w1, w2 = 1 / s1 ** 2, 1 / s2 ** 2
            mus["fused_v2_iaaft"] = ((w1 * m1 + w2 * m2) / (w1 + w2), np.sqrt(1 / (w1 + w2) + 0.25 * (m1 - m2) ** 2))
            truth_full = x0.copy(); truth_full[h] = z[h]
            for m, (mu, sd) in mus.items():
                recs[m].append(dict(id=s.id, kind=s.kind, draw=d, y=z[h], mu=mu, sd=sd, R=s.vis_range_z))
                pf = x0.copy(); pf[h] = mu
                ssim[m][(s.id, d)] = ssim_hidden(truth_full, pf, h, s.vis_range_z)
        rows = []
        for m in METHODS:
            for r in H.calibrate(recs[m], "image_xdraw"):
                met = C.image_metrics(r["y"], r["mu"], r["sd"], r["R"]) | {"ssim": ssim[m][(r["id"], r["draw"])]}
                rows.append(dict(method=m, ds=ds, id=r["id"], kind=r["kind"], draw=r["draw"], **met))
        json.dump(rows, open(p.replace(".npz", ".json"), "w"))
        np.savez(p, done=1)
        print(f"{ds}: {len(recs['final_v2'])} hides, {time.time() - t0:.0f}s", flush=True)
    return True


# ----------------------------------------------------------------------------- report
def agg(rows, ds=None, kind=None):
    """server-style: per image mean over draws -> mean per kind -> equal mean over kinds (-> mean over datasets)."""
    out = {}
    for m in METHODS:
        per_ds = []
        for d in ([ds] if ds else DS):
            R = [r for r in rows if r["method"] == m and r["ds"] == d and (kind is None or r["kind"] == kind)]
            if not R:
                continue
            kinds = {}
            for r in R:
                kinds.setdefault(r["kind"], {}).setdefault(r["id"], []).append(r)
            per_kind = [{x: np.mean([np.mean([q[x] for q in im]) for im in ims.values()]) for x in METRICS}
                        for ims in kinds.values()]
            per_ds.append({x: np.mean([p[x] for p in per_kind]) for x in METRICS})
        out[m] = {x: float(np.mean([p[x] for p in per_ds])) for x in METRICS}
    return out


def table(res, methods):
    hdr = "| method | " + " | ".join(METRICS) + " |\n|---|" + "---|" * len(METRICS) + "\n"
    return hdr + "\n".join(f"| {m} | " + " | ".join(f"{res[m][x]:.4f}" for x in METRICS) + " |" for m in methods)


def better(a, b, x):
    """is b better than a on metric x"""
    if x == "coverage_90":
        return abs(b[x] - 0.9) < abs(a[x] - 0.9)
    return b[x] > a[x] if x in ("psnr", "ssim", "pearson", "unc_err_corr") else b[x] < a[x]


def report(s1_txt):
    rows = sum((json.load(open(os.path.join(OUT, f"{ds}.json"))) for ds in DS), [])
    ov = agg(rows)
    best = min(("iaaft_peaks", "iaaft_full", "fused_v2_iaaft"), key=lambda m: ov[m]["crps"])
    L = ["# E42 — conditioned IAAFT surrogate ensembles vs final_v2 (rapid feasibility screen)\n",
         "Local only (0 server calls, 0 lockbox images). One non-lockbox image per (dataset, mask kind) × 2 real-geometry hides; "
         "all methods per-image self-calibrated (cross-draw). Mean over images → kinds (equal) → datasets (equal).\n", s1_txt,
         "\n### Table 1 — overall (5-dataset mean)\n", table(ov, METHODS),
         f"\n\nbest IAAFT variant by CRPS: **{best}**\n", "### Table 2 — per dataset (final_v2 vs best)\n"]
    for ds in DS:
        L += [f"\n**{ds}**\n", table(agg(rows, ds=ds), ["final_v2", best])]
    L.append("\n### Table 3 — per mask kind (final_v2 vs best; mean over datasets)\n")
    for k in KINDS:
        L += [f"\n**{k}**\n", table(agg(rows, kind=k), ["final_v2", best])]
    # gates
    a = ov["final_v2"]
    verdict = []
    for m in ("iaaft_peaks", "iaaft_full", "fused_v2_iaaft"):
        b = ov[m]
        crps_gain = (a["crps"] - b["crps"]) / a["crps"]
        two = sum(better(a, b, x) for x in ("nrmse", "ssim", "pearson", "unc_err_corr"))
        ok = crps_gain >= 0.015 and two >= 2 and b["calib_error"] <= a["calib_error"] and not better(b, a, "coverage_90")
        verdict.append(f"- {m}: CRPS {100 * crps_gain:+.1f} %, better on {two}/4 of (nrmse, ssim, pearson, unc_err_corr), "
                       f"CalErr {a['calib_error']:.4f}→{b['calib_error']:.4f}, Cov90 {a['coverage_90']:.3f}→{b['coverage_90']:.3f}"
                       f" → {'**PROMOTE**' if ok else 'no promote'}")
    f = ov["fused_v2_iaaft"]
    unc_only = (f["unc_err_corr"] - a["unc_err_corr"] >= 0.02) and f["crps"] < a["crps"]
    per_ds = {ds: agg(rows, ds=ds) for ds in DS}
    kill = all(not better(per_ds[ds]["final_v2"], per_ds[ds][m], x) or
               abs(per_ds[ds][m][x] - per_ds[ds]["final_v2"][x]) < 1e-4
               for ds in DS for m in ("iaaft_peaks", "iaaft_full", "fused_v2_iaaft") for x in ("crps", "nrmse", "ssim"))
    L += ["\n### Gates\n"] + verdict + [f"- uncertainty-only signal (fused: ΔUncErr r ≥ +0.02 and lower CRPS): {'YES' if unc_only else 'no'}",
                                         f"- KILL (final_v2 wins or ties CRPS, NRMSE, SSIM in every dataset, every variant): {'YES' if kill else 'no'}"]
    txt = "\n".join(L)
    print(txt)
    open(os.path.join(OUT, "e42_iaaft.md"), "w").write(txt)
    open(os.path.join(H.LOG_DIR, "e42_iaaft.md"), "w").write(txt)


if __name__ == "__main__":
    torch.set_num_threads(4)
    cmd = sys.argv[1] if len(sys.argv) > 1 else "all"
    if cmd in ("step1", "all"):
        s1_txt, s1 = step1()
        os.makedirs(OUT, exist_ok=True)
        open(os.path.join(OUT, "step1.md"), "w").write(s1_txt)
        print(s1_txt, flush=True)
    if cmd in ("step2", "all"):
        if not step2(float(sys.argv[sys.argv.index("--budget") + 1]) if "--budget" in sys.argv else 530):
            sys.exit(0)
    if cmd in ("report", "all"):
        report(open(os.path.join(OUT, "step1.md")).read())
