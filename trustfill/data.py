"""Load the masked challenge images and normalise them per image."""

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

DATASETS = ("afm_height", "pfm_amplitude", "topography", "kpfm", "stem")
DATA_DIR = Path(__file__).resolve().parent.parent / "challenge" / "data"


@dataclass
class Image:
    id: str
    dataset: str
    kind: str              # the organizers' mask type for this image
    masked: np.ndarray     # float64, NaN where missing
    mask: np.ndarray       # bool, True = missing


def load(datasets=DATASETS, data_dir=DATA_DIR):
    """All masked images of the given datasets, as a list of Image."""
    images = []
    for name in datasets:
        npz = Path(data_dir) / f"{name}.npz"
        if not npz.exists():
            raise FileNotFoundError(f"{npz} missing: download it first with scoring_client.get_data('{name}')")
        z = np.load(npz)
        manifest = json.loads((Path(data_dir) / f"{name}_manifest.json").read_text())
        for e in manifest:
            images.append(Image(e["id"], name, e["mask_kind"],
                                z[e["id"] + "__masked"].astype(np.float64),
                                z[e["id"] + "__mask"].astype(bool)))
    return images


def robust_scale(img, visible):
    """Offset and scale that map the 1st..99th percentile of the visible pixels to 0..1.

    Ranges differ by up to 1e14 between images (PFM alone spans 1e-10 to 3e3),
    so every method works in these normalised units.
    """
    lo, hi = np.percentile(img[visible], [1, 99])
    scale = hi - lo
    if not np.isfinite(scale) or scale <= 0:
        scale = np.std(img[visible]) or 1.0
    return lo, scale
