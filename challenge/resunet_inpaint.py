"""
Method 3: residual U-Net on top of the GP (needs the GP bank from gp_bank.py).

The GP gives a calibrated but smooth first guess (gp_mean, gp_std). A small U-Net with an FFC
(Fourier) bottleneck learns corrections to it:

    mean = gp_mean + delta_mu            std = gp_std * exp(delta_log_std)

The output layer starts at zero, so an untrained network reproduces the GP exactly; training
can only move away from the GP where that helps on the hidden pixels.

  input channels : filled image (observed, gp_mean in the holes) | missing mask | gp_std |
                   row coord | col coord | one-hot dataset (5) | one-hot mask kind (6)
                   Holes are filled with the GP mean rather than zeros, so no zero-fill
                   artifacts reach the features (the job partial convolutions would do).
  training       : self-supervised on the GP bank's training hide masks (GP recomputed without
                   the hidden pixels, so there is no leak); loss = Gaussian CRPS (or NLL)
                   + optional Sobel edge loss, on hidden pixels only
  ensemble       : M seeds x horizontal-flip TTA, combined by the law of total variance
  calibration    : per mask kind, std -> alpha*std + beta, fitted on holdout images
  routing        : per mask kind, keep the residual U-Net or fall back to the GP, whichever has
                   the lower calibrated CRPS on the holdout images (--no-route to disable)

Run (terminal or Jupyter `%run`), on a GPU, after gp_bank.py:
    python gp_bank.py --datasets all
    python resunet_inpaint.py --datasets all --check
    python resunet_inpaint.py --datasets all --seeds 5 --edge-weight 0.1 --check

Outputs (default challenge/outputs/resunet/<tag>/; metrics also appended to outputs/results.csv,
see compare.py):
    predictions_<dataset>.npz, calibration.json, model_seed<k>.pt, server_<dataset>.json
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
from gp_bank import DEFAULT_BANK_DIR, load_bank
from unet_inpaint import ConvBlock, FFCBlock

N_IN = 5 + len(C.DATASETS) + len(C.KINDS)
SD_FLOOR = 0.02   # normalised units (images have unit std)


# ---------------------------------------------------------------------------
# Model
# ---------------------------------------------------------------------------

class ResUNet(nn.Module):
    def __init__(self, cin=N_IN, widths=(32, 64, 128, 128), n_ffc=3):
        super().__init__()
        w = list(widths)
        self.enc = nn.ModuleList([ConvBlock(cin, w[0])] +
                                 [ConvBlock(w[i], w[i + 1]) for i in range(len(w) - 1)])
        self.down = nn.ModuleList([nn.Conv2d(c, c, 3, stride=2, padding=1) for c in w[:-1]])
        self.ffc = nn.Sequential(*[FFCBlock(w[-1]) for _ in range(n_ffc)])
        self.up = nn.ModuleList([nn.Conv2d(w[i + 1], w[i], 1) for i in range(len(w) - 1)])
        self.dec = nn.ModuleList([ConvBlock(2 * w[i], w[i]) for i in range(len(w) - 1)])
        self.head = nn.Conv2d(w[0], 2, 1)
        nn.init.zeros_(self.head.weight)   # start exactly at the GP
        nn.init.zeros_(self.head.bias)

    def forward(self, x, gp_mu, gp_sd):
        skips = []
        n = len(self.down)
        for i in range(n):
            x = self.enc[i](x)
            skips.append(x)
            x = self.down[i](x)
        x = self.ffc(self.enc[n](x))
        for i in reversed(range(n)):
            x = F.interpolate(x, size=skips[i].shape[-2:], mode="bilinear", align_corners=False)
            x = self.dec[i](torch.cat([self.up[i](x), skips[i]], 1))
        d = self.head(x)
        mu = gp_mu + d[:, :1]
        sd = gp_sd.clamp_min(SD_FLOOR) * torch.exp(d[:, 1:].clamp(-4, 4))
        return mu, sd


# ---------------------------------------------------------------------------
# Inputs
# ---------------------------------------------------------------------------

def make_input(z, in_mask, gp_mu, gp_sd, dataset, kind):
    """All (H, W); z normalised (NaN ok). Returns (N_IN, H, W) float32."""
    H, W = z.shape
    x = np.zeros((N_IN, H, W), np.float32)
    x[0] = np.where(in_mask, gp_mu, np.nan_to_num(z))
    x[1] = in_mask
    x[2] = np.where(in_mask, gp_sd, 0.0)
    x[3] = np.linspace(-1, 1, H)[:, None]
    x[4] = np.linspace(-1, 1, W)[None, :]
    x[5 + C.DATASETS.index(dataset)] = 1
    x[5 + len(C.DATASETS) + C.KINDS.index(kind)] = 1
    return x


def make_batch(train, zs, bank, rng, batch, device):
    """Balanced over datasets; a random precomputed training draw per image; flips."""
    by_ds = {}
    for s in train:
        by_ds.setdefault(s.dataset, []).append(s)
    names = sorted(by_ds)
    X, Y, T, M, GM, GS = [], [], [], [], [], []
    for _ in range(batch):
        group = by_ds[names[int(rng.integers(len(names)))]]
        s = group[int(rng.integers(len(group)))]
        b = bank[s.id]
        k = int(rng.integers(b["tr_hide"].shape[0]))
        arrs = [zs[s.id], s.mask, b["tr_hide"][k], b["tr_mu"][k].astype(np.float32),
                b["tr_sd"][k].astype(np.float32)]
        if rng.random() < 0.5:
            arrs = [a[:, ::-1] for a in arrs]
        if s.kind != "cutoff" and rng.random() < 0.5:
            arrs = [a[::-1] for a in arrs]
        z, mask, hide, gm, gs = [np.ascontiguousarray(a) for a in arrs]
        in_mask = mask | hide
        X.append(make_input(z, in_mask, gm, gs, s.dataset, s.kind))
        Y.append(np.nan_to_num(z).astype(np.float32))
        T.append(hide)
        M.append(mask)
        GM.append(gm)
        GS.append(gs)
    to = lambda a: torch.from_numpy(np.stack(a)).to(device)
    return to(X), to(Y)[:, None], to(T)[:, None], to(M)[:, None], to(GM)[:, None], to(GS)[:, None]


# ---------------------------------------------------------------------------
# Losses
# ---------------------------------------------------------------------------

def crps_loss(mu, sd, y):
    zz = (y - mu) / sd
    pdf = torch.exp(-0.5 * zz * zz) / math.sqrt(2 * math.pi)
    cdf = 0.5 * (1 + torch.erf(zz / math.sqrt(2)))
    return sd * (zz * (2 * cdf - 1) + 2 * pdf - 1 / math.sqrt(math.pi))


def nll_loss(mu, sd, y):
    return torch.log(sd) + 0.5 * ((y - mu) / sd) ** 2


_SOBEL = torch.tensor([[-1, 0, 1], [-2, 0, 2], [-1, 0, 1]], dtype=torch.float32) / 8


def sobel(x):
    k = torch.stack([_SOBEL, _SOBEL.T])[:, None].to(x)
    return F.conv2d(F.pad(x, (1, 1, 1, 1), mode="replicate"), k)


def edge_loss(mu, y, target, orig_mask):
    """L1 between Sobel gradients of prediction and truth, at hidden pixels whose 3x3 neighbourhood
    holds no originally-missing pixel (there the truth is unknown)."""
    comp = torch.where(target, mu, y)
    unknown = F.max_pool2d(orig_mask.float(), 3, 1, 1) > 0
    valid = (target & ~unknown).float()
    diff = (sobel(comp) - sobel(y)).abs().sum(1, keepdim=True)
    return (diff * valid).sum() / valid.sum().clamp_min(1)


# ---------------------------------------------------------------------------
# Training and inference
# ---------------------------------------------------------------------------

def train_one(train, zs, bank, args, seed, device):
    torch.manual_seed(seed)
    rng = np.random.default_rng(seed)
    model = ResUNet(widths=args.widths, n_ffc=args.n_ffc).to(device)
    opt = torch.optim.AdamW(model.parameters(), lr=args.lr, weight_decay=1e-4)
    sched = torch.optim.lr_scheduler.OneCycleLR(opt, max_lr=args.lr, total_steps=args.steps, pct_start=max(0.05, 3 / args.steps))
    base = crps_loss if args.loss == "crps" else nll_loss
    t0, run, run_gp = time.time(), [], []
    model.train()
    for step in range(1, args.steps + 1):
        x, y, t, m, gm, gs = make_batch(train, zs, bank, rng, args.batch, device)
        mu, sd = model(x, gm, gs)
        tf = t.float()
        main_loss = (base(mu, sd, y) * tf).sum() / tf.sum().clamp_min(1)
        loss = main_loss
        if args.edge_weight > 0:
            loss = loss + args.edge_weight * edge_loss(mu, y, t, m)
        opt.zero_grad(set_to_none=True)
        loss.backward()
        nn.utils.clip_grad_norm_(model.parameters(), 1.0)
        opt.step()
        sched.step()
        run.append(main_loss.item())
        with torch.no_grad():   # the GP alone on the same pixels, for reference
            run_gp.append(((base(gm, gs.clamp_min(SD_FLOOR), y) * tf).sum() / tf.sum().clamp_min(1)).item())
        if step % args.log_every == 0 or step == args.steps:
            print(f"  seed {seed} step {step:>6}/{args.steps}  {args.loss} {np.mean(run):.4f}  "
                  f"(GP alone {np.mean(run_gp):.4f})  lr {sched.get_last_lr()[0]:.2e}  "
                  f"({time.time() - t0:.0f}s)")
            run, run_gp = [], []
    model.eval()
    return model


@torch.no_grad()
def predict(models, items, zs, device, batch=8, tta=True):
    """items: list of (Sample, in_mask, gp_mu, gp_sd). Returns list of (mu, sd), normalised units."""
    out = []
    for i in range(0, len(items), batch):
        chunk = items[i:i + batch]
        x = torch.from_numpy(np.stack([make_input(zs[s.id], m, gm, gs, s.dataset, s.kind)
                                       for s, m, gm, gs in chunk])).to(device)
        gm = torch.from_numpy(np.stack([c[2] for c in chunk]).astype(np.float32))[:, None].to(device)
        gs = torch.from_numpy(np.stack([c[3] for c in chunk]).astype(np.float32))[:, None].to(device)
        mus, vars_ = [], []
        for model in models:
            for flip in ([False, True] if tta else [False]):
                f = (lambda a: a.flip(-1)) if flip else (lambda a: a)
                mu, sd = model(f(x), f(gm), f(gs))
                mus.append(f(mu))
                vars_.append(f(sd) ** 2)
        mus, vars_ = torch.stack(mus), torch.stack(vars_)
        m = mus.mean(0)
        v = vars_.mean(0) + mus.var(0, unbiased=False)
        for j in range(len(chunk)):
            out.append((m[j, 0].cpu().numpy().astype(np.float64),
                        v[j, 0].sqrt().cpu().numpy().astype(np.float64)))
    return out


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--datasets", nargs="+", default=["all"], help=f"one or more of {C.DATASETS}, or 'all'")
    p.add_argument("--data-dir", default=C.DEFAULT_DATA_DIR)
    p.add_argument("--bank-dir", default=DEFAULT_BANK_DIR)
    p.add_argument("--out-dir", default=os.path.join(C.DEFAULT_OUT_DIR, "resunet"))
    p.add_argument("--seeds", type=int, default=3, help="ensemble size")
    p.add_argument("--steps", type=int, default=5000, help="training steps per seed")
    p.add_argument("--batch", type=int, default=8)
    p.add_argument("--lr", type=float, default=3e-4)
    p.add_argument("--widths", type=lambda s: [int(v) for v in s.split(",")], default=[32, 64, 128, 128],
                   help="channels per U-Net level, comma-separated (len-1 downsamplings)")
    p.add_argument("--n-ffc", type=int, default=3, help="FFC blocks in the bottleneck")
    p.add_argument("--loss", choices=["crps", "nll"], default="crps")
    p.add_argument("--edge-weight", type=float, default=0.0, help="Sobel edge loss weight (0 = off)")
    p.add_argument("--holdout-frac", type=float, default=0.2)
    p.add_argument("--no-route", action="store_true", help="never fall back to the GP per mask kind")
    p.add_argument("--no-tta", action="store_true")
    p.add_argument("--seed", type=int, default=0, help="holdout split / validation masks; match gp_bank.py")
    p.add_argument("--log-every", type=int, default=500)
    p.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    p.add_argument("--tag", default=None, help="run name (default: timestamp); outputs go to <out-dir>/<tag>/")
    p.add_argument("--check", action="store_true", help="score on the server after predicting")
    p.add_argument("--maps-per-group", type=int, default=1)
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
    bank = load_bank(samples, args.bank_dir)
    zs = {s.id: s.z for s in samples}
    holdout = C.split_holdout(samples, args.holdout_frac, args.seed)
    train = [s for s in samples if s.id not in holdout]
    held = [s for s in samples if s.id in holdout]
    print(f"{len(samples)} images: {len(train)} train, {len(held)} holdout for calibration; "
          f"{bank[train[0].id]['tr_hide'].shape[0]} GP-bank training draws per image")

    os.makedirs(args.out_dir, exist_ok=True)
    models = []
    for k in range(args.seeds):
        print(f"\n--- training model {k + 1}/{args.seeds} ---")
        model = train_one(train, zs, bank, args, seed=1000 + k, device=device)
        torch.save(model.state_dict(), os.path.join(args.out_dir, f"model_seed{k}.pt"))
        models.append(model)

    # --- holdout: residual U-Net vs GP on the same validation masks ---
    items, meta = [], []
    for s in held:
        b = bank[s.id]
        for v in range(b["va_hide"].shape[0]):
            h = b["va_hide"][v]
            items.append((s, s.mask | h, b["va_mu"][v].astype(np.float32), b["va_sd"][v].astype(np.float32)))
            meta.append((s, h, v))
    vpred = predict(models, items, zs, device, tta=not args.no_tta)
    val_nn, val_gp, ranges = [], [], []
    for (s, h, v), (mu, sd), it in zip(meta, vpred, items):
        y = np.nan_to_num(zs[s.id])[h]
        val_nn.append((s.kind, y, mu[h], sd[h]))
        val_gp.append((s.kind, y, it[2][h].astype(np.float64), np.maximum(it[3][h], SD_FLOOR)))
        ranges.append(s.vis_range_z)

    C.evaluate(val_gp, ranges, None, "holdout, GP alone, raw std")
    C.evaluate(val_nn, ranges, None, "holdout, residual U-Net, raw std")
    cal_gp = C.fit_affines(val_gp)
    cal_nn = C.fit_affines(val_nn)
    sum_gp = C.evaluate(val_gp, ranges, cal_gp, "holdout, GP alone, calibrated (in-sample)")
    sum_nn = C.evaluate(val_nn, ranges, cal_nn, "holdout, residual U-Net, calibrated (in-sample)")
    route = {}
    for k in C.KINDS:
        if k in sum_nn["by_kind"]:
            better_gp = sum_gp["by_kind"][k]["crps"] < sum_nn["by_kind"][k]["crps"]
            route[k] = "gp" if (better_gp and not args.no_route) else "resunet"
    print("calibration (alpha, beta) residual U-Net:", {k: tuple(round(x, 3) for x in v) for k, v in cal_nn.items()})
    print("calibration (alpha, beta) GP:            ", {k: tuple(round(x, 3) for x in v) for k, v in cal_gp.items()})
    print("routing per mask kind:", route)
    C.record(sum_gp, "resunet:gp", args.tag, "all", "local_holdout_alldraws_cal")
    C.record(sum_nn, "resunet", args.tag, "all", "local_holdout_alldraws_cal")

    # what is actually submitted: routed per mask kind, each with its own calibration
    val_fin = [val_gp[j] if route.get(val_nn[j][0]) == "gp" else val_nn[j] for j in range(len(val_nn))]
    cal_fin = {k: (cal_gp if route.get(k) == "gp" else cal_nn)[k] for k in cal_nn}

    d0 = [j for j, (s, h, v) in enumerate(meta) if v == 0]
    for ds in datasets:
        sel = [j for j in d0 if meta[j][0].dataset == ds]
        if not sel:
            continue
        hr = [ranges[j] for j in sel]
        for name, vals, cal in (("resunet:gp", val_gp, cal_gp), ("resunet", val_nn, cal_nn)):
            hv = [vals[j] for j in sel]
            C.record(C.evaluate(hv, hr, None, f"{ds}: holdout draw 0, {name}, raw"),
                     name, args.tag, ds, "local_holdout_d0_raw")
            C.record(C.evaluate(hv, hr, cal, f"{ds}: holdout draw 0, {name}, calibrated"),
                     name, args.tag, ds, "local_holdout_d0_cal")
        C.record(C.evaluate([val_fin[j] for j in sel], hr, cal_fin,
                            f"{ds}: holdout draw 0, FINAL (routed) — compare with gp_inpaint.py"),
                 "resunet", args.tag, ds, "local_holdout_d0_final")
    C.save_json({"cal_resunet": cal_nn, "cal_gp": cal_gp, "route": route, "holdout": sorted(holdout),
                 "local_validation": {"gp": sum_gp, "resunet": sum_nn}, "args": vars(args)},
                os.path.join(args.out_dir, "calibration.json"))

    # --- predict every image with its real mask ---
    items = [(s, s.mask, bank[s.id]["test_mu"].astype(np.float32), bank[s.id]["test_sd"].astype(np.float32))
             for s in samples]
    tpred = predict(models, items, zs, device, tta=not args.no_tta)
    preds = {}
    for (s, _, gm, gs), (mu, sd) in zip(items, tpred):
        if route.get(s.kind, "resunet") == "gp":
            mu, sd = gm.astype(np.float64), C.apply_cal(np.maximum(gs, SD_FLOOR), cal_gp[s.kind])
        else:
            sd = C.apply_cal(sd, cal_nn.get(s.kind, 1.0))
        preds[s.id] = C.to_prediction(s, mu, sd)
    for ds in datasets:
        sub = {sid: v for sid, v in preds.items() if sid.startswith(ds + "_")}
        C.save_predictions(sub, os.path.join(args.out_dir, f"predictions_{ds}.npz"))
        if args.check:
            C.server_check(sub, ds, args.data_dir, args.maps_per_group,
                           os.path.join(args.out_dir, "error_maps"), "resunet", args.tag, args.out_dir)


if __name__ == "__main__":
    main()
