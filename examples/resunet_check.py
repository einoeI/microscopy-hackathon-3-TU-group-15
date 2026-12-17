"""Short GPU check (#43): holdout loss in train and eval mode on identical fixed batches.

    python -m examples.resunet_check --source ~/microscopy-hackathon/challenge/data \
        --data ~/microscopy-hackathon/data/external/processed --checkpoint runs/weights/resunet-imagenet.pt

Phase 1 fine-tunes both networks briefly on Challenge Train of rotation 1 (standard), phase 2
pretrains them briefly on the external data if --data is given. Afterwards every source gets
fixed batches from that source alone, plus mixed batches where all crop sizes agree. A
batch-independent network has the same loss in both modes and a gap ratio near 0; with batch
statistics the eval-mode output deviates. Writes no checkpoint. Needs runs/v3/dataset.
"""

import argparse
import copy
import json
import time
from pathlib import Path

import numpy as np
import torch

from examples.pretrain_common import (
    FAMILIES,
    ImageSource,
    MaskedImageStream,
    challenge_sources,
    external_sources,
    holdout_loss,
    recover_images,
    train_networks,
)
from examples.resunet import compute_loss, features, load_networks
from trustfill import data
from trustfill.adapters import Examples

SEED = 152026
FIXED_BATCHES = 3


@torch.no_grad()
def compare_modes(
    networks: dict[str, torch.nn.Module],
    sources: dict[str, list[ImageSource]],
    batch_size: int,
    device: torch.device,
    autocast_dtype: torch.dtype | None,
) -> dict[str, dict[str, float]]:
    """Holdout loss of the fill, train mode and eval mode, and the relative output gap.

    Args:
        networks: network per family.
        sources: image sources per family.
        batch_size: samples per fixed batch.
        device: computation device.
        autocast_dtype: mixed precision type or None.

    Returns:
        Per "<family>/<source or mixed>": axes_fill, train_mode and eval_mode losses and
        gap_over_correction = |train output - eval output| / |eval output - fill|.
    """
    rng = np.random.default_rng(SEED)
    result = {}
    for family, family_sources in sources.items():
        groups = {
            source.name: [MaskedImageStream([source], features, batch_size, SEED).batch(rng) for _ in range(FIXED_BATCHES)]
            for source in family_sources
        }
        mixed = MaskedImageStream(family_sources, features, batch_size, SEED)
        if len(family_sources) > 1 and len(mixed.size_groups) == 1:
            groups["mixed"] = [mixed.batch(rng) for _ in range(FIXED_BATCHES)]
        for name, batches in groups.items():
            values = {"axes_fill": [], "train_mode": [], "eval_mode": [], "gap_over_correction": []}
            for batch in batches:
                batch = {key: value.to(device) for key, value in batch.items()}
                fill = batch["inputs"][:, 0, :, :]
                with torch.autocast(device.type, dtype=autocast_dtype, enabled=autocast_dtype is not None):
                    evaluation = networks[family].eval()(batch["inputs"]).float()
                    training = copy.deepcopy(networks[family]).train()(batch["inputs"]).float()
                values["axes_fill"].append(holdout_loss(fill, batch).item())
                values["train_mode"].append(holdout_loss(training, batch).item())
                values["eval_mode"].append(holdout_loss(evaluation, batch).item())
                values["gap_over_correction"].append(
                    ((training - evaluation).norm() / (evaluation - fill).norm().clamp_min(1e-12)).item())
            result[f"{family}/{name}"] = {key: round(float(np.mean(items)), 5) for key, items in values.items()}
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", type=Path, required=True, help="Challenge data directory")
    parser.add_argument("--data", type=Path, help="processed external archives; enables phase 2")
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--steps", type=int, default=150)
    parser.add_argument("--batch-size", type=int, default=8)
    parser.add_argument("--external-batch-size", type=int, default=16)
    parser.add_argument("--lr", type=float, default=0.0003)
    parser.add_argument("--external-lr", type=float, default=0.001)
    parser.add_argument("--device", default="cuda" if torch.cuda.is_available() else "cpu")
    parser.add_argument("--precision", choices=("float32", "float16", "bfloat16"), default="float16")
    parser.add_argument("--workers", type=int, default=4)
    args = parser.parse_args()
    device = torch.device(args.device)
    precision = args.precision if device.type == "cuda" else "float32"
    autocast_dtype = {"float16": torch.float16, "bfloat16": torch.bfloat16}.get(precision)
    manifest, cases = data.load(args.source, Path("runs/v3/dataset"))
    images = recover_images(Examples(data.select(cases, "standard", 0, "train"), {}, SEED))
    phases = {"finetune": ({family: challenge_sources(images, family) for family in FAMILIES}, args.batch_size, args.lr)}
    if args.data:
        phases["pretrain"] = (
            {family: external_sources(args.data, family, False) for family in FAMILIES},
            args.external_batch_size,
            args.external_lr,
        )
    print(json.dumps({"manifest": manifest, "train_images": {key: len(value) for key, value in images.items()}}), flush=True)
    for phase, (sources, batch_size, lr) in phases.items():
        torch.manual_seed(SEED)
        start = time.perf_counter()
        networks = load_networks(args.checkpoint, device)
        streams = {family: MaskedImageStream(sources[family], features, batch_size, SEED) for family in FAMILIES}
        config = {
            "steps": args.steps, "lr": lr, "device": args.device, "precision": precision, "workers": args.workers,
            "log_every": max(1, args.steps // 3), "checkpoint_every": args.steps + 1,
        }
        train_networks(networks, streams, compute_loss, config, Path(f"runs/resume/resunet-check-{phase}"))
        comparison = compare_modes(networks, sources, batch_size, device, autocast_dtype)
        print(json.dumps({"phase": phase, "seconds": round(time.perf_counter() - start, 1), "modes": comparison}, indent=1), flush=True)


if __name__ == "__main__":
    main()
