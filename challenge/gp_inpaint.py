"""
Method 1: local Gaussian-process inpainting with calibrated uncertainty.

Per image:
  1. normalise (median / std of the visible pixels)
  2. fit an anisotropic Matern-5/2 kernel (row and column length scales, signal and noise
     variance) by maximising the marginal likelihood on random visible windows
  3. predict every missing pixel with an exact GP on local tiles: each tile is conditioned on
     the visible pixels in a window around it. A constant-kernel term models the unknown local
     mean, so far from any data (deep in a cutoff or a lake) the std grows to the image's spread.
  4. validation: hide extra visible pixels shaped like the image's mask kind, predict them,
     and fit one std scale per mask kind so that coverage is right at 50/80/90/95 %.

Run (terminal or Jupyter `%run`):
    python gp_inpaint.py --datasets pfm_amplitude --check
    python gp_inpaint.py --datasets all --check --maps-per-group 2

Outputs (default challenge/outputs/gp/<tag>/; metrics also appended to outputs/results.csv,
see compare.py):
    predictions_<dataset>.npz   mean/std for every image (scoring_client.check format)
    calibration_<dataset>.json  std scale per mask kind + local validation metrics
    server_<dataset>.json       server scores (with --check)
"""

import argparse
import math
import os
import time

import numpy as np
import torch

import common as C


# ---------------------------------------------------------------------------
# GP core (torch, float64; runs on GPU if available)
# ---------------------------------------------------------------------------

def matern52(X1, X2, ly, lx):
    """X1 (..., n, 2), X2 (..., m, 2) pixel coords (row, col) -> (..., n, m) correlation."""
    dy = (X1[..., :, None, 0] - X2[..., None, :, 0]) / ly
    dx = (X1[..., :, None, 1] - X2[..., None, :, 1]) / lx
    d = torch.sqrt((dy * dy + dx * dx).clamp_min(1e-12))
    s = math.sqrt(5.0) * d
    return (1 + s + s * s / 3) * torch.exp(-s)


class Hyper:
    """Kernel: sf2 * Matern52(ly, lx) + sc2 (constant: unknown local mean) + sn2 * I."""

    def __init__(self, ly, lx, sf2, sn2, sc2, mean):
        self.ly, self.lx, self.sf2, self.sn2, self.sc2, self.mean = ly, lx, sf2, sn2, sc2, mean

    def __repr__(self):
        return (f"ly={self.ly:.2f} lx={self.lx:.2f} sf2={self.sf2:.3f} "
                f"sn2={self.sn2:.4f} sc2={self.sc2:.3f}")


def _grid_coords(rows, cols):
    return np.stack([rows, cols], axis=-1).astype(np.float64)


def fit_hyper(z, vis, rng, device, n_windows=6, win=40, n_pts=350, steps=100, lr=0.08):
    """Maximise the GP marginal likelihood on a batch of random visible windows."""
    H, W = z.shape
    zg = z[vis]
    gmean, gvar = float(zg.mean()), float(zg.var())
    Xs, Ys = [], []
    for _ in range(200):
        if len(Xs) >= n_windows:
            break
        y0, x0 = rng.integers(0, H - win + 1), rng.integers(0, W - win + 1)
        r, c = np.nonzero(vis[y0:y0 + win, x0:x0 + win])
        if r.size < n_pts:
            continue
        idx = rng.choice(r.size, n_pts, replace=False)
        r, c = r[idx] + y0, c[idx] + x0
        Xs.append(_grid_coords(r, c))
        vals = z[r, c]
        Ys.append(vals - vals.mean())
    if not Xs:   # very sparse image: one window from all visible pixels
        r, c = np.nonzero(vis)
        idx = rng.choice(r.size, min(n_pts, r.size), replace=False)
        Xs, Ys = [_grid_coords(r[idx], c[idx])], [z[r[idx], c[idx]] - z[r[idx], c[idx]].mean()]

    X = torch.tensor(np.stack(Xs), device=device)
    Y = torch.tensor(np.stack(Ys), device=device)
    n = X.shape[1]
    wvar = float(Y.var())
    raw = torch.tensor([math.log(3.0), math.log(3.0), math.log(max(wvar, 1e-6)),
                        math.log(max(0.05 * wvar, 1e-6))], device=device, dtype=torch.float64,
                       requires_grad=True)
    opt = torch.optim.Adam([raw], lr=lr)
    eye = torch.eye(n, device=device, dtype=torch.float64)

    def unpack(p):
        ly = p[0].exp().clamp(0.3, 60)
        lx = p[1].exp().clamp(0.3, 60)
        sf2 = p[2].exp().clamp_min(1e-6)
        sn2 = p[3].exp().clamp_min(1e-6)
        return ly, lx, sf2, sn2

    for _ in range(steps):
        opt.zero_grad()
        ly, lx, sf2, sn2 = unpack(raw)
        K = sf2 * matern52(X, X, ly, lx) + (sn2 + 1e-6) * eye
        L = torch.linalg.cholesky(K)
        a = torch.cholesky_solve(Y[..., None], L)
        nll = 0.5 * (Y[..., None] * a).sum((-1, -2)) + torch.log(torch.diagonal(L, dim1=-2, dim2=-1)).sum(-1)
        loss = nll.mean() / n
        loss.backward()
        opt.step()

    ly, lx, sf2, sn2 = (float(v) for v in unpack(raw.detach()))
    # variance of the local mean around the global mean: what the windows' mean removal hid
    sc2 = max(gvar - sf2 - sn2, 0.1 * gvar)
    return Hyper(ly, lx, sf2, sn2, sc2, gmean)


