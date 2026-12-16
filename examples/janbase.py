"""janbase: offline trustfill adapter for the training-free GP–Kalman fusion model (issue #11).

Each prediction uses only the case's own visible pixels. Normalise by the visible median/std, fit
GP hyperparameters on visible windows, then predict with
  expert A: tiled Matérn-5/2 GP (STEM: rotated anisotropic nearest-neighbour GP),
  expert B: row-wise Kalman/RTS smoother (OU across rows × Matérn-5/2 within a row, ly by likelihood),
and fuse them by precision weighting with a disagreement term.

Switches in ``x.config`` (defaults give the plain fused model without self-calibration):
  experts      "fused" | "gp" | "kalman"
  selfcal      int, number of hide draws for in-image self-calibration (0 = off; v3.1 uses 6).
               Fits a std factor alpha and, outside STEM, an activity factor gamma on pixels hidden
               from the case's own visible part.
  activity     bool, allow gamma > 0 in the self-calibration (v3.1: true)
  stem_sqrt    bool, model STEM in sqrt space and back-transform each expert (v3.1: true)
  stem_rotated bool, rotated NN-GP as expert A on STEM (v3.1: true)

The trustfill calibration ("scale") then multiplies ``std_raw`` with a factor fitted on the separate
calibration images. Provenance: experts, selfcal, activity, stem_sqrt and stem_rotated were chosen with
earlier server scores; configs/janbase.json makes each one switchable so its effect is measured here.
"""

import numpy as np

from trustfill.api import Input, Prediction

from . import janbase_core as K

DEFAULTS = {
    "experts": "fused",
    "selfcal": 0,
    "activity": True,
    "stem_sqrt": True,
    "stem_rotated": True,
}


def options(config):
    opts = {**DEFAULTS, **config}
    if opts["experts"] not in ("fused", "gp", "kalman"):
        raise ValueError(f"janbase: unknown experts {opts['experts']!r}")
    return opts


def sample(x: Input) -> K.Sample:
    image = np.where(x.mask, np.nan, np.asarray(x.image, dtype=np.float64))
    visible = image[~x.mask]
    return K.Sample(
        "case", x.dataset, x.mask_kind, image, np.array(x.mask, dtype=bool),
        float(np.median(visible)), float(visible.std()) or 1.0,
    )


def hides(s: K.Sample, n: int, seed: int):
    """Extra pixels hidden from the visible part, shaped like the case's mask kind (own mask as shape pool)."""
    pool = [s.mask]
    return [K.make_hide_mask(s, np.random.default_rng([seed, d]), pool) for d in range(n)]


def model(s: K.Sample, opts, hide_masks):
    """-> (mu, sd) in normalised units for the target and each hide context; mirrors v3.1 ``process``."""
    stem = s.dataset == "stem"
    use_sqrt = stem and opts["stem_sqrt"]
    use_rot = stem and opts["stem_rotated"]
    z = np.nan_to_num(s.z)
    st = K.sqrt_sample(s) if use_sqrt else None
    zw = np.nan_to_num(st.z) if use_sqrt else z
    tr = (lambda m, sd: K.back(s, st, m, sd)) if use_sqrt else (lambda m, sd: (m, sd))
    hp = K.fit_hyper(zw, ~s.mask, np.random.default_rng(0), K.DEV)
    rp = K.fit_rotated(zw, ~s.mask, hp, np.random.default_rng(0)) if use_rot else None

    ctxs = [~s.mask & ~h for h in hide_masks] + [~s.mask]
    tgts = list(hide_masks) + [s.mask]
    kals = K.kalman_experts(zw, ctxs, hp) if opts["experts"] != "gp" else [None] * len(ctxs)

    out = []
    for ctx, tgt, kal in zip(ctxs, tgts, kals):
        if opts["experts"] == "kalman":
            mu, sd = tr(*kal)
        elif opts["experts"] == "gp":
            if use_rot:
                mu, sd = tr(*K.vecchia_predict(zw, ctx, tgt, rp, hp.sc2, hp.mean))
            else:
                mu, sd = tr(*K.gp_predict(zw, ctx, tgt, hp, K.DEV, 24, 12, rng=np.random.default_rng(0)))
        elif use_rot:
            mu, sd = K.predict_fused_rot(zw, ctx, tgt, hp, rp, tr, kal)
        else:
            mu, sd = K.predict_fused(zw, ctx, tgt, hp, tr=tr if use_sqrt else None, kal=kal)
        out.append((mu, sd))
    return z, out


def predict(x: Input) -> Prediction:
    opts = options(x.config)
    s = sample(x)
    hide_masks = hides(s, int(opts["selfcal"]), x.seed) if opts["selfcal"] else []
    hide_masks = [h for h in hide_masks if h.sum() >= 20]
    z, out = model(s, opts, hide_masks)
    mu, sd = out[-1]

    gamma, alpha = 0.0, 1.0
    if hide_masks:
        no_activity = s.dataset == "stem" or not opts["activity"]
        recs = [
            dict(y=z[h], mu=m[h], sd=np.maximum(v[h], 1e-9),
                 a=0.0 if no_activity else K.activity(z, ~s.mask & ~h)[h])
            for h, (m, v) in zip(hide_masks, out[:-1])
        ]
        gamma = 0.0 if no_activity else K.choose_gamma(recs)
        alpha = K.fit_scale(recs, gamma)
        sd = sd * alpha * (1 + gamma * K.activity(z, ~s.mask)) if gamma else sd * alpha

    p = K.to_prediction(s, mu, sd)
    meta = {"gamma": float(gamma), "alpha": float(alpha), "hides": len(hide_masks)}
    return Prediction(p["mean"], std_raw=p["std"], metadata=meta)
