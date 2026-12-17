"""Fit and seal all five #87 tables using only the respective outer Train."""

from collections import defaultdict
from datetime import UTC, datetime
from itertools import product
from time import perf_counter

import numpy as np
from scipy.optimize import minimize_scalar

from research import finalmix_oof
from research import gmrfpair as pair
from research import gmrfpair_inputs as inputs
from research import lookup_oof as oof
from research import strongweight_oof as bank
from research.fixedweight_fit import case_weights
from research.selector_fit import membership
from trustfill import data
from trustfill.api import DATASETS, MASKS
from trustfill.storage import checksum, fingerprint, save_json


def products(case, sw, other):
    """Three sufficient moments on H, normalized by the range before H."""
    h, truth = case.holdout, case.truth.astype(np.float64)
    span = float(np.ptp(truth[np.isfinite(truth)])) or 1.0
    base = sw[h].astype(np.float64)
    e = (base - truth[h]) / span
    u = (other[h].astype(np.float64) - base) / span
    return np.mean(e * e), np.mean(e * u), np.mean(u * u)


def fit_cell(rows):
    if not rows:
        raise ValueError("Missing Train cell")
    a, b, d = np.asarray([v for _, v in rows], dtype=float).T
    if not np.isfinite([a, b, d]).all() or np.any(a < 0) or np.any(d < 0):
        raise ValueError("Invalid pair moments")
    if len({c.group_id for c, _ in rows}) < 2:
        return 0.0, "support"
    if not d.any():
        return 0.0, "identical"
    mass = case_weights(rows)

    def loss(t):
        # The radicand is a squared norm and can round just below zero.
        value = float(mass @ np.sqrt(np.maximum(a + 2 * t * b + t * t * d, 0)))
        if not np.isfinite(value):
            raise ValueError("Nonfinite mean NRMSE")
        return value

    left, right = loss(0), loss(1)
    if left == right == loss(0.5):  # Equality at the midpoint of a convex function.
        return 0.0, "constant"
    fit = minimize_scalar(
        loss, method="bounded", bounds=(0, 1), options={"xatol": 1e-10}
    )
    if not fit.success or not np.isfinite([fit.x, fit.fun]).all():
        raise ValueError("Failed to fit the paired weight")
    _, t = min((left, 0.0), (right, 1.0), (float(fit.fun), float(fit.x)))
    return t, "fit"


def train_roles(cases, fold, rows):
    """Reject leakage, missing cases and repetitions before any target access."""
    expected = data.select(cases, "full", fold, "train")
    ids = {c.case_id for c, _ in rows}
    forbidden = {fold, (fold + 1) % data.FOLDS}
    outside = {c.group_id for c in cases if c.fold in forbidden}
    if (
        len(rows) != len(ids)
        or ids != {c.case_id for c in expected}
        or any(c.fold in forbidden or c.group_id in outside for c, _ in rows)
    ):
        raise ValueError("Missing, duplicate or forbidden Train case")
    return dict(
        outer_fold=fold,
        train_images=sorted({c.image_id for c in expected}),
        **{"train_" + k: v for k, v in membership(rows).items()},
    )


def fit_fold(args, cases, fold, hashes, memo):
    rows = list(finalmix_oof.inner_rows(args.bank, cases, "full", fold))
    log = train_roles(cases, fold, rows)
    cells = defaultdict(list)
    for c, members in rows:
        if not pair.eligible(c.dataset, c.mask_kind):
            continue
        key = c.case_id
        if key not in memo:
            with np.load(inputs.sw_path(args.sw, c), allow_pickle=False) as archive:
                sw = inputs.checked_mean(c, archive["mean"], hashes[key])
            # Only stateless, case-local moments are shared between Train roles.
            memo[key] = {
                name: products(c, sw, bank.load_mean(args.bank, members[partner]))
                for name, partner in pair.PARTNERS.items()
            }
        cells[c.dataset, c.mask_kind].append((c, memo[key]))
    model = {name: {d: {} for d in DATASETS} for name in pair.PARTNERS}
    support = {}
    for d, m in product(DATASETS, MASKS):
        part = cells[d, m]
        record = {
            "groups": len({c.group_id for c, _ in part}),
            "images": len({c.image_id for c, _ in part}),
            "cases": len(part),
            "reason": {},
        }
        for name in pair.PARTNERS:
            t, reason = (0.0, "excluded")
            if pair.eligible(d, m):
                t, reason = fit_cell([(c, values[name]) for c, values in part])
            model[name][d][m] = t
            record["reason"][name] = reason
        support[f"{d}/{m}"] = record
    pair.validate(model)
    return model, dict(log, support=support)


