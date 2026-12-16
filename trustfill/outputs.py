"""Rebuild reports entirely from stored case metrics. Plotting is separate."""

import csv
import json
import time
from pathlib import Path

import numpy as np

from . import data
from .report import report
from .storage import checksum, digest, read_json, save_json


def _csv(path, rows):
    fields = list(dict.fromkeys(k for row in rows for k in row))
    with path.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


def rerank(run: Path, ranking: Path):
    info = json.loads(read_json(run / "run.json"))
    rows = json.loads(read_json(run / "results.json"))
    ranking_config = json.loads(read_json(ranking))
    sha = digest(ranking_config)
    directory = run / "reports" / f"{time.time_ns()}-{sha[:12]}"
    report(rows, ranking_config, directory)
    save_json(directory / "ranking.json", ranking_config)
    save_json(
        directory / "report.json",
        {
            "ranking_sha256": sha,
            "results_sha256": checksum(run / "results.json"),
            "report_code_sha256": checksum(Path(__file__).with_name("report.py")),
            "version": ranking_config["version"],
            "manifest": info["manifest"],
            "limitations": info["limitations"],
        },
    )
    _csv(
        directory / "cases.csv",
        [{k: v for k, v in r.items() if k != "cutoff"} for r in rows],
    )
    _csv(
        directory / "cutoff_depth.csv",
        [
            dict(method=r["method"], case_id=r["case_id"], **bin_)
            for r in rows
            for bin_ in r.get("cutoff", [])
        ],
    )
    print("Report", directory, flush=True)
    return directory


def plot(run: Path, case_id=None):
    """Render common scales across methods. Error is defined only on H."""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    info = json.loads(read_json(run / "run.json"))
    rows = json.loads(read_json(run / "results.json"))
    manifest, cases = data.load(Path(info["source"]), run.parent / "dataset")
    if manifest != info["manifest"]:
        raise ValueError("plot requires the original dataset manifest")
    by_id = {c.case_id: c for c in cases}
    ok = [r for r in rows if r["status"] == "ok"]
    if case_id is None:
        # Fixed selection by identity only, independent of method scores.
        ids = {}
        for r in sorted(
            ok, key=lambda r: (r["dataset"] != "pfm_amplitude", r["case_id"])
        ):
            ids.setdefault(r["mask_kind"], r["case_id"])
        chosen = [ids[k] for k in ("scan_lines", "cutoff") if k in ids] or list(
            ids.values()
        )[:1]
    else:
        chosen = [case_id]
    for key in chosen:
        matches = [r for r in ok if r["case_id"] == key]
        if not matches:
            raise ValueError(f"no successful prediction for {key}")
        case = by_id[key]
        h = case.holdout
        truth = case.truth
        masked = np.where(h, np.nan, truth)
        lo, hi = np.nanpercentile(truth, [1, 99])
        maps = []
        for row in matches:
            with np.load(row["prediction"], allow_pickle=False) as archive:
                mu = archive["mean"]
                maps.append(
                    (
                        masked,
                        truth,
                        mu,
                        np.where(h, np.abs(mu - truth), np.nan),
                        np.where(np.isnan(masked), archive["std"], np.nan),
                    )
                )
        max_error = max(
            float(np.nanpercentile(m, 99)) for images in maps for m in images[3:]
        )
        fig, axes = plt.subplots(
            len(matches),
            5,
            figsize=(13, 2.4 * len(matches) + 1.2),
            squeeze=False,
            layout="constrained",
        )
        fig.suptitle(
            f"{key}   ·   local {info['config']['mode']}   ·   fold {case.fold + 1}",
            fontsize=15,
        )
        for i, (r, images) in enumerate(zip(matches, maps, strict=True)):
            for j, (ax, image) in enumerate(zip(axes[i], images, strict=True)):
                ax.set_facecolor("#d9dee4")
                ax.set_xticks([])
                ax.set_yticks([])
                if i == 0:
                    ax.set_title(
                        (
                            "Masked input",
                            "Known reference",
                            "Reconstruction",
                            "|Error| on H",
                            "σ on all gaps",
                        )[j]
                    )
                if j == 0:
                    ax.set_ylabel(r["method"])
                im = ax.imshow(
                    image,
                    cmap="viridis" if j < 3 else "inferno",
                    interpolation="nearest",
                    vmin=lo if j < 3 else 0,
                    vmax=hi if j < 3 else max_error,
                )
                if i == len(matches) - 1 and j in (2, 4):
                    fig.colorbar(
                        im,
                        ax=axes[:, 0:3] if j == 2 else axes[:, 3:],
                        orientation="horizontal",
                        shrink=0.78,
                        aspect=40,
                        extend="both" if j == 2 else "max",
                        label="Signal (original units)"
                        if j == 2
                        else "Absolute error / σ (original units)",
                    )
        path = run / "figures" / (key.replace("/", "_") + ".png")
        path.parent.mkdir(exist_ok=True)
        fig.savefig(path, dpi=160)
        plt.close(fig)
        print(path)
