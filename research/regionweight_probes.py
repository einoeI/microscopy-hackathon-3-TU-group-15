"""S3. An input-addressed, atomic, visible-only memo shared across outer folds."""

import argparse
import json
from pathlib import Path
from time import perf_counter

import numpy as np

from examples import regionweight_probes as rp
from research import finalmix_generate
from research import lookup_oof as oof
from research import regionweight_data as rd
from trustfill.adapters import make_input
from trustfill.storage import atomic, checksum, digest, encode, save_json


def generate(folder, x, members, origin):
    key = rp.identity(x)
    path = folder / f"{key}.npz"
    if not path.exists():
        arrays, checks = rp.probe(x, members)
        rp.verify(x, arrays, checks, members)
        with atomic(path) as tmp:
            np.savez(tmp, key=key, origin=origin, checks=encode(checks), **arrays)
    with np.load(path, allow_pickle=False) as z:
        if str(z["origin"]) != origin or str(z["key"]) != key:
            raise ValueError("Incompatible probe origin")
        meta = json.loads(str(z["checks"]))
    return (
        key,
        checksum(path),
        path.stat().st_size,
        sum(sum(r["seconds"].values()) for r in meta),
        sum(len(r["failed"]) for r in meta),
    )


def populate(root, source, bank, action, shard, shards):
    start = perf_counter()
    folder = root / "regionweight"
    gate = oof.read(folder / "oracle.json")
    if gate["l6"]:
        raise ValueError("This sparse memo requires S2 to rule out L6")
    settings = oof.read("configs/regionweight.json")["candidates"]
    members = rp.candidates(settings)
    idx = rd.index_for(bank)
    for name, candidate in members.items():
        if candidate.params != idx["catalog"][name]["method"].get("params", {}):
            raise ValueError(f"Different parameters for {name}")
    panels = gate["panels"]
    origin = digest(
        [
            idx["manifest"],
            rd.SEED,
            idx["catalog"],
            rp.CHECKS,
            panels,
            checksum(Path(rp.__file__)),
            checksum("trustfill/masks.py"),
        ]
    )
    cases = oof.dataset(source, root)
    memo = folder / "probes"
    if action == "index":
        records = [oof.read(folder / f"shard-{i}.json") for i in range(shards)]
        files = {k: v for r in records for k, v in r["files"].items()}
        if (
            any(r["origin"] != origin for r in records)
            or len(files) != len(cases)
            or files.keys() != {rp.identity(make_input(c, {}, rd.SEED)) for c in cases}
        ):
            raise ValueError("Different or incomplete probes")
        result = {
            "origin": origin,
            "files": files,
            "params": digest(settings),
            "panels": panels,
            "failures": sum(r["failures"] for r in records),
            "seconds": sum(r["seconds"] for r in records),
        }
        save_json(memo / "index.json", result)
        print(len(files), result["failures"], result["seconds"])
        return
    if action == "pilot":
        selected = finalmix_generate.pilot_cases(cases)
        destination = folder / "pilot.json"
    else:
        pilot = oof.read(folder / "pilot.json")
        if len(pilot["files"]) != 30 or pilot["origin"] != origin:
            raise ValueError("Pilot mismatch")
        selected = cases[shard::shards]
        destination = folder / f"shard-{shard}.json"
    files, size, seconds, failures = {}, 0, 0.0, 0
    for i, c in enumerate(selected, 1):
        chosen = {n: members[n] for n in panels[c.dataset]}
        key, sha, used, elapsed, failed = generate(
            memo, make_input(c, {}, rd.SEED), chosen, origin
        )
        files[key] = sha
        size += used
        seconds += elapsed
        failures += failed
        if i % 50 == 0:
            print(
                shard,
                i,
                len(selected),
                round(perf_counter() - start, 1),
                failures,
                flush=True,
            )
    stats = {
        "origin": origin,
        "size": size,
        "seconds": seconds,
        "failures": failures,
        "wall": perf_counter() - start,
    }
    save_json(destination, dict(stats, files=files))
    print(len(files), stats)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("pilot", "generate", "index"))
    for key in ("root", "source", "bank"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--shard", type=int, default=0)
    parser.add_argument("--shards", type=int, default=1)
    populate(**vars(parser.parse_args()))
