"""Paired, exploratory analysis of frozen panel members and controlled self-probe ablations."""

import argparse
import math
from pathlib import Path

import numpy as np
from scipy.fft import dct

from examples import regionweight
from research.stem_raw import (
    MANIFEST,
    NAMES,
    SEED,
    cases_at,
    edge_values,
    loadraw,
    make_input,
    read,
)
from trustfill.adapters import checked_array
from trustfill.api import Prediction
from trustfill.calibration import Calibrator
from trustfill.metrics import evaluate
from trustfill.storage import save_json


def energy(a):
    return float(np.sum(a * a, dtype=float))


def ratio(a, b):
    return math.sqrt(energy(a) / energy(b)) if energy(b) > 0 else None


def corr(a, b, center=True):
    if not a.size:
        return None
    if center:
        a, b = a - a.mean(), b - b.mean()
    den = math.sqrt(energy(a) * energy(b))
    return float(np.sum(a * b) / den) if den else None


def common(c, x):
    h = c.holdout
    truth = c.truth.astype(float)
    ref = truth[h]
    v = x.image[~x.mask].astype(float)
    scale = float(np.ptp(truth[np.isfinite(truth)])) or 1.0
    return {
        "span": scale,
        "pairs": edge_values(truth, h).size,
        "max_above": float(np.mean(ref > v.max())),
        "min_below": float(np.mean(ref < v.min())),
        "visible": len(v),
        "heldout": len(ref),
        "visible_mean": v.mean(),
        "ref_mean": ref.mean(),
        "visible_sd": v.std(),
        "ref_sd": ref.std(),
        "last": int(np.flatnonzero((~x.mask).any(axis=1))[-1]),
        "ref_min": ref.min(),
        "ref_max": ref.max(),
        "visible_min": v.min(),
        "visible_max": v.max(),
    }


def band(a, h, L=32):
    good = h.reshape(-1, L).all(axis=1)
    if not good.any():
        return np.empty(0)
    return dct(a.reshape(-1, L)[good], axis=-1, norm="ortho")[
        :, 2 * L // 32 : 2 * L // 8 + 1
    ].ravel()


def metrics(c, mu, sd):
    t, h = c.truth.astype(float), c.holdout
    span = float(np.ptp(t[np.isfinite(t)])) or 1.0
    m = mu.astype(float)
    err = m[h] - t[h]
    result = evaluate(c.truth, h, mu, sd)
    result.update(
        bias=err.mean() / span,
        bias_mse=err.mean() ** 2 / np.mean(err**2) if energy(err) > 0 else None,
        contrast=ratio(m[h] - m[h].mean(), t[h] - t[h].mean()),
    )
    for step in (1, 4, 16):
        g = edge_values(t, h, step)
        v = edge_values(m, h, step)
        key = "grad" if step == 1 else "grad" + str(step)
        result[key + "_ratio"] = ratio(v, g)
        result[key + "_error"] = ratio(g - v, g)
        result[key + "_corr"] = corr(v, g)
    if c.mask_kind == "cutoff":
        b, bt = band(m, h), band(t, h)
        result.update(
            mid_ratio=ratio(b, bt),
            mid_cos=corr(b, bt, False),
            mid_error=ratio(b - bt, bt),
        )
    return result


def bounds(c, x, means, meta):
    h = c.holdout
    t = c.truth.astype(float)
    r = t[h]
    span = float(np.ptp(t[np.isfinite(t)])) or 1.0
    ys = np.stack([means[n].astype(float) for n in NAMES])
    lower, upper = ys[:, h].min(0), ys[:, h].max(0)
    short = np.clip(r, lower, upper) - r
    err = means["regionprobe"][h] - r
    weights = np.asarray(meta["panel"]["weights"])
    assert NAMES == meta["panel"]["names"]
    pi = regionweight.membership(x.mask_kind, 3, regionweight.depth(x, h))
    f = np.zeros_like(ys)
    f[:, h] = weights.T @ pi
    agg = np.einsum("ij,ij->j", ys[:, h], f[:, h])
    assert np.allclose(agg, means["regionprobe"][h], rtol=1e-6, atol=1e-4)
    d = []
    for axis in (1, 2):
        a, b = (slice(None), slice(None, -1)), (slice(None), slice(1, None))
        if axis == 1:
            a, b = a[::-1], b[::-1]
        ok = h[a] & h[b]
        p, q = (slice(None), *a), (slice(None), *b)
        each = ys[q][:, ok] - ys[p][:, ok]
        contribution = (f[p][:, ok] + f[q][:, ok]) * each / 2
        d.append((np.sum(contribution, axis=0), np.sum(np.abs(contribution), axis=0)))
    signed, total = [np.concatenate(g) for g in zip(*d, strict=True)]
    residual = edge_values(means["regionprobe"].astype(float), h) - signed
    pixel_error = energy(err)
    return {
        "outside": float(np.mean((r < lower) | (r > upper))),
        "above": float(np.mean(r > upper)),
        "floor": float(np.sqrt(np.mean(short**2)) / span),
        "locked_mse": energy(short) / pixel_error if pixel_error else None,
        "gradient_retained": ratio(signed, total),
        "gradient_weight_effect": ratio(residual, edge_values(t, h)),
        "weight": dict(zip(NAMES, f[:, h].mean(1).tolist(), strict=True)),
        "deepest": meta["panel"]["deepest"],
        "routes": meta["panel"]["routes"],
        "depth": float(np.max(regionweight.depth(x, h))),
        "mean_spread": float(np.mean(upper - lower) / span),
    }


def states_for(root, tag):
    obj = read(root / (tag + "-states.json"))
    assert obj["manifest"] == MANIFEST
    return {
        int(f): {name: Calibrator.from_state(st) for name, st in names.items()}
        for f, names in obj["states"].items()
    }


def sigmas(x, means, cals):
    return {
        n: checked_array(cals[n].predict(x, Prediction(a)), x, "std", sigma=True)
        for n, a in means.items()
    }


def assess(src, root, cases, load=loadraw, tag="panel"):
    states = states_for(root, tag)
    results = {}
    for i, c in enumerate(cases):
        x = make_input(c, {}, SEED)
        means, meta = load(root, c, x)
        sd = sigmas(x, means, states[c.fold])
        report = {n: metrics(c, m, sd[n]) for n, m in means.items()}
        entry = {
            "mask": c.mask_kind,
            "tile": c.image_id,
            "fold": c.fold,
            "rep": c.replicate,
            "metrics": report,
            "context": common(c, x),
        }
        if tag == "panel":
            entry["bound"] = bounds(c, x, means, meta)
            entry["weights"] = meta["weights"]
            entry["probes"] = meta["inner"]
        else:
            entry["model"] = meta
        results[c.case_id] = entry
        if not i % 95:
            print(tag, i, c.case_id, flush=True)
    save_json(root / (tag + "-analysis.json"), {"manifest": MANIFEST, "rows": results})


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("src", type=Path)
    p.add_argument("root", type=Path)
    a = p.parse_args()
    assess(a.src, a.root, cases_at(a.src))
