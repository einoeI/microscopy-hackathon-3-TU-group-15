"""#79. Select one local rule on the three grouped Train partitions per rotation."""

import argparse
from pathlib import Path
from time import perf_counter

import numpy as np

from examples import holeweight as hw
from examples import holeweight_inputs as inputs
from examples import nearweight, regionweight
from examples import regionweight_probes as probes
from research import finalists, regionweight_check, regionweight_fit, selector_fit
from research import lookup_oof as oof
from research import regionweight_data as rd
from research.fixedweight_fit import case_weights
from trustfill import data, runner
from trustfill.api import DATASETS, MASKS
from trustfill.storage import checksum, digest, save_json

ORDER = (nearweight.BASE, *hw.BASES.values(), *hw.GRID)
SPLITS = [("full", k) for k in range(5)] + [("quick", 0)]


def select(rows):
    if len({c.case_id for c, _ in rows}) != len(rows) or len(
        {(c.dataset, c.mask_kind) for c, _ in rows}
    ) != len(DATASETS) * len(MASKS):
        raise ValueError("Missing cells or duplicate Train cases")
    values = np.array([[s[k] for k in ORDER] for _, s in rows])
    if not np.isfinite(values).all() or np.any(values < 0):
        raise ValueError("Invalid Train losses")
    scores = dict(zip(ORDER, case_weights(rows) @ values, strict=True))

    def simplest(keys):
        limit = min(scores[k] for k in keys) * 1.001
        return next(key for key in keys if scores[key] <= limit)

    return {"scores": scores, "choice": simplest(hw.GRID), "free": simplest(ORDER)}


def train_losses(case, view):
    """Only this Train scorer reads H. Simulate the runner's Float32 handoff."""
    target = case.truth[case.holdout].astype(float)
    span = np.ptp(case.truth[np.isfinite(case.truth)].astype(float)) or 1.0

    def loss(mean):
        error = (mean[case.holdout].astype(np.float32) - target) / span
        return float(np.sqrt(np.mean(error**2)))

    result = {name: loss(view.control(level)) for level, name in hw.BASES.items()}
    for key, (level, _, _) in hw.GRID.items():
        result[key] = (
            result[hw.BASES[level]] if view.count == 1 else loss(view.predict(key).mean)
        )
    return result


def sources(region, stage1, bank, cases, mode, k):
    """Recheck #76's grouped solver choice and #77's fixed #61 Train losses."""
    model, log = regionweight_check.checked_model(region, bank, cases, mode, k)
    if model["choice"] != {
        "rule": "self",
        "level": 3,
        "ridge": regionweight.RIDGE,
    } or model["panels"] != {d: hw.panel(d) for d in DATASETS}:
        raise ValueError("Unexpected #76 panel or policy")
    folder = stage1 / "nearweight" / mode / str(k)
    prior = oof.read(folder / "training.json")
    scores = oof.read(folder / "losses.json")
    if (
        prior["losses_sha256"] != checksum(folder / "losses.json")
        or prior["grid"] != [[n, list(v)] for n, v in nearweight.GRID.items()]
        or any(
            prior[key] != log[key]
            for key in (
                "manifest",
                "seed",
                "mode",
                "outer_fold",
                "train_ids_sha256",
                "train_groups",
            )
        )
        or scores.keys() != {c.case_id for c in data.select(cases, mode, k, "train")}
    ):
        raise ValueError("Mismatched #77 Train scores")
    return (
        model["panels"],
        scores,
        {
            "region_model": log["sha256"],
            "strong_losses": prior["losses_sha256"],
        },
    )


def folder(root, mode, fold):
    stage = "quick" if mode == "quick" else "full"
    return root / "holeweight" / stage / str(fold)


