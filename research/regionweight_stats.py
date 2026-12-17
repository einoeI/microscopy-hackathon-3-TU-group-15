"""Paired, image-balanced differences under complete provenance-group deletions."""

import numpy as np

from research.fixedweight_fit import case_weights


def paired(rows):
    """Rows hold (case, [A NRMSE, A CRPS, B NRMSE, B CRPS]). Negative favours A."""
    if not rows or len({c.case_id for c, _ in rows}) != len(rows):
        raise ValueError("Missing or repeated case in a paired comparison")
    values = np.asarray([v for _, v in rows])
    if values.shape != (len(rows), 4) or not np.isfinite(values).all():
        raise ValueError("Incomplete paired metrics")
    groups = sorted({c.group_id for c, _ in rows})
    cells = {(c.dataset, c.mask_kind) for c, _ in rows}
    means = case_weights(rows) @ values
    diff = means[:2] - means[2:]
    dropped = []
    for group in groups:
        keep = [(c, v) for c, v in rows if c.group_id != group]
        if len({(c.dataset, c.mask_kind) for c, _ in keep}) != len(cells):
            continue
        mu = case_weights(keep) @ np.asarray([v for _, v in keep])
        dropped.append(mu[:2] - mu[2:])
    out = {
        "cases": len(rows),
        "cells": len(cells),
        "groups": len(groups),
        "omissions": len(dropped),
        "left": means[:2].tolist(),
        "right": means[2:].tolist(),
        "delta": diff.tolist(),
    }
    if not dropped:
        return dict(out, inconclusive=[True, True])
    lo = np.min(dropped, axis=0)
    hi = np.max(dropped, axis=0)
    return dict(
        out,
        low=lo.tolist(),
        high=hi.tolist(),
        width=(hi - lo).tolist(),
        inconclusive=((np.abs(diff) <= hi - lo) | ((lo <= 0) & (hi >= 0))).tolist(),
    )


def subsets(rows):
    return {
        key: paired(selected)
        for key, selected in {
            "all": rows,
            "without_stem": [(c, v) for c, v in rows if c.dataset != "stem"],
            "without_cutoff": [(c, v) for c, v in rows if c.mask_kind != "cutoff"],
            "stem_cutoff": [
                (c, v)
                for c, v in rows
                if c.mask_kind == "cutoff" and c.dataset == "stem"
            ],
        }.items()
        if selected
    }


def wins(comparison):
    """#32 prioritizes NRMSE. A tie with the deletion width favours simplicity."""
    return (
        comparison["omissions"] > 0
        and comparison["delta"][0] < -comparison["width"][0]
        and comparison["high"][0] < 0
    )


def stable_without_stem(comparison):
    """The extra #76 condition is a strict advantage in *every* omission."""
    return (
        comparison["groups"] == comparison["omissions"] > 0
        and comparison["delta"][0] < 0
        and comparison["high"][0] < 0
    )
