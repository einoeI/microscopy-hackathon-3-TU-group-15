"""Matched diagnostics on H for #40. No functions in this module are used by fit."""

from collections import defaultdict

import numpy as np

from examples import pixel
from research import lookup_report
from research.patch_report import _scores, _summary
from research.pixel_fit import case_weights
from trustfill.storage import atomic

EDGE_METHODS = (
    "pixel",
    "image",
    "harmonic",
    "selector",
    "equal",
    "axes",
    "point",
    "cnn",
)


def edges(case, means, maps):
    """Signed gradient errors, normalized as for NRMSE, on exactly paired edges."""
    truth = case.truth.astype(float)
    known = np.isfinite(truth)
    h = case.holdout
    visible = known & ~h
    span = np.ptp(truth[known]) or 1.0
    winner = maps.argmax(axis=0)
    error = np.stack([(means[k].astype(float) - truth) / span for k in EDGE_METHODS])
    sums, counts = defaultdict(lambda: np.zeros(len(EDGE_METHODS))), defaultdict(int)
    variation = 0.0
    for axis in (0, 1):
        a = (slice(None),) * axis + (slice(None, -1),)
        b = (slice(None),) * axis + (slice(1, None),)
        across = (h[a] & visible[b]) | (visible[a] & h[b])
        inside = h[a] & h[b]
        switch = inside & (winner[a] != winner[b])
        diffs = np.abs(np.diff(error, axis=axis + 1))
        for label, hit in (("seam", across), ("inside", inside), ("switch", switch)):
            sums[label] += diffs[:, hit].sum(axis=1)
            counts[label] += int(hit.sum())
        jumps = np.abs(np.diff(maps, axis=axis + 1))
        variation += 0.5 * float(jumps[:, inside].sum(dtype=float))
    result = {}
    for kind, n in counts.items():
        if n:
            result[kind] = dict(zip(EDGE_METHODS, sums[kind] / n, strict=True), edges=n)
    if counts["inside"]:
        result["inside"]["half_l1"] = variation / counts["inside"]
        result["inside"]["switch_rate"] = counts["switch"] / counts["inside"]
    return result


def edge_summary(rows):
    result = {}
    for kind in ("seam", "inside", "switch"):
        subset = [(c, scores[kind]) for c, scores in rows if kind in scores]
        if subset:
            weights = case_weights([c for c, _ in subset])
            result[kind] = {
                k: float(np.dot(weights, [v[k] for _, v in subset]))
                for k in subset[0][1]
                if k != "edges"
            }
            result[kind].update(
                cases=len(subset), edges=sum(v["edges"] for _, v in subset)
            )
    return result


def paths(case, arrays, metadata, route, kind, pair):
    """Cases in each gate path, plus subregions using each base's own fallback."""
    h = case.holdout
    count = int(h.sum())
    yield f"gate/{route}", count, pair
    yield f"architecture/{kind}", count, pair
    reason = metadata["harmonic"]["fallback_reason"] or "solver_ok"
    yield f"harmonic/{reason}", count, pair
    if case.dataset == "stem":
        yield "fourier/" + (metadata["fourier"]["fallback"] or "lattice"), count, pair
    for member in ("patch", "nlm"):
        back = np.zeros_like(h)
        total = 0
        for label, pixels in lookup_report.pixel_routes(case, member, metadata[member]):
            n = int(pixels.sum())
            if not n:
                continue
            total += n
            if "/fallback/" in label:
                back |= pixels
                if not np.array_equal(
                    arrays[member][0][pixels], arrays["axes"][0][pixels]
                ):
                    raise ValueError(
                        f"{member} fallback differs from axes on {case.case_id}"
                    )
            values = (
                pair
                if n == count
                else _scores(case, pixels, [arrays["pixel"], arrays["axes"]])
            )
            yield "pixels/" + label, n, values
        if total != count:
            raise ValueError(f"Incomplete {member} paths")
        status = (
            "supported"
            if not back.any()
            else "fallback"
            if back.sum() == count
            else "mixed"
        )
        yield f"cases/{member}/{status}", count, pair


def path_summary(groups):
    return {name: _summary(rows, ("pixel", "axes")) for name, rows in groups.items()}


def save_maps(folder, case, mask, maps):
    """Illustrative local copies only. All reductions use the original weights."""
    path = folder / "weights" / f"{case.case_id}.npz"
    with atomic(path) as tmp:
        np.savez_compressed(
            tmp, weights=maps.astype(np.float16), mask=mask, names=pixel.NAMES
        )


def plot_maps(folder, case, x, means, maps):
    import matplotlib.pyplot as plt

    fig, panels = plt.subplots(2, 3, figsize=(10, 6.8), layout="constrained")
    observed = x.image[~x.mask]
    lo, hi = np.percentile(observed, [1, 99])
    for ax, title, gray in (
        (panels[0, 0], "Messwerte", x.image),
        (panels[0, 1], "Mischung", means["pixel"]),
    ):
        ax.imshow(gray, vmin=lo, vmax=hi, cmap="gray", interpolation="nearest")
        ax.set_title(title)
    for i, ax in enumerate(panels.flat[2:]):
        name = pixel.NAMES[i]
        layer = np.where(x.mask, maps[i], np.nan)
        heat = ax.imshow(layer, vmin=0, vmax=1, cmap="viridis", interpolation="nearest")
        ax.set_title(name if name in pixel.names(case.dataset) else f"{name} · inaktiv")
    for ax in panels.flat:
        ax.set_xticks([])
        ax.set_yticks([])
    fig.colorbar(
        heat, ax=panels.ravel().tolist(), label="Gewicht in der Lücke", shrink=0.8
    )
    fig.suptitle(f"{case.dataset} · {case.mask_kind} · Fold {case.fold} · Replikat 0")
    path = folder / "figures" / f"{case.dataset}-{case.mask_kind}.png"
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=135)
    plt.close(fig)
