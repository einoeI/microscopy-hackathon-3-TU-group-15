"""#76. Convex per-image mixtures from two fresh, visible-only probes."""

import json
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from scipy.ndimage import distance_transform_edt, gaussian_filter

from examples import fixedweight, selfweight
from examples import regionweight_probes as probes
from trustfill.api import DATASETS, MASKS, Input, Prediction, Reconstructor

RIDGE = 0.02
MIN_PIXELS = 64
VARIANTS = ("regionweight", "regionweight_l1", "regionweight_learned")


def visible_span(x):
    return float(np.ptp(x.image[~x.mask].astype(float))) or 1.0


def blend(x, means, names, weights, pi):
    """Expand only on B. Accumulate Float32 member means in Float64."""
    field = weights.T @ pi
    values = sum(
        w * means[n][x.mask].astype(float) for n, w in zip(names, field, strict=True)
    )
    mean = x.image.astype(float)
    mean[x.mask] = values
    return mean, field


def centres(kind):
    return np.array([4, 16, 48] if kind == "cutoff" else [1, 4, 12], dtype=float)


def depth(x, pixels):
    if x.mask_kind == "cutoff":
        end = np.flatnonzero((~x.mask).any(axis=1))[-1]
        return np.maximum(0, np.nonzero(pixels)[0] - end).astype(float)
    return distance_transform_edt(x.mask)[pixels]


def disagreement(x, means, names, pixels):
    values = np.stack([means[n] for n in names])
    spread = np.std(values, axis=0, dtype=np.float64) / visible_span(x)
    return gaussian_filter(spread, sigma=1.0)[pixels]


def membership(kind, level, distances, spread=None, median=None):
    """Partition of unity, including below the first and beyond the last centre."""
    if level == 1:
        return np.ones((1, len(distances)))
    t = np.interp(np.log1p(distances), np.log1p(centres(kind)), np.arange(3))
    bands = np.maximum(1 - np.abs(t[None] - np.arange(3)[:, None]), 0)
    if level == 3:
        return bands
    if level != 6 or spread is None or median is None or median < 0:
        raise ValueError("Expected L1, L3 or L6 with a training median")
    high = np.divide(
        spread,
        spread + median,
        out=np.zeros_like(spread, dtype=float),
        where=spread + median > 0,
    )
    return np.vstack((bands * (1 - high), bands * high))


def weighted_gram(errors, mass):
    """Keep covariance between members. Each supported probe has one vote."""
    total = mass.sum()
    if total == 0:
        return None
    return (errors * mass) @ errors.T / total


@dataclass(frozen=True)
class Evidence:
    image: np.ndarray
    regions: tuple
    pixels: np.ndarray
    total: int
    maximum: float
    kind: str


def evidence(x, names, children, arrays):
    """Compute sufficient statistics on I, never on a pixel of the parent mask."""
    full, regional = [], [[] for _ in range(3)]
    mass, total, maximum = np.zeros(3), 0, 0.0
    for i, (inner, child) in enumerate(children):
        d = depth(child, inner)
        pi = membership(x.mask_kind, 3, d)
        scale = visible_span(child)
        target = x.image[inner].astype(float)
        e = np.stack([(arrays[f"{i}_{n}"] - target) / scale for n in names])
        total += len(target)
        maximum = max(maximum, d.max())
        full.append(e @ e.T / len(target))
        mass += pi.sum(axis=1)
        for group, region in zip(regional, pi, strict=True):
            gram = weighted_gram(e, region)
            if gram is not None:
                group.append(gram)
    zero = np.zeros((len(names), len(names)))
    return Evidence(
        np.mean(full, axis=0) if full else zero,
        tuple(np.mean(group, axis=0) if group else zero for group in regional),
        mass,
        total,
        maximum,
        x.mask_kind,
    )


def anchored(gram, anchor, ridge):
    """On the simplex w @ (I - 1 aᵀ) = w - a. Reuse #61's constrained solver."""
    scale = gram.diagonal().mean()
    if scale == 0:
        return anchor.copy()
    delta = np.eye(len(anchor)) - anchor[None, :]
    return selfweight.weights(gram / scale + ridge * (delta @ delta.T), "mix", 0.0)


def weights_for(stats, policy, cell):
    """One, three, or three learned-only rows. No interpolation across images."""
    rule, level, ridge = policy["rule"], policy["level"], policy["ridge"]
    base = np.asarray(cell["cell"], dtype=float)
    if rule == "learned":
        w = base[None] if level == 1 else np.asarray(cell["regions"], dtype=float)
        return w, ["learned"] * level

    uniform = np.full(len(base), 1 / len(base))
    if rule == "self" or level == 1:
        image = uniform if rule == "self" else base
        route = "fit"
        if stats.total < MIN_PIXELS:
            route = "few"
        elif not stats.image.diagonal().any():
            route = "zero"
        elif rule == "self":
            image = selfweight.weights(stats.image, "mix", ridge)
        else:
            image = anchored(stats.image, base, ridge)
        if level == 1:
            return image[None], [route]
        anchors = np.tile(image, (3, 1))
    else:
        anchors = np.asarray(cell["regions"], dtype=float)
    results, routes = [], []
    for g, n, centre, a in zip(
        stats.regions, stats.pixels, centres(stats.kind), anchors, strict=True
    ):
        if centre > stats.maximum:
            route = "deep"
        elif n < MIN_PIXELS:
            route = "few"
        elif not g.diagonal().any():
            route = "zero"
        else:
            route = "fit"
        results.append(anchored(g, a, ridge) if route == "fit" else a)
        routes.append(route)
    return np.stack(results), routes