def experiment(root, mode, *, cached=True):
    cfg = oof.read("configs/strongweight.json")
    spec = oof.read("configs/holeweight.json")
    parent = regionweight_fit.settings()
    methods = {"axes": cfg["methods"]["axes"]}
    for variant in hw.VARIANTS:
        params = {"variant": variant, "candidates": parent["candidates"]}
        resources = parent["method"]["sources"] + spec["sources"]
        if cached:
            params["memo"] = str(root.resolve() / "holeweight/memo.json")
            resources.append(params["memo"])
            info = oof.read(params["memo"])
            resources.append(info["parent"])
            if info["extra"]:
                resources.append(info["extra"])
        methods[variant] = dict(
            spec,
            sources=resources,
            params=params,
            checkpoint=str(folder(root.resolve(), mode, "{fold}") / "model.pt"),
        )
    return dict(cfg, mode=mode, methods=methods)


def check(root, cases):
    work = root / "holeweight"
    gate = oof.read(work / "freeze.json")
    if gate["memo"] != checksum(work / "memo.json"):
        raise ValueError("Different input memo")
    for mode, k in SPLITS:
        directory = folder(root, mode, k)
        config = experiment(root, mode)
        roles = runner.split(cases, config, k)
        entry = {"checkpoint": True, mode: gate["models"][mode]}
        finalists.check_model(config["methods"][hw.VARIANTS[0]], entry, mode, k, roles)
        log = oof.read(directory / "training.json")
        model = oof.read(directory / "model.pt")
        losses = oof.read(directory / "losses.json")
        rows = [(c, losses[c.case_id]) for c in roles["train"]]
        result = select(rows)
        if (
            len(rows) != len(losses)
            or log["losses_sha256"] != checksum(directory / "losses.json")
            or any(
                log["train_" + key] != v
                for key, v in selector_fit.membership(rows).items()
            )
            or log["grid"] != [[n, list(v)] for n, v in hw.GRID.items()]
            or log["free"] != result["free"]
            or log["choice"] != model["choice"]
            or model["choice"] != result["choice"]
            or model["count"] != gate["count"]
            or model["panels"] != {d: hw.panel(d) for d in DATASETS}
            or any(
                abs(log["scores"][key] - result["scores"][key]) > 1e-14 for key in ORDER
            )
        ):
            raise ValueError(f"{mode}/{k}: inconsistent Train decision")


def extension(extra, stage2, parent, index):
    """Bind the #93 index to the exact generator, #76, #78 and #69 inputs."""
    # SHA-256 of research/regionprobe_probes.py at 438509b, not of timed outputs.
    generator = "e71bfa0bd40cae1dc69e0459546d949278e60968692725357c41d0b2da4646e7"
    near = stage2 / "nearprobe/probes-rest.json"
    expected = digest([checksum(parent), checksum(near), digest(index), generator])
    original, added = oof.read(parent), oof.read(extra)
    if (
        added["origin"] != expected
        or added["files"].keys() != original["files"].keys()
        or added["panels"] != original["panels"]
        or checksum(near) != oof.read(stage2 / "nearprobe/freeze.json")["memo"]
    ):
        raise ValueError("Incomplete or incompatible #93 extension")
    return probes.Memo(extra, regionweight_fit.settings()["candidates"])


