"""Train two convex pixel gates with nested, grouped stopping times (#40)."""

import argparse
import resource
import shutil
import time
from collections import Counter
from pathlib import Path

import numpy as np
import torch

from examples import pixel
from research import lookup_oof as oof
from research.selector_fit import inner_splits, membership
from trustfill import data, runner
from trustfill.adapters import make_input
from trustfill.api import DATASETS
from trustfill.storage import atomic, checksum, digest, fingerprint, save_json


def case_weights(cases):
    """Equal cells, then images per cell, then repetitions per image."""
    counts = Counter((c.dataset, c.mask_kind, c.image_id) for c in cases)
    images = Counter((d, m) for d, m, _ in counts)
    return np.array(
        [
            1
            / (
                len(images)
                * images[c.dataset, c.mask_kind]
                * counts[c.dataset, c.mask_kind, c.image_id]
            )
            for c in cases
        ]
    )


def train_cases(cases, mode, fold):
    # Check all groups, even those not sampled by the Quick calibration.
    common, _ = oof.experiments()
    runner.split(cases, common, fold)
    result = data.select(cases, mode, fold, "train")
    rows = [(c, i) for i, c in enumerate(result)]
    return rows, list(inner_splits(rows, fold))


def example(case, means, seed):
    x = make_input(case, {}, seed)
    base, center, scale = pixel.planes(x.image, x.mask, x.dataset, means)
    h = case.holdout
    if not h.any() or not np.isfinite(case.truth[h]).all():
        raise ValueError(f"Invalid Train targets for {case.case_id}")
    target = np.zeros_like(base[0])
    target[h] = (case.truth[h].astype(float) - center) / scale
    span = np.ptp(case.truth[np.isfinite(case.truth)].astype(float)) or 1.0
    return np.concatenate([base, target[None], h[None]]), scale / span


class Table:
    """Only one outer Train on the device. Generate pair planes per batch."""

    def __init__(self, rows, bank, seed, device):
        shape = rows[0][0].truth.shape
        self.values = torch.empty((len(rows), 9, *shape), device=device)
        ratios, channels = [], []
        for c, i in rows:
            planes, ratio = example(c, bank.means(c), seed)
            self.values[i].copy_(torch.from_numpy(planes))
            ratios.append(ratio)
            channels.append(DATASETS.index(c.dataset))
        self.ratio = torch.tensor(ratios, dtype=torch.float32, device=device)
        self.channels = torch.tensor(channels, device=device)
        self.device = device

    def batch(self, indices, rng=None):
        ix = torch.as_tensor(indices, device=self.device)
        batch = self.values.index_select(0, ix)
        if rng is not None:
            flip = torch.as_tensor(rng.random(len(indices)) < 0.5, device=self.device)
            batch = torch.where(flip[:, None, None, None], batch.flip(-1), batch)
        return batch, self.ratio[ix], self.channels[ix]


def losses(model, batch, ratio, channels, regularization=0.0, training=False):
    """Each image contributes one normalized RMSE, irrespective of |H|."""
    base, target, h = batch[:, :7], batch[:, 7], batch[:, 8].bool()
    w, active, _ = pixel.weights(model, base, channels)
    prediction = (w * base[:, :4]).sum(dim=1)
    count = h.sum((1, 2))
    error = (prediction - target).masked_fill(~h, 0) * ratio[:, None, None]
    mse = error.square().sum((1, 2)) / count
    if not training:
        return mse.sqrt()
    uniform = active.float() / active.sum(dim=1, keepdim=True)
    deviation = (w - uniform[:, :, None, None]).square().sum(dim=1)
    penalty = deviation.masked_fill(~h, 0).sum((1, 2)) / count
    return (mse + 1e-12).sqrt() + regularization * penalty


@torch.inference_mode()
def held_losses(model, table, held, batch_size):
    model.eval()
    indices = [i for _, i in held]
    parts = [
        losses(model, *table.batch(indices[j : j + batch_size]))
        for j in range(0, len(indices), batch_size)
    ]
    values = torch.cat(parts).cpu().numpy()
    if not np.isfinite(values).all():
        raise ValueError("Nonfinite inner score")
    return values


def now(device):
    if torch.device(device).type == "cuda":
        torch.cuda.synchronize()
    return time.perf_counter()