@torch.no_grad()
def gp_predict(z, vis, target, hp, device, tile=24, margin=12, max_ctx=2500, rng=None):
    """Predictive mean and std (normalised units) at `target` pixels; elsewhere 0 / 0."""
    H, W = z.shape
    mu = np.zeros((H, W))
    sd = np.zeros((H, W))
    prior_var = hp.sf2 + hp.sc2 + hp.sn2
    rng = rng or np.random.default_rng(0)
    for ty in range(0, H, tile):
        for tx in range(0, W, tile):
            tgt = target[ty:ty + tile, tx:tx + tile]
            if not tgt.any():
                continue
            tr, tc = np.nonzero(tgt)
            tr, tc = tr + ty, tc + tx
            y0, y1 = max(0, ty - margin), min(H, ty + tile + margin)
            x0, x1 = max(0, tx - margin), min(W, tx + tile + margin)
            cr, cc = np.nonzero(vis[y0:y1, x0:x1])
            cr, cc = cr + y0, cc + x0
            if cr.size < 5:
                mu[tr, tc] = hp.mean
                sd[tr, tc] = math.sqrt(prior_var)
                continue
            if cr.size > max_ctx:
                idx = rng.choice(cr.size, max_ctx, replace=False)
                cr, cc = cr[idx], cc[idx]
            Xc = torch.tensor(_grid_coords(cr, cc), device=device)
            Xt = torch.tensor(_grid_coords(tr, tc), device=device)
            yc = torch.tensor(z[cr, cc] - hp.mean, device=device)
            Kcc = hp.sf2 * matern52(Xc, Xc, hp.ly, hp.lx) + hp.sc2
            Kcc += (hp.sn2 + 1e-6) * torch.eye(Xc.shape[0], device=device, dtype=torch.float64)
            Ktc = hp.sf2 * matern52(Xt, Xc, hp.ly, hp.lx) + hp.sc2
            L = torch.linalg.cholesky(Kcc)
            alpha = torch.cholesky_solve(yc[:, None], L)[:, 0]
            V = torch.linalg.solve_triangular(L, Ktc.T, upper=False)
            m = Ktc @ alpha + hp.mean
            var = (prior_var - (V * V).sum(0)).clamp_min(hp.sn2)
            mu[tr, tc] = m.cpu().numpy()
            sd[tr, tc] = var.sqrt().cpu().numpy()
    return mu, sd


# ---------------------------------------------------------------------------
# Driver
# ---------------------------------------------------------------------------