def policy_for(choice, variant):
    if variant == "regionweight_l1":
        return dict(choice, level=1)
    if variant == "regionweight_learned":
        return dict(choice, rule="learned", ridge=0.0)
    if variant != "regionweight":
        raise ValueError(f"Unknown variant {variant}")
    return choice


def restrict(cell, original, names):
    """Condition the learned simplex on the members available on this image."""
    if tuple(names) == tuple(original):
        return cell
    keep = [original.index(n) for n in names]

    def project(w):
        p = np.asarray(w)[keep]
        return p / p.sum() if p.sum() else np.full(len(keep), 1 / len(keep))

    return dict(
        cell, cell=project(cell["cell"]), regions=[project(w) for w in cell["regions"]]
    )


def predict_from(x, panel, cell, policy, outer, raw):
    """Shared live and offline computation. No labels or original mask are passed."""
    failed, stats = {}, None
    if policy["rule"] != "learned":
        arrays, checks = raw
        children, failed = probes.verify(x, arrays, checks, panel)
    names = [n for n in panel if n in outer and n not in failed]
    if not names:
        raise ValueError("No common member across checks and input")
    if policy["rule"] != "learned":
        stats = evidence(x, names, children, arrays)
    active = restrict(cell, panel, names)
    weights, routes = weights_for(stats, policy, active)
    pi = membership(x.mask_kind, policy["level"], depth(x, x.mask))
    mean, field = blend(x, outer, names, weights, pi)
    info = {
        "names": names,
        "weights": weights.tolist(),
        "routes": routes,
        "mass": pi.sum(axis=1).tolist(),
        "probe_failures": failed,
        "anchor": cell["route"],
        "anchor_regions": cell["routes"],
    }
    if stats is not None:
        info.update(
            probe_px=stats.pixels.tolist(),
            probe_total=stats.total,
            deepest=float(stats.maximum),
            checks=len(checks),
        )
    return Prediction(mean, metadata=info), field


def baseline(x, members):
    """S1 uses the production L1 rule with the exact #61 candidate panel."""
    panel = sorted(members)
    dummy = {
        "cell": np.full(len(panel), 1 / len(panel)),
        "route": "uniform",
        "routes": [],
    }
    policy = {"rule": "self", "level": 1, "ridge": RIDGE}
    raw = probes.probe(x, members)
    predictions, failed, _ = probes.run_members(x, members)
    if failed:
        raise ValueError("Member failure in parity gate")
    outer = {n: p.mean for n, p in predictions.items()}
    return predict_from(x, panel, dummy, policy, outer, raw)[0]


def validate(model):
    choice = model["choice"]
    if choice not in (
        {"rule": "self", "level": 3, "ridge": RIDGE},
        {"rule": "both", "level": 3, "ridge": RIDGE},
        {"rule": "both", "level": 3, "ridge": 10 * RIDGE},
    ):
        raise ValueError("Expected a per-image L3 choice")
    if model["panels"].keys() != set(DATASETS) or model["cells"].keys() != set(
        DATASETS
    ):
        raise ValueError("Missing channel")
    for d, panel in model["panels"].items():
        fixed = {"harmonic", "nlm", "wavelet", "fourier" if d == "stem" else "patch"}
        if (
            len(panel) != 5
            or panel != sorted(panel)
            or not fixed.issubset(panel)
            or not set(panel) & {"biharmonic", "gmrf_aniso"}
        ):
            raise ValueError("Invalid channel membership")
        if model["cells"][d].keys() != set(MASKS):
            raise ValueError("Missing mask")
        for cell in model["cells"][d].values():
            w = np.asarray([cell["cell"], *cell["regions"]], dtype=float)
            if (
                w.shape != (4, len(panel))
                or not np.isfinite(w).all()
                or np.any(w < 0)
                or np.any(np.abs(w.sum(axis=1) - 1) > 1e-12)
                or cell["route"] not in ("cell", "fallback_channel")
                or len(cell["routes"]) != 3
                or not set(cell["routes"]) <= {"region", "fallback_cell"}
            ):
                raise ValueError("Invalid anchor weights or routes")


def build(config: dict) -> Reconstructor:
    model = json.loads(Path(config["checkpoint"]).read_text())
    validate(model)
    members = probes.candidates(config["candidates"])
    policy = policy_for(model["choice"], config["variant"])
    memo = None
    if "probe_index" in config and policy["rule"] != "learned":
        memo = probes.Memo(config["probe_index"], config["candidates"])

    def predict(x: Input) -> Prediction:
        names = model["panels"][x.dataset]
        cell = model["cells"][x.dataset][x.mask_kind]
        chosen = {n: members[n] for n in names}
        raw = None
        if policy["rule"] != "learned":
            raw = memo(x) if memo else probes.probe(x, chosen)
        values, failed, _ = probes.run_members(x, chosen)
        means = {n: p.mean for n, p in values.items()}
        result, _ = predict_from(x, names, cell, policy, means, raw)
        result.metadata.update(
            failed=failed,
            candidates={
                n: fixedweight.path_metadata(values[n].metadata)
                for n in result.metadata["names"]
            },
        )
        return result

    return predict
