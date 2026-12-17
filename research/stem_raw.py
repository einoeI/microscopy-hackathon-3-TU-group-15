"""Paired analyses of the frozen STEM panel. Input-only probe fitting."""

import argparse
import json
import time
from pathlib import Path

import numpy as np

from examples import nearprobe_masks, regionprobe, selfweight
from trustfill import data
from trustfill.adapters import checked_prediction, make_input
from trustfill.api import Prediction
from trustfill.storage import atomic, checksum, save_json

MANIFEST = "a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615"
SEED = 152026
NAMES = ["fourier", "gmrf_aniso", "harmonic", "nlm", "wavelet"]
TARGET = "stem/stem_0012/cutoff/2"
LABELS = {
    "harmonic": "Harmonic",
    "fourier": "Fourier",
    "regionprobe": "Regionprobe",
    "strongweight": "Strongweight",
    "regionweight": "Regionweight",
    "wavelet": "Wavelet",
    "gmrf_aniso": "GMRF",
    "nlm": "NLM",
    "mse_mix": "Pixel · Mischung",
    "mse_hard": "Pixel · Einzelwahl",
    "grad_mix": "Struktur · Mischung",
    "grad_hard": "Struktur · Einzelwahl",
}


def read(path):
    return json.loads(Path(path).read_text())


def cases_at(src):
    manifest, cases = data.load(src / "challenge/data", src / "runs/issue-93/dataset")
    subset = [c for c in cases if c.dataset == "stem"]
    if (
        manifest != MANIFEST
        or len(subset) != 570
        or len({c.case_id for c in subset}) != 570
    ):
        raise ValueError("Unexpected STEM benchmark")
    return sorted(subset, key=lambda c: (c.case_id != TARGET, c.case_id))


def edge_values(a, h, lag=1):
    return np.concatenate(
        [
            (a[..., lag:, :] - a[..., :-lag, :])[..., h[lag:, :] & h[:-lag, :]],
            (a[..., :, lag:] - a[..., :, :-lag])[..., h[:, lag:] & h[:, :-lag]],
        ],
        axis=-1,
    )


def alternative(x, masks, inputs):
    # All targets here are observed in x, and withheld from each inner member.
    means, _, arrays, records = inputs
    pixel_grams, grad_grams, diagnostics = [], [], []
    for i, (inner, record) in enumerate(zip(masks, records, strict=True)):
        if np.any(inner & x.mask) or record["failed"]:
            raise ValueError("Invalid probe")
        target = x.image[inner].astype(float)
        span = float(np.ptp(x.image[~(x.mask | inner)].astype(float))) or 1.0
        e = np.stack([arrays[f"{i}_{n}"].astype(float) - target for n in NAMES])
        err = e / span
        pixel_grams.append(err @ err.T / target.size)
        cube = np.zeros((len(NAMES), *x.mask.shape))
        cube[:, inner] = e
        gs = []
        for lag in (1, 4, 16):
            ref = edge_values(x.image.astype(float), inner, lag)
            den = ref @ ref
            if den > 0:
                v = edge_values(cube, inner, lag)
                gs.append(v @ v.T / den)
        if gs:
            grad_grams.append(np.mean(gs, axis=0))
        diagnostics.append(
            {
                "count": len(target),
                "mean": target.mean(),
                "shift": (
                    target.mean() - np.mean(x.image[~(x.mask | inner)], dtype=float)
                )
                / span,
                "err": np.sqrt(pixel_grams[-1].diagonal()).tolist(),
                "cols": int(np.any(inner, axis=0).sum()),
                "rows": int(np.any(inner, axis=1).sum()),
            }
        )
    if not pixel_grams:
        raise ValueError("No visible probes")
    values, weights = {}, {}
    for kind, grams in (("mse", pixel_grams), ("grad", grad_grams or pixel_grams)):
        for mode in ("mix", "hard"):
            w = selfweight.weights(np.mean(grams, axis=0), mode, 0.02)
            name = kind + "_" + mode
            y = x.image.copy()
            y[x.mask] = sum(
                a * means[n][x.mask].astype(float)
                for a, n in zip(w, NAMES, strict=True)
            )
            values[name] = checked_prediction(x, Prediction(y)).mean
            weights[name] = w.tolist()
    return values, weights, diagnostics


