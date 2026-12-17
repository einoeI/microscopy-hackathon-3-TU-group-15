"""Compare our three deep-learning models, strongweight and fixed or fitted blends on all Full cases.

    cd ~/microscopy-hackathon && python -m research.dlblend_compare

Blend weights are either fixed or fitted per rotation on its calibration images only. Sigma comes
from the team calibration "distance", fitted on the same calibration images. No server contact.
"""

import os

os.environ.setdefault("OMP_NUM_THREADS", "1")
os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")

import json
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile

import numpy as np
from scipy.optimize import minimize

sys.path.insert(0, str(Path.cwd()))

from trustfill import data
from trustfill.adapters import make_input, resolve
from trustfill.api import Prediction
from trustfill.calibration import Calibrator
from trustfill.metrics import evaluate

SEED = 152026
HOME = Path(os.environ.get("BLEND_HOME", Path.home()))
SOURCE = HOME / "microscopy-hackathon/challenge/data"
DATASET = HOME / "microscopy-hackathon/runs/v3/dataset"
TRAINED = {
    "lama": ("microscopy-hackathon-49", "lama_s4000"),
    "unet": ("microscopy-hackathon-43", "resunet_s1000"),
    "diffusion": ("microscopy-hackathon-23", "diffusion_s5000"),
}
MEMBERS = (*TRAINED, "strongweight")
FIXED = {
    "lama": (1, 0, 0, 0),
    "unet": (0, 1, 0, 0),
    "diffusion": (0, 0, 1, 0),
    "strongweight": (0, 0, 0, 1),
    "DL gleich": (1 / 3, 1 / 3, 1 / 3, 0),
    "DL + strong 50/50": (1 / 6, 1 / 6, 1 / 6, 1 / 2),
}
FITTED = {"DL gelernt": (0, 1, 2), "DL + strong gelernt": (0, 1, 2, 3)}


def strongweight_mean(case):
    """Compute and store one training-free strongweight prediction.

    Args:
        case: offline case.

    Returns:
        None, or the error text.
    """
    path = HOME / f"blend/strongweight/{case.case_id}.npy"
    if path.exists():
        return None
    method = json.loads(Path("configs/strongweight.json").read_text())["methods"]["strongweight"]
    try:
        if "predict" not in strongweight_mean.__dict__:
            strongweight_mean.predict = resolve(method["factory"])(dict(method["params"]))
        x = make_input(case, method["params"], SEED)
        mean = np.where(x.mask, strongweight_mean.predict(x).mean, x.image).astype(np.float32)
        path.parent.mkdir(parents=True, exist_ok=True)
        temporary = path.with_suffix(f".{os.getpid()}.tmp.npy")
        np.save(temporary, mean)
        temporary.replace(path)
    except Exception as error:
        return f"{case.case_id}: {type(error).__name__}: {error}"
    return None


def cell_average(records):
    """Average replicates, then images, then the 30 cells equally.

    Args:
        records: tuples (dataset, mask kind, image id, value).

    Returns:
        Mean as float.
    """
    images = defaultdict(list)
    for dataset, kind, image, value in records:
        images[dataset, kind, image].append(value)
    cells = defaultdict(list)
    for (dataset, kind, _), values in images.items():
        cells[dataset, kind].append(np.mean(values))
    return float(np.mean([np.mean(values) for values in cells.values()]))


def fit_weights(cases, grams, active):
    """Simplex weights that minimize the cell-averaged NRMSE.

    Args:
        cases: calibration cases.
        grams: normalized error products, shape (n_cases, n_members, n_members).
        active: member indices that may receive weight.

    Returns:
        Weights, shape (n_members,).
    """
    per_image = defaultdict(int)
    images = defaultdict(set)
    for case in cases:
        per_image[case.dataset, case.mask_kind, case.image_id] += 1
        images[case.dataset, case.mask_kind].add(case.image_id)
    importance = np.array([
        1 / (len(images) * len(images[case.dataset, case.mask_kind]) * per_image[case.dataset, case.mask_kind, case.image_id])
        for case in cases
    ])
    selected = np.array(active)
    reduced = grams[:, selected[:, None], selected[None, :]]

    def objective(weights):
        return float(importance @ np.sqrt(np.maximum(np.einsum("i,nij,j->n", weights, reduced, weights), 0)))

    start = np.full(len(selected), 1 / len(selected))
    result = minimize(objective, start, method="SLSQP", bounds=[(0, 1)] * len(selected),
                      constraints={"type": "eq", "fun": lambda weights: weights.sum() - 1})
    chosen = result.x if result.success and result.fun <= objective(start) else start
    weights = np.zeros(len(MEMBERS))
    weights[selected] = np.clip(chosen, 0, None) / np.clip(chosen, 0, None).sum()
    return weights


