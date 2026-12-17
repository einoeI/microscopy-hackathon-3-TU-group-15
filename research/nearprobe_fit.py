"""Issue #78. Score stateless rules only on authorized Train rows, then freeze."""

import argparse
from pathlib import Path
from time import perf_counter

import numpy as np

from examples import nearprobe as method
from examples import nearweight
from examples.nearprobe_memo import Memo
from research import finalists, nearprobe_probes, selector_fit
from research import lookup_oof as oof
from research import regionweight_stats as stats
from research import strongweight_oof as bank
from research.fixedweight_fit import case_weights
from research.regionweight_data import SEED
from trustfill import data, runner
from trustfill.adapters import make_input
from trustfill.api import DATASETS, MASKS
from trustfill.storage import checksum, digest, save_json

BASE = nearweight.BASE
OPTIONS = (*method.GRID, *method.CONTROL.values())


def select(rows):
    if (
        len({(c.dataset, c.mask_kind) for c, _ in rows}) != len(DATASETS) * len(MASKS)
        or len({c.case_id for c, _ in rows}) != len(rows)
        or any(set(v) != set(OPTIONS) for _, v in rows)
    ):
        raise ValueError("Incomplete Train cases, options or cells")
    matrix = np.array([[v[key] for key in OPTIONS] for _, v in rows])
    if not np.isfinite(matrix).all() or (matrix < 0).any():
        raise ValueError("Invalid training loss")
    scores = dict(zip(OPTIONS, case_weights(rows) @ matrix, strict=True))

    def simplest(keys):
        limit = min(scores[k] for k in keys) * 1.001
        return next(k for k in keys if scores[k] <= limit)

    return {
        "scores": scores,
        "choice": simplest(tuple(method.GRID)),
        "free": simplest((BASE, *method.GRID)),
        "beats_both": [
            k
            for k, control in method.CONTROL.items()
            if scores[k] < min(scores[control], scores[BASE])
        ],
    }


def score_case(c, members, memo, active):
    x = make_input(c, {}, SEED)
    estimates = method.Checks(x, 4, active, memo=memo)
    for n, mean in estimates.means.items():
        if oof.mean_hash(mean) != members[n]["sha256"]:
            raise ValueError(f"{c.case_id}: unpaired {n} input")
    # Only the Train scorer opens H. Float32 rounding matches the runner.
    values = np.stack([estimates.means[n][c.holdout] for n in estimates.names]).astype(
        float
    )
    target = c.truth[c.holdout].astype(float)
    span = np.ptp(c.truth[np.isfinite(c.truth)].astype(float)) or 1.0

    def loss(option, random):
        fit = estimates.trial(option, random=random).fit
        pred = sum(w * v for w, v in zip(fit.weights, values, strict=True))
        err = (pred.astype(np.float32) - target) / span
        return float(np.sqrt(np.mean(err**2)))

    result = {}
    for key, control in method.CONTROL.items():
        result[control] = loss(key, True)
        result[key] = loss(key, False) if c.mask_kind in active else result[control]
    return result


def signature(index):
    return digest([checksum(index), checksum(method.__file__), checksum(__file__)])


def compute(root, cases, stage, shard, shards):
    path = root / "nearprobe"
    index = path / f"probes-{stage}.json"
    memo = Memo(index)
    cfg = oof.read(index)
    if cfg["origin"] != nearprobe_probes.source_info(Path(cfg["parent"]))["origin"]:
        raise ValueError("Different probe protocol")
    # #61 masks and member predictions are fixed per input. Reuse an existing
    # loss only if the new rotation independently identifies this case as Train.
    active = set(cfg["active"])
    old = (
        set()
        if stage == "train"
        else set(oof.read(path / "probes-train.json")["active"])
    )
    folds = [0] if stage == "train" else range(1, data.FOLDS)
    required = {}
    for k in folds:
        for c, members in bank.inner_rows(memo.parent.bank, cases, "full", k):
            if stage == "train" or c.fold in (0, 1) or c.mask_kind in active - old:
                required.setdefault(c.case_id, (c, members))
    selected = list(required.values())[shard::shards]
    scores = {}
    start = perf_counter()
    for i, (c, members) in enumerate(selected, 1):
        scores[c.case_id] = score_case(c, members, memo, active)
        if i % 100 == 0:
            print(i, len(selected), round(perf_counter() - start, 1), flush=True)
    save_json(
        path / f"losses-{stage}-{shard}.json",
        {"scores": scores, "signature": signature(index)},
    )
    print(shard, len(scores), perf_counter() - start, flush=True)