def archive(path, method, c):
    file = path / method / str(c.fold) / (c.case_id + ".npz")
    with np.load(file, allow_pickle=False) as a:
        return a["mean"]


def base_sources(src):
    runs = src / "runs"
    return {
        "regionprobe": runs / "issue-93/full-c73363086071e9a5",
        "regionweight": runs / "issue-76/full-2d5380123a07afb4",
        "strongweight": runs / "issue-61/full-58d8efdf085e8c1f",
    }


def rawpath(root, c):
    return root / "panel" / (c.case_id + ".npz")


def loadraw(root, c, x):
    with np.load(rawpath(root, c), allow_pickle=False) as a:
        meta = json.loads(str(a["metadata"]))
        if meta["case_id"] != c.case_id or meta["seed"] != x.seed:
            raise ValueError("case mismatch")
        means = {}
        for name in LABELS:
            result = x.image.copy()
            result[x.mask] = a[name]
            means[name] = result
    return means, meta


def prepare(src, root, subset):
    sources = base_sources(src)
    info = {name: read(p / "run.json") for name, p in sources.items()}
    for rec in info.values():
        if rec["manifest"] != MANIFEST or rec["config"]["seed"] != SEED:
            raise ValueError("wrong source")
    cfg = info["regionprobe"]["config"]["methods"]["regionprobe"]["params"]
    memo = regionprobe.Memo(cfg["memo"], cfg["candidates"])
    for i, c in enumerate(subset):
        x = make_input(c, {}, SEED)
        dest = rawpath(root, c)
        if dest.exists():
            if read_version(dest) != checksum(__file__):
                raise ValueError("different panel version")
            continue
        masks = nearprobe_masks.random_masks(x, 4)
        inputs = memo.inputs(x, NAMES, 4)
        baseline = regionprobe.mix(x, NAMES, {"cell": [0.2] * 5}, 3, masks, inputs)
        if baseline.metadata["names"] != NAMES or baseline.metadata["checks"] != 4:
            raise ValueError("unexpected inputs")
        means = dict(inputs[0])
        extra, weights, probes = alternative(x, masks, inputs)
        means.update(extra)
        for name, p in sources.items():
            means[name] = archive(p, name, c)
        if not np.array_equal(
            checked_prediction(x, baseline).mean, means["regionprobe"]
        ):
            raise ValueError("panel mismatch")
        if set(means) != set(LABELS) or any(
            not np.isfinite(a).all() or not np.array_equal(a[~x.mask], x.image[~x.mask])
            for a in means.values()
        ):
            raise ValueError("invalid predictions")
        meta = dict(
            case_id=c.case_id,
            seed=x.seed,
            panel=baseline.metadata,
            inner=probes,
            weights=weights,
            code=checksum(__file__),
        )
        with atomic(dest) as tmp:
            np.savez(
                tmp,
                metadata=json.dumps(meta),
                **{n: v[x.mask] for n, v in means.items()},
            )
        if (i % 100) == 0:
            print("panel", i, c.case_id, flush=True)
    save_json(
        root / ("raw-" + str(len(subset)) + ".json"),
        dict(
            manifest=MANIFEST,
            script=checksum(__file__),
            sources={n: checksum(p / "run.json") for n, p in sources.items()},
            cases=[c.case_id for c in subset],
        ),
    )


def read_version(dest):
    with np.load(dest, allow_pickle=False) as z:
        return json.loads(str(z["metadata"]))["code"]


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("src", type=Path)
    p.add_argument("root", type=Path)
    p.add_argument("--pilot", action="store_true")
    a = p.parse_args()
    start = time.monotonic()
    cases = cases_at(a.src)
    if a.pilot:
        cases = [cases[0]] + [
            next(c for c in cases if c.mask_kind == q and c.image_id == "stem_0001")
            for q in [
                "scan_lines",
                "random_lines",
                "dropped_pixels",
                "blobs",
                "lakes",
                "cutoff",
            ]
        ]
    prepare(a.src, a.root, cases)
    print(len(cases), round(time.monotonic() - start, 1))
