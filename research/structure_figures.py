"""Local-only measured and reconstructed profiles from the fixed #30 illustrations."""

import argparse
from pathlib import Path

import numpy as np
from matplotlib import colormaps, rc_context
from matplotlib.figure import Figure
from numpy.lib.stride_tricks import sliding_window_view

from research import strongweight_oof as bank
from research.lookup_oof import dataset, mean_hash, read
from research.structure_metrics import _profiles
from research.structure_report import records

INK, BLUE, ORANGE = "#162f42", "#007878", "#c34912"
TITLES = {
    "wall": "PFM  /  Transverse wall profile",
    "rms": "Surface height  /  RMS roughness",
    "high": "Surface height  /  High-frequency power",
    "depth": "Scan cutoff  /  Horizontal differences from row 33",
    "peak": "STEM  /  Peak positions",
}


def section(key, case, pair, folder):
    """Choose a supported line for display only. Metrics always use the whole case."""
    h = case.holdout
    if key in ("wall", "peak"):
        data = read(folder / "details" / (case.case_id + ".json"))
        if key == "wall":
            a, b = [np.array(data[m]["failed"]) for m in pair]
            # First discordant reference site in the fixed contrast ordering.
            index = np.argmax(a & ~b)
            return np.array(data["coords"][index]), "Normal offset (px)"
        i = np.argmax(data[pair[0]]["lost"])
        y, x = np.rint(data["reference"][i]).astype(int)
        return np.column_stack((np.full(5, y), np.arange(x - 2, x + 3))), "Column (px)"
    if key == "high":
        complete = sliding_window_view(h, (16, 16))[::8, ::8].all(axis=(-1, -2))
        y, x = 8 * np.argwhere(complete)[0]
        return np.column_stack((np.full(16, y + 8), x + np.arange(16))), "Column (px)"
    # Longest continuous horizontal trace, breaking ties towards the bottom.
    valid = h.copy()
    if key == "depth":
        valid[: np.flatnonzero(h.any(axis=1))[0] + 32] = False
    edges = np.diff(np.pad(valid.astype(int), ((0, 0), (1, 1))), axis=1)
    y, start = np.nonzero(edges == 1)
    end = np.nonzero(edges == -1)[1]
    j = len(y) - 1 - np.argmax((end - start)[::-1])
    x = np.arange(start[j], end[j])
    return np.column_stack((np.full(len(x), y[j]), x)), "Column (px)"


def label(key, values):
    if key == "wall":
        return f"Failed profiles {values['loss']:.1%}"
    if key == "peak":
        return f"Peak F1 {1 - values['loss']:.3f}"
    if key == "depth":
        return f"Gradient RMS ratio {values['ratio_33']:.3f}"
    return f"{'RMS' if key == 'rms' else 'Power'} ratio {values['ratio']:.3f}"


