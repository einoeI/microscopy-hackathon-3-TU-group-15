"""Bind the #76 folds and the evidence from the two probe banks. No selection."""

import argparse
import shutil
from pathlib import Path

import numpy as np

from examples import nearprobe_masks, regionprobe, regionweight_probes
from research import finalists, regionprobe_probes, regionweight_check, regionweight_fit
from research import lookup_oof as oof
from research import regionweight_data as rd
from research.fixedweight_fit import case_weights
from research.lookup_fit import id_hash
from trustfill import data, runner
from trustfill.adapters import checked_prediction, make_input
from trustfill.storage import checksum, digest, save_json

MAIN, IMAGE = "regionprobe", "regionprobe_l1"


def experiment(root, mode, *, cached=True):
    cfg = regionweight_fit.experiment(root, mode, cached=False)
    base = cfg["methods"]["regionweight"]
    spec = oof.read("configs/regionprobe.json")
    methods = {"axes": cfg["methods"]["axes"]}
    for name, level in spec["levels"].items():
        params = {
            "candidates": base["params"]["candidates"],
            "checks": 4,
            "level": level,
        }
        sources = base["sources"] + spec["method"]["sources"]
        if cached:
            params["memo"] = str(root.resolve() / "regionprobe/memo.json")
            memo = oof.read(params["memo"])
            sources.extend([params["memo"], memo["first"], memo["extra"]])
        methods[name] = dict(
            spec["method"],
            sources=sources,
            params=params,
            checkpoint=base["checkpoint"],
        )
    return dict(cfg, methods=methods)


def prepare(root, cases, region, near, bank):
    """Import the six frozen models, including adjacent Train records. No fitting."""
    folder = root / MAIN
    origin, parent, near_memo, _ = regionprobe_probes.inputs(region, near, bank)
    first = region.resolve() / "regionweight/probes/index.json"
    extra = folder.resolve() / "extra/index.json"
    new = oof.read(extra)
    if (
        new["origin"] != origin
        or new["panels"] != parent["panels"]
        or parent["files"]
        != {key: pair[0] for key, pair in near_memo.parent.hashes.items()}
    ):
        raise ValueError("Mismatched probe provenance")
    entry = oof.read("configs/regionweight-finalist.json")
    for mode in ("full", "quick"):
        for k, expected in enumerate(entry[mode]):
            model, log = regionweight_check.checked_model(region, bank, cases, mode, k)
            if (
                log["sha256"] != expected
                or model["choice"]["rule"] != "self"
                or model["panels"] != new["panels"]
            ):
                raise ValueError("Different #76 checkpoint or candidates")
            destination = regionweight_fit.folder(root, mode, k)
            destination.mkdir(parents=True, exist_ok=True)
            for name in ("model.pt", "training.json"):
                shutil.copyfile(
                    regionweight_fit.folder(region, mode, k) / name, destination / name
                )

    outer = {}
    for k in range(data.FOLDS):
        # Like #77, keep only the path and hash of each stateless Train mean.
        for c, members in rd.rows_for(bank, cases, "full", k, "train"):
            key = regionweight_probes.identity(make_input(c, {}, rd.SEED))
            outer[key] = {
                n: {field: members[n][field] for field in ("path", "sha256")}
                for n in new["panels"][c.dataset]
            }
    if (
        len(outer) != len(cases)
        or outer.keys() != parent["files"].keys()
        or outer.keys() != new["files"].keys()
    ):
        raise ValueError("Incomplete pairing of visible inputs")
    save_json(
        folder / "memo.json",
        {
            "bank": str(bank.resolve()),
            "outer": outer,
            "first": str(first),
            "extra": str(extra),
            "first_sha256": checksum(first),
            "extra_sha256": checksum(extra),
        },
    )
    for mode in ("quick", "standard", "full"):
        cfg = experiment(root, mode)
        runner.validate(cfg)
        save_json(folder / f"{mode}.json", cfg)


def train_case(c, model, memo):
    """Only Train scoring uses H. Both arms share the same verified Float32 means."""
    x = make_input(c, {}, rd.SEED)
    panel = model["panels"][c.dataset]
    cell = model["cells"][c.dataset][c.mask_kind]
    masks = nearprobe_masks.random_masks(x, 4)
    means, failed, arrays, records = memo.inputs(x, panel, 4)
    result = {}
    for count in (2, 4):
        inputs = means, failed, arrays, records[:count]
        pred = regionprobe.mix(x, panel, cell, 3, masks[:count], inputs)
        mu = checked_prediction(x, pred).mean
        residuals = rd.loss_inputs(c, {"mu": mu}, ["mu"])
        result[str(count)] = float(np.sqrt(np.mean(residuals**2)))
        result[f"sha{count}"] = oof.mean_hash(mu)
    return result


def compare_train(root, cases, shard, shards, merge):
    """The self-only recipe is identical in all five folds. Reuse each loss on Train only."""
    folder = root / MAIN
    cfg = experiment(root, "full")
    method = cfg["methods"][MAIN]
    entry = oof.read("configs/regionweight-finalist.json")
    params = method["params"]
    paths = method["sources"]
    origin = digest([checksum(p) for p in paths] + [checksum(regionprobe.__file__)])
    cache = {}
    if not merge:
        memo = regionprobe.Memo(params["memo"], params["candidates"])
    else:
        for i in range(shards):
            part = oof.read(folder / f"losses-{i}.json")
            if part["origin"] != origin or cache.keys() & part["losses"].keys():
                raise ValueError("Mixed or repeated Train evidence")
            cache.update(part["losses"])
    report = {}
    for k in range(data.FOLDS):
        roles = runner.split(cases, cfg, k)
        finalists.check_model(method, entry, "full", k, roles)
        model = oof.read(method["checkpoint"].format(fold=k))
        if not merge:
            for c in roles["train"]:
                if c.case_id not in cache and c.fold % shards == shard:
                    cache[c.case_id] = train_case(c, model, memo)
            print(k, len(cache), flush=True)
            continue
        rows = [(c, [cache[c.case_id][n] for n in ("2", "4")]) for c in roles["train"]]
        two, four = case_weights(rows) @ np.asarray([v for _, v in rows])
        report[str(k)] = {
            "cases": len(rows),
            "ids": id_hash(c.case_id for c, _ in rows),
            "two": two,
            "four": four,
            "beats_two": four < two,
        }
    if not merge:
        save_json(folder / f"losses-{shard}.json", {"origin": origin, "losses": cache})
        return
    if cache.keys() != {c.case_id for c in cases}:
        raise ValueError("Missing or unexpected Train case")
    save_json(
        folder / "train.json", {"origin": origin, "folds": report, "losses": cache}
    )
    print(report, flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "train"))
    for name in ("root", "source", "region", "near", "bank"):
        parser.add_argument("--" + name, type=Path, required=name in ("root", "source"))
    parser.add_argument("--shard", type=int, default=0)
    parser.add_argument("--shards", type=int, default=1)
    parser.add_argument("--merge", action="store_true")
    a = parser.parse_args()
    dataset = oof.dataset(a.source, a.root)
    if a.action == "prepare":
        prepare(a.root, dataset, a.region, a.near, a.bank)
    else:
        if not 0 <= a.shard < a.shards <= 5:
            parser.error("Expected 1–5 disjoint shards")
        compare_train(a.root, dataset, a.shard, a.shards, a.merge)
