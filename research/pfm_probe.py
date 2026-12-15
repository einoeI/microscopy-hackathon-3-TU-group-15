"""Lokaler Maskentest mit den PFM-Daten des Starterkits. Kein Serverzugriff."""
from pathlib import Path
import json

import numpy as np

DATA = Path(__file__).resolve().parents[1] / "challenge/data/pfm_amplitude"


def interpolate(image):
    """Linear entlang jeder Zeile, konstante Randfortsetzung, sonst NaN."""
    x = np.arange(image.shape[1])
    out = image.copy()
    for row in out:
        known = np.isfinite(row)
        if known.any():
            row[~known] = np.interp(x[~known], x[known], row[known])
    return out


def evaluate(image, mask):
    test = mask & np.isfinite(image)
    train = np.where(mask, np.nan, image)
    center = np.nanmedian(train)
    scale = np.nanmax(train) - np.nanmin(train)
    if not test.any() or not scale > 0:
        return None
    h, v = interpolate(train), interpolate(train.T).T
    count = np.isfinite(h).astype(int) + np.isfinite(v)
    avg = (np.nan_to_num(h) + np.nan_to_num(v)) / np.maximum(count, 1)
    predictions = [np.full_like(image, center), h, v, np.where(count, avg, center)]
    return [np.sqrt(np.mean((np.nan_to_num(p[test], nan=center) - image[test])**2))
            / scale for p in predictions]


def main():
    entries = json.loads(DATA.with_name(DATA.name + "_manifest.json").read_text())
    with np.load(DATA.with_suffix(".npz")) as data:
        images = {e["id"]: data[e["id"] + "__masked"].astype(float) for e in entries}
        for kind in sorted({e["mask_kind"] for e in entries}):
            masks = [(e["id"], data[e["id"] + "__mask"]) for e in entries
                     if e["mask_kind"] == kind]
            assert all(np.array_equal(m, np.isnan(images[i])) for i, m in masks)
            scores = []
            for name, image in images.items():
                trials = [evaluate(image, m) for i, m in masks if i != name]
                valid = [s for s in trials if s is not None]
                if valid:
                    scores.append(np.mean(valid, axis=0))
            print(kind, len(masks), len(scores), *[f"{v:.4f}" for v in np.mean(scores, axis=0)])


if __name__ == "__main__":
    main()
