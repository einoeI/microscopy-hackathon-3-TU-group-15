"""Blend LaMa, U-Net, diffusion and strongweight with weights per mask kind and per depth in the gap.

    cd ~/microscopy-hackathon && python -m research.dlblend_weights

Needs the files of research.dlblend_compare. All weights are fitted on the calibration images of each rotation
and judged on its validation images. Ridge and depth centres are fixed in advance. No server contact.
"""

import json
from concurrent.futures import ProcessPoolExecutor

import numpy as np
from scipy.ndimage import distance_transform_edt
from scipy.optimize import minimize

from research.dlblend_compare import DATASET, HOME, MEMBERS, SEED, SOURCE, TRAINED, cell_average
from trustfill import data
from trustfill.adapters import make_input
from trustfill.api import DATASETS, MASKS, Prediction
from trustfill.calibration import Calibrator
from trustfill.metrics import evaluate

RIDGE = 0.02
REGIONS = 3
DEPTH_CENTRES = (1, 4, 12)
CUTOFF_CENTRES = (4, 16, 48)
VARIANTS = ("global", "je Maske", "je Maske + Tiefe")


def depth_membership(mask, mask_kind):
    """Soft membership of every pixel in the near, middle and deep region.

    Args:
        mask: True where the value is missing, shape (height, width).
        mask_kind: one of the six mask kinds.

    Returns:
        Memberships that sum to one, shape (REGIONS, height, width).
    """
    centres = np.log1p(CUTOFF_CENTRES if mask_kind == "cutoff" else DEPTH_CENTRES)
    depth = np.log1p(distance_transform_edt(mask))
    return np.stack([np.interp(depth, centres, np.eye(REGIONS)[region, :]) for region in range(REGIONS)])


def fit(cases, grams, anchor, regional):
    """Simplex weights per region that minimize cell-averaged NRMSE plus a ridge to the anchor.

    Args:
        cases: calibration cases used for this fit.
        grams: error products, shape (n_cases, REGIONS * n_members, REGIONS * n_members).
        anchor: starting weights, shape (REGIONS, n_members).
        regional: separate weights per region if True, else shared.

    Returns:
        Weights, shape (REGIONS, n_members).
    """
    members = anchor.shape[1]
    replicates, images = {}, {}
    for case in cases:
        key = (case.dataset, case.mask_kind)
        replicates[(*key, case.image_id)] = replicates.get((*key, case.image_id), 0) + 1
        images.setdefault(key, set()).add(case.image_id)
    importance = np.array([
        1 / (len(images) * len(images[case.dataset, case.mask_kind]) * replicates[case.dataset, case.mask_kind, case.image_id])
        for case in cases
    ])
    rows = REGIONS if regional else 1
    if not regional:
        grams = grams.reshape(len(cases), REGIONS, members, REGIONS, members).sum(axis=(1, 3))
    start = anchor[:rows, :].ravel()

    def nrmse(weights):
        return float(importance @ np.sqrt(np.maximum(np.einsum("i,nij,j->n", weights, grams, weights), 0)))

    reference = nrmse(start)

    def objective(weights):
        return nrmse(weights) / reference + RIDGE * float(np.sum((weights - start) ** 2)) / rows

    constraints = [
        {"type": "eq", "fun": lambda weights, row=row: weights[row * members:(row + 1) * members].sum() - 1} for row in range(rows)
    ]
    result = minimize(objective, start, method="SLSQP", bounds=[(0, 1)] * len(start), constraints=constraints, options={"maxiter": 300})
    chosen = result.x if result.success and result.fun <= objective(start) else start
    weights = np.clip(chosen.reshape(rows, members), 0, None)
    weights = weights / weights.sum(axis=1, keepdims=True)
    return weights if regional else np.repeat(weights, REGIONS, axis=0)


def fit_variants(cases, grams):
    """Fit the global, mask and depth weights in this order.

    Args:
        cases: calibration cases.
        grams: error products, shape (n_cases, REGIONS * n_members, REGIONS * n_members).

    Returns:
        Weights by variant and mask kind, each of shape (REGIONS, n_members).
    """
    equal = np.full((REGIONS, len(MEMBERS)), 1 / len(MEMBERS))
    overall = fit(cases, grams, equal, regional=False)
    weights = {variant: {} for variant in VARIANTS}
    for mask_kind in MASKS:
        selected = [index for index, case in enumerate(cases) if case.mask_kind == mask_kind]
        subset = [cases[index] for index in selected]
        weights["global"][mask_kind] = overall
        weights["je Maske"][mask_kind] = fit(subset, grams[selected, :, :], overall, regional=False)
        weights["je Maske + Tiefe"][mask_kind] = fit(subset, grams[selected, :, :], weights["je Maske"][mask_kind], regional=True)
    return weights


def error_products(stack, case, membership):
    """Normalized products of the member errors, split by depth region.

    Args:
        stack: member predictions, shape (n_members, height, width).
        case: offline case with truth and holdout.
        membership: soft regions, shape (REGIONS, height, width).

    Returns:
        Matrix of shape (REGIONS * n_members, REGIONS * n_members).
    """
    known = case.truth[~np.isnan(case.truth)]
    errors = (stack[:, case.holdout].astype(np.float64) - case.truth[case.holdout]) / (float(np.ptp(known)) or 1.0)
    split = (membership[:, None, case.holdout] * errors[None, :, :]).reshape(-1, errors.shape[1])
    return split @ split.T / errors.shape[1]


