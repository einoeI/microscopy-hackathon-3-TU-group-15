"""One global GP coefficient per base and outer rotation. Train only."""

import numpy as np

from research.fixedweight_fit import solve
from trustfill.api import Prediction


def gram(c, base, extra):
    truth = c.truth.astype(float)
    span = np.ptp(truth[np.isfinite(truth)]) or 1.0
    target = truth[c.holdout]
    errors = np.stack([(m[c.holdout] - target) / span for m in (base, extra)])
    matrix = errors @ errors.T / target.size
    if not np.isfinite(matrix).all():
        raise ValueError("Invalid training residual")
    return matrix


def fit_weight(train, fold, get):
    if (
        not train
        or any(c.fold in {fold, (fold + 1) % 5} for c in train)
        or len(train) != len({c.case_id for c in train})
    ):
        raise ValueError("Expected distinct Train cases only")
    rows = []
    for c in train:
        base, gp = get(c)
        rows.append((c, gram(c, base.mean, gp.mean)))
    weights = solve(rows, width=2, ridge=0.0)
    return float(weights[1])


def mix(x, base, gp, weight):
    if not 0 <= weight <= 1 or gp.std_raw is None:
        raise ValueError("Invalid GP mixture")
    h = x.mask
    mean = x.image.astype(np.float32, copy=True)
    mean[h] = (1 - weight) * base.mean[h].astype(float) + weight * gp.mean[h].astype(
        float
    )
    return Prediction(mean, gp.std_raw, metadata={"gp_weight": weight})
