"""Lehrbeispiel mit dem separat bezogenen S2-Kern. Siehe Vault/Reddy-Kalinin.md."""
import argparse
from pathlib import Path
import sys

import matplotlib.pyplot as plt
import numpy as np


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("repo", type=Path, help="Lokaler Checkout von spm-reconstruction")
    args = parser.parse_args()
    sys.path.insert(0, str(args.repo.resolve() / "spm_reconstruct"))
    import _base as core

    k = np.arange(64)
    truth = 0.5 + 0.25 * np.sin((k - 20) / 8)
    a = core.make_A_s2()
    fig, axes = plt.subplots(1, 2, figsize=(10, 4), sharey=True, layout="constrained")
    for ax, stop, title in zip(axes, (44, 64), ("Innere Lücke", "Scanabbruch")):
        gap = (k >= 32) & (k < stop)
        obs = np.where(gap, 0., truth)[:, None]
        quality = np.where(gap, 1e-6, 1.)[:, None]
        xf, pf, xp, pp, _ = core.kalman_forward(
            obs, quality, a, core.make_C(2), core.make_Q_s2(core.DEFAULTS_S2),
            np.array([[0.05**2]]), core.make_P0_s2(), 25, 0.95)
        xs, ps, _ = core.kalman_backward(xf, pf, xp, pp, a)
        f, s = xf[:, 0, 0], xs[:, 0, 0]
        std = np.sqrt(ps[:, 0, 0, 0])
        assert np.isfinite(std).all()
        print(title, "Zeile 38, Vorhersage / RTS / sigma / Referenz:",
              *(round(float(arr[38]), 5) for arr in (f, s, std, truth)))
        ax.axvspan(31.5, stop - 0.5, color="#eaeff5")
        ax.plot(k, truth, "--", color="#3a414c", label="Wahrer Verlauf")
        ax.scatter(k[~gap], truth[~gap], s=12, color="#3a414c", label="Messwerte")
        ax.plot(k[gap], f[gap], color="#b84c09", lw=2, label="Vorwärtsfilter")
        ax.plot(k[gap], s[gap], ":", color="#006b82", lw=3, label="RTS")
        ax.set(title=title, xlabel="Scanzeile (ab 0)", xlim=(15, 64), ylim=(0, 1.48))
        ax.spines[["top", "right"]].set_visible(False)
    axes[0].set_ylabel("Normierter Wert")
    axes[0].legend(loc="lower left", fontsize=9, frameon=False)
    fig.savefig(Path(__file__).parent / "Vault" / "RTS.png", dpi=150)


if __name__ == "__main__":
    main()
