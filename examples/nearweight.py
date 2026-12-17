"""#77. Reweight the two visible-only self-tests of #61, keeping its simplex."""

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.ndimage import distance_transform_edt

from examples import equal, selfweight, strongweight
from examples import regionweight as rw
from examples import regionweight_probes as probes
from trustfill.api import Input, Prediction, Reconstructor
from trustfill.calibration import _DISTANCE_EDGES

# In the declared order of simplicity. None means no spatial decay.
BASE = "strongweight"
GRID = {
    BASE: (None, False),
    "g48": (48, False),
    "g16": (16, False),
    "ratio": (None, True),
    "g48r": (48, True),
    "g16r": (16, True),
}
VARIANTS = ("nearweight", "nearweight_shuffled")


def panel(x):
    return tuple(strongweight.candidates(3, x.dataset == "stem"))


def bins(x, pixels):
    """For cutoff, #76 uses row depth from the last still measured row."""
    return np.searchsorted(_DISTANCE_EDGES, rw.depth(x, pixels), side="right")


def ratios(target, probe):
    """Only occupied probe classes enter the quotient. Zero target mass clips to .2."""
    n = len(_DISTANCE_EDGES) + 1
    a = np.bincount(target, minlength=n) / len(target)
    b = np.bincount(probe, minlength=n) / len(probe)
    return np.clip(a[probe] / b[probe], 0.2, 5.0)


@dataclass(frozen=True)
class Fit:
    gram: np.ndarray
    weights: np.ndarray
    effective: float
    route: str


def estimate(errors, masses, seed, shuffle=False):
    """Equal votes for the checks, regardless of scale, size or proximity."""
    if len(errors) != len(masses) or not errors:
        raise ValueError("Expected paired probe residuals and masses")
    # Effective size of the concatenation after each mask receives unit mass.
    concentration = sum(float(w @ w) / float(w.sum()) ** 2 for w in masses)
    effective = len(masses) ** 2 / concentration
    few = effective < rw.MIN_PIXELS
    matrices = []
    for i, (e, w) in enumerate(zip(errors, masses, strict=True)):
        if few or np.ptp(w) == 0:
            # Keep #61's symmetric product. Even multiplying by ones first
            # can select a different BLAS kernel and change the last bit.
            matrices.append(e @ e.T / e.shape[1])
            continue
        if shuffle:
            w = np.random.default_rng([77, seed, i]).permutation(w)
        matrices.append(rw.weighted_gram(e, w))
    gram = np.mean(matrices, axis=0)
    weights = selfweight.weights(gram, "mix", rw.RIDGE)
    route = "few" if few else ("zero" if not gram.any() else "fit")
    return Fit(gram, weights, effective, route)


def fits(x, raw, choices, *, shuffle=False):
    """Form all requested Grams from exactly the same residuals on I, never H."""
    names = panel(x)
    arrays, checks = raw
    children, failed = probes.verify(x, arrays, checks, names)
    if failed:
        raise ValueError(f"Missing #61 member: {failed}")
    if not children:
        size = len(names)
        gram = np.zeros((size, size))
        fit = Fit(gram, selfweight.weights(gram, "mix", rw.RIDGE), 0.0, "few")
        return {key: fit for key in choices}

    g = distance_transform_edt(~x.mask) if x.mask.any() else np.zeros(x.mask.shape)
    target = bins(x, x.mask) if any(GRID[k][1] for k in choices) else None
    errors, masses = [], {key: [] for key in choices}
    for i, (inner, child) in enumerate(children):
        y = x.image[inner].astype(float)
        scale = rw.visible_span(child)
        errors.append(np.stack([(arrays[f"{i}_{n}"] - y) / scale for n in names]))
        ratio = (
            ratios(target, bins(child, inner))
            if target is not None and target.size
            else 1.0
        )
        distance = g[inner]
        for key in choices:
            length, match = GRID[key]
            w = np.ones_like(y) if length is None else np.exp(-distance / length)
            masses[key].append(w * ratio if match else w)
    return {
        key: estimate(errors, weights, x.seed, shuffle)
        for key, weights in masses.items()
    }


def mixture(x, means, fit, checks, choice, shuffle):
    names = panel(x)
    weights = dict(zip(names, fit.weights.tolist(), strict=True))
    mean, _ = rw.blend(
        x, means, names, fit.weights[None], np.ones((1, int(x.mask.sum())))
    )
    info = {
        "choice": choice,
        "shuffled": shuffle,
        "route": fit.route,
        "n_eff": fit.effective,
        "weights": weights,
        "gram": fit.gram.tolist(),
        "checks": [
            {"fourier_fallback": c["members"]["fourier"]["fallback"]}
            if "fourier" in names
            else {}
            for c in checks
        ],
    }
    return Prediction(mean, metadata=info)


def build(config: dict) -> Reconstructor:
    variant = config["variant"]
    model = json.loads(Path(config["checkpoint"]).read_text())
    choice = model["choice"]
    if variant not in VARIANTS or choice == BASE or choice not in GRID:
        raise ValueError("Expected a frozen nearweight setting")
    shuffle = variant == VARIANTS[1]
    members = equal.load_candidates(strongweight.candidates(3, True))
    memo = None
    if "memo" in config:
        from examples.nearweight_memo import Memo

        memo = Memo(config["memo"])

    def predict(x: Input) -> Prediction:
        chosen = {n: members[n] for n in panel(x)}
        if memo is None:
            raw = probes.probe(x, chosen)
            means = {n: p.mean for n, p in equal.run_candidates(chosen, x).items()}
        else:
            raw, means = memo(x)
        fit = fits(x, raw, (choice,), shuffle=shuffle)[choice]
        return mixture(x, means, fit, raw[1], choice, shuffle)

    return predict
