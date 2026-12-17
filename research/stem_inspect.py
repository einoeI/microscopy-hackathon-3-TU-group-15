"""Visual diagnostics from local STEM arrays. Same display scale within each case."""

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
from scipy.ndimage import gaussian_filter

from research.stem_raw import SEED, cases_at, loadraw, make_input
from trustfill.storage import save_json


def sheets(cases, root):
    tiles = {c.image_id: c.truth for c in cases}
    for clean in (False, True):
        fig, axs = plt.subplots(4, 5, figsize=(14, 11.4), layout="constrained")
        cm = plt.get_cmap("gray").copy()
        cm.set_bad("#6f939c")
        for ax, (tile, t) in zip(axs.ravel(), sorted(tiles.items()), strict=False):
            visible = np.isfinite(t)
            v = np.where(visible, t, 0).astype(float)
            if clean:
                v -= gaussian_filter(v, 6) / np.maximum(
                    gaussian_filter(visible.astype(float), 6), 1e-8
                )
            lo, hi = np.percentile(v[visible], [1, 99])
            ax.imshow(
                np.where(visible, v, np.nan),
                cmap=cm,
                vmin=lo,
                vmax=hi,
                interpolation="nearest",
            )
            ax.set_title(tile[-4:], loc="left", fontsize=13)
            ax.axis("off")
        axs[-1, -1].axis("off")
        axs[-1, -1].text(
            0.03,
            0.54,
            ("Rest nach Abzug\ndes Hintergrunds" if clean else "Messwerte")
            + "\n\n1.–99. Perzentil je Kachel\nBlaugrau = unbekannt",
            va="center",
            fontsize=12,
        )
        fig.savefig(root / ("tiles-residual.png" if clean else "tiles.png"), dpi=102)
        plt.close(fig)
    ids = [
        ("0000", "scan_lines", 3),
        ("0008", "cutoff", 2),
        ("0018", "cutoff", 2),
        ("0005", "lakes", 1),
        ("0012", "cutoff", 2),
    ]
    fig, axs = plt.subplots(len(ids), 6, figsize=(15, 12.7), layout="constrained")
    key = {}
    rng = np.random.default_rng(90731)
    for row, (tile, kind, rep) in zip(axs, ids, strict=True):
        c = next(
            c
            for c in cases
            if c.image_id == "stem_" + tile
            and c.mask_kind == kind
            and c.replicate == rep
        )
        x = make_input(c, {}, SEED)
        means, _ = loadraw(root, c, x)
        order = rng.permutation(
            ["regionprobe", "harmonic", "fourier", "grad_hard", "gmrf_aniso"]
        ).tolist()
        key[c.case_id] = order
        lo, hi = np.nanpercentile(c.truth, [0.25, 99.75])
        for j, (ax, a) in enumerate(
            zip(row, [c.truth] + [means[n] for n in order], strict=True)
        ):
            ax.imshow(
                np.where(np.isfinite(c.truth), a, np.nan),
                cmap=cm,
                vmin=lo,
                vmax=hi,
                interpolation="nearest",
            )
            ax.contour(
                c.holdout.astype(float),
                levels=[0.5],
                colors=["#dd9365"],
                linewidths=0.19,
                alpha=0.60,
            )
            ax.axis("off")
            ax.set_title(
                f"{tile} · {kind} · {rep}" if not j else "ABCDE"[j - 1],
                loc="left",
                fontsize=11,
            )
    fig.savefig(root / "blind.png", dpi=100)
    save_json(root / "order.json", key)
    plt.close(fig)


if __name__ == "__main__":
    sheets(cases_at(Path(sys.argv[1])), Path(sys.argv[2]))
