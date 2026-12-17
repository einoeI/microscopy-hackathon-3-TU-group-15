"""S2 only. Joint clairvoyant simplex fits restricted to Train 0."""

import argparse
from pathlib import Path

import numpy as np
from scipy.optimize import minimize

from examples import regionweight as rw
from research import fixedweight_fit, selector_fit
from research import lookup_oof as oof
from research import regionweight_data as rd
from trustfill.api import DATASETS, MASKS
from trustfill.storage import save_json


def joint_minimum(errors, pi):
    """Optimize the actual mixture, including cross terms from soft boundaries."""
    pi = pi[pi.sum(axis=1) > 0]
    count, width = len(pi), len(errors)
    design = (pi[:, None] * errors).reshape(count * width, -1)
    gram = design @ design.T / design.shape[1]
    scale = gram.diagonal().mean()
    if scale == 0:
        return 0.0
    q = gram / scale
    equalities = np.repeat(np.eye(count), width, axis=1)
    result = minimize(
        lambda w: w @ q @ w,
        np.full(count * width, 1 / width),
        jac=lambda w: 2 * (q @ w),
        method="SLSQP",
        bounds=[(0, 1)] * len(q),
        constraints={
            "type": "eq",
            "fun": lambda w: equalities @ w - 1,
            "jac": lambda w: equalities,
        },
        options={"ftol": 1e-10, "maxiter": 300},
    )
    if not result.success or not np.isfinite(result.fun):
        raise ValueError(result.message)
    return float(np.sqrt(max(0.0, result.x @ gram @ result.x)))


def train_median(source, rows, names):
    values = []
    for case, members in rows:
        x, means = rd.outer(source, case, members, names)
        values.append(rw.disagreement(x, means, names, x.mask))
    return float(np.median(np.concatenate(values), overwrite_input=True))


def oracle(source, cases):
    rows = list(rd.rows_for(source, cases, "full", 0))
    panels, scores = rd.choose_members(rows)
    out = {
        "train": selector_fit.membership(rows),
        "panels": panels,
        "scores": scores,
        "medians": {},
    }
    losses = []
    support = {k: np.zeros(3) for k in MASKS}
    for d in DATASETS:
        local = [(c, m) for c, m in rows if c.dataset == d]
        names = panels[d]
        median = train_median(source, local, names)
        out["medians"][d] = median
        for c, members in local:
            x, means = rd.outer(source, c, members, names)
            errors = rd.loss_inputs(c, means, names)
            depth = rw.depth(x, c.holdout)
            s = rw.disagreement(x, means, names, c.holdout)
            pi = [
                rw.membership(c.mask_kind, level, depth, s, median)
                for level in (1, 3, 6)
            ]
            support[c.mask_kind] += pi[1].sum(axis=1)
            minima = [joint_minimum(errors, p) for p in pi]
            if np.max(np.diff(minima)) > 1e-6:
                raise ValueError(f"Non-nested optima for {c.case_id}")
            losses.append((c, minima))
        print(d, names, median, len(local), flush=True)
    values = fixedweight_fit.case_weights(losses) @ np.array([v for _, v in losses])
    gain = 1 - values[2] / values[0]
    return dict(
        out,
        mass={k: v.tolist() for k, v in support.items()},
        nrmse=values.tolist(),
        gain=gain,
        l6=bool(gain >= 0.01),
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("root", "source", "bank"):
        parser.add_argument("--" + key, type=Path, required=True)
    args = parser.parse_args()
    folder = args.root / "regionweight"
    gate = oof.read(folder / "parity.json")
    if (
        gate["count"] != 30
        or not gate["bitwise_float32"]
        or gate["manifest"] != oof.settings()["manifest"]
    ):
        raise ValueError("S1 must pass before S2")
    result = oracle(args.bank, oof.dataset(args.source, args.root))
    save_json(folder / "oracle.json", result)
    print(result["nrmse"], result["gain"], result["l6"])
