"""Generate just the two missing, stateless #61 candidates without scoring H."""

import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import perf_counter

from research import lookup_oof as oof
from trustfill import data
from trustfill.adapters import checked_prediction, make_input, resolve
from trustfill.storage import (
    digest,
    environment,
    fingerprint,
    save_json,
    save_prediction,
)

COMMITS = {
    "harmonic": "f0fd88e369cb7833091ca7598f7c3dfb3e2e2669",
    "biharmonic": "6ef4aa51637e5afdc9b58ab6e3c29d794cd1e00f",
    "tv": "e88ffee7902ebba7c29cdfe1e3eb30f51129ff96",
}
NEW = ("biharmonic", "tv")


def experiment(name):
    """Use exactly the frozen adapter and parameters with constant calibration."""
    config = oof.read(f"configs/{name}.json")
    methods = config["methods"]
    method = methods[name + "_constant"]
    if (
        method != dict(methods[name], calibration="constant")
        or method["predict"] != f"examples.{name}:predict"
        or set(method) != {"predict", "params", "calibration"}
        or "checkpoint" in method["params"]
        or config["seed"] != oof.settings()["seed"]
    ):
        raise ValueError(f"{name}: expected the fixed, training-free adapter")
    return dict(config, mode="full", methods={"axes": methods["axes"], name: method})


def supplement():
    result = {}
    for name, commit in COMMITS.items():
        method = experiment(name)["methods"][name]
        result[name] = {
            "commit": commit,
            "method": method,
            "model": fingerprint(method, range(data.FOLDS)),
        }
    return result


def provenance():
    spec = oof.settings()
    env = environment()
    return {
        "manifest": spec["manifest"],
        "seed": spec["seed"],
        "catalog": supplement(),
        "software": {k: env[k] for k in ("python", "packages", "platform")},
    }


def generate(root, cases, threads):
    info = provenance()
    folder = root / "strongweight" / "raw"
    header = folder / "provenance.json"
    if header.exists():
        if oof.read(header) != info:
            raise ValueError("Changed inputs or code, use a fresh output directory")
    else:
        save_json(header, info)
    adapters = {n: resolve(info["catalog"][n]["method"]["predict"]) for n in NEW}
    source_id = digest(info)

    def infer(case):
        for name, predict in adapters.items():
            path = folder / name / f"{case.case_id}.npz"
            if path.exists():
                continue  # Atomic writes. The indexer verifies identity on read.
            params = info["catalog"][name]["method"]["params"]
            x = make_input(case, params, info["seed"])
            start = perf_counter()
            prediction = checked_prediction(x, predict(x))
            save_prediction(
                path,
                prediction,
                perf_counter() - start,
                origin=source_id,
                case_id=case.case_id,
                candidate=name,
                seed=x.seed,
            )

    with ThreadPoolExecutor(max_workers=threads) as pool:
        for i, _ in enumerate(pool.map(infer, cases), 1):
            if i % 100 == 0 or i == len(cases):
                print(f"{i}/{len(cases)} cases", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--threads", type=int, choices=range(1, 4), default=1)
    args = parser.parse_args()
    generate(args.root, oof.dataset(args.source, args.root), args.threads)
