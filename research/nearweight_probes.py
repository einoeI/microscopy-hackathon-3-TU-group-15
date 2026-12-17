"""#77. First check 30 Train examples, then complete only missing probes of #76."""

import argparse
import json
from pathlib import Path
from time import perf_counter

import numpy as np

from examples import equal, strongweight
from examples import nearweight as nw
from examples import regionweight as rw
from examples import regionweight_probes as probes
from examples.nearweight_memo import combine
from research import finalmix_generate, regionweight_probes, strongweight_generate
from research import lookup_oof as oof
from research import strongweight_oof as bank
from research.regionweight_data import SEED, outer
from trustfill.adapters import checked_prediction, make_input
from trustfill.storage import checksum, digest, save_json

# #76 at 10638fe. Its origin binds the v3 manifest, candidate catalog, masks,
# panels and probe code. File hashes vary with measured timings across reruns.
ORIGIN = "141e2422184d15f11b3caf4f92c2aa574fedf565a5a14158c9f4cbbc3e28bf18"


def inputs(base, parent):
    idx = bank.read_index(base)
    if idx["catalog"] != oof.catalog() | strongweight_generate.supplement():
        raise ValueError("Changed #61 member or adapter")
    before = oof.read(parent / "index.json")
    paths = oof.read("configs/regionweight.json")["candidates"]
    members = equal.load_candidates(strongweight.candidates(3, True))
    if (
        before["origin"] != ORIGIN
        or before["failures"]
        or before["params"] != digest(paths)
        or any(
            m.params != idx["catalog"][n]["method"].get("params", {})
            for n, m in members.items()
        )
    ):
        raise ValueError("Unexpected #76 or #61 settings")
    source = digest([digest(idx), ORIGIN, probes.CHECKS, checksum(probes.__file__)])
    return before["files"], {"biharmonic": members["biharmonic"]}, source


def parity(cases, base, reference, parent, folder, existing, missing, origin):
    spec = oof.read(reference / "run.json")
    cfg = oof.read("configs/strongweight.json")
    if (
        spec["manifest"] != oof.settings()["manifest"]
        or spec["config"] != dict(cfg, mode="full")
        or cfg["methods"][nw.BASE]["params"]
        != {"panel": 3, "checks": probes.CHECKS, "ridge": rw.RIDGE, "rule": "mix"}
    ):
        raise ValueError("Unexpected #61 reference")
    train = {
        c.case_id: members for c, members in bank.inner_rows(base, cases, "full", 0)
    }
    ids = []
    for c in finalmix_generate.pilot_cases(cases):
        x, means = outer(
            base, c, train[c.case_id], strongweight.candidates(3, c.dataset == "stem")
        )
        key, sha, _, _, failures = regionweight_probes.generate(
            folder, x, missing, origin
        )
        if failures:
            raise ValueError("Incomplete pilot")
        raw = combine(
            x,
            probes.read_probes(parent, x, existing[key]),
            probes.read_probes(folder, x, sha),
        )
        fit = nw.fits(x, raw, (nw.BASE,))[nw.BASE]
        p = checked_prediction(x, nw.mixture(x, means, fit, raw[1], nw.BASE, False))
        with np.load(
            reference / nw.BASE / str(c.fold) / f"{c.case_id}.npz", allow_pickle=False
        ) as archive:
            expected = json.loads(str(archive["metadata"]))
            if (
                not np.array_equal(p.mean, archive["mean"])
                or not np.array_equal(fit.gram, expected["gram"])
                or p.metadata["weights"] != expected["weights"]
            ):
                raise ValueError(f"{c.case_id}: ω=1 differs from strongweight")
        ids.append(c.case_id)
    return {
        "count": len(ids),
        "ids": digest(ids),
        "reference": reference.name,
        "bitwise_float32": True,
    }


def populate(action, root, source, base, parent, reference=None, shard=0, shards=1):
    start = perf_counter()
    if not 0 <= shard < shards <= 4:
        raise ValueError("Expected 1–4 disjoint shards")
    cases = oof.dataset(source, root)
    folder = root / "nearweight"
    destination = folder / "biharmonic"
    existing, missing, origin = inputs(base, parent)
    gate = folder / "parity.json"
    if action == "pilot":
        result = parity(
            cases, base, reference, parent, destination, existing, missing, origin
        )
        save_json(
            gate, dict(result, origin=origin, parent=checksum(parent / "index.json"))
        )
        print(result)
        return
    proof = oof.read(gate)
    if (
        proof["count"] != 30
        or not proof["bitwise_float32"]
        or proof["origin"] != origin
        or proof["parent"] != checksum(parent / "index.json")
        or proof["ids"]
        != digest([c.case_id for c in finalmix_generate.pilot_cases(cases)])
    ):
        raise ValueError("Missing or incompatible parity gate")
    if action == "index":
        records = [oof.read(folder / f"part-{s}.json") for s in range(shards)]
        files = {k: v for r in records for k, v in r["files"].items()}
        if (
            any(r["origin"] != origin for r in records)
            or sum(len(r["files"]) for r in records) != len(cases)
            or files.keys() != {probes.identity(make_input(c, {}, SEED)) for c in cases}
            or any(values[0] != existing[key] for key, values in files.items())
        ):
            raise ValueError("Incompatible or missing probe shards")
        save_json(
            folder / "probes.json",
            {
                "files": files,
                "origin": origin,
                "parent": str(parent.resolve()),
                "bank": str(base.resolve()),
                "seconds": sum(r["seconds"] for r in records),
            },
        )
        print(len(files), sum(r["bytes"] for r in records))
        return
    files, size, seconds = {}, 0, 0.0
    for i, c in enumerate(cases[shard::shards], 1):
        x = make_input(c, {}, SEED)
        key, sha, used, elapsed, failed = regionweight_probes.generate(
            destination, x, missing, origin
        )
        if failed:
            raise ValueError(f"{c.case_id}: missing biharmonic prediction")
        files[key] = (existing[key], sha)
        size += used
        seconds += elapsed
        if i % 100 == 0:
            print(shard, i, round(perf_counter() - start, 1), flush=True)
    save_json(
        folder / f"part-{shard}.json",
        {"files": files, "bytes": size, "seconds": seconds, "origin": origin},
    )
    print(shard, len(files), seconds, size, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("pilot", "generate", "index"))
    for name in ("root", "source", "base", "parent", "reference"):
        parser.add_argument("--" + name, type=Path, required=name != "reference")
    parser.add_argument("--shard", type=int, default=0)
    parser.add_argument("--shards", type=int, default=1)
    populate(**vars(parser.parse_args()))