def draw(key, sample, case, row, means, folder):
    a, b = sample["pair"]
    points, xlabel = section(key, case, (a, b), folder)
    h = case.holdout
    if not np.all(_profiles(h.astype(float), points) >= 1 - 1e-12):
        raise ValueError(f"Display profile leaves H: {case.case_id}")
    i, j = points.T
    size = int(max(24, np.ptp(j) + 10, np.ptp(i) + 10)) if key == "wall" else 44
    y0, x0 = np.clip(
        np.rint([i.mean(), j.mean()]).astype(int) - size // 2,
        0,
        np.maximum(np.array(h.shape) - size, 0),
    )
    y1, x1 = min(y0 + size, h.shape[0]), min(x0 + size, h.shape[1])
    if key in ("depth", "rms"):
        # Keep the observed scan geometry when showing the whole cutoff.
        y0, y1 = np.flatnonzero(h.any(axis=1))[[0, -1]] + [0, 1]
        x0, x1 = 0, h.shape[1]
    span = row.scores[a]["data_range"]
    baseline = np.median(case.truth[h])
    maps = {"Measured": case.truth, b: means[b], a: means[a]}
    colors = {"Measured": INK, b: BLUE, a: ORANGE}
    signals = {m: (z.astype(float) - baseline) * 100 / span for m, z in maps.items()}
    crop = np.s_[y0:y1, x0:x1]
    lo, hi = np.percentile(signals["Measured"][crop][h[crop]], (1, 99))
    cmap = colormaps["viridis"].with_extremes(bad="#e4e9ec")
    fig = Figure(figsize=(13, 7.7), facecolor="white")
    fig.text(0.055, 0.94, TITLES[key], fontsize=21, weight="bold", color=INK)
    note = (
        "NRMSE win with higher structural loss"
        if sample["conflict"]
        else "Descriptive example"
    )
    if np.array_equal(means[a][h], means[b][h]):
        note += "   ·   Identical reconstructed values"
    thin = (x1 - x0) > 4 * (y1 - y0)
    if thin:
        note += "   ·   Centre detail below each strip"
    fig.text(
        0.055,
        0.896,
        f"{case.case_id}    ·    Fold {case.fold}    ·    {note}",
        color=INK,
    )
    lines = {}
    for k, (name, image) in enumerate(signals.items()):
        left = 0.055 + k * 0.302
        ax = fig.add_axes(
            (left, 0.715, 0.269, 0.08) if thin else (left, 0.49, 0.269, 0.30)
        )
        masked = np.ma.masked_where(~h, image)
        art = ax.imshow(masked, cmap=cmap, vmin=lo, vmax=hi, interpolation="nearest")
        ax.set_xlim(x0 - 0.5, x1 - 0.5)
        ax.set_ylim(y1 - 0.5, y0 - 0.5)
        ax.set_axis_off()
        ax.plot(j, i, color="black", lw=2.8)
        ax.plot(j, i, color="white", lw=1.3)
        if thin:
            inset = fig.add_axes((left, 0.49, 0.269, 0.20))
            inset.imshow(masked, cmap=cmap, vmin=lo, vmax=hi, interpolation="nearest")
            center, radius = (x0 + x1) // 2, y1 - y0
            inset.set_xlim(center - radius - 0.5, center + radius - 0.5)
            inset.set_ylim(y1 - 0.5, y0 - 0.5)
            inset.set_axis_off()
            for edge in (center - radius - 0.5, center + radius - 0.5):
                ax.axvline(edge, color="white", lw=1.1, ls=":")
        lines[name] = _profiles(np.where(h, image, 0), points)
        if name == "Measured":
            desc = "Held-out measurements"
        else:
            score = row.scores[name]
            desc = f"NRMSE {score['nrmse']:.5f}   ·   " + label(
                key, row.diagnostics[key]["values"][name]
            )
        fig.text(
            left + 0.134,
            0.847,
            name,
            ha="center",
            color=colors[name],
            fontsize=14,
            weight="bold",
        )
        fig.text(left + 0.134, 0.814, desc, ha="center", fontsize=9.7)
    fig.colorbar(art, cax=fig.add_axes((0.947, 0.52, 0.009, 0.24))).ax.tick_params(
        labelsize=8
    )
    profile = fig.add_axes((0.07, 0.155, 0.401, 0.227))
    error = fig.add_axes((0.565, 0.155, 0.401, 0.227))
    axis = np.arange(-6, 7) if key == "wall" else j
    for name, line in lines.items():
        style = {
            "color": colors[name],
            "lw": 1.8,
            "ls": "--" if name == a else "-",
            "label": name,
            "marker": "." if len(line) < 30 else None,
        }
        profile.plot(axis, line, **style)
        if name != "Measured":
            error.plot(axis, line - lines["Measured"], **style)
            bound = 1.645 * row.scores[name]["sigma"] * 100 / span
            error.axhspan(-bound, bound, alpha=0.11, color=colors[name])
    error.axhline(0, color=INK, lw=0.7)
    for ax, title in (
        (
            profile,
            (
                "Transverse profile"
                if key == "wall"
                else f"Signal along row {int(i[0])}"
            ),
        ),
        (error, "Reconstruction minus measurement"),
    ):
        ax.set_title(title, fontsize=12, weight="bold", color=INK, loc="left")
        ax.set_xlabel(xlabel)
        ax.set_ylabel("% of image range")
        ax.grid(axis="y", alpha=0.24)
        ax.spines[["right", "top"]].set_visible(False)
        ax.margins(x=0.01)
    fig.legend(
        *profile.get_legend_handles_labels(),
        loc="center",
        ncol=3,
        frameon=False,
        bbox_to_anchor=(0.5, 0.454),
        handlelength=3,
    )
    fig.text(
        0.055,
        0.043,
        "Grey marks points outside H. Signals are relative to the H median. "
        "Shading shows ±1.645 σ for individual pixels. Case metrics use all eligible sites.",
        color=INK,
        fontsize=10,
    )
    fig.savefig(folder / "figures" / f"{key}.png", dpi=150)


