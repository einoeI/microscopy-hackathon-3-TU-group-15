"""One frozen reconstruction per channel and mask, with two fixed controls."""

import json
from dataclasses import replace
from pathlib import Path

from examples import fourier, nlm, patch, patch_control
from trustfill.api import DATASETS, MASKS, Input, Prediction, Reconstructor
from trustfill.reference import axes

# Static imports make the runner fingerprint all inference code. No bank, IDs,
# split information, truth or reference scores are needed to reconstruct a case.
PREDICT = {
    "axes": axes,
    "patch_smooth": patch_control.smooth,
    "nlm": nlm.predict,
    "patch": patch.predict,
    "fourier": fourier.predict,
}


def candidates(dataset: str) -> tuple[str, ...]:
    return tuple(n for n in PREDICT if n != "fourier" or dataset == "stem")


def choice(model: dict, policy: str, dataset: str, mask: str) -> tuple[str, str]:
    if dataset not in DATASETS or mask not in MASKS:
        raise ValueError(f"Unknown lookup cell {dataset}/{mask}")
    if policy == "fixed":
        return model["fixed"], "fixed"
    if policy == "channel":
        return model["channels"][dataset], "channel"
    if policy != "lookup":
        raise ValueError(f"Unknown lookup policy {policy}")
    cell = model["cells"][dataset][mask]
    return cell["selected"], cell["route"]


def build(config: dict) -> Reconstructor:
    """Load a single fold's small JSON checkpoint and run only its chosen member."""
    model = json.loads(Path(config["checkpoint"]).read_text(encoding="utf-8"))
    policy = config["policy"]
    for dataset in DATASETS:
        for mask in MASKS:
            name, _ = choice(model, policy, dataset, mask)
            if name not in candidates(dataset):
                raise ValueError(f"{name} cannot predict {dataset}/{mask}")

    def predict(x: Input) -> Prediction:
        name, route = choice(model, policy, x.dataset, x.mask_kind)
        member = PREDICT[name](replace(x, config=model["params"][name].copy()))
        return Prediction(
            member.mean,
            metadata={"selected": name, "route": route, "member": member.metadata},
        )

    return predict
