"""
Experiment harness: run a predictor on the validation hides, cache the results, compare methods.

    predictor(s, z, ctx, tgt) -> (mu, sd)   full-size arrays, normalised units
        s   : common.Sample      z   : normalised image, 0 at missing
        ctx : bool, pixels the method may look at      tgt : bool, pixels to predict

Records are cached in logs/validation/cache/<method>/<dataset>.npz so later experiments
(blends, calibrations) reuse them without recomputing.

Comparison: per image (averaged over draws), server-style aggregation (mean over images per
mask kind, then over kinds); paired bootstrap over images within each kind -> 95 % interval of
the OVERALL difference.
"""

import os
import sys
import time

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
CH = os.path.dirname(HERE)
sys.path.insert(0, CH)
import common as C  # noqa: E402

LOG_DIR = os.path.join(CH, "logs", "validation")
CACHE = os.path.join(LOG_DIR, "cache")
_SAMPLES = {}


def samples(ds):
    if ds not in _SAMPLES:
        _SAMPLES[ds] = C.load_samples([ds])
    return _SAMPLES[ds]


def hides(ds, n_draws=2, seed=0):
    S = samples(ds)
    pool = C.build_pool(S)
    out = []
    for i, (s, h) in enumerate(C.validation_hides(S, pool, seed=seed, n_draws=n_draws)):
        out.append((s, i % n_draws, h))
    return out


def run(name, predictor, datasets, n_draws=2, seed=0, force=False, kinds=None, verbose=True):
    """Run predictor on all hides of the datasets (cached). -> {ds: list of records}."""
    out = {}
    for ds in datasets:
        path = os.path.join(CACHE, name, f"{ds}_d{n_draws}_s{seed}.npz")
        if os.path.exists(path) and not force:
            out[ds] = load(path)
        else:
            recs, t0 = [], time.time()
            for s, d, h in hides(ds, n_draws, seed):
                if kinds and s.kind not in kinds:
                    continue
                z = np.nan_to_num(s.z)
                ctx = ~s.mask & ~h
                mu, sd = predictor(s, z, ctx, h)
                recs.append(dict(id=s.id, kind=s.kind, draw=d, y=z[h], mu=mu[h],
                                 sd=np.maximum(sd[h], 1e-9), R=s.vis_range_z))
            save(recs, path)
            out[ds] = recs
            if verbose:
                print(f"  [{name}] {ds}: {len(recs)} hides in {time.time() - t0:.0f}s", flush=True)
    return out


