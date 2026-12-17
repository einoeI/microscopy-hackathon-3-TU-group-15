"""
Method 2: self-supervised, mask-aware U-Net with an FFC (Fourier) bottleneck,
heteroscedastic (mean, std) output, trained with a Gaussian NLL, as a seed ensemble.

There are no clean images, so training is self-supervised on the masked images themselves:
every step hides extra VISIBLE pixels (shaped like the image's own mask kind) and the network
learns to predict them from the rest. One model is trained on all chosen datasets together;
dataset and mask kind are given to the network as extra input channels.

  input channels : masked image (normalised, 0 at missing) | missing mask | row coordinate |
                   one-hot dataset (5) | one-hot mask kind (6)
  output         : mean and std per pixel
  loss           : beta-NLL (Gaussian NLL weighted by var^beta, stops the mean being neglected)
  ensemble       : M seeds; mean = average of means, var = mean of vars + var of means
  calibration    : one std scale per mask kind, fitted on held-out images (never trained on)

Run (terminal or Jupyter `%run`), on a GPU:
    python unet_inpaint.py --datasets all --check
    python unet_inpaint.py --datasets pfm_amplitude stem --seeds 5 --steps 8000 --check

Outputs (default challenge/outputs/unet/<tag>/; metrics also appended to outputs/results.csv,
see compare.py):
    predictions_<dataset>.npz   mean/std for every image (scoring_client.check format)
    calibration.json            std scale per mask kind + local holdout metrics
    server_<dataset>.json       server scores (with --check)
    model_seed<k>.pt            trained weights
"""

import argparse
import math
import os
import time

import numpy as np
import torch
import torch.nn as nn
import torch.nn.functional as F

import common as C

N_IN = 3 + len(C.DATASETS) + len(C.KINDS)


# ---------------------------------------------------------------------------
# Model
# ---------------------------------------------------------------------------

def norm(c):
    return nn.GroupNorm(min(8, c), c)


class ConvBlock(nn.Module):
    def __init__(self, cin, cout):
        super().__init__()
        self.net = nn.Sequential(nn.Conv2d(cin, cout, 3, padding=1), norm(cout), nn.GELU(),
                                 nn.Conv2d(cout, cout, 3, padding=1), norm(cout), nn.GELU())

    def forward(self, x):
        return self.net(x)


class SpectralTransform(nn.Module):
    """Global branch of an FFC: 1x1 conv in the Fourier domain -> image-wide receptive field."""

    def __init__(self, c):
        super().__init__()
        self.conv = nn.Sequential(nn.Conv2d(2 * c, 2 * c, 1), norm(2 * c), nn.GELU())

    def forward(self, x):
        H, W = x.shape[-2:]
        f = torch.fft.rfft2(x.float(), norm="ortho")
        f = self.conv(torch.cat([f.real, f.imag], 1))
        re, im = f.chunk(2, 1)
        return torch.fft.irfft2(torch.complex(re, im), s=(H, W), norm="ortho")


class FFCBlock(nn.Module):
    """Residual block: local 3x3 branch + global spectral branch, fused by a 1x1 conv."""

    def __init__(self, c):
        super().__init__()
        self.local = nn.Sequential(nn.Conv2d(c, c, 3, padding=1), norm(c), nn.GELU())
        self.glob = SpectralTransform(c)
        self.fuse = nn.Sequential(nn.Conv2d(2 * c, c, 1), norm(c))

    def forward(self, x):
        return F.gelu(x + self.fuse(torch.cat([self.local(x), self.glob(x)], 1)))


class UNetFFC(nn.Module):
    def __init__(self, cin=N_IN, base=32, n_ffc=4):
        super().__init__()
        ch = [base, base * 2, base * 4, base * 8]
        self.enc = nn.ModuleList([ConvBlock(cin, ch[0]), ConvBlock(ch[0], ch[1]),
                                  ConvBlock(ch[1], ch[2]), ConvBlock(ch[2], ch[3])])
        self.down = nn.ModuleList([nn.Conv2d(c, c, 3, stride=2, padding=1) for c in ch[:3]])
        self.ffc = nn.Sequential(*[FFCBlock(ch[3]) for _ in range(n_ffc)])
        self.up = nn.ModuleList([nn.Conv2d(ch[i + 1], ch[i], 1) for i in range(3)])
        self.dec = nn.ModuleList([ConvBlock(2 * ch[i], ch[i]) for i in range(3)])
        self.head = nn.Conv2d(ch[0], 2, 1)

    def forward(self, x):
        skips = []
        for i in range(3):
            x = self.enc[i](x)
            skips.append(x)
            x = self.down[i](x)
        x = self.ffc(self.enc[3](x))
        for i in reversed(range(3)):
            x = F.interpolate(x, scale_factor=2, mode="bilinear", align_corners=False)
            x = self.dec[i](torch.cat([self.up[i](x), skips[i]], 1))
        out = self.head(x)
        mu = out[:, :1]
        sd = F.softplus(out[:, 1:]) + 1e-3
        return mu, sd


