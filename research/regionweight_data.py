"""Role-checked views of the #61 and #69 frozen outer-mask means."""

import numpy as np

from research import (
    finalmix_generate,
    finalmix_oof,
    fixedweight_fit,
    strongweight_generate,
)
from research import lookup_oof as oof
from research import strongweight_oof as bank
from trustfill.adapters import make_input
from trustfill.api import DATASETS
from trustfill.storage import digest

SEED = 152026
EXTRA = ("gmrf_aniso", "wavelet")


def index_for(source):
    # #69 includes a CS column from before a change to its convergence norm.
    # Check every column we use, ignore CS entirely. Never rewrite another bank.
    idx = oof.read(source / finalmix_oof.FOLDER / "index.json")
    base = bank.read_index(source / finalmix_oof.BASE)
    expected = oof.catalog() | strongweight_generate.supplement()
    expected.update({n: finalmix_generate.candidate(n) for n in EXTRA})
    if (
        idx["base_sha256"] != digest(base)
        or idx["parts"].keys() != bank.PARTS
        or any(idx[k] != base[k] for k in ("split_id", "manifest", "seed", "software"))
        or base["seed"] != SEED
        or {k: v for k, v in idx["catalog"].items() if k != "cs"} != expected
    ):
        raise ValueError("Incompatible #61/#69 bank")
    return idx


def rows_for(source, cases, mode, fold, role="train"):
    """Read only matching partitions. No losses in calibration or validation."""
    idx = index_for(source)
    base = source / finalmix_oof.BASE
    if role == "train":
        pairs = bank.inner_rows(base, cases, mode, fold)
    else:
        pairs = bank.evaluation_rows(base, cases, mode, fold, role)
    part = None
    for case, cols in pairs:
        if case.fold != part:
            part = case.fold
            extra = bank._partition(source / finalmix_oof.FOLDER, idx, part)
        row = extra[case.case_id]
        if any(row[k] != v for k, v in bank._identity(case, SEED).items()):
            raise ValueError("Different #69 input")
        members = {
            n: dict(m, path=str(finalmix_oof.BASE / m["path"])) for n, m in cols.items()
        }
        for name in EXTRA:
            m = row["members"][name]
            members[name] = (
                m if role == "train" else {k: m[k] for k in ("path", "sha256")}
            )
        yield case, members


def choose_members(rows):
    """Choose one of two overlapping solvers on *these fit groups* only."""
    options = ("biharmonic", "gmrf_aniso")
    panels, scores = {}, {}
    for d in DATASETS:
        local = [(c, m) for c, m in rows if c.dataset == d]
        if not local or len({c.mask_kind for c, _ in local}) != 6:
            raise ValueError(f"Incomplete fit for {d}")
        mass = fixedweight_fit.case_weights(local)
        scores[d] = {
            n: float(mass @ [m[n]["nrmse"] for _, m in local]) for n in options
        }
        if not np.all(np.isfinite(list(scores[d].values()))):
            raise ValueError("Invalid candidate scores")
        best = min(options, key=scores[d].get)
        panels[d] = sorted(
            ("harmonic", "nlm", "wavelet", best, "fourier" if d == "stem" else "patch")
        )
    return panels, scores


def outer(source, case, members, names):
    x = make_input(case, {}, SEED)
    means = {n: bank.load_mean(source, members[n]) for n in names}
    return x, means


def loss_inputs(case, means, names):
    """Only for fits and scoring. Inputs and features never use these values."""
    h = case.holdout
    scale = np.ptp(case.truth[np.isfinite(case.truth)].astype(float)) or 1.0
    target = case.truth[h].astype(float)
    return np.stack([(means[n][h] - target) / scale for n in names])