def directory(root, mode, fold):
    stage = "quick" if mode == "quick" else "full"
    return root / "nearprobe" / stage / str(fold)


def experiment(root, mode, *, cached=True):
    common = oof.read("configs/strongweight.json")
    methods = {"axes": common["methods"]["axes"]}
    for name in method.VARIANTS:
        spec = oof.read("configs/nearprobe.json")["method"]
        params = {"variant": name}
        if cached:
            index = root.resolve() / "nearprobe/probes-rest.json"
            params["memo"] = str(index)
            spec["sources"].extend([str(index), oof.read(index)["parent"]])
        methods[name] = dict(
            spec,
            params=params,
            checkpoint=str(directory(root.resolve(), mode, "{fold}") / "model.pt"),
        )
    return dict(common, mode=mode, methods=methods)


def contrasts(rows):
    """Both coordinates are NRMSE: unweighted checks, then the r-weighted pair."""
    result = {}
    for label, keys in {
        "random_count": ("random_four", "random_four_r", BASE, "random_two_r"),
        "two": ("two", "two_r", BASE, "random_two_r"),
        "four": ("four", "four_r", "random_four", "random_four_r"),
        "ring_count": ("four", "four_r", "two", "two_r"),
    }.items():
        pairs = [(c, [v[k] for k in keys]) for c, v in rows]
        result[label] = stats.subsets(pairs)
        for mask in MASKS:
            result[label][mask] = stats.paired(
                [(c, v) for c, v in pairs if c.mask_kind == mask]
            )
    return result


def freeze(root, cases, stage, shards):
    path = root / "nearprobe"
    index = path / f"probes-{stage}.json"
    cfg = oof.read(index)
    current, losses = {}, {}
    stamp = signature(index)
    for shard in range(shards):
        record = oof.read(path / f"losses-{stage}-{shard}.json")
        if record["signature"] != stamp or current.keys() & record["scores"].keys():
            raise ValueError("Incompatible Train partitions")
        current.update(record["scores"])
    modes = [("full", 0), ("quick", 0)]
    if stage == "rest":
        modes = [("full", k) for k in range(1, data.FOLDS)]
        old = oof.read(path / "scores-train.json")
        if old["signature"] != signature(path / "probes-train.json"):
            raise ValueError("Changed Train 0 evidence")
        losses.update(old["scores"])
    losses.update(current)
    requested = cases if stage == "rest" else data.select(cases, "full", 0, "train")
    if losses.keys() != {c.case_id for c in requested}:
        raise ValueError("Incomplete scores")
    save_json(path / f"scores-{stage}.json", {"signature": stamp, "scores": losses})
    parent = Path(cfg["parent"]).parent
    for mode, fold in modes:
        dest = directory(root, mode, fold)
        geo = oof.read(dest / "geometry.json")
        train = data.select(cases, mode, fold, "train")
        ids = sorted(c.case_id for c in train)
        if geo["ids"] != digest(ids) or not set(geo["active"]) <= set(cfg["active"]):
            raise ValueError("Incorrect geometry Train split")
        baseline = oof.read(parent / mode / str(fold) / "losses.json")
        if sorted(baseline) != ids:
            raise ValueError("Incorrect #77 Train membership")
        rows = []
        for c in train:
            s = dict(losses[c.case_id])
            if c.mask_kind not in geo["active"]:
                for key, control in method.CONTROL.items():
                    s[key] = s[control]
            reference = baseline[c.case_id]
            if s[BASE] != reference[BASE] or s["random_two_r"] != reference["ratio"]:
                raise ValueError(f"{c.case_id}: different #61/#77 loss")
            rows.append((c, s))
        result = select(rows)
        model = {"choice": result["choice"], "active": geo["active"]}
        save_json(dest / "model.pt", model)
        save_json(dest / "losses.json", {c.case_id: s for c, s in rows})
        log = {
            "sha256": checksum(dest / "model.pt"),
            "outer_fold": fold,
            "mode": mode,
            "seed": SEED,
            "manifest": oof.settings()["manifest"],
            "train_images": sorted({c.image_id for c in train}),
            **{f"train_{k}": v for k, v in selector_fit.membership(rows).items()},
            "geometry_sha256": checksum(dest / "geometry.json"),
            "losses_sha256": checksum(dest / "losses.json"),
            "signature": stamp,
            **result,
        }
        save_json(dest / "training.json", log)
        if mode == "full":
            save_json(dest / "contrasts.json", contrasts(rows))
        print(mode, fold, result, log["sha256"], flush=True)
    if stage == "rest":
        for mode in ("quick", "standard", "full"):
            config = experiment(root, mode)
            runner.validate(config)
            save_json(path / f"{mode}.json", config)
        files = {
            f"{mode}/{k}": checksum(directory(root, mode, k) / "training.json")
            for mode, count in (("quick", 1), ("full", data.FOLDS))
            for k in range(count)
        }
        save_json(path / "freeze.json", {"training": files, "memo": checksum(index)})
        check(root, cases)