# ---------------------------------------------------------------------------
# Inputs
# ---------------------------------------------------------------------------

def make_input(z, in_mask, dataset, kind):
    """z: (H, W) normalised (NaN ok), in_mask: (H, W) bool missing -> (N_IN, H, W) float32."""
    H, W = z.shape
    x = np.zeros((N_IN, H, W), np.float32)
    x[0] = np.where(in_mask, 0.0, np.nan_to_num(z))
    x[1] = in_mask
    x[2] = np.linspace(-1, 1, H)[:, None]
    x[3 + C.DATASETS.index(dataset)] = 1
    x[3 + len(C.DATASETS) + C.KINDS.index(kind)] = 1
    return x


def augment(z, mask, kind, rng):
    """Flips that keep the scan geometry: rows stay rows; cutoff stays at the bottom."""
    if rng.random() < 0.5:
        z, mask = z[:, ::-1], mask[:, ::-1]
    if kind != "cutoff" and rng.random() < 0.5:
        z, mask = z[::-1], mask[::-1]
    return np.ascontiguousarray(z), np.ascontiguousarray(mask)


def make_batch(samples, pool, rng, batch, device):
    """Balanced over datasets: pick a dataset, then an image, then a training hide mask."""
    by_ds = {}
    for s in samples:
        by_ds.setdefault(s.dataset, []).append(s)
    names = sorted(by_ds)
    xs, ys, ts = [], [], []
    for _ in range(batch):
        group = by_ds[names[int(rng.integers(len(names)))]]
        s = group[int(rng.integers(len(group)))]
        z, mask = augment(s.z, s.mask, s.kind, rng)
        aug = C.Sample(s.id, s.dataset, s.kind, z, mask)
        hide = C.make_hide_mask(aug, rng, pool, train=True)
        xs.append(make_input(z, mask | hide, s.dataset, s.kind))
        ys.append(np.nan_to_num(z).astype(np.float32))
        ts.append(hide)
    to = lambda a: torch.from_numpy(np.stack(a)).to(device)
    return to(xs), to(ys)[:, None], to(ts)[:, None]


def beta_nll(mu, sd, y, target, beta=0.5):
    var = sd * sd
    nll = 0.5 * (torch.log(var) + (y - mu) ** 2 / var)
    if beta > 0:
        nll = nll * var.detach() ** beta
    t = target.float()
    return (nll * t).sum() / t.sum().clamp_min(1)


# ---------------------------------------------------------------------------
# Training and inference
# ---------------------------------------------------------------------------

def train_one(train_samples, pool, args, seed, device):
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    model = UNetFFC(base=args.base, n_ffc=args.n_ffc).to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=args.lr, total_steps=args.steps,
                                                pct_start=max(0.05, 3 / args.steps))
    t0, run = time.time(), []
    model.train()
    for step in range(1, args.steps + 1):
        x, y, t = make_batch(train_samples, pool, rng, args.batch, device)
        mu, sd = model(x)
        loss = beta_nll(mu, sd, y, t, args.beta)
        opt.zero_grad(set_to_none=True)
        loss.backward()
        nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step()
        sched.step()
        run.append(loss.item())
        if step % args.log_every == 0 or step == args.steps:
            print(f"  seed {seed} step {step:>6}/{args.steps}  loss {np.mean(run):.4f}  "
                  f"lr {sched.get_last_lr()[0]:.2e}  ({time.time() - t0:.0f}s)")
            run = []
    model.eval()
    return model