def peak_stability(rows, folder):
    """Show why the frozen reference checks do or do not allow a STEM estimate."""
    peaks = [c.diagnostics["peak"] for c in rows if c.dataset == "stem"]
    supported = [p for p in peaks if p.get("excluded") not in {"flat", "no_7x7"}]
    enough = [p for p in supported if p["n"] >= 5]
    accepted = [p for p in enough if "values" in p]
    fig = Figure(figsize=(11, 4.7), facecolor="white")
    fig.text(
        0.055,
        0.89,
        "STEM  /  Can we locate the same peaks twice?",
        fontsize=19,
        weight="bold",
        color=INK,
    )
    fig.text(
        0.055,
        0.805,
        "Reference measurements on H only    ·    19 tiles from two source frames    ·    0.7 and 1.0 px Gaussian scales",
        color=INK,
    )
    panel = fig.add_axes((0.24, 0.215, 0.217, 0.46))
    totals = [len(t) for t in (peaks, supported, enough, accepted)]
    bars = panel.barh(range(4), totals, color=[INK, BLUE, BLUE, ORANGE], height=0.56)
    panel.set_yticks(
        range(4),
        ("All STEM cases", "Full 7 × 7 support", "≥ 5 stable peaks", "Also F1 ≥ 0.75"),
    )
    panel.set_xlim(0, max(totals) * 1.21)
    panel.invert_yaxis()
    panel.spines[:].set_visible(False)
    panel.set_xticks([])
    panel.tick_params(length=0, pad=10)
    panel.bar_label(bars, padding=4, color=INK, weight="bold")
    scatter = fig.add_axes((0.575, 0.23, 0.36, 0.46))
    scatter.scatter(
        [p["n"] for p in enough],
        [p["scale_f1"] for p in enough],
        s=20,
        color=BLUE,
        alpha=0.76,
        linewidths=0,
    )
    scatter.axhline(0.75, color=ORANGE, ls="--", lw=1.5)
    scatter.set(
        xlabel="Stable reference peaks per case", ylabel="Cross-scale F1", ylim=(0, 1)
    )
    scatter.spines[["right", "top"]].set_visible(False)
    scatter.text(
        0.97, 0.79, "Required F1", color=ORANGE, ha="right", transform=scatter.transAxes
    )
    fig.text(
        0.055,
        0.05,
        "Only cases passing both reference checks contribute to estimates of peak loss, extra detections or location error.",
        color=INK,
    )
    fig.savefig(folder / "figures" / "stem-stability.png", dpi=150)


def plot(source, root, store, wavelet):
    folder = root / "structure"
    (folder / "figures").mkdir(exist_ok=True)
    spec = read(folder / "sources.json")["methods"]
    sources = [
        store,
        wavelet,
        store / bank.SOURCES / "lookup",
        store / bank.SOURCES / "harmonic",
    ]
    cases = {c.case_id: c for c in dataset(source, root)}
    info = {r.case_id: r for r in records(folder)}
    peak_stability(info.values(), folder)
    for key, sample in read(folder / "summary.json")["examples"].items():
        cid = sample["case_id"]
        case, row = cases[cid], info[cid]
        means = {}
        for m in sample["pair"]:
            path = Path(spec[m]["run"]) / m / str(case.fold) / (cid + ".npz")
            (file,) = {(s / path).resolve() for s in sources if (s / path).is_file()}
            with np.load(file, allow_pickle=False) as archive:
                means[m] = archive["mean"]
            if mean_hash(means[m]) != row.scores[m]["sha256"]:
                raise ValueError(
                    f"Illustration no longer matches the measured mean: {cid}"
                )
        with rc_context({"font.family": "DejaVu Sans", "font.size": 10}):
            draw(key, sample, case, row, means, folder)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for arg in ("source", "root", "store", "wavelet"):
        parser.add_argument("--" + arg, required=True, type=Path)
    plot(**vars(parser.parse_args()))
