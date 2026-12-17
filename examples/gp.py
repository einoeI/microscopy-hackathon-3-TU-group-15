"""gp: local Matérn-5/2 Gaussian process as a standalone offline method (issue #12).

Per case, only from its own visible pixels:
  1. normalise by the visible median and std,
  2. fit ly, lx (row and column length scales), sf2 (latent variance) and sn2 (measurement noise) by
     maximising the marginal likelihood on ``n_windows`` random visible windows of ``win`` x ``win`` px;
     sc2 (variance of the unknown local mean) follows from the visible variance,
  3. predict tile by tile: each ``tile`` x ``tile`` block of missing pixels conditions on the visible
     pixels within ``margin`` px around it (at most ``max_ctx``, drawn with the case seed if more).

No fusion and no Kalman expert: this is the GP expert of janbase alone (examples.janbase_core), with the
same kernel and fit. Parameters in ``x.config``:
  noise   "measurement" (default): std of a new measurement, latent variance + sn2
          "latent": std of the noise-free surface only (sn2 removed)
  tile, margin, max_ctx, n_windows, win: neighbourhood and fit windows (defaults as in janbase)

Metadata reports the fitted hyperparameters, the noise share sn2 / (sf2 + sn2), the neighbourhood, the
share of target pixels that fell back to the prior (no visible pixel within the margin) and the peak GPU
memory of the case.
"""

import math

import numpy as np

from trustfill.api import Input, Prediction

from . import janbase_core as K

DEFAULTS = {"noise": "measurement", "tile": 24, "margin": 12, "max_ctx": 2500, "n_windows": 6, "win": 40}


def options(config):
    opts = {**DEFAULTS, **config}
    if opts["noise"] not in ("measurement", "latent"):
        raise ValueError(f"gp: unknown noise {opts['noise']!r}")
    for key in ("tile", "margin", "max_ctx", "n_windows", "win"):
        if int(opts[key]) < 1:
            raise ValueError(f"gp: {key} must be positive")
    return opts


def predict(x: Input) -> Prediction:
    import torch

    opts = options(x.config)
    image = np.where(x.mask, np.nan, np.asarray(x.image, dtype=np.float64))
    vis = ~np.asarray(x.mask, dtype=bool)
    center = float(np.median(image[vis]))
    scale = float(image[vis].std()) or 1.0
    z = np.nan_to_num((image - center) / scale)

    if K.DEV.type == "cuda":
        torch.cuda.reset_peak_memory_stats(K.DEV)
    hp = K.fit_hyper(z, vis, np.random.default_rng(x.seed), K.DEV,
                     n_windows=int(opts["n_windows"]), win=int(opts["win"]))
    mu, sd = K.gp_predict(z, vis, x.mask, hp, K.DEV, int(opts["tile"]), int(opts["margin"]),
                          int(opts["max_ctx"]), rng=np.random.default_rng(x.seed))
    prior = math.sqrt(hp.sf2 + hp.sc2 + hp.sn2)
    fallback = float(np.mean(np.isclose(sd[x.mask], prior))) if x.mask.any() else 0.0
    if opts["noise"] == "latent":
        sd = np.sqrt(np.maximum(sd * sd - hp.sn2, 1e-12))

    mean = np.where(x.mask, mu * scale + center, image)
    std = np.where(x.mask, np.maximum(sd, 1e-6) * scale, 0.0)
    meta = {
        "ly": hp.ly, "lx": hp.lx, "sf2": hp.sf2, "sn2": hp.sn2, "sc2": hp.sc2,
        "noise_share": hp.sn2 / (hp.sf2 + hp.sn2),
        "noise": opts["noise"], "tile": int(opts["tile"]), "margin": int(opts["margin"]),
        "max_ctx": int(opts["max_ctx"]), "prior_fallback_share": fallback,
        "gpu_peak_mb": (torch.cuda.max_memory_allocated(K.DEV) / 2 ** 20) if K.DEV.type == "cuda" else 0.0,
    }
    return Prediction(mean, std_raw=std, metadata=meta)