def experiment(root, mode):
    base = oof.read("configs/strongweight.json")
    sw = base["methods"][pair.SW]
    if sw["params"] != pair.SW_PARAMS:
        raise ValueError("Changed SW setup")
    method = {
        "factory": "research.gmrfpair:build",
        "checkpoint": str(root.resolve() / "gmrfpair/{fold}/model.pt"),
        "provenance": "Issue #87, full outer Train only. See adjacent training.json.",
        "sources": [
            *sw["sources"],
            "configs/strongweight.json",
            "configs/gmrf.json",
            "configs/gmrfpair-requirements.txt",
            "configs/wavelet.json",
            "examples/gmrf.py",
            "examples/finalmix_gmrf.py",
            "examples/strongweight.py",
            "research/gmrfpair_fit.py",
            "research/gmrfpair_inputs.py",
        ],
        "calibration": "constant",
    }
    return dict(
        base, mode=mode, methods={"axes": base["methods"]["axes"], pair.FIT: method}
    )


def freeze(args):
    start = perf_counter()
    cases, hashes = inputs.cases_for(args), inputs.verified(args)
    out = args.root / "gmrfpair"
    out.mkdir(exist_ok=False)
    memo, tables = {}, []
    for k in range(data.FOLDS):
        folder = out / str(k)
        model, log = fit_fold(args, cases, k, hashes, memo)
        save_json(folder / "model.pt", model)
        sha = checksum(folder / "model.pt")
        save_json(
            folder / "training.json",
            dict(
                log,
                mode="full",
                seed=inputs.SEED,
                manifest=inputs.MANIFEST,
                bank_sha256=inputs.INDEX,
                sw_sha256=inputs.SW_MEANS,
                sha256=sha,
            ),
        )
        tables.append([sha, checksum(folder / "training.json")])
        print(k, log["train_cases"], sha, flush=True)
    save_json(args.root / "quick.json", experiment(args.root, "quick"))
    method = experiment(args.root, "full")["methods"][pair.FIT]
    seal = {
        "utc": datetime.now(UTC).isoformat(),
        "tables": tables,
        "adapter": fingerprint(method, range(data.FOLDS)),
        "train_s": perf_counter() - start,
    }
    save_json(out / "freeze.json", seal)
    print("Freeze", seal["utc"], checksum(out / "freeze.json"))


def frozen(root, cases, sha):
    out = root / "gmrfpair"
    if checksum(out / "freeze.json") != sha:
        raise ValueError("Changed pre-validation freeze")
    seal = oof.read(out / "freeze.json")
    method = experiment(root, "full")["methods"][pair.FIT]
    if seal["adapter"] != fingerprint(method, range(data.FOLDS)):
        raise ValueError("Changed frozen code or weights")
    models = []
    for k, (expected, log_hash) in zip(range(data.FOLDS), seal["tables"], strict=True):
        folder = out / str(k)
        log = oof.read(folder / "training.json")
        rows = [(c, None) for c in data.select(cases, "full", k, "train")]
        if (
            checksum(folder / "model.pt") != expected
            or log["sha256"] != expected
            or checksum(folder / "training.json") != log_hash
            or any(log[key] != v for key, v in train_roles(cases, k, rows).items())
        ):
            raise ValueError(f"Unverified model {k}")
        model = oof.read(folder / "model.pt")
        pair.validate(model)
        models.append(model)
    return models


if __name__ == "__main__":
    freeze(inputs.arguments(__doc__).parse_args())