def save(recs, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    arr = {}
    for i, r in enumerate(recs):
        for k in ("y", "mu", "sd"):
            arr[f"{i}__{k}"] = r[k].astype(np.float32)
    meta = np.array([(r["id"], r["kind"], r["draw"], r["R"]) for r in recs], dtype=object)
    np.savez_compressed(path, meta=meta, **arr)


def load(path):
    z = np.load(path, allow_pickle=True)
    return [dict(id=m[0], kind=m[1], draw=int(m[2]), R=float(m[3]),
                 y=z[f"{i}__y"].astype(np.float64), mu=z[f"{i}__mu"].astype(np.float64),
                 sd=z[f"{i}__sd"].astype(np.float64)) for i, m in enumerate(z["meta"])]


# ---------------------------------------------------------------------------
# calibration and metrics
# ---------------------------------------------------------------------------

def calibrate(recs, how="none"):
    """Return records with calibrated sd. how: none | kind_loo (scale per kind, other images)."""
    if how == "none":
        return recs
    out = []
    for r in recs:
        if how == "kind_loo":
            az = [np.abs(q["y"] - q["mu"]) / q["sd"] for q in recs if q["kind"] == r["kind"] and q["id"] != r["id"]]
            a = C.fit_std_scale(np.concatenate(az)) if az else 1.0
        elif how == "image_xdraw":
            # per-image self-calibration (E1): fit on the image's OTHER draws with a different mask;
            # if none (cutoff: one possible hide), fall back to the per-kind scale of other images
            own = [q for q in recs if q["id"] == r["id"] and q["draw"] != r["draw"]
                   and not (q["y"].size == r["y"].size and np.array_equal(q["y"], r["y"]))]
            if own:
                a = C.fit_std_scale(np.concatenate([np.abs(q["y"] - q["mu"]) / q["sd"] for q in own]))
            else:
                az = [np.abs(q["y"] - q["mu"]) / q["sd"] for q in recs if q["kind"] == r["kind"] and q["id"] != r["id"]]
                a = C.fit_std_scale(np.concatenate(az)) if az else 1.0
        else:
            raise ValueError(how)
        out.append(r | {"sd": r["sd"] * a})
    return out


def per_image(recs):
    acc = {}
    for r in recs:
        m = C.image_metrics(r["y"], r["mu"], r["sd"], r["R"])
        acc.setdefault(r["id"], (r["kind"], []))[1].append(m)
    return {sid: (k, {m: float(np.mean([d[m] for d in ms])) for m in C.LOCAL_METRICS}) for sid, (k, ms) in acc.items()}


def overall(pi, metrics=C.LOCAL_METRICS):
    by = {}
    for sid, (k, m) in pi.items():
        by.setdefault(k, []).append(m)
    table = {k: {m: float(np.mean([d[m] for d in v])) for m in metrics} for k, v in by.items()}
    return {m: float(np.mean([t[m] for t in table.values()])) for m in metrics}, table


def compare(recs_a, recs_b, metrics=("nrmse", "crps", "pearson", "calib_error", "coverage_90", "unc_err_corr"),
            n_boot=2000, seed=0):
    """Paired comparison B - A on the same hides. -> {metric: (a, b, diff, lo, hi)} and per-kind diffs."""
    pa, pb = per_image(recs_a), per_image(recs_b)
    ids = sorted(set(pa) & set(pb))
    groups = {}
    for sid in ids:
        groups.setdefault(pa[sid][0], []).append(sid)
    rng = np.random.default_rng(seed)
    res = {}
    for m in metrics:
        f = (lambda d: abs(d - 0.9)) if m == "coverage_90" else (lambda d: d)
        da = {sid: f(pa[sid][1][m]) for sid in ids}
        db = {sid: f(pb[sid][1][m]) for sid in ids}
        A = np.mean([np.mean([da[i] for i in g]) for g in groups.values()])
        B = np.mean([np.mean([db[i] for i in g]) for g in groups.values()])
        boots = []
        for _ in range(n_boot):
            vals = []
            for g in groups.values():
                pick = [g[j] for j in rng.integers(len(g), size=len(g))]
                vals.append(np.mean([db[i] - da[i] for i in pick]))
            boots.append(np.mean(vals))
        name = "|cov90-0.9|" if m == "coverage_90" else m
        res[name] = (A, B, B - A, float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5)))
    per_kind = {k: {m: float(np.mean([pb[i][1][m] - pa[i][1][m] for i in g])) for m in ("nrmse", "crps")}
                for k, g in groups.items()}
    return res, per_kind


def concat(rd, datasets=None):
    return [r for ds, recs in rd.items() if datasets is None or ds in datasets for r in recs]


def fmt_compare(res, a="A", b="B"):
    lines = [f"| metric | {a} | {b} | {b} - {a} | 95% CI |", "|---|---|---|---|---|"]
    for m, (x, y, d, lo, hi) in res.items():
        better = "lower" if m in ("nrmse", "crps", "calib_error", "|cov90-0.9|") else "higher"
        sig = ""
        if lo > 0 or hi < 0:
            good = (d < 0) if better == "lower" else (d > 0)
            sig = " ✅" if good else " ❌"
        lines.append(f"| {m} | {x:.4f} | {y:.4f} | {d:+.4f}{sig} | [{lo:+.4f}, {hi:+.4f}] |")
    return "\n".join(lines)


# ---------------------------------------------------------------------------
# GP predictor (gp_inpaint.py), hyperparameters cached per image
# ---------------------------------------------------------------------------

class GP:
    def __init__(self, device="cuda", tile=24, margin=12, kernel=None, fit_kw=None):
        import torch
        import gp_inpaint as G
        self.G, self.dev = G, torch.device(device)
        self.tile, self.margin, self.fit_kw = tile, margin, fit_kw or {}
        self.hp = {}

    def hyper(self, s, z):
        if s.id not in self.hp:
            self.hp[s.id] = self.G.fit_hyper(z, ~s.mask, np.random.default_rng(0), self.dev, **self.fit_kw)
        return self.hp[s.id]

    def __call__(self, s, z, ctx, tgt):
        return self.G.gp_predict(z, ctx, tgt, self.hyper(s, z), self.dev, self.tile, self.margin,
                                 rng=np.random.default_rng(0))


def test_predictions(predictor, ds, cal=None):
    """Predict the real missing pixels of every image. cal: {kind: alpha} or {id: alpha} or None."""
    preds = {}
    for s in samples(ds):
        z = np.nan_to_num(s.z)
        mu, sd = predictor(s, z, ~s.mask, s.mask)
        a = 1.0
        if cal:
            a = cal.get(s.id, cal.get(s.kind, 1.0))
        preds[s.id] = C.to_prediction(s, mu, sd * a)
    return preds


def server(preds, ds, method, tag):
    res = C.server_check(preds, ds, maps_per_group=0, method=method, tag=tag)
    return {k: v for k, v in res.items() if k != "maps"}
