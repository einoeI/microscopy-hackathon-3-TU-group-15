"""#93. Complete random checks 3 and 4 once, after a 30-case Train pilot."""

import argparse
from pathlib import Path
from time import perf_counter

import numpy as np

from examples import fixedweight, nearprobe_masks, nearprobe_memo
from examples import regionweight_probes as probes
from research import finalmix_generate, nearprobe_probes, regionweight_fit
from research import lookup_oof as oof
from research import regionweight_data as rd
from trustfill.adapters import make_input
from trustfill.storage import atomic, checksum, digest, encode, save_json


def inputs(region, near, bank):
    first = region / "regionweight/probes/index.json"
    extra = near / "nearprobe/probes-rest.json"
    parent, index = oof.read(first), oof.read(extra)
    expected = nearprobe_probes.source_info(Path(index["parent"]))
    config = regionweight_fit.settings()["candidates"]
    members = probes.candidates(config)
    catalog = rd.index_for(bank)
    if (
        any(index[k] != v for k, v in expected.items())
        or checksum(extra) != oof.read(near / "nearprobe/freeze.json")["memo"]
        or checksum(first) != oof.read(region / "regionweight/full/0/training.json")["probe_sha256"]
        or parent["failures"]
        or parent["params"] != digest(config)
        or any(m.params != catalog["catalog"][n]["method"].get("params", {})
               for n, m in members.items())
    ):
        raise ValueError("Changed #76/#78 probes or member parameters")
    origin = digest([checksum(first), checksum(extra), digest(catalog), checksum(__file__)])
    return origin, parent, nearprobe_memo.Memo(extra), members


def complete(x, panel, members, previous, memo):
    """Reuse only identical visible inputs. Discard #78's unused biharmonic row."""
    prefix, failed = probes.verify(x, *previous, panel)
    masks = nearprobe_masks.random_masks(x, 4)
    if failed or len(prefix) != 2 or not all(
        np.array_equal(a, b) for (a, _), b in zip(prefix, masks[:2], strict=True)
    ):
        raise ValueError("Different #76 prefix")
    arrays, checks = {}, []
    for i, inner in enumerate(masks[2:]):
        child = nearprobe_memo.hide(x, inner)
        p = memo.extra(child, inner)
        shared = dict(zip(p.record["names"], p.values, strict=True))
        missing = {n: members[n] for n in panel if n not in shared}
        pp, failed, times = probes.run_members(child, missing)
        metadata = {}
        for n in panel:
            if n in shared:
                arrays[f"{i}_{n}"] = shared[n]
                metadata[n] = p.record["members"][n]
                times[n] = p.record["seconds"][n]
            elif n in pp:
                arrays[f"{i}_{n}"] = pp[n].mean[inner]
                metadata[n] = fixedweight.path_metadata(pp[n].metadata)
        checks.append(dict(input=p.record["input"], members=metadata, failed=failed,
                           seconds=times, computed=list(missing)))
    return arrays, checks


def generate(folder, x, panel, members, first, near, origin):
    key = probes.identity(x)
    path = folder / f"{key}.npz"
    if not path.exists():
        arrays, checks = complete(x, panel, members, first(x), near)
        with atomic(path) as tmp:
            np.savez(tmp, key=key, origin=origin, checks=encode(checks), **arrays)
    with np.load(path, allow_pickle=False) as archive:
        if str(archive["key"]) != key or str(archive["origin"]) != origin:
            raise ValueError("Changed probe inputs")
    return checksum(path), path.stat().st_size


def main(root, source, region, near, bank, action, shard, shards):
    if not 0 <= shard < shards <= 5:
        raise ValueError("Expected 1–5 disjoint shards")
    start = perf_counter()
    cases = oof.dataset(source, root)
    origin, parent, memo, members = inputs(region, near, bank)
    first = probes.Memo(region / "regionweight/probes/index.json",
                        regionweight_fit.settings()["candidates"])
    folder = root / "regionprobe"
    pilot = finalmix_generate.pilot_cases(cases)
    ids = digest(sorted(c.case_id for c in pilot))
    if action != "pilot":
        gate = oof.read(folder / "pilot.json")
        if gate["origin"] != origin or gate["ids"] != ids or len(gate["files"]) != 30:
            raise ValueError("Missing or incompatible pilot")
    if action == "index":
        parts = [oof.read(folder / f"part-{s}.json") for s in range(shards)]
        files = {k: v for part in parts for k, v in part["files"].items()}
        if (any(part["origin"] != origin for part in parts)
            or sum(len(part["files"]) for part in parts) != len(cases)
            or set(files) != {probes.identity(make_input(c, {}, rd.SEED)) for c in cases}
            or any(files[k] != sha for k, sha in gate["files"].items())):
            raise ValueError("Incomplete coverage or changed pilot")
        save_json(folder / "extra/index.json", dict(origin=origin, files=files,
                  params=parent["params"], panels=parent["panels"]))
        print(len(files), sum(part["bytes"] for part in parts))
        return
    selected = pilot if action == "pilot" else cases[shard::shards]
    size, files = 0, {}
    for i, c in enumerate(selected, 1):
        x = make_input(c, {}, rd.SEED)
        sha, used = generate(folder / "extra", x, parent["panels"][c.dataset],
                             members, first, memo, origin)
        files[probes.identity(x)] = sha
        size += used
        if i % 25 == 0:
            print(i, len(selected), round(perf_counter() - start, 1), flush=True)
    name = "pilot" if action == "pilot" else f"part-{shard}"
    info = dict(origin=origin, cases=len(files), bytes=size, wall=perf_counter() - start,
                ids=digest(sorted(c.case_id for c in selected)))
    save_json(folder / f"{name}.json", dict(info, files=files))
    print(info, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("pilot", "generate", "index"))
    for name in ("root", "source", "region", "near", "bank"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--shard", type=int, default=0)
    parser.add_argument("--shards", type=int, default=1)
    main(**vars(parser.parse_args()))