def fit(table, rows, held, kind, seed, spec, epochs, deadline):
    """Fit from scratch. No weights or optimizer state cross an inner split."""
    rng = np.random.default_rng(seed)
    torch.manual_seed(seed)
    model = pixel.network(kind).to(table.device)
    opt = torch.optim.AdamW(
        model.parameters(), lr=spec["learning_rate"], weight_decay=spec["weight_decay"]
    )
    idx = np.array([i for _, i in rows])
    weights = torch.as_tensor(
        case_weights([c for c, _ in rows]) * len(rows),
        dtype=torch.float32,
        device=table.device,
    )
    b = spec["batch"]
    scores, timings = {}, {"fit_s": 0.0, "held_s": 0.0}
    for epoch in range(1, max(epochs) + 1):
        start = now(table.device)
        model.train()
        order = rng.permutation(len(idx))
        for j in range(0, len(rows), b):
            if time.perf_counter() >= deadline:
                raise TimeoutError("Pixel training budget exhausted")
            take = order[j : j + b]
            opt.zero_grad(set_to_none=True)
            values = losses(
                model,
                *table.batch(idx[take], rng),
                regularization=spec["regularization"],
                training=True,
            )
            loss = (weights[torch.as_tensor(take, device=table.device)] * values).mean()
            if not torch.isfinite(loss):
                raise ValueError("Nonfinite Train loss")
            loss.backward()
            torch.nn.utils.clip_grad_norm_(
                model.parameters(), 1.0, error_if_nonfinite=True
            )
            opt.step()
        timings["fit_s"] += now(table.device) - start
        if held and epoch in epochs:
            start = now(table.device)
            scores[epoch] = held_losses(model, table, held, b)
            timings["held_s"] += now(table.device) - start
    return model.eval(), scores, timings


def choose(scores, cases):
    """Pool inner predictions across groups before reducing them to a scalar."""
    weights = case_weights(cases)
    means, stops = {}, {}
    for kind, by_epoch in scores.items():
        means[kind] = {}
        for epoch, values in by_epoch.items():
            if values.shape != weights.shape or not np.isfinite(values).all():
                raise ValueError("Incomplete inner OOF scores")
            means[kind][epoch] = float(np.dot(weights, values))
        stops[kind] = min(means[kind], key=lambda e: (means[kind][e], int(e)))
    winner = min(("point", "cnn"), key=lambda k: means[k][stops[k]])
    return {"errors": means, "epochs": stops, "winner": winner}


def select(table, rows, splits, spec, epochs, deadline):
    scores = {
        kind: {e: np.full(len(rows), np.nan) for e in epochs}
        for kind in spec["architectures"]
    }
    details = []
    for train, held in splits:
        entry = {"fit": membership(train), "held": membership(held), "timings": {}}
        for kind in scores:
            _, predictions, elapsed = fit(
                table, train, held, kind, spec["seeds"][0], spec, epochs, deadline
            )
            entry["timings"][kind] = elapsed
            ix = [i for _, i in held]
            for epoch, values in predictions.items():
                scores[kind][epoch][ix] = values
        details.append(entry)
    result = choose(scores, [c for c, _ in rows])
    return dict(
        result,
        splits=details,
        losses={k: {e: v.tolist() for e, v in scores[k].items()} for k in scores},
    )


def resources():
    return {
        "peak_rss_bytes": resource.getrusage(resource.RUSAGE_SELF).ru_maxrss * 1024,
        "max_allocated_bytes": torch.cuda.max_memory_allocated(),
        "max_reserved_bytes": torch.cuda.max_memory_reserved(),
    }


def plan(pilot, spec):
    """One deterministic resource decision, made without validation scores."""
    estimates = {}
    for limit in spec["check_at"]:
        checks = sum(e <= limit for e in spec["check_at"])
        estimate = 6 * pilot["load_s"] * 2220 / pilot["cases"]
        for timing in pilot["timings"].values():
            per_train = timing["fit_s"] / (2 * pilot["train_cases"])
            per_held = timing["held_s"] / pilot["held_cases"]
            estimate += (18 * 1500 + 10 * 2220) * limit * per_train
            estimate += 18 * 780 * checks * per_held
        estimates[limit] = 1.25 * (estimate + pilot["seconds"])
    feasible = [e for e, cost in estimates.items() if cost <= spec["time_limit_s"]]
    if not feasible:
        raise TimeoutError(
            f"Pilot exceeds training budget even at 2 epochs: {estimates}"
        )
    return {"estimates_s": estimates, "limit": max(feasible)}


def pilot(root, bank, cases, spec, device):
    start = now(device)
    rows, splits = train_cases(cases, "full", 0)
    train, held = splits[0]
    if {c.fold for c, _ in held} != {2}:
        raise ValueError("Expected fold 2 for the pilot")
    table = Table(
        rows, bank.partition("full", 0, "train"), oof.settings()["seed"], device
    )
    stats = {
        "load_s": now(device) - start,
        "cases": len(rows),
        "train_cases": len(train),
        "held_cases": len(held),
        "fit": membership(train),
        "held": membership(held),
        "batch": spec["batch"],
        "bank_sha256": bank.sha256,
        "config_sha256": digest(spec),
        "sources": fingerprint(spec["method"], []),
        "gpu": torch.cuda.get_device_name(),
        "timings": {},
    }
    for kind in spec["architectures"]:
        _, _, timings = fit(
            table,
            train,
            held,
            kind,
            spec["seeds"][0],
            spec,
            [2],
            start + spec["time_limit_s"],
        )
        stats["timings"][kind] = timings
        print(kind, timings, resources(), flush=True)
    stats.update(resources(), seconds=now(device) - start)
    stats.update(plan(stats, spec))
    save_json(root / "pixel" / "pilot.json", stats)
    print("Maximum epochs", stats["limit"], stats["estimates_s"], flush=True)


