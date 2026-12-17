"""#79 S2. Compare two clairvoyant L3 optima exclusively on outer Train 0."""

import argparse
from pathlib import Path
from time import perf_counter

import numpy as np

from examples import holeweight_geometry as geo
from examples import regionweight as rw
from examples import regionweight_probes as probes
from research import finalmix_generate, selector_fit
from research import lookup_oof as oof
from research import regionweight_data as rd
from research.fixedweight_fit import case_weights
from research.nearweight_probes import ORIGIN
from research.regionweight_oracle import joint_minimum
from trustfill.api import MASKS
from trustfill.storage import checksum, save_json


def optima(errors, pi, groups):
    """The loss separates across holes, but not across overlapping depth bands."""
    base = joint_minimum(errors, pi)
    distinct = np.unique(groups)
    if len(distinct) == 1:
        return [base, base]
    squared = 0.0
    for j in distinct:
        take = groups == j
        squared += take.sum() * joint_minimum(errors[:, take], pi[:, take]) ** 2
    local = np.sqrt(squared / groups.size)
    if local > base + 1e-6:
        raise ValueError("Non-nested Train optima")
    return [base, local]


def measure(c, members, bank, panel, memo):
    x, means = rd.outer(bank, c, members, panel)
    labels, count = geo.groups(x)
    arrays, checks = memo(x)
    children, failed = probes.verify(x, arrays, checks, panel)
    if failed or len(children) != probes.CHECKS:
        raise ValueError("Incomplete #76 probes")
    inner_pi = [geo.bands(child, inner) for inner, child in children]
    pi = geo.bands(x, x.mask)
    support = []
    for j in range(1, count + 1):
        active = pi[:, labels[x.mask] == j].sum(axis=1) > 0
        distances = geo.proximity(labels, j, children)
        sizes = [
            geo.effective(geo.local_mass(distances, inner_pi, length))
            for length in geo.LENGTHS
        ]
        for r in np.flatnonzero(active):
            support.append([int(r), *(float(values[r]) for values in sizes)])
    # Only this Train evaluator has access to H and its true values.
    errors = rd.loss_inputs(c, means, panel)
    losses = optima(errors, geo.bands(x, c.holdout), labels[c.holdout])
    return {"nrmse": losses, "groups": count, "support": support}


def distribution(rows):
    a = np.array([s for _, row in rows for s in row["support"]]).reshape(-1, 3)
    counts = {}
    for region in (-1, 0, 1, 2):
        subset = a if region == -1 else a[a[:, 0] == region]
        if len(subset):
            counts[str(region)] = {
                "n": len(subset),
                "median": np.median(subset[:, 1:], axis=0).tolist(),
                "few": (subset[:, 1:] < rw.MIN_PIXELS).sum(axis=0).tolist(),
            }
    if not rows:
        return {"cases": 0}
    values = case_weights(rows) @ np.asarray([s["nrmse"] for _, s in rows])
    return {
        "cases": len(rows),
        "cells": len({(c.dataset, c.mask_kind) for c, _ in rows}),
        "nrmse": values.tolist(),
        "gain": 1 - values[1] / values[0],
        "support": counts,
    }


def oracle(root, source, bank, parent, pilot=False):
    start = perf_counter()
    cases = oof.dataset(source, root)
    train = list(rd.rows_for(bank, cases, "full", 0))
    panels, _ = rd.choose_members(train)
    path = parent / "index.json"
    index = oof.read(path)
    if index["origin"] != ORIGIN or index["failures"] or index["panels"] != panels:
        raise ValueError("Expected the frozen #76 Train-0 panel")
    memo = probes.Memo(path, oof.read("configs/regionweight.json")["candidates"])
    work = root / "holeweight"
    pilot_ids = {c.case_id for c in finalmix_generate.pilot_cases(cases)}
    proof = {
        "parent": checksum(path),
        "bank": rd.index_for(bank)["manifest"],
        "panels": panels,
    }
    previous = {}
    if not pilot:
        test = oof.read(work / "pilot.json")
        if test["proof"] != proof or test["rows"].keys() != pilot_ids:
            raise ValueError("Missing or incompatible pilot")
        previous = test["rows"]
    rows = []
    for c, members in train:
        if pilot and c.case_id not in pilot_ids:
            continue
        result = previous.get(c.case_id) or measure(
            c, members, bank, panels[c.dataset], memo
        )
        rows.append((c, result))
        if len(rows) % 300 == 0:
            print(len(rows), round(perf_counter() - start, 1), flush=True)
    multi = [(c, r) for c, r in rows if r["groups"] >= 2]
    summary = {"all": distribution(rows), "multiple": distribution(multi)}
    for kind in MASKS:
        summary[kind] = distribution([(c, r) for c, r in multi if c.mask_kind == kind])
    sizes = summary["multiple"].get("support", {}).get("-1")
    limited = (
        summary["all"]["gain"] < 0.01 or not sizes or min(sizes["few"]) > sizes["n"] / 2
    )
    result = {
        "proof": proof,
        "summary": summary,
        "limited": limited,
        "train": selector_fit.membership(rows),
        "rows": {c.case_id: r for c, r in rows},
        "seconds": perf_counter() - start,
    }
    save_json(work / ("pilot.json" if pilot else "oracle.json"), result)
    print(summary["all"], summary["multiple"], limited, result["seconds"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "source", "bank", "parent"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--pilot", action="store_true")
    oracle(**vars(parser.parse_args()))
