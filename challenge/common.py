"""
Shared helpers for the GP and U-Net inpainting scripts (challenge 1.27).

  * load the masked data of one or several datasets (via scoring_client)
  * per-image normalisation
  * "hide" masks: extra pixels removed from the VISIBLE part of an image, shaped like the
    image's own mask kind, so a method can be validated where the truth is known
  * local versions of the server metrics (no SSIM)
  * per-mask-kind std calibration
  * packing, saving and server-checking predictions
"""

import csv
import json
import os
import sys
import time
import zlib
from dataclasses import dataclass

import numpy as np
from scipy.special import erf

HERE = os.path.dirname(os.path.abspath(__file__))
if HERE not in sys.path:
    sys.path.insert(0, HERE)
import scoring_client as ch  # noqa: E402

DATASETS = ["afm_height", "pfm_amplitude", "topography", "kpfm", "stem"]
KINDS = ["scan_lines", "random_lines", "lakes", "blobs", "dropped_pixels", "cutoff"]
DEFAULT_DATA_DIR = os.path.join(HERE, "data")
DEFAULT_OUT_DIR = os.environ.get("INPAINT_OUT_DIR", os.path.join(HERE, "outputs"))

LEVELS = np.array([0.5, 0.8, 0.9, 0.95])
Q_LEVELS = np.array([0.674490, 1.281552, 1.644854, 1.959964])   # two-sided normal quantiles


# ---------------------------------------------------------------------------
# Data
# ---------------------------------------------------------------------------

@dataclass
class Sample:
    id: str
    dataset: str
    kind: str
    image: np.ndarray      # float64, NaN at missing pixels, original units
    mask: np.ndarray       # bool, True = missing
    center: float = 0.0    # normalisation: z = (image - center) / scale
    scale: float = 1.0

    @property
    def z(self):
        """Normalised image, NaN at missing pixels."""
        return (self.image - self.center) / self.scale

    @property
    def vis_range_z(self):
        """Data range of the visible pixels in normalised units (stand-in for the true range)."""
        v = self.z[~self.mask]
        return float(v.max() - v.min())


def load_samples(datasets, data_dir=DEFAULT_DATA_DIR):
    """Download (once) and load the masked images of the given datasets."""
    samples = []
    for ds in datasets:
        data, manifest = ch.get_data(ds, data_dir)
        for sid in sorted(data):
            img = data[sid]["masked"].astype(np.float64)
            mask = data[sid]["mask"].astype(bool)
            v = img[~mask]
            center = float(np.median(v))
            scale = float(v.std()) or 1.0
            samples.append(Sample(sid, ds, manifest[sid]["mask_kind"], img, mask, center, scale))
    return samples


def split_holdout(samples, frac=0.2, seed=0):
    """Deterministic per-dataset, per-kind holdout: returns the set of held-out ids."""
    held = set()
    groups = {}
    for s in samples:
        groups.setdefault((s.dataset, s.kind), []).append(s.id)
    for key in sorted(groups):
        ids = sorted(groups[key])
        rng = np.random.default_rng([seed, zlib.crc32("|".join(key).encode())])
        n = int(round(frac * len(ids)))
        if frac > 0 and len(ids) >= 2:
            n = max(n, 1)
        held.update(rng.permutation(ids)[:n].tolist())
    return held


# ---------------------------------------------------------------------------
# Hide masks (validation / self-supervised training)
# ---------------------------------------------------------------------------

def build_pool(samples):
    """Real masks grouped by (dataset, kind), used as shapes for hide masks."""
    pool = {}
    for s in samples:
        pool.setdefault((s.dataset, s.kind), []).append((s.id, s.mask))
    return pool


def _dihedral(m, rng):
    k = int(rng.integers(4))
    m = np.rot90(m, k)
    if rng.random() < 0.5:
        m = m[:, ::-1]
    return np.ascontiguousarray(m)


def cutoff_row(mask):
    """Index of the first of the fully-missing rows at the bottom (H if there are none)."""
    full = mask.all(axis=1)
    H = mask.shape[0]
    r = H
    while r > 0 and full[r - 1]:
        r -= 1
    return r


