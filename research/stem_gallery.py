"""Lossless local numerical fields, no service. Never upload the generated assets."""

import argparse
import base64
import json
import time
import zlib
from pathlib import Path

import numpy as np
from scipy import fft

from research.stem_analysis import metrics, sigmas, states_for
from research.stem_raw import LABELS, SEED, cases_at, loadraw, make_input, read
from trustfill.storage import atomic


def packed(a, kind="<f4"):
    return base64.b64encode(
        zlib.compress(np.ascontiguousarray(a, dtype=kind).tobytes(), 1)
    ).decode("ascii")


def spectrum(a, known, window):
    # The same support for all transforms. Unobserved original pixels contribute no signal.
    v = np.where(known, a - a[known].mean(dtype=float), 0) * window
    return np.log1p(np.abs(fft.fftshift(fft.fft2(v))))


def js(path, key, value):
    with atomic(path) as tmp:
        tmp.write_text(
            "window."
            + key
            + "="
            + json.dumps(value, separators=(",", ":"), allow_nan=False)
            + ";\n"
        )


def export(dest, c, x, means, sds, table, names):
    h, w = c.truth.shape
    known = np.isfinite(c.truth)
    mask = np.where(~known, 1, np.where(c.holdout, 2, 0))
    assert np.array_equal(mask != 0, x.mask)
    window = np.outer(np.hanning(h), np.hanning(w))
    fields = {"truth": c.truth, **{n: means[n] for n in names}}
    spectra = {n: spectrum(a, known, window) for n, a in fields.items()}
    peak = max(float(s.max()) for s in spectra.values()) or 1.0

    def spectral(name):
        return packed(np.rint(spectra[name] * (255 / peak)), "u1")

    low = min(float(a[known].min()) for a in fields.values())
    high = max(float(a[known].max()) for a in fields.values())
    errmax = max(
        float(np.abs(means[n][c.holdout] - c.truth[c.holdout]).max()) for n in names
    )
    stdmax = max(float(sds[n][c.holdout].max()) for n in names)
    d = {
        "id": c.case_id,
        "w": w,
        "h": h,
        "lo": low,
        "hi": high,
        "errmax": errmax,
        "stdmax": stdmax,
        "mask": packed(mask, "u1"),
        "truth": packed(c.truth),
        "spectrum": spectral("truth"),
        "pred": {},
    }
    for n in names:
        score = table[n] if table is not None else metrics(c, means[n], sds[n])
        d["pred"][n] = {
            "mean": packed(means[n]),
            "std": packed(sds[n]),
            "spectrum": spectral(n),
            "metrics": score,
        }
    js(dest, "STEM_CASE", d)


def build(src, root, subset, version, options=None):
    locations = [("panel", LABELS, loadraw), *(options or [])]
    states = {tag: states_for(root, tag) for tag, _, _ in locations}
    tables = {
        tag: read(root / f"{tag}-analysis.json")["rows"]
        if (root / f"{tag}-analysis.json").exists()
        else None
        for tag, _, _ in locations
    }
    names = {n: label for _, labels, _ in locations for n, label in labels.items()}
    catalog = {
        "cases": [],
        "methods": [{"id": n, "label": label} for n, label in names.items()],
    }
    out = root / "galerie"
    folder = out / "data" / version
    folder.mkdir(exist_ok=True, parents=True)
    for i, c in enumerate(subset):
        file = folder / (c.case_id.replace("/", "_") + ".js")
        x = make_input(c, {}, SEED)
        if not file.exists():
            means, sd, tab = {}, {}, {}
            for tag, labels, load in locations:
                m, _ = load(root, c, x)
                means.update(m)
                sd.update(sigmas(x, m, states[tag][c.fold]))
                if tables[tag] is not None:
                    tab.update(tables[tag][c.case_id]["metrics"])
            export(
                file, c, x, means, sd, tab if set(names) <= set(tab) else None, names
            )
        catalog["cases"].append(
            {
                "id": c.case_id,
                "tile": c.image_id,
                "mask": c.mask_kind,
                "rep": c.replicate,
                "file": str(file.relative_to(out)),
            }
        )
        if not i % 80:
            print("case", i, c.case_id, flush=True)
    catalog["cases"].sort(key=lambda row: (row["tile"], row["mask"], row["rep"]))
    js(out / "catalog.js", "STEM_CATALOG", catalog)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("src", type=Path)
    p.add_argument("root", type=Path)
    p.add_argument("--pilot", action="store_true")
    a = p.parse_args()
    start = time.monotonic()
    cases = cases_at(a.src)
    if a.pilot:
        cases = [
            c
            for c in cases
            if c.image_id == "stem_0012"
            and c.replicate == 2
            or c.image_id == "stem_0000"
            and c.replicate == 0
        ]
    build(a.src, a.root, cases, "panel")
    print(len(cases), round(time.monotonic() - start, 1))
