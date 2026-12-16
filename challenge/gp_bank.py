"""
Precompute the GP bank for the residual U-Net (resunet_inpaint.py).

The residual U-Net takes the GP mean/std as inputs. During self-supervised training it hides
extra visible pixels; the GP inputs must then be computed WITHOUT those pixels, otherwise the
GP has seen the answer and the network just learns to copy it. A GP prediction is too slow to
run every training step, so this script precomputes, per image:

  test  : GP on the real mask                                  (input at prediction time)
  train : GP on real mask + K random training hide masks        (training inputs)
  val   : GP on real mask + V validation hide masks             (calibration on holdout images)

The validation masks are the same as in gp_inpaint.py (draw 0) and unet_inpaint.py.
GP hyperparameters are fitted once per image and reused for all its draws.
One file per image, so an interrupted run resumes where it stopped.

Run (terminal or Jupyter `%run`):
    python gp_bank.py --datasets all
    python gp_bank.py --datasets all --train-draws 16

Output: <bank-dir>/<dataset>/<image id>.npz (+ bank_meta.json), default challenge/outputs/gp_bank/
"""

import argparse
import json
import os
import time
import zlib

import numpy as np
import torch

import common as C
from gp_inpaint import fit_hyper, gp_predict

DEFAULT_BANK_DIR = os.path.join(C.DEFAULT_OUT_DIR, "gp_bank")


def bank_path(bank_dir, s):
    return os.path.join(bank_dir, s.dataset, f"{s.id}.npz")


def build_image(s, pool, args, device):
    z = np.nan_to_num(s.z)
    vis = ~s.mask
    rng = np.random.default_rng(args.seed)
    hp = fit_hyper(z, vis, rng, device, n_windows=args.fit_windows, n_pts=args.fit_points,
                   steps=args.fit_steps)

    def run(hide):
        miss = s.mask | hide
        mu, sd = gp_predict(z, ~miss, miss, hp, device, args.tile, args.margin, rng=rng)
        return mu.astype(np.float16), sd.astype(np.float16)

    out = {"hp": np.array(json.dumps(vars(hp)))}
    out["test_mu"], out["test_sd"] = run(np.zeros_like(s.mask))

    tr = [C.make_hide_mask(s, np.random.default_rng([args.seed, zlib.crc32(s.id.encode()), 10_000 + k]),
                           pool, train=True) for k in range(args.train_draws)]
    va = [h for _, h in C.validation_hides([s], pool, seed=args.seed, n_draws=args.val_draws)]
    for name, hides in (("tr", tr), ("va", va)):
        res = [run(h) for h in hides]
        out[f"{name}_hide"] = np.stack(hides)
        out[f"{name}_mu"] = np.stack([r[0] for r in res])
        out[f"{name}_sd"] = np.stack([r[1] for r in res])
    return out, hp


def load_bank(samples, bank_dir=DEFAULT_BANK_DIR):
    """{image id: dict of arrays} for all samples; raises if an image is missing."""
    bank, missing = {}, []
    for s in samples:
        p = bank_path(bank_dir, s)
        if not os.path.exists(p):
            missing.append(s.id)
            continue
        with np.load(p) as z:
            bank[s.id] = {k: z[k] for k in z.files if k != "hp"}
    if missing:
        raise FileNotFoundError(f"{len(missing)} image(s) not in the GP bank ({bank_dir}), e.g. "
                                f"{missing[:3]}. Run gp_bank.py first with the same --datasets.")
    return bank


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--datasets", nargs="+", default=["all"], help=f"one or more of {C.DATASETS}, or 'all'")
    p.add_argument("--data-dir", default=C.DEFAULT_DATA_DIR)
    p.add_argument("--bank-dir", default=DEFAULT_BANK_DIR)
    p.add_argument("--train-draws", type=int, default=8, help="training hide masks per image (K)")
    p.add_argument("--val-draws", type=int, default=4, help="validation hide masks per image (V)")
    p.add_argument("--tile", type=int, default=24)
    p.add_argument("--margin", type=int, default=12)
    p.add_argument("--fit-steps", type=int, default=100)
    p.add_argument("--fit-windows", type=int, default=6)
    p.add_argument("--fit-points", type=int, default=350)
    p.add_argument("--seed", type=int, default=0, help="must match --seed of resunet_inpaint.py")
    p.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    p.add_argument("--overwrite", action="store_true", help="recompute images already in the bank")
    args = p.parse_args(argv)
    datasets = C.DATASETS if args.datasets == ["all"] else args.datasets
    device = torch.device(args.device)
    print(f"device: {device}")

    samples = C.load_samples(datasets, args.data_dir)
    pool = C.build_pool(samples)
    os.makedirs(args.bank_dir, exist_ok=True)
    meta_path = os.path.join(args.bank_dir, "bank_meta.json")
    meta = {k: getattr(args, k) for k in ("train_draws", "val_draws", "tile", "margin", "seed")}
    if os.path.exists(meta_path) and not args.overwrite:
        with open(meta_path) as f:
            old = json.load(f)
        if old != meta:
            raise SystemExit(f"bank settings differ from {meta_path}: {old} vs {meta}. "
                             f"Use another --bank-dir or --overwrite.")
    C.save_json(meta, meta_path)

    todo = [s for s in samples if args.overwrite or not os.path.exists(bank_path(args.bank_dir, s))]
    print(f"{len(samples)} images, {len(samples) - len(todo)} already in the bank, {len(todo)} to compute "
          f"({1 + args.train_draws + args.val_draws} GP predictions each)")
    t0 = time.time()
    for i, s in enumerate(todo):
        out, hp = build_image(s, pool, args, device)
        path = bank_path(args.bank_dir, s)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        tmp = path[:-4] + ".tmp.npz"
        np.savez_compressed(tmp, **out)
        os.replace(tmp, path)
        el = time.time() - t0
        print(f"  [{i + 1:>3}/{len(todo)}] {s.id:<22} {s.kind:<15} {hp}   "
              f"({el:.0f}s, ~{el / (i + 1) * (len(todo) - i - 1) / 60:.0f} min left)")
    print("GP bank complete.")


if __name__ == "__main__":
    main()