def _synthetic(kind, shape, rng):
    """Fallback shapes when no real mask of that kind is available."""
    H, W = shape
    yy, xx = np.mgrid[:H, :W]
    m = np.zeros(shape, bool)
    if kind == "random_lines":
        for _ in range(int(rng.integers(6, 16))):
            th = rng.uniform(0, np.pi)
            y0, x0 = rng.uniform(0, H), rng.uniform(0, W)
            d = np.abs((yy - y0) * np.cos(th) - (xx - x0) * np.sin(th))
            m |= d < rng.uniform(0.5, 1.5)
    elif kind == "lakes":
        for _ in range(int(rng.integers(1, 4))):
            cy, cx = rng.uniform(0, H), rng.uniform(0, W)
            ay, ax = rng.uniform(6, 25, size=2)
            m |= ((yy - cy) / ay) ** 2 + ((xx - cx) / ax) ** 2 < 1
    elif kind == "blobs":
        for _ in range(int(rng.integers(15, 35))):
            cy, cx = rng.uniform(0, H), rng.uniform(0, W)
            m |= (yy - cy) ** 2 + (xx - cx) ** 2 < rng.uniform(2, 5) ** 2
    return m


def make_hide_mask(s, rng, pool, train=False):
    """
    Extra pixels to hide from the visible part of sample s, shaped like s.kind.
    Small amounts at validation time, so the remaining context looks like the real test input.
    With train=True the amount is randomised.
    """
    mask = s.mask
    H, W = mask.shape
    vis = ~mask
    hide = np.zeros_like(mask)
    for _ in range(10):
        if s.kind == "scan_lines":
            p = rng.uniform(0.1, 0.35) if train else 0.15
            hide[:] = False
            hide[rng.random(H) < p] = True
        elif s.kind == "dropped_pixels":
            p = rng.uniform(0.1, 0.35) if train else 0.15
            hide = rng.random(mask.shape) < p
        elif s.kind == "cutoff":
            c = cutoff_row(mask)
            depth = H - c if c < H else int(0.3 * H)
            if train:
                depth = int(rng.uniform(0.15, 0.45) * H)
            start = max(c - depth, min(32, c // 2))
            hide[:] = False
            hide[start:c] = True
        else:
            cands = [m for (sid, m) in pool.get((s.dataset, s.kind), []) if sid != s.id]
            if not cands:
                cands = [m for (ds, k), lst in pool.items() if k == s.kind
                         for (sid, m) in lst if sid != s.id]
            hide = _dihedral(cands[int(rng.integers(len(cands)))], rng) if cands \
                else _synthetic(s.kind, mask.shape, rng)
        hide = hide & vis
        if hide.sum() >= 20:
            break
    return hide


def validation_hides(samples, pool, seed=0, n_draws=1):
    """Deterministic hide masks per (image, draw): identical across the GP and U-Net scripts."""
    out = []
    for s in samples:
        for d in range(n_draws):
            rng = np.random.default_rng([seed, zlib.crc32(s.id.encode()), d])
            out.append((s, make_hide_mask(s, rng, pool, train=False)))
    return out


# ---------------------------------------------------------------------------
# Metrics (local approximation of the server; no SSIM)
# ---------------------------------------------------------------------------

def _phi(z):
    return np.exp(-0.5 * z * z) / np.sqrt(2 * np.pi)


def _Phi(z):
    return 0.5 * (1 + erf(z / np.sqrt(2)))


def gaussian_crps(y, mu, sd):
    z = (y - mu) / sd
    return sd * (z * (2 * _Phi(z) - 1) + 2 * _phi(z) - 1 / np.sqrt(np.pi))


def _corr(a, b):
    if a.size < 2 or a.std() == 0 or b.std() == 0:
        return 0.0
    return float(np.corrcoef(a, b)[0, 1])


def image_metrics(truth, mu, sd, data_range):
    """Metrics on the scored pixels of one image (1D arrays)."""
    R = data_range if data_range > 0 else 1.0
    sd = np.maximum(sd, 1e-12)
    e = mu - truth
    az = np.abs(e) / sd
    cov = (az[:, None] <= Q_LEVELS[None, :]).mean(0)
    return {
        "nrmse": float(np.sqrt(np.mean(e ** 2)) / R),
        "nmae": float(np.mean(np.abs(e)) / R),
        "psnr": float(-20 * np.log10(max(np.sqrt(np.mean(e ** 2)) / R, 1e-12))),
        "pearson": _corr(mu, truth),
        "crps": float(np.mean(gaussian_crps(truth, mu, sd)) / R),
        "calib_error": float(np.mean(np.abs(cov - LEVELS))),
        "coverage_90": float(cov[2]),
        "unc_err_corr": _corr(sd, np.abs(e)),
    }


LOCAL_METRICS = ["nrmse", "nmae", "psnr", "pearson", "crps", "calib_error", "coverage_90", "unc_err_corr"]


def summarize(records, title="local validation"):
    """records: list of (kind, metrics dict). Averages per kind, then over kinds (like the server)."""
    by_kind = {}
    for kind, m in records:
        by_kind.setdefault(kind, []).append(m)
    table = {k: {m: float(np.mean([r[m] for r in v])) for m in LOCAL_METRICS} | {"n": len(v)}
             for k, v in by_kind.items()}
    kinds = [k for k in KINDS if k in table]
    overall = {m: float(np.mean([table[k][m] for k in kinds])) for m in LOCAL_METRICS}
    print(f"── {title} " + "─" * 50)
    print(f"{'mask type':<16}" + "".join(f"{m[:10]:>12}" for m in LOCAL_METRICS) + f"{'n':>5}")
    for k in kinds:
        print(f"{k:<16}" + "".join(f"{table[k][m]:>12.4f}" for m in LOCAL_METRICS) + f"{table[k]['n']:>5}")
    print(f"{'OVERALL':<16}" + "".join(f"{overall[m]:>12.4f}" for m in LOCAL_METRICS))
    return {"by_kind": table, "overall": overall}


# ---------------------------------------------------------------------------
# Calibration
# ---------------------------------------------------------------------------

def fit_std_scale(abs_z):
    """Scale alpha so that |error| / (alpha*std) has the right coverage at 50/80/90/95 %."""
    abs_z = np.asarray(abs_z)
    if abs_z.size == 0:
        return 1.0
    alphas = np.exp(np.linspace(np.log(0.05), np.log(50), 400))
    errs = [np.mean(np.abs((abs_z[:, None] <= a * Q_LEVELS[None, :]).mean(0) - LEVELS)) for a in alphas]
    return float(alphas[int(np.argmin(errs))])


def fit_scales(val_results):
    """val_results: list of (kind, truth, mu, sd) in normalised units -> {kind: alpha}."""
    per_kind = {}
    for kind, y, mu, sd in val_results:
        per_kind.setdefault(kind, []).append(np.abs(y - mu) / np.maximum(sd, 1e-12))
    return {k: fit_std_scale(np.concatenate(v)) for k, v in per_kind.items()}


def fit_affine(abs_e, sd, rng=None, n_max=50000):
    """(alpha, beta) for std -> alpha*std + beta, minimising calib_error + relative CRPS."""
    abs_e, sd = np.asarray(abs_e), np.maximum(np.asarray(sd), 1e-12)
    if abs_e.size == 0:
        return (1.0, 0.0)
    rng = rng or np.random.default_rng(0)
    if abs_e.size > n_max:
        idx = rng.choice(abs_e.size, n_max, replace=False)
        abs_e, sd = abs_e[idx], sd[idx]
    crps_ref = np.mean(gaussian_crps(abs_e, 0.0, sd))
    med = float(np.median(sd))
    best, best_ab = np.inf, (1.0, 0.0)
    for b in [0.0, 0.1 * med, 0.25 * med, 0.5 * med, 1.0 * med, 2.0 * med]:
        for a in np.exp(np.linspace(np.log(0.05), np.log(20), 120)):
            s = a * sd + b
            if b > 0 and a * med < 0.02 * b:
                continue
            cov = (abs_e[:, None] <= s[:, None] * Q_LEVELS[None, :]).mean(0)
            obj = np.mean(np.abs(cov - LEVELS)) + np.mean(gaussian_crps(abs_e, 0.0, s)) / crps_ref
            if obj < best:
                best, best_ab = obj, (float(a), float(b))
    return best_ab


def fit_affines(val_results):
    """val_results: list of (kind, truth, mu, sd) -> {kind: (alpha, beta)}."""
    per_kind = {}
    for kind, y, mu, sd in val_results:
        per_kind.setdefault(kind, ([], []))
        per_kind[kind][0].append(np.abs(y - mu))
        per_kind[kind][1].append(sd)
    return {k: fit_affine(np.concatenate(e), np.concatenate(s)) for k, (e, s) in per_kind.items()}


def apply_cal(sd, cal):
    """cal: a scale alpha, or (alpha, beta) for alpha*sd + beta."""
    if isinstance(cal, (tuple, list)):
        return cal[0] * sd + cal[1]
    return cal * sd


def evaluate(val_results, ranges, alphas=None, title="local validation"):
    """val_results: list of (kind, truth, mu, sd); ranges: matching list of data ranges.
    alphas: {kind: alpha or (alpha, beta)}."""
    recs = []
    for (kind, y, mu, sd), R in zip(val_results, ranges):
        a = 1.0 if alphas is None else alphas.get(kind, 1.0)
        recs.append((kind, image_metrics(y, mu, apply_cal(sd, a), R)))
    return summarize(recs, title)


# ---------------------------------------------------------------------------
# Predictions
# ---------------------------------------------------------------------------

def to_prediction(s, mu_z, sd_z):
    """Normalised full-image mean/std -> original units; visible pixels keep their values."""
    mean = np.where(s.mask, mu_z * s.scale + s.center, s.image)
    std = np.where(s.mask, np.maximum(sd_z, 1e-6) * s.scale, 0.0)
    return {"mean": mean.astype(np.float64), "std": std.astype(np.float64)}


def save_predictions(preds, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    arrs = {}
    for sid, p in preds.items():
        arrs[f"{sid}__mean"] = p["mean"].astype(np.float32)
        arrs[f"{sid}__std"] = p["std"].astype(np.float32)
    np.savez_compressed(path, **arrs)
    print(f"saved predictions -> {path}")


def load_predictions(path):
    z = np.load(path)
    preds = {}
    for k in z.files:
        sid, field = k.rsplit("__", 1)
        preds.setdefault(sid, {})[field] = z[k]
    return preds


def save_json(obj, path):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        json.dump(obj, f, indent=1)


RESULTS_CSV = os.path.join(DEFAULT_OUT_DIR, "results.csv")
RESULT_FIELDS = ["time", "method", "tag", "dataset", "stage", "mask_kind", "n"] + list(ch.METRICS)


def default_tag():
    return time.strftime("%Y%m%d-%H%M%S")


def record(summary, method, tag, dataset, stage, csv_path=RESULTS_CSV):
    """
    Append one result table to results.csv: one row per mask kind + one OVERALL row.
    summary: the dict from summarize()/evaluate() ({"by_kind", "overall"}) or a server result
    ({"by_group", "overall"}). stage says what was measured, e.g. "local_holdout_d0_cal" or "server".
    Local tables have no SSIM (left empty).
    """
    by = summary.get("by_kind") or summary.get("by_group") or {}
    stamp = time.strftime("%Y-%m-%d %H:%M:%S")
    rows = []
    for kind, m in list(by.items()) + [("OVERALL", summary["overall"])]:
        row = {"time": stamp, "method": method, "tag": tag, "dataset": dataset, "stage": stage,
               "mask_kind": kind, "n": m.get("n", "")}
        row.update({k: (f"{m[k]:.6g}" if k in m else "") for k in ch.METRICS})
        rows.append(row)
    os.makedirs(os.path.dirname(csv_path), exist_ok=True)
    new = not os.path.exists(csv_path)
    with open(csv_path, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=RESULT_FIELDS)
        if new:
            w.writeheader()
        w.writerows(rows)


def server_check(preds, dataset, data_dir=DEFAULT_DATA_DIR, maps_per_group=1, maps_dir=None,
                 method=None, tag=None, out_dir=None):
    """Score one dataset's predictions on the server. Saves the error maps (maps_dir), the scores
    as JSON (out_dir/server_<dataset>.json) and a row set in results.csv (if method is given)."""
    sub = {sid: p for sid, p in preds.items() if sid.startswith(dataset + "_")}
    res = ch.check(sub, dataset, data_dir=data_dir, show_maps=maps_per_group > 0,
                   maps_per_group=maps_per_group)
    if maps_dir and res.get("maps"):
        paths = ch.save_error_maps(res, os.path.join(maps_dir, dataset))
        print(f"error maps -> {os.path.dirname(paths[0])}/")
    scores = {k: v for k, v in res.items() if k != "maps"}
    if out_dir:
        save_json(scores | {"method": method, "tag": tag}, os.path.join(out_dir, f"server_{dataset}.json"))
    if method:
        record(scores, method, tag, dataset, "server")
    return res