def check(root, cases):
    path = root / "nearprobe"
    gate = oof.read(path / "freeze.json")
    if gate["memo"] != checksum(path / "probes-rest.json"):
        raise ValueError("Changed probe index")
    for mode, count in (("quick", 1), ("full", data.FOLDS)):
        cfg = experiment(root, mode)
        hashes = [checksum(directory(root, mode, k) / "model.pt") for k in range(count)]
        for fold in range(count):
            dest = directory(root, mode, fold)
            roles = runner.split(cases, cfg, fold)
            finalists.check_model(
                cfg["methods"][method.VARIANTS[0]],
                {"checkpoint": True, mode: hashes},
                mode,
                fold,
                roles,
            )
            log = oof.read(dest / "training.json")
            losses = oof.read(dest / "losses.json")
            rows = [(c, losses[c.case_id]) for c in roles["train"]]
            result = select(rows)
            geo = oof.read(dest / "geometry.json")
            stage = "rest" if fold else "train"
            if (
                gate["training"][f"{mode}/{fold}"] != checksum(dest / "training.json")
                or log["geometry_sha256"] != checksum(dest / "geometry.json")
                or geo["ids"] != digest(sorted(c.case_id for c, _ in rows))
                or log["signature"] != signature(path / f"probes-{stage}.json")
                or log["losses_sha256"] != checksum(dest / "losses.json")
                or log["train_ids_sha256"]
                != selector_fit.membership(rows)["ids_sha256"]
                or len(rows) != len(losses)
                or any(result[k] != log[k] for k in result)
                or oof.read(dest / "model.pt")
                != {"choice": result["choice"], "active": geo["active"]}
            ):
                raise ValueError(f"Different selection: {mode}/{fold}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("train", "rest", "check"))
    for name in ("root", "source"):
        parser.add_argument("--" + name, type=Path, required=True)
    parser.add_argument("--shard", type=int, default=0)
    parser.add_argument("--shards", type=int, default=1)
    parser.add_argument("--merge", action="store_true")
    args = parser.parse_args()
    if not 0 <= args.shard < args.shards <= 4:
        parser.error("Expected 1 to 4 disjoint shards")
    all_cases = oof.dataset(args.source, args.root)
    if args.stage == "check":
        check(args.root, all_cases)
    elif args.merge:
        freeze(args.root, all_cases, args.stage, args.shards)
    else:
        compute(args.root, all_cases, args.stage, args.shard, args.shards)