@torch.no_grad()
def predict(models, items, device, batch=8, tta=True):
    """items: list of (Sample, input-mask). Returns list of (mu, sd) full-image arrays (normalised).
    Ensemble (and horizontal-flip TTA) combined as a Gaussian mixture: var = E[var] + Var[mean]."""
    out = []
    for i in range(0, len(items), batch):
        chunk = items[i:i + batch]
        x = torch.from_numpy(np.stack([make_input(s.z, m, s.dataset, s.kind) for s, m in chunk])).to(device)
        mus, vars_ = [], []
        for model in models:
            for flip in ([False, True] if tta else [False]):
                xi = x.flip(-1) if flip else x
                mu, sd = model(xi)
                if flip:
                    mu, sd = mu.flip(-1), sd.flip(-1)
                mus.append(mu)
                vars_.append(sd * sd)
        mus, vars_ = torch.stack(mus), torch.stack(vars_)
        m = mus.mean(0)
        v = vars_.mean(0) + mus.var(0, unbiased=False)
        for j in range(len(chunk)):
            out.append((m[j, 0].cpu().numpy().astype(np.float64),
                        v[j, 0].sqrt().cpu().numpy().astype(np.float64)))
    return out


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--datasets", nargs="+", default=["all"],
                   help=f"one or more of {C.DATASETS}, or 'all' (all are used for training)")
    p.add_argument("--data-dir", default=C.DEFAULT_DATA_DIR)
    p.add_argument("--out-dir", default=os.path.join(C.DEFAULT_OUT_DIR, "unet"))
    p.add_argument("--seeds", type=int, default=3, help="ensemble size")
    p.add_argument("--steps", type=int, default=6000, help="training steps per seed")
    p.add_argument("--batch", type=int, default=8)
    p.add_argument("--lr", type=float, default=3e-4)
    p.add_argument("--base", type=int, default=32, help="channels of the first U-Net level")
    p.add_argument("--n-ffc", type=int, default=4, help="FFC blocks in the bottleneck (0 = plain U-Net)")
    p.add_argument("--beta", type=float, default=0.5, help="beta-NLL exponent (0 = plain NLL)")
    p.add_argument("--holdout-frac", type=float, default=0.2,
                   help="images per (dataset, kind) held out of training, for calibration")
    p.add_argument("--val-draws", type=int, default=4, help="hide masks per holdout image")
    p.add_argument("--no-tta", action="store_true", help="disable horizontal-flip test-time augmentation")
    p.add_argument("--seed", type=int, default=0, help="seed of the holdout split / validation masks")
    p.add_argument("--log-every", type=int, default=500)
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
    if device.type == "cpu":
        print("WARNING: no GPU, training will be slow")

    samples = C.load_samples(datasets, args.data_dir)
    pool = C.build_pool(samples)
    holdout = C.split_holdout(samples, args.holdout_frac, args.seed)
    train = [s for s in samples if s.id not in holdout]
    held = [s for s in samples if s.id in holdout]
    print(f"{len(samples)} images: {len(train)} train, {len(held)} holdout for calibration")

    # --- train the ensemble ---
    os.makedirs(args.out_dir, exist_ok=True)
    models = []
    for k in range(args.seeds):
        print(f"\n--- training model {k + 1}/{args.seeds} ---")
        model = train_one(train, pool, args, seed=1000 + k, device=device)
        torch.save(model.state_dict(), os.path.join(args.out_dir, f"model_seed{k}.pt"))
        models.append(model)

    # --- calibrate on the holdout images (draw 0 matches gp_inpaint.py's validation masks) ---
    vh = C.validation_hides(held, pool, seed=args.seed, n_draws=args.val_draws)
    vpred = predict(models, [(s, s.mask | h) for s, h in vh], device, tta=not args.no_tta)
    val = [(s.kind, np.nan_to_num(s.z)[h], mu[h], sd[h]) for (s, h), (mu, sd) in zip(vh, vpred)]
    ranges = [s.vis_range_z for s, _ in vh]
    C.evaluate(val, ranges, None, "holdout, raw ensemble std")
    alphas = C.fit_scales(val)
    print("std scale per mask kind:", {k: round(v, 3) for k, v in alphas.items()})
    summ = C.evaluate(val, ranges, alphas, "holdout, calibrated (in-sample for alpha)")
    C.record(summ, "unet", args.tag, "all", "local_holdout_alldraws_cal")
    d0 = [j for j, (s, h) in enumerate(vh) if j % args.val_draws == 0]
    for ds in datasets:
        sel = [j for j in d0 if vh[j][0].dataset == ds]
        if sel:
            hv, hr = [val[j] for j in sel], [ranges[j] for j in sel]
            C.record(C.evaluate(hv, hr, None, f"{ds}: holdout draw 0, raw"),
                     "unet", args.tag, ds, "local_holdout_d0_raw")
            C.record(C.evaluate(hv, hr, alphas, f"{ds}: holdout draw 0, calibrated (compare with gp_inpaint.py)"),
                     "unet", args.tag, ds, "local_holdout_d0_cal")
    C.save_json({"alphas": alphas, "holdout": sorted(holdout), "local_validation": summ,
                 "args": vars(args)}, os.path.join(args.out_dir, "calibration.json"))

    # --- predict every image with its real mask ---
    tpred = predict(models, [(s, s.mask) for s in samples], device, tta=not args.no_tta)
    preds = {s.id: C.to_prediction(s, mu, sd * alphas.get(s.kind, 1.0))
             for s, (mu, sd) in zip(samples, tpred)}
    for ds in datasets:
        sub = {sid: v for sid, v in preds.items() if sid.startswith(ds + "_")}
        C.save_predictions(sub, os.path.join(args.out_dir, f"predictions_{ds}.npz"))
        if args.check:
            C.server_check(sub, ds, args.data_dir, args.maps_per_group,
                           os.path.join(args.out_dir, "error_maps"), "unet", args.tag, args.out_dir)


if __name__ == "__main__":
    main()