def train(root, source, bank, region, stage1, extra=None, stage2=None, trial=False):
    """Cache per-input losses only after checking each split's Train membership."""
    cases = oof.dataset(source, root)
    work = root / "holeweight"
    oracle = oof.read(work / "oracle.json")
    path = region.resolve() / "regionweight/probes/index.json"
    if (
        oracle["proof"]["parent"] != checksum(path)
        or oracle["proof"]["bank"] != oof.settings()["manifest"]
        or oracle["train"]
        != selector_fit.membership(
            [(c, None) for c in data.select(cases, "full", 0, "train")]
        )
        or (trial and extra)
        or (extra and not stage2)
    ):
        raise ValueError("Incompatible Train-0 experiment")
    first = probes.Memo(path, regionweight_fit.settings()["candidates"])
    index = rd.index_for(bank)
    added = extension(extra, stage2, path, index) if extra else None
    count = 4 if extra else 2
    cache, references = {}, {}
    if not trial and count == 2:
        earlier = oof.read(work / "two.json")
        if earlier["oracle"] != checksum(work / "oracle.json"):
            raise ValueError("Different S2 trial")
        cache.update(earlier["losses"])
        references.update(earlier["outer"])
    hashes = {"quick": [], "full": []}
    for mode, k in SPLITS:
        start = perf_counter()
        panels, strong, prior = sources(region, stage1, bank, cases, mode, k)
        expected = data.select(cases, mode, k, "train")
        train_rows = list(rd.rows_for(bank, cases, mode, k))
        membership = selector_fit.membership(train_rows)
        if membership != selector_fit.membership([(c, None) for c in expected]):
            raise ValueError("Incomplete Train membership")
        parity = None
        if trial:
            parity = oof.read(region / "regionweight/full/0/inner.json")["held"]
        losses = []
        for i, (c, members) in enumerate(train_rows, 1):
            cid, names = c.case_id, panels[c.dataset]
            if cid not in cache:
                x, means = rd.outer(bank, c, members, names)
                key = probes.identity(x)
                sample = inputs.assemble(
                    x, names, means, first(x), added(x) if added else None
                )
                if sample.failed or len(sample.children) != count:
                    raise ValueError(f"{cid}: incomplete checks")
                view = hw.Image(x, sample)
                if parity is not None:
                    w, routes, _ = view.base(3)
                    known = parity[cid]["weights"]["self"]
                    if (
                        known["w"] != w.tolist()
                        or known["routes"] != routes
                        or oracle["rows"][cid]["groups"] != view.count
                    ):
                        raise ValueError(f"{cid}: changed #76 anchor or geometry")
                cache[cid] = train_losses(c, view)
                references[key] = {
                    n: {j: members[n][j] for j in ("path", "sha256")} for n in names
                }
                if len(cache) % 300 == 0:
                    print(
                        mode,
                        k,
                        i,
                        len(cache),
                        round(perf_counter() - start, 1),
                        flush=True,
                    )
            losses.append(
                (c, {**cache[cid], nearweight.BASE: strong[cid][nearweight.BASE]})
            )
        result = select(losses)
        print(mode, k, result, flush=True)
        if trial:
            save_json(
                work / "two.json",
                {
                    "losses": cache,
                    "outer": references,
                    "result": result,
                    "oracle": checksum(work / "oracle.json"),
                },
            )
            return
        dest = folder(root, mode, k)
        save_json(
            dest / "model.pt",
            {"choice": result["choice"], "panels": panels, "count": count},
        )
        hashes[mode].append(checksum(dest / "model.pt"))
        save_json(dest / "losses.json", {c.case_id: s for c, s in losses})
        save_json(
            dest / "training.json",
            {
                "mode": mode,
                "outer_fold": k,
                "seed": rd.SEED,
                "sha256": hashes[mode][-1],
                "manifest": index["manifest"],
                "bank_sha256": digest(index),
                "seconds": perf_counter() - start,
                "parent_sha256": checksum(path),
                "extra_sha256": checksum(extra) if extra else None,
                "grid": list(hw.GRID.items()),
                "sources": prior,
                "losses_sha256": checksum(dest / "losses.json"),
                "train_images": sorted({c.image_id for c in expected}),
                **{"train_" + key: val for key, val in membership.items()},
                **result,
            },
        )
    if references.keys() != first.hashes.keys() or len(references) != len(cases):
        raise ValueError("Different input identities")
    save_json(
        work / "memo.json",
        {
            "count": count,
            "parent": str(path),
            "parent_sha256": checksum(path),
            "bank": str(bank.resolve()),
            "outer": references,
            "extra": str(extra.resolve()) if extra else None,
            "extra_sha256": checksum(extra) if extra else None,
        },
    )
    for mode in ("quick", "standard", "full"):
        cfg = experiment(root, mode)
        runner.validate(cfg)
        save_json(work / f"{mode}.json", cfg)
    save_json(
        work / "freeze.json",
        {"models": hashes, "count": count, "memo": checksum(work / "memo.json")},
    )
    check(root, cases)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("root", "source", "bank", "region", "stage1"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--extra", type=Path)
    parser.add_argument("--stage2", type=Path)
    parser.add_argument("--trial", action="store_true")
    train(**vars(parser.parse_args()))
