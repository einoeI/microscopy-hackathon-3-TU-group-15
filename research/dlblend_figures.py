"""Write the result images of #109 for the slides in presentation/, from stored local predictions only.

    cd ~/microscopy-hackathon && python -m research.dlblend_figures

Fixed case rule from #109: rotation 1, replicate 0, smallest image id. PFM amplitude with lakes fills
the slides, STEM with cutoff is written as a second set.
"""

import json
from zipfile import ZIP_DEFLATED, ZipFile

import matplotlib

matplotlib.use("Agg")
import numpy as np
from matplotlib import colormaps, image

from research.dlblend_compare import DATASET, HOME, SEED, SOURCE
from research.dlblend_weights import load_stack, member_caches
from trustfill import data
from trustfill.adapters import make_input
from trustfill.api import Prediction
from trustfill.calibration import Calibrator
from trustfill.metrics import evaluate

FOLD = 1
VARIANT = "je Maske"
LABELS = ("LaMa", "Residual U-Net", "Diffusion", "Classical mix")
CASES = {"main": ("pfm_amplitude", "lakes", "PFM amplitude · lakes"), "second": ("stem", "cutoff", "STEM · cutoff")}
GAP_COLOR = (0.82, 0.86, 0.90, 1.0)
MIN_PIXELS = 768


def save_map(path, values, low, high, colormap):
    """Save one array as a square-pixel image, unknown values in light gray blue.

    Args:
        path: target file.
        values: array of shape (height, width), NaN where nothing is shown.
        low: value of the darkest color.
        high: value of the brightest color.
        colormap: matplotlib colormap name.
    """
    scaled = np.clip((values - low) / ((high - low) or 1.0), 0, 1)
    colors = colormaps[colormap](np.nan_to_num(scaled))
    colors[np.isnan(values)] = GAP_COLOR
    factor = int(np.ceil(MIN_PIXELS / min(values.shape)))
    path.parent.mkdir(parents=True, exist_ok=True)
    image.imsave(path, np.kron(colors, np.ones((factor, factor, 1))))


def main():
    cases = {case.case_id: case for case in data.load(SOURCE, DATASET)[1]}
    weights = json.loads((HOME / "blend/mask-results.json").read_text())["weights"][str(FOLD)][VARIANT]
    shares = {kind: np.array(value)[0, :] for kind, value in weights.items()}
    caches, splits = member_caches(FOLD)
    calibrator = Calibrator("distance")
    wanted = {(dataset, kind) for dataset, kind, _ in CASES.values()}
    for case_id in splits["calibration"]["cases"]:
        case = cases[case_id]
        if case.dataset in {dataset for dataset, _ in wanted}:
            mean = np.einsum("m,mhw->hw", shares[case.mask_kind], load_stack(case_id, caches))
            calibrator.update(make_input(case, {}, SEED), Prediction(mean), case.truth, case.holdout, case.image_id, case.group_id)
    base = HOME / "blend/presentation"
    summary = {"fold": FOLD, "rule": "replicate 0, smallest image id", "cases": {}}
    for name, (dataset, kind, title) in CASES.items():
        case = min((cases[case_id] for case_id in splits["validation"]["cases"]
                    if (cases[case_id].dataset, cases[case_id].mask_kind, cases[case_id].replicate) == (dataset, kind, 0)),
                   key=lambda candidate: candidate.image_id)
        x = make_input(case, {}, SEED)
        stack = load_stack(case.case_id, caches)
        mean = np.where(x.mask, np.einsum("m,mhw->hw", shares[kind], stack), x.image)
        sigma = calibrator.predict(x, Prediction(mean))
        low, high = np.nanpercentile(case.truth, [1, 99])
        prefix = "figures" if name == "main" else f"figures/{name}"
        folder = base / prefix
        unknown = np.isnan(case.truth)
        members = []
        for index, label in enumerate(LABELS):
            file_name = label.lower().replace(" ", "-") + ".png"
            save_map(folder / "result" / file_name, stack[index, :, :], low, high, "viridis")
            members.append({"name": label, "weight": round(float(shares[kind][index]), 3), "src": f"{prefix}/result/{file_name}"})
        for file_name, values in (("input", x.image), ("truth", case.truth), ("mix", mean)):
            save_map(folder / f"result/{file_name}.png", np.where(unknown, np.nan, values) if file_name == "truth" else values, low, high, "viridis")
        shown = np.where(x.mask, sigma, np.nan)
        ratio = np.where(case.holdout, np.abs(mean - case.truth) / np.where(x.mask, sigma, 1), np.nan)
        save_map(folder / "uncertainty/sigma.png", shown, 0, float(np.nanmax(shown)), "magma")
        save_map(folder / "uncertainty/ratio.png", ratio, 0, 3, "magma")
        scores = evaluate(case.truth, case.holdout, mean, sigma)
        errors = {label: evaluate(case.truth, case.holdout, np.where(x.mask, stack[index, :, :], x.image), sigma)["nrmse"]
                  for index, label in enumerate(LABELS)}
        figures = {
            "result": {"title": title, "input": f"{prefix}/result/input.png", "truth": f"{prefix}/result/truth.png",
                       "mix": f"{prefix}/result/mix.png", "members": members},
            "uncertainty": {"sigma": f"{prefix}/uncertainty/sigma.png", "ratio": f"{prefix}/uncertainty/ratio.png"},
        }
        script = "figures.js" if name == "main" else f"figures-{name}.js"
        (base / "figures" / script).write_text(f"window.TRUSTFILL_FIGURES = {json.dumps(figures, ensure_ascii=False, indent=2)};\n", encoding="utf-8")
        summary["cases"][name] = {"case_id": case.case_id, "weights": dict(zip(LABELS, shares[kind].round(4).tolist())),
                                  "nrmse_mix": scores["nrmse"], "crps_mix": scores["crps"], "coverage_90": scores["coverage_90"], "nrmse_members": errors}
    (base / "figures/summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    with ZipFile(HOME / "blend/figures.zip", "w", ZIP_DEFLATED) as archive:
        for path in sorted((base / "figures").rglob("*")):
            if path.is_file():
                archive.write(path, path.relative_to(base))
    print(json.dumps(summary, indent=2))
    print(f"FERTIG {HOME / 'blend/figures.zip'}")


if __name__ == "__main__":
    main()
