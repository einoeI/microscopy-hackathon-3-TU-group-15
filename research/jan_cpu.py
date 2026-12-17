"""Accelerate the separate interim GP result, never write to canonical GPU caches."""

import argparse
import multiprocessing
import os
import time
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from research.finalists_calibration import raw_folder
from research.jan_pairs import MANIFEST, SEED, logged, read, validate_info
from trustfill import data
from trustfill.adapters import checked_prediction, make_input
from trustfill.storage import checksum, digest, fingerprint, save_json, save_prediction


def calculate(args):
    import torch

    from examples import gp
    from examples.regionweight_probes import identity

    case, params, store, gpu = args
    if gp.K.DEV.type != "cpu" or torch.get_num_threads() != 1:
        raise ValueError("Expected a single CPU thread")
    dest = store / f"{case.case_id}.npz"
    if dest.exists() or (gpu / f"{case.case_id}.npz").exists():
        return case.case_id, 0
    x = make_input(case, params, SEED)
    before = time.perf_counter()
    p = checked_prediction(x, gp.predict(x))
    elapsed = time.perf_counter() - before
    save_prediction(dest, p, elapsed, device="cpu", input_id=identity(x))
    return case.case_id, elapsed


def main():
    import torch

    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("root", type=Path)
    p.add_argument("--workers", type=int, default=6)
    p.add_argument("--count", type=int, default=900)
    a = p.parse_args()
    if os.environ.get("CUDA_VISIBLE_DEVICES") != "" or torch.cuda.is_available():
        raise ValueError("Isolate this CPU pool from CUDA")
    manifest, cases = data.load(a.source, a.root / "dataset")
    source = logged(a.root, "gpu.full")
    info = validate_info(source, "full")
    method = info["config"]["methods"]["gp"]
    if manifest != MANIFEST or info["models"]["gp"] != fingerprint(
        method, info["folds"]
    ):
        raise ValueError("Unexpected code or inputs")
    gpu = raw_folder(source, info, "gp", 0)
    splits = read(source / "splits.json")
    order = dict.fromkeys(
        k
        for f in range(5)
        for r in ("calibration", "validation")
        for k in splits[str(f)][r]["cases"]
    )
    lookup = {c.case_id: c for c in cases}
    if set(order) != set(lookup) or len(lookup) != 3660:
        raise ValueError("Expected the complete v3 case set")
    ids = list(reversed(order))[: a.count]
    root = a.root / "early"
    spec = {
        "manifest": manifest,
        "seed": SEED,
        "code": checksum(__file__),
        "model": info["models"]["gp"],
        "source": source.name,
        "method": method,
        "torch": torch.__version__,
        "device": "cpu",
        "workers": a.workers,
        "cases": ids,
        "software": info["software"],
    }
    store = root / ("cpu-" + digest(spec)[:16])
    save_json(store / "index.json", spec)
    print(store, len(ids), a.workers, flush=True)
    jobs = ((lookup[k], method["params"], store, gpu) for k in ids)
    start = time.perf_counter()
    with ProcessPoolExecutor(
        max_workers=a.workers, mp_context=multiprocessing.get_context("spawn")
    ) as pool:
        for i, (name, seconds) in enumerate(
            pool.map(calculate, jobs, buffersize=2 * a.workers), 1
        ):
            if i in (1, 6) or i % 30 == 0:
                print(
                    i,
                    name,
                    round(seconds, 2),
                    round(time.perf_counter() - start, 1),
                    flush=True,
                )


if __name__ == "__main__":
    main()
