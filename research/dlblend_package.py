"""Pack the blend of LaMa, U-Net, diffusion and strongweight for the 122 original images. Local only.

    cd ~/microscopy-hackathon && python -m research.dlblend_package

Needs research.dlblend_weights and the original exports (python -m trustfill export) to be finished. Weights per mask kind are the mean of the
five rotations. Network means are averaged over the five rotations. Sigma uses the team calibration
"distance" on held-out predictions of all five rotations, one per case.
"""

import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from research.dlblend_compare import DATASET, HOME, MEMBERS, SEED, SOURCE
from research.dlblend_weights import load_stack, member_caches
from research import finalists as catalog
from research import finalists_preview as preview
from trustfill import data
from trustfill.adapters import make_input, resolve
from trustfill.api import DATASETS, MASKS, Case, Prediction
from trustfill.calibration import Calibrator
from trustfill.storage import checksum, digest, save_json

NAME = "dlblend"
VARIANT = "je Maske"
EXPORTS = {
    "lama": ("microscopy-hackathon-49", "lama_s4000"),
    "unet": ("microscopy-hackathon-43", "resunet_s1000"),
    "diffusion": ("microscopy-hackathon-23", "diffusion_s5000_distance"),
}


def original_input(image):
    """Build the model input of one original image without synthetic gaps.

    Args:
        image: original image record.

    Returns:
        Input with the original gap as mask.
    """
    case = Case(f"original/{image.dataset}/{image.image_id}", image.dataset, image.image_id, image.group_id, 0,
                image.original_kind, 0, 0, image.truth, np.zeros_like(image.original_mask))
    return make_input(case, {}, SEED)


def strongweight_original(image):
    """Reconstruct one original image with strongweight.

    Args:
        image: original image record.

    Returns:
        (image id, mean of shape (height, width)).
    """
    method = json.loads(Path("configs/strongweight.json").read_text())["methods"]["strongweight"]
    predict = resolve(method["factory"])(dict(method["params"]))
    x = original_input(image)
    return image.image_id, np.where(x.mask, predict(x).mean, x.image)


def network_originals():
    """Average the exported original reconstructions over the five rotations.

    Returns:
        (means by network and image id, export folder names).
    """
    means, sources = {}, {}
    for member, (folder, method) in EXPORTS.items():
        totals = {}
        for fold in range(5):
            found = sorted((HOME / folder / "runs/v3").glob(f"full-*/exports/{method}/{fold}/*/export.json"))
            if len(found) != 1:
                raise SystemExit(f"{method}, Rotation {fold}: {len(found)} Exporte gefunden, erwartet 1")
            sources[f"{member}/{fold}"] = found[0].parent.name
            for dataset in DATASETS:
                with np.load(found[0].parent / f"{dataset}-full.npz", allow_pickle=False) as archive:
                    for key in archive.files:
                        if key.endswith("__mean"):
                            name = key.removesuffix("__mean")
                            totals[name] = totals.get(name, 0) + archive[key].astype(np.float64) / 5
        means[member] = totals
    return means, sources


def pooled_calibration(weights):
    """Fit sigma on the held-out blend of every case, using the weights of its own rotation.

    Args:
        weights: fitted weights by rotation, variant and mask kind.

    Returns:
        Calibrator state.
    """
    cases = {case.case_id: case for case in data.load(SOURCE, DATASET)[1]}
    calibrator = Calibrator("distance")
    for fold in range(5):
        caches, splits = member_caches(fold)
        for case_id in splits["validation"]["cases"]:
            case = cases[case_id]
            shares = np.array(weights[str(fold)][VARIANT][case.mask_kind])[0, :]
            mean = np.einsum("m,mhw->hw", shares, load_stack(case_id, caches))
            calibrator.update(make_input(case, {}, SEED), Prediction(mean), case.truth, case.holdout, case.image_id, case.group_id)
        print(f"Kalibrierung Rotation {fold} fertig", flush=True)
    return calibrator.state()


def main():
    spec = catalog.settings()
    weights = json.loads((HOME / "blend/mask-results.json").read_text())["weights"]
    final = {kind: np.mean([np.array(weights[str(fold)][VARIANT][kind])[0, :] for fold in range(5)], axis=0) for kind in MASKS}
    networks, sources = network_originals()
    images = list(data._images(SOURCE))
    with ProcessPoolExecutor(6) as pool:
        strong = dict(pool.map(strongweight_original, images))
    print(f"{len(images)} Originale geladen", flush=True)
    state = pooled_calibration(weights)
    records, blended = {}, {}
    for image in images:
        x = original_input(image)
        members = np.stack([*(networks[member][image.image_id] for member in EXPORTS), strong[image.image_id]])
        mean = np.where(x.mask, np.einsum("m,mhw->hw", final[image.original_kind], members), x.image)
        blended[image.image_id + "__mean"] = mean.astype(np.float32)
        records[image.image_id] = {"seed": x.seed, "mask_kind": image.original_kind}
    parent = HOME / f"blend/previews/{NAME}"
    parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=parent) as temporary:
        folder = Path(temporary) / "package"
        folder.mkdir()
        channels = {
            dataset: preview.pack_channel(folder, [image for image in images if image.dataset == dataset], blended, records, None,
                                          Calibrator.from_state(state))
            for dataset in DATASETS
        }
        proof = {
            "status": "local-preview", "method": NAME, "manifest": spec["manifest"], "channels": channels,
            "mean": "per-mask-weights, networks averaged over five rotations",
            "members": list(MEMBERS), "weights": {kind: value.tolist() for kind, value in final.items()}, "source_exports": sources,
            "calibration": state, "calibration_scope": "all-five", "catalog_sha256": digest(spec),
            "weights_sha256": checksum(HOME / "blend/mask-results.json"),
            "files": {path.name: checksum(path) for path in folder.iterdir()},
        }
        save_json(folder / "proposal.json", proof)
        target = parent / digest(proof)
        if not target.exists():
            folder.rename(target)
    preview.verify_files(target)
    print(f"\n{'Abstand zu strongweight auf den Lücken, geteilt durch die Bildstreuung':65}")
    for kind in MASKS:
        gaps = []
        for image in images:
            if image.original_kind == kind:
                difference = blended[image.image_id + "__mean"] - strong[image.image_id]
                gaps.append(np.sqrt(np.mean(difference[image.original_mask] ** 2)) / np.nanstd(image.truth))
        print(f"{kind:16} Bilder {len(gaps):3}  Median {np.median(gaps):.3f}  Maximum {np.max(gaps):.3f}  Gewichte {final[kind].round(2).tolist()}")
    print(f"\nBilder {state['images']}, Kalibrierfälle {state['cases']}\nPAKET FERTIG {target}")


if __name__ == "__main__":
    main()