def directory(root, mode, fold):
    return root / "pixel" / ("quick" if mode == "quick" else "full") / str(fold)


def model_path(folder, kind, seed):
    return folder / f"{kind}-{seed}" / "model.pt"


def save_model(folder, path, model, meta):
    with atomic(path) as tmp:
        torch.save(
            {
                "names": pixel.NAMES,
                "kind": meta["architecture"],
                "state": model.cpu().state_dict(),
            },
            tmp,
        )
    save_json(
        path.with_name("training.json"),
        dict(
            meta,
            sha256=checksum(path),
            inner_sha256=checksum(folder / "inner.json"),
        ),
    )


def fit_outer(root, bank, cases, mode, fold, spec, epochs, deadline, device):
    start = now(device)
    rows, splits = train_cases(cases, mode, fold)
    folder = directory(root, mode, fold)
    table = Table(
        rows, bank.partition(mode, fold, "train"), oof.settings()["seed"], device
    )
    cv = select(table, rows, splits, spec, epochs, deadline)
    save_json(folder / "inner.json", cv)
    print(mode, fold, cv["errors"], cv["winner"], flush=True)
    seeds = spec["seeds"] if mode == "full" and fold < 2 else spec["seeds"][:1]
    for kind in spec["architectures"]:
        for seed in seeds:
            model, _, timings = fit(
                table, rows, [], kind, seed, spec, [cv["epochs"][kind]], deadline
            )
            path = model_path(folder, kind, seed)
            meta = {
                "manifest": oof.settings()["manifest"],
                "config_sha256": digest(spec),
                "bank_sha256": bank.sha256,
                "mode": mode,
                "outer_fold": fold,
                "architecture": kind,
                "seed": seed,
                "epochs": cv["epochs"][kind],
                "selected": kind == cv["winner"] and seed == seeds[0],
                "seconds": timings["fit_s"],
                "torch": str(torch.__version__),
                "train_images": sorted({c.image_id for c, _ in rows}),
                **{f"train_{k}": v for k, v in membership(rows).items()},
            }
            save_model(folder, path, model, meta)
            if meta["selected"]:
                # Real adjacent files, never a detached checkpoint without its origin.
                for name in ("model.pt", "training.json"):
                    with atomic(folder / name) as tmp:
                        shutil.copyfile(path.with_name(name), tmp)
    return dict(
        resources(),
        seconds=now(device) - start,
        winner=cv["winner"],
        epochs=cv["epochs"],
    )


def experiment(root, mode):
    common, _ = oof.experiments()
    path = directory(root.resolve(), mode, "{fold}") / "model.pt"
    method = dict(pixel.settings()["method"], checkpoint=str(path))
    # The factory also reads the adjacent provenance. Bind it to the raw cache.
    folds = range(data.FOLDS) if mode == "full" else [0]
    method["sources"] = [
        *method["sources"],
        str(root.resolve() / "pixel" / "strongweight_oof.py"),
        str(root.resolve() / "pixel" / "index.json"),
        *(str(directory(root.resolve(), mode, k) / "training.json") for k in folds),
    ]
    return dict(
        common, mode=mode, methods={"axes": common["methods"]["axes"], "pixel": method}
    )


def train(root, bank, cases, spec, device):
    start = now(device)
    folder = root / "pixel"
    pilot_stats = oof.read(folder / "pilot.json")
    if (
        pilot_stats["bank_sha256"] != bank.sha256
        or pilot_stats["config_sha256"] != digest(spec)
        or pilot_stats["sources"] != fingerprint(spec["method"], [])
        or pilot_stats["limit"] != plan(pilot_stats, spec)["limit"]
    ):
        raise ValueError("Pilot does not match the current bank or experiment")
    deadline = start + spec["time_limit_s"] - pilot_stats["seconds"]
    epochs = [e for e in spec["check_at"] if e <= pilot_stats["limit"]]
    stats = {}
    for mode, fold in [("quick", 0), *(("full", k) for k in range(data.FOLDS))]:
        stats[f"{mode}/{fold}"] = fit_outer(
            root, bank, cases, mode, fold, spec, epochs, deadline, device
        )
        print(mode, fold, stats[f"{mode}/{fold}"], flush=True)
    for mode in ("quick", "standard", "full"):
        save_json(folder / f"{mode}.json", experiment(root, mode))
    save_json(
        folder / "fits.json",
        dict(
            resources(),
            fits=stats,
            seconds=now(device) - start + pilot_stats["seconds"],
        ),
    )


if __name__ == "__main__":
    from research.pixel_bank import Bank

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", choices=("pilot", "train"))
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--bank", type=Path, required=True)
    args = parser.parse_args()
    pixel.deterministic_cuda()
    torch.cuda.set_per_process_memory_fraction(0.60)
    dataset = oof.dataset(args.source, args.root)
    store = Bank(args.root, args.bank, dataset)
    execute = pilot if args.stage == "pilot" else train
    execute(args.root, store, dataset, pixel.settings(), "cuda")
