"""Cost pilot on Train 0, then compute the missing #78 checks once."""

import argparse
import json
from pathlib import Path
from time import perf_counter

import numpy as np

from examples import equal, nearweight, strongweight
from examples import nearprobe_memo as memo
from examples import regionweight_probes as probes
from examples.nearweight_memo import Memo as Parent
from research import finalmix_generate, nearweight_probes
from research import lookup_oof as oof
from research import nearprobe_geometry as geometry
from research.regionweight_data import SEED
from trustfill import data
from trustfill.adapters import make_input
from trustfill.storage import atomic, checksum, digest, encode, save_json


def source_info(parent):
    index = oof.read(parent)
    old, _, origin = nearweight_probes.inputs(
        Path(index["bank"]), Path(index["parent"])
    )
    if (
        index["origin"] != origin
        or set(index["files"]) != set(index["outer"])
        or any(old[k] != entry[0] for k, entry in index["files"].items())
        or checksum(parent) != oof.read(parent.parent / "freeze.json")["memo"]
    ):
        raise ValueError("Expected the frozen #77 memo")
    return {
        "parent": str(parent.resolve()),
        "parent_sha256": checksum(parent),
        "origin": digest(
            [origin, geometry.origin(), checksum(memo.__file__), checksum(__file__)]
        ),
    }


def generate(folder, child, inner, members, origin):
    key = probes.identity(child)
    path = folder / f"{key}.npz"
    if not path.exists():
        p = memo.fresh(child, inner, members)
        record = dict(p.record, names=list(nearweight.panel(child)))
        with atomic(path) as tmp:
            np.savez(
                tmp,
                key=key,
                origin=origin,
                checks=encode([record]),
                **{"0_values": p.values},
            )
    with np.load(path, allow_pickle=False) as z:
        if str(z["origin"]) != origin or str(z["key"]) != key:
            raise ValueError("Incompatible #78 cache entry")
        result = memo.verified(
            child, inner, {"0_values": z["0_values"]}, json.loads(str(z["checks"]))
        )
    return (
        key,
        checksum(path),
        path.stat().st_size,
        sum(result.record["seconds"].values()),
    )


def settings(path, stage):
    sources = oof.read(path / f"geometry-{'rest' if stage == 'rest' else 'train'}.json")
    if sources["origin"] != geometry.origin():
        raise ValueError("Different geometry protocol")
    modes = [("quick", 0), ("full", 0)]
    if stage == "rest":
        modes.extend(("full", k) for k in range(1, 5))
    active = set()
    for mode, fold in modes:
        active.update(oof.read(path / mode / str(fold) / "geometry.json")["active"])
    return sources["files"], active


def run(root, selected, config, stage, sources, active):
    folder = root / "nearprobe/checks"
    parent = Parent(config["parent"])
    all_members = equal.load_candidates(strongweight.candidates(3, True))
    start = perf_counter()
    files, size, seconds = {}, 0, 0.0
    for i, c in enumerate(selected, 1):
        x = make_input(c, {}, SEED)
        masks, _ = geometry.read_record(root, x, sources[c.case_id])
        names = nearweight.panel(x)
        members = {n: all_members[n] for n in names}
        if stage == "pilot":
            previous = memo.original(x, parent.raw(x))
            if not all(
                np.array_equal(p.inner, masks[j]) for j, p in enumerate(previous)
            ):
                raise ValueError("Different #61 prefix")
        # Never compute the two existing checks or count a fallback twice.
        seen = {m.tobytes() for m in masks[:2]}
        for inner in masks[2 : 8 if x.mask_kind in active else 4]:
            if inner.tobytes() in seen:
                continue
            seen.add(inner.tobytes())
            key, sha, used, elapsed = generate(
                folder, memo.hide(x, inner), inner, members, config["origin"]
            )
            files[key] = sha
            size += used
            seconds += elapsed
        if i % 25 == 0:
            print(
                i,
                len(selected),
                len(files),
                round(perf_counter() - start, 1),
                flush=True,
            )
    stats = {
        "cases": len(selected),
        "ids": digest(sorted(c.case_id for c in selected)),
        "active": sorted(active),
        "checks": len(files),
        "bytes": size,
        "member_seconds": seconds,
        "wall": perf_counter() - start,
    }
    print(stats, flush=True)
    return dict(config, files=files, **stats)


def main(root, source, parent, stage, shard, shards, merge):
    if not 0 <= shard < shards <= 4:
        raise ValueError("Expected 1 to 4 disjoint shards")
    path = root / "nearprobe"
    cases = oof.dataset(source, root)
    config = source_info(parent)
    sources, active = settings(path, stage)
    pilot = finalmix_generate.pilot_cases(cases)
    if stage == "pilot":
        save_json(path / "pilot.json", run(root, pilot, config, stage, sources, active))
        return
    gate = oof.read(path / "pilot.json")
    if gate["origin"] != config["origin"] or gate["ids"] != digest(
        sorted(c.case_id for c in pilot)
    ):
        raise ValueError("Missing pilot on 30 Train examples")
    train = data.select(cases, "full", 0, "train")
    selected = train
    if stage == "rest":
        # Only visit old cases again if a further Train enables a new geometry.
        old = oof.read(path / "probes-train.json")
        extra = active - set(old["active"])
        selected = [c for c in cases if c.fold in (0, 1) or c.mask_kind in extra]
    if not merge:
        result = run(root, selected[shard::shards], config, stage, sources, active)
        save_json(path / f"probes-{stage}-{shard}.json", result)
        return
    files = {} if stage == "train" else dict(old["files"])
    for s in range(shards):
        record = oof.read(path / f"probes-{stage}-{s}.json")
        if (
            record["ids"] != digest(sorted(c.case_id for c in selected[s::shards]))
            or record["active"] != sorted(active)
            or any(record[k] != v for k, v in config.items())
            or any(files[k] != v for k, v in record["files"].items() if k in files)
        ):
            raise ValueError("Changed or incomplete probe shards")
        files.update(record["files"])
    if any(files[k] != v for k, v in gate["files"].items()):
        raise ValueError("Pilot not reused exactly")
    save_json(
        path / f"probes-{stage}.json", dict(config, files=files, active=sorted(active))
    )
    print("New checks", len(files), flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("pilot", "train", "rest"))
    for name in ("root", "source", "parent"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--shard", type=int, default=0)
    parser.add_argument("--shards", type=int, default=1)
    parser.add_argument("--merge", action="store_true")
    main(**vars(parser.parse_args()))
