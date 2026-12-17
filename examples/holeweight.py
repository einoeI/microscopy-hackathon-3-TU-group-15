"""#79. Shrink the simplex per spatial group towards the corresponding #76 row."""

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from examples import holeweight_geometry as geo
from examples import holeweight_inputs as inputs
from examples import regionweight as rw
from examples import regionweight_probes as probes
from trustfill.api import DATASETS, Input, Prediction, Reconstructor

# Simplicity order within the 0.1% band. No tuning on outer results.
GRID = {
    f"L{level}-{length}-{strength}": (level, length, strength)
    for level in (1, 3)
    for length in geo.LENGTHS
    for strength in (0.5, 0.1, 0.02)
}
VARIANTS = ("holeweight", "holeweight_shuffled")
BASES = {1: "regionweight_l1", 3: "regionweight"}
N0 = 256


def permutation(count, seed):
    """A fixed-point-free draw, moving complete depth profiles together."""
    rng = np.random.default_rng([79, seed])
    ids = np.arange(count)
    if count < 2:
        return ids
    order = rng.permutation(ids)
    while np.any(order == ids):
        order = rng.permutation(ids)
    return order


@dataclass(frozen=True)
class Local:
    gram: np.ndarray | None
    effective: float
    route: str

    def solve(self, anchor, strength):
        if self.route != "fit":
            return anchor
        return rw.anchored(self.gram, anchor, strength * (1 + N0 / self.effective))


def regional_fits(errors, masses, routes):
    """No new fit where #76 itself has insufficient evidence for the depth."""
    support = geo.effective(masses) if masses else np.zeros(len(routes))
    for r, (base_route, size) in enumerate(zip(routes, support, strict=True)):
        if base_route != "fit":
            yield Local(None, size, "base_" + base_route)
        elif size < rw.MIN_PIXELS:
            yield Local(None, size, "few")
        else:
            grams = [
                rw.weighted_gram(e, mass[r])
                for e, mass in zip(errors, masses, strict=True)
                if mass[r].any()
            ]
            gram = np.mean(grams, axis=0)
            yield Local(gram, size, "fit" if gram.diagonal().any() else "zero")


class Image:
    """One visible input. Share geometry and probe statistics across Train options."""

    def __init__(self, x, sample):
        self.x, self.sample = x, sample
        self.names = list(sample.means)
        self.labels, self.count = geo.groups(x)
        self.stats = rw.evidence(x, self.names, sample.children, sample.arrays)
        self.depth = rw.depth(x, x.mask)
        self._bases, self._local = {}, {}
        self.errors, self.bands, self.distances = [], [], []
        if self.count > 1:
            for i, (inner, child) in enumerate(sample.children):
                y = x.image[inner].astype(float)
                self.errors.append(
                    np.stack([sample.arrays[f"{i}_{n}"] - y for n in self.names])
                    / rw.visible_span(child)
                )
                self.bands.append(geo.bands(child, inner))
            self.distances = [
                geo.proximity(self.labels, j, sample.children)
                for j in range(1, self.count + 1)
            ]

    def base(self, level):
        if level not in self._bases:
            policy = {"rule": "self", "level": level, "ridge": rw.RIDGE}
            cell = {"cell": np.full(len(self.names), 1 / len(self.names))}
            weights, routes = rw.weights_for(self.stats, policy, cell)
            pi = rw.membership(self.x.mask_kind, level, self.depth)
            self._bases[level] = weights, routes, pi
        return self._bases[level]

    def control(self, level):
        weights, _, pi = self.base(level)
        return rw.blend(self.x, self.sample.means, self.names, weights, pi)[0]

    def local(self, level, length):
        key = level, length
        if key not in self._local:
            _, routes, pi = self.base(level)
            bands = (
                self.bands
                if level == 3
                else [p.sum(axis=0, keepdims=True) for p in self.bands]
            )
            fits = [
                list(
                    regional_fits(self.errors, geo.local_mass(d, bands, length), routes)
                )
                for d in self.distances
            ]
            # One group indicator and a soft depth partition at each gap pixel.
            active = self.labels[self.x.mask] - 1
            mixed = np.vstack([pi * (active == j) for j in range(self.count)])
            self._local[key] = fits, mixed
        return self._local[key]

    def predict(self, choice, *, shuffle=False):
        level, length, strength = GRID[choice]
        base, routes, pi = self.base(level)
        order = np.arange(self.count)
        if self.count <= 1:
            weights = base[None]
            reasons, support = [["single"] * level], None
        else:
            fits, pi = self.local(level, length)
            if shuffle:
                order = permutation(self.count, self.x.seed)
            weights = np.array(
                [
                    [
                        row.solve(a, strength)
                        for row, a in zip(fits[j], base, strict=True)
                    ]
                    for j in order
                ]
            )
            reasons = [[r.route for r in fits[j]] for j in order]
            support = [[r.effective for r in fits[j]] for j in order]
        mean, field = rw.blend(
            self.x,
            self.sample.means,
            self.names,
            weights.reshape(-1, len(self.names)),
            pi,
        )
        if field.size and (
            np.min(field) < 0 or np.max(np.abs(field.sum(axis=0) - 1)) > 1e-12
        ):
            raise ValueError("Non-simplex spatial mixture")
        return Prediction(
            mean,
            metadata={
                "choice": choice,
                "groups": self.count,
                "order": order.tolist(),
                "weights": weights.tolist(),
                "base": base.tolist(),
                "routes": reasons,
                "base_routes": routes,
                "effective": support,
                "mass": pi.sum(axis=1).reshape(-1, level).tolist(),
                "names": self.names,
                "failed": self.sample.failed,
                "checks": len(self.sample.children),
            },
        )


def panel(dataset):
    return sorted(
        (
            "harmonic",
            "gmrf_aniso",
            "nlm",
            "wavelet",
            "fourier" if dataset == "stem" else "patch",
        )
    )


def build(config: dict) -> Reconstructor:
    model = json.loads(Path(config["checkpoint"]).read_text())
    choice, count = model["choice"], model["count"]
    variant = config["variant"]
    if (
        choice not in GRID
        or count not in (2, 4)
        or variant not in VARIANTS
        or model["panels"] != {d: panel(d) for d in DATASETS}
    ):
        raise ValueError("Invalid frozen holeweight model")
    memo = (
        inputs.Memo(config["memo"], config["candidates"], count)
        if "memo" in config
        else None
    )
    members = None

    def predict(x: Input) -> Prediction:
        nonlocal members
        names = model["panels"][x.dataset]
        if memo and probes.identity(x) in memo.outer:
            sample = memo.read(x, names)
        else:
            if members is None:
                members = probes.candidates(config["candidates"])
            sample = inputs.live(x, {n: members[n] for n in names}, count)
        return Image(x, sample).predict(choice, shuffle=variant == VARIANTS[1])

    return predict