def run_dataset(ds, samples, args, device):
    print(f"\n=== {ds}: {len(samples)} images ===")
    pool = C.build_pool(samples)
    hides = dict((s.id, h) for s, h in C.validation_hides(samples, pool, seed=args.seed))
    holdout = C.split_holdout(samples, args.holdout_frac, args.seed)

    raw_preds, val, val_ranges, val_ids, params = {}, [], [], [], {}
    t0 = time.time()
    for i, s in enumerate(samples):
        z = np.nan_to_num(s.z)
        vis = ~s.mask
        rng = np.random.default_rng(args.seed)
        hp = fit_hyper(z, vis, rng, device, n_windows=args.fit_windows, n_pts=args.fit_points,
                       steps=args.fit_steps)
        params[s.id] = vars(hp)

        # test prediction at the missing pixels
        mu, sd = gp_predict(z, vis, s.mask, hp, device, args.tile, args.margin, rng=rng)
        raw_preds[s.id] = (mu, sd)

        # validation: hide extra visible pixels, predict them
        hide = hides[s.id]
        mu_v, sd_v = gp_predict(z, vis & ~hide, hide, hp, device, args.tile, args.margin, rng=rng)
        val.append((s.kind, z[hide], mu_v[hide], sd_v[hide]))
        val_ranges.append(s.vis_range_z)
        val_ids.append(s.id)
        print(f"  [{i + 1:>3}/{len(samples)}] {s.id:<22} {s.kind:<15} {hp}   "
              f"({time.time() - t0:.0f}s)")

    C.evaluate(val, val_ranges, None, f"{ds}: local validation, raw GP std")
    alphas = C.fit_scales(val)
    print("std scale per mask kind:", {k: round(v, 3) for k, v in alphas.items()})
    summ = C.evaluate(val, val_ranges, alphas, f"{ds}: local validation, calibrated (in-sample)")
    C.record(summ, "gp", args.tag, ds, "local_allimages_cal")

    # same holdout images and masks as the U-Net scripts, for an apples-to-apples comparison
    sel = [j for j, sid in enumerate(val_ids) if sid in holdout]
    if sel:
        hv, hr = [val[j] for j in sel], [val_ranges[j] for j in sel]
        C.record(C.evaluate(hv, hr, None, f"{ds}: holdout draw 0, raw"),
                 "gp", args.tag, ds, "local_holdout_d0_raw")
        C.record(C.evaluate(hv, hr, alphas, f"{ds}: holdout draw 0, calibrated (compare with the U-Nets)"),
                 "gp", args.tag, ds, "local_holdout_d0_cal")

    preds = {}
    for s in samples:
        mu, sd = raw_preds[s.id]
        preds[s.id] = C.to_prediction(s, mu, sd * alphas.get(s.kind, 1.0))

    C.save_predictions(preds, os.path.join(args.out_dir, f"predictions_{ds}.npz"))
    C.save_json({"alphas": alphas, "local_validation": summ, "gp_params": params, "args": vars(args)},
                os.path.join(args.out_dir, f"calibration_{ds}.json"))
    if args.check:
        C.server_check(preds, ds, args.data_dir, args.maps_per_group,
                       os.path.join(args.out_dir, "error_maps"), "gp", args.tag, args.out_dir)
    return preds


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--datasets", nargs="+", default=["pfm_amplitude"],
                   help=f"one or more of {C.DATASETS}, or 'all'")
    p.add_argument("--data-dir", default=C.DEFAULT_DATA_DIR)
    p.add_argument("--out-dir", default=os.path.join(C.DEFAULT_OUT_DIR, "gp"))
    p.add_argument("--tile", type=int, default=24, help="prediction tile size (px)")
    p.add_argument("--margin", type=int, default=12, help="context margin around each tile (px)")
    p.add_argument("--fit-steps", type=int, default=100, help="Adam steps for the hyperparameters")
    p.add_argument("--fit-windows", type=int, default=6, help="random windows for the hyperparameter fit")
    p.add_argument("--fit-points", type=int, default=350, help="visible pixels per fit window")
    p.add_argument("--holdout-frac", type=float, default=0.2,
                   help="only for reporting the same holdout subset as the U-Net script")
    p.add_argument("--seed", type=int, default=0)
    p.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    p.add_argument("--tag", default=None, help="run name (default: timestamp); outputs go to <out-dir>/<tag>/")
    p.add_argument("--check", action="store_true", help="score on the server after predicting")
    p.add_argument("--maps-per-group", type=int, default=1, help="error-map rows per mask kind (0-3)")
    args = p.parse_args(argv)
    args.tag = args.tag or C.default_tag()
    args.out_dir = os.path.join(args.out_dir, args.tag)
    print(f"run '{args.tag}' -> {args.out_dir}  (results also appended to {C.RESULTS_CSV})")
    datasets = C.DATASETS if args.datasets == ["all"] else args.datasets
    device = torch.device(args.device)
    print(f"device: {device}")

    samples = C.load_samples(datasets, args.data_dir)
    for ds in datasets:
        run_dataset(ds, [s for s in samples if s.dataset == ds], args, device)


if __name__ == "__main__":
    main()