def member_caches(fold):
    """Locate the stored raw predictions of the three networks for one rotation.

    Args:
        fold: zero-based rotation.

    Returns:
        (cache folder by member, splits of this rotation).
    """
    caches = {}
    for member, (folder, method) in TRAINED.items():
        newest = max((HOME / folder / "runs/v3").glob(f"full-*/{method}/{fold}/training.json"), key=lambda path: path.stat().st_mtime)
        checkpoint = json.loads(newest.read_text())["sha256"]
        caches[member] = next((HOME / folder / "runs/v3/cache").glob(f"*/{checkpoint}"))
        splits = json.loads((newest.parents[2] / "splits.json").read_text())[str(fold)]
    return caches, splits


def load_stack(case_id, caches):
    """Read the four member predictions of one case.

    Args:
        case_id: offline case id.
        caches: folder by network, see member_caches.

    Returns:
        Array of shape (n_members, height, width).
    """
    stack = [np.load(caches[member] / f"{case_id}.npz")["mean"] for member in TRAINED]
    stack.append(np.load(HOME / f"blend/strongweight/{case_id}.npy"))
    return np.stack(stack).astype(np.float32)


def run_fold(fold):
    """Fit and evaluate all variants on one rotation.

    Args:
        fold: zero-based rotation.

    Returns:
        (rows, weights, fold).
    """
    cases = {case.case_id: case for case in data.load(SOURCE, DATASET)[1]}
    caches, splits = member_caches(fold)
    calibration, means, memberships, grams = [], [], [], []
    for case_id in splits["calibration"]["cases"]:
        case = cases[case_id]
        stack = load_stack(case_id, caches)
        membership = depth_membership(np.isnan(case.truth) | case.holdout, case.mask_kind).astype(np.float32)
        calibration.append(case)
        means.append(stack)
        memberships.append(membership)
        grams.append(error_products(stack, case, membership))
    weights = fit_variants(calibration, np.stack(grams))
    calibrators = {variant: Calibrator("distance") for variant in VARIANTS}
    for case, stack, membership in zip(calibration, means, memberships):
        x = make_input(case, {}, SEED)
        for variant in VARIANTS:
            mean = np.einsum("rhw,rm,mhw->hw", membership, weights[variant][case.mask_kind], stack, optimize=True)
            calibrators[variant].update(x, Prediction(mean), case.truth, case.holdout, case.image_id, case.group_id)
    rows = []
    for case_id in splits["validation"]["cases"]:
        case = cases[case_id]
        stack = load_stack(case_id, caches)
        x = make_input(case, {}, SEED)
        membership = depth_membership(x.mask, case.mask_kind)
        for variant in VARIANTS:
            prediction = Prediction(np.einsum("rhw,rm,mhw->hw", membership, weights[variant][case.mask_kind], stack, optimize=True))
            metrics = evaluate(case.truth, case.holdout, prediction.mean, calibrators[variant].predict(x, prediction))
            rows.append({"blend": variant, "fold": fold, "dataset": case.dataset, "mask_kind": case.mask_kind, "image_id": case.image_id,
                         "case_id": case_id, **{key: metrics[key] for key in ("nrmse", "crps", "ssim", "coverage_90")}})
    return rows, {variant: {kind: value.tolist() for kind, value in by_mask.items()} for variant, by_mask in weights.items()}, fold


def main():
    rows, weights = [], {}
    with ProcessPoolExecutor(3) as pool:
        for fold_rows, fold_weights, fold in pool.map(run_fold, range(5)):
            rows.extend(fold_rows)
            weights[fold] = fold_weights
            print(f"Rotation {fold} fertig", flush=True)
    (HOME / "blend/mask-results.json").write_text(json.dumps({"members": MEMBERS, "weights": weights, "rows": rows}))

    def average(variant, key, **conditions):
        return cell_average([
            (row["dataset"], row["mask_kind"], row["image_id"], row[key]) for row in rows
            if row["blend"] == variant and row[key] is not None and all(row[field] == value for field, value in conditions.items())
        ])

    print(f"\n{'Full, distance':18}{'NRMSE':>9}{'CRPS':>9}{'SSIM':>8}{'cov90':>8}")
    for variant in VARIANTS:
        print(f"{variant:18}{average(variant, 'nrmse'):9.5f}{average(variant, 'crps'):9.5f}"
              f"{average(variant, 'ssim'):8.4f}{average(variant, 'coverage_90'):8.4f}")
    for field, values in (("mask_kind", MASKS), ("dataset", DATASETS), ("fold", range(5))):
        print(f"\n{'NRMSE':18}" + "".join(f"{str(value)[:13]:>15}" for value in values))
        for variant in VARIANTS:
            print(f"{variant:18}" + "".join(f"{average(variant, 'nrmse', **{field: value}):15.5f}" for value in values))
    print(f"\nGewichte, Mittel der 5 Rotationen {MEMBERS}")
    for mask_kind in MASKS:
        mean = np.mean([weights[fold]["je Maske + Tiefe"][mask_kind] for fold in range(5)], axis=0)
        shared = np.mean([weights[fold]["je Maske"][mask_kind][0] for fold in range(5)], axis=0)
        print(f"{mask_kind:15} gesamt {shared.round(2).tolist()}  nah {mean[0, :].round(2).tolist()}"
              f"  mitte {mean[1, :].round(2).tolist()}  tief {mean[2, :].round(2).tolist()}")
    print("FERTIG")


if __name__ == "__main__":
    main()
