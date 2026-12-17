"""Recompute the original five members and one Jan member live on v3 examples."""

import argparse
import time
from pathlib import Path

import numpy as np

from examples import janregional, nearprobe_masks, regionprobe, regionweight_probes
from research.jan_pairs import MANIFEST, SEED, logged, read
from research.jan_prove import fixed_members
from trustfill import data
from trustfill.adapters import checked_prediction, make_input, resolve
from trustfill.storage import checksum, save_json


def sample(cases, mask):
    # First replicate of the lexicographically first image per dataset and fold.
    selected = {}
    for c in sorted(cases, key=lambda a: a.case_id):
        if c.replicate == 0 and c.mask_kind == mask:
            selected.setdefault((c.dataset, c.fold), c)
    if len(selected) != 25:
        raise ValueError("Incomplete v3 sample")
    return list(selected.values())


def active_member(root, cfg, name, fold):
    m = cfg["methods"]["regionprobe_" + name]
    params = m["params"]
    method = params["method"]
    if name in ("ar", "damped"):
        s = read(root / "selection" / f"{name}-{fold}.json")
        if s["role"] != "train" or s["fold"] != fold or s["manifest"] != MANIFEST:
            raise ValueError("Incompatible Train selection")
        method = dict(method, params={"by_dataset": s["by_dataset"]})
    pred = resolve(method["predict"])

    def values(x, mask):
        return janregional.member_values(x, mask, method, pred, "live", None)

    return values


def compare(run, c, x, masks, name, panel, inputs):
    times = {}
    for count, label in ((2, "regionweight"), (4, "regionprobe")):
        method = label + ("_" + name if name else "")
        before = time.perf_counter()
        subset = (*inputs[:3], inputs[3][:count])
        raw = regionprobe.mix(
            x, panel, {"cell": [1 / len(panel)] * len(panel)}, 3, masks[:count], subset
        )
        p = checked_prediction(x, raw)
        times[method] = time.perf_counter() - before
        with np.load(
            run / method / str(c.fold) / f"{c.case_id}.npz", allow_pickle=False
        ) as z:
            ref = z["mean"]
        if not np.array_equal(ref, p.mean) or not np.array_equal(
            raw.mean[~x.mask], x.image[~x.mask]
        ):
            raise ValueError(f"{c.case_id} live mismatch for {method}")
    return times


def check(root, cases, kind):
    run = logged(root, f"panel-{kind}-full")
    cfg = read(run / "run.json")["config"]
    candidates = regionweight_probes.candidates(
        cfg["methods"]["regionprobe"]["params"]["candidates"]
    )
    (mask,) = cfg["masks"]
    extra = ("ar", "damped") if kind == "cut" else ("kalman_rts",)
    results = {}
    for c in sample(cases, mask):
        x = make_input(c, {}, SEED)
        masks = nearprobe_masks.random_masks(x, 4)
        panel = fixed_members(c.dataset)
        before = time.perf_counter()
        inputs = regionprobe.live(x, {n: candidates[n] for n in panel}, masks)
        record = {"five_live_s": time.perf_counter() - before}
        record.update(compare(run, c, x, masks, None, panel, inputs))
        for name in extra:
            fn = active_member(root, cfg, name, c.fold)
            before = time.perf_counter()
            more = janregional.append_member(x, masks, inputs, name, fn)
            record[name + "_live_s"] = time.perf_counter() - before
            record.update(compare(run, c, x, masks, name, panel + [name], more))
        results[c.case_id] = record
        if len(results) % 5 == 0:
            print(kind, len(results), "live cases verified", flush=True)
    save_json(
        root / "checks" / f"{kind}-live.json",
        {
            "cases": results,
            "members": extra,
            "run_sha256": checksum(run / "run.json"),
            "code": checksum(__file__),
            "manifest": MANIFEST,
        },
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("root", type=Path)
    p.add_argument("kind", choices=("cut", "lines"))
    a = p.parse_args()
    manifest, cases = data.load(a.source, a.root / "dataset")
    if manifest != MANIFEST or len(cases) != 3660:
        raise ValueError("Unexpected data")
    check(a.root, cases, a.kind)