def run_fold(fold):
    """Evaluate all blends on one rotation.

    Args:
        fold: zero-based rotation.

    Returns:
        (rows, fitted weights, fold).
    """
    cases = {case.case_id: case for case in data.load(SOURCE, DATASET)[1]}
    caches = {}
    for member, (folder, method) in TRAINED.items():
        runs = [path for path in (HOME / folder / "runs/v3").glob(f"full-*/{method}/{fold}/training.json")]
        newest = max(runs, key=lambda path: path.stat().st_mtime)
        checkpoint = json.loads(newest.read_text())["sha256"]
        caches[member] = next((HOME / folder / "runs/v3/cache").glob(f"*/{checkpoint}"))
        splits = json.loads((newest.parents[2] / "splits.json").read_text())[str(fold)]

    def load(role):
        ids = splits[role]["cases"]
        means, grams = [], []
        for case_id in ids:
            case = cases[case_id]
            stack = [np.load(caches[member] / f"{case_id}.npz")["mean"] for member in TRAINED]
            stack.append(np.load(HOME / f"blend/strongweight/{case_id}.npy"))
            stack = np.stack(stack).astype(np.float32)
            known = case.truth[~np.isnan(case.truth)]
            errors = (stack[:, case.holdout].astype(np.float64) - case.truth[case.holdout]) / (float(np.ptp(known)) or 1.0)
            grams.append(errors @ errors.T / errors.shape[1])
            means.append(stack)
        return [cases[case_id] for case_id in ids], means, np.stack(grams)

    calibration_cases, calibration_means, calibration_grams = load("calibration")
    validation_cases, validation_means, _ = load("validation")
    blends = {name: np.array(weights, dtype=float) for name, weights in FIXED.items()}
    blends.update({name: fit_weights(calibration_cases, calibration_grams, active) for name, active in FITTED.items()})
    rows = []
    for name, weights in blends.items():
        calibrator = Calibrator("distance")
        for case, stack in zip(calibration_cases, calibration_means):
            mean = np.einsum("m,mij->ij", weights, stack)
            calibrator.update(make_input(case, {}, SEED), Prediction(mean), case.truth, case.holdout, case.image_id, case.group_id)
        for case, stack in zip(validation_cases, validation_means):
            x = make_input(case, {}, SEED)
            prediction = Prediction(np.einsum("m,mij->ij", weights, stack))
            metrics = evaluate(case.truth, case.holdout, prediction.mean, calibrator.predict(x, prediction))
            rows.append({"blend": name, "fold": fold, "dataset": case.dataset, "mask_kind": case.mask_kind, "image_id": case.image_id,
                         "case_id": case.case_id, **{key: metrics[key] for key in ("nrmse", "crps", "ssim", "coverage_90")}})
    return rows, {name: blends[name].round(3).tolist() for name in FITTED}, fold


def collect_details():
    """Print runtimes and model sizes for the issues and pack the night configs.

    Returns:
        None.
    """
    print(f"{'pro Rotation':18}{'Training min':>13}{'Vorhersage s/Fall':>19}{'model.pt MB':>13}")
    with ZipFile(HOME / "blend/night-configs.zip", "w", ZIP_DEFLATED) as archive:
        for folder, method in TRAINED.values():
            for config in sorted((HOME / folder / "runs").glob("night-*.json")):
                archive.write(config, f"{folder}/{config.name}")
            run = max((HOME / folder / "runs/v3").glob("full-*/results.json"), key=lambda path: path.stat().st_mtime).parent
            seconds = [json.loads(path.read_text())["seconds"] for path in (run / method).glob("*/training.json")]
            sizes = [path.stat().st_size / 1e6 for path in (run / method).glob("*/model.pt")]
            inference = [row["inference_s"] for row in json.loads((run / "results.json").read_text()) if row["method"] == method]
            print(f"{method:18}{np.mean(seconds) / 60:13.1f}{np.mean(inference):19.3f}{np.mean(sizes):13.0f}  {run.name}")


def main():
    workers = int(os.environ.get("BLEND_WORKERS", "12"))
    (HOME / "blend/strongweight").mkdir(parents=True, exist_ok=True)
    collect_details()
    cases = data.load(SOURCE, DATASET)[1]
    print(f"{len(cases)} Fälle, strongweight mit {workers} Prozessen", flush=True)
    errors = []
    with ProcessPoolExecutor(workers) as pool:
        for index, error in enumerate(pool.map(strongweight_mean, cases, chunksize=4), 1):
            if error:
                errors.append(error)
            if index % 500 == 0:
                print(f"strongweight {index}/{len(cases)}", flush=True)
    if errors:
        raise SystemExit(f"{len(errors)} Fehler bei strongweight, erster: {errors[0]}")
    rows, weights = [], {}
    with ProcessPoolExecutor(5) as pool:
        for fold_rows, fold_weights, fold in pool.map(run_fold, range(5)):
            rows.extend(fold_rows)
            weights[fold] = fold_weights
            print(f"Rotation {fold} fertig", flush=True)
    (HOME / "blend/results.json").write_text(json.dumps({"members": MEMBERS, "weights": weights, "rows": rows}))

    def average(name, key, **conditions):
        return cell_average([
            (row["dataset"], row["mask_kind"], row["image_id"], row[key]) for row in rows
            if row["blend"] == name and row[key] is not None and all(row[field] == value for field, value in conditions.items())
        ])

    names = [*FIXED, *FITTED]
    print(f"\n{'Full, distance':22}{'NRMSE':>9}{'CRPS':>9}{'SSIM':>8}{'cov90':>8}")
    for name in names:
        print(f"{name:22}{average(name, 'nrmse'):9.5f}{average(name, 'crps'):9.5f}{average(name, 'ssim'):8.4f}{average(name, 'coverage_90'):8.4f}")
    for field in ("mask_kind", "dataset", "fold"):
        values = list(dict.fromkeys(row[field] for row in rows))
        print(f"\n{'NRMSE':22}" + "".join(f"{str(value)[:13]:>15}" for value in values))
        for name in names:
            print(f"{name:22}" + "".join(f"{average(name, 'nrmse', **{field: value}):15.5f}" for value in values))
    print(f"\nGelernte Gewichte {MEMBERS}")
    for fold, fold_weights in weights.items():
        print(fold, fold_weights)
    print("FERTIG")


if __name__ == "__main__":
    main()
