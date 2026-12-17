"""Two training-free stages, one prediction and one downstream calibration (#62)."""

from dataclasses import replace
from time import perf_counter

import numpy as np

from examples import fourier
from examples.equal import load_candidates
from research.patch_report import fallback_map
from trustfill.api import Input, Prediction, Reconstructor

# Closed set of stage pairs. The same files also define the standalone controls.
_FIRST = {
    "support": {"nlm": "configs/nlm.json", "patch": "configs/patch.json"},
    "residual": dict.fromkeys(("lattice", "gaussian"), "configs/cascade_stem.json"),
}


def trend(x: Input) -> Prediction:
    """Raw field, including estimates *at* measurements. Never clip or interpolate."""
    visible = ~x.mask
    observed = x.image[visible].astype(float)
    if not observed.size:
        raise ValueError("trend requires visible measurements")
    if np.ptp(observed) == 0:
        return Prediction(
            np.full(x.mask.shape, observed[0]), metadata={"fallback": "constant"}
        )
    center, scale = observed.mean(), observed.std()
    z = np.zeros(x.mask.shape)
    z[visible] = (observed - center) / scale
    reason = None
    if "max_peaks" in x.config:
        frequencies, reason = fourier._peaks(z, visible, x.config["max_peaks"])
    if "max_peaks" in x.config and reason is None:
        field, _ = fourier._lattice(z, visible, frequencies, x.config["phase_sigma"])
    else:
        field = fourier._smooth(z, visible)
    return Prediction(center + scale * field, metadata={"fallback": reason})


def fallback_pixels(name: str, mask: np.ndarray, metadata: dict) -> np.ndarray:
    """Decode actual missing-pixel decisions, never infer them from equal values."""
    if name == "patch":
        return fallback_map(mask, metadata)
    if name != "nlm":
        raise ValueError(f"{name} has no support bitmap")
    # NLM packs the entire image. Its report helper requires evaluator-only truth.
    packed = bytes.fromhex(metadata["fallback_packbits_hex"])
    if len(packed) != (mask.size + 7) // 8:
        raise ValueError("invalid NLM bitmap length")
    bits = np.unpackbits(np.frombuffer(packed, np.uint8), count=mask.size)
    fallback = bits.reshape(mask.shape).astype(bool)
    if (
        (fallback & ~mask).any()
        or fallback.sum() != metadata["fallback_pixels"]
        or mask.sum() - fallback.sum() != metadata["nlm_pixels"]
    ):
        raise ValueError("inconsistent NLM fallback map")
    return fallback


def _stage(x, member):
    if x.dataset not in member.datasets or x.mask_kind not in member.masks:
        raise ValueError(f"stage does not cover {x.dataset}/{x.mask_kind}")
    start = perf_counter()
    # Do not call checked_prediction here. It would overwrite the trend at
    # measurements and round the residual correction before addition.
    p = member.predict(replace(x, config=member.params.copy()))
    if p.mean.shape != x.image.shape or not np.isfinite(p.mean).all():
        raise ValueError("expected a finite image-shaped field from each stage")
    return p, perf_counter() - start


def _info(name, seconds, pixels, total, fallback):
    return {
        "name": name,
        "seconds": seconds,
        "pixels": pixels,
        "fraction": pixels / total if total else 0.0,
        "fallback": fallback,
    }


def build(config: dict) -> Reconstructor:
    kind, stages = config.get("kind"), config.get("stages")
    if (
        config.keys() != {"kind", "stages"}
        or not isinstance(kind, str)
        or kind not in _FIRST
        or not isinstance(stages, list)
        or len(stages) != 2
        or stages[1] != "harmonic"
        or not isinstance(stages[0], str)
        or stages[0] not in _FIRST[kind]
    ):
        raise ValueError(
            "expected support [nlm|patch, harmonic] or residual "
            "[lattice|gaussian, harmonic] with a non-interpolating trend"
        )
    first, last = stages
    members = load_candidates(
        {first: _FIRST[kind][first], last: "configs/harmonic.json"}
    )

    def predict(x: Input) -> Prediction:
        if (
            x.mask.dtype != np.bool_
            or x.mask.ndim != 2
            or x.mask.shape != x.image.shape
        ):
            raise ValueError("expected an image-shaped boolean mask")
        mask = x.mask.copy()
        image = np.where(mask, np.nan, x.image)
        if mask.all() or not np.isfinite(image[~mask]).all():
            raise ValueError("cascade requires finite visible measurements")
        image.flags.writeable = mask.flags.writeable = False
        clean = replace(x, image=image, mask=mask)
        total = int(mask.sum())
        initial, elapsed = _stage(clean, members[first])
        if kind == "residual":
            residual = image.astype(float) - initial.mean
            if not np.any(residual[~mask]):
                raise ValueError("trend interpolates all measurements: zero residual")
            residual.flags.writeable = False
            second_input = replace(clean, image=residual)
            use_second = mask
            reason = initial.metadata["fallback"]
            count = total
        else:
            use_second = fallback_pixels(first, mask, initial.metadata)
            second_input = clean
            count = total - int(use_second.sum())
            reason = "unsupported" if count < total else None

        info = [_info(first, elapsed, count, total, reason)]
        mean = initial.mean.astype(float)
        n = int(use_second.sum())
        elapsed, reason = 0.0, None
        if n:
            final, elapsed = _stage(second_input, members[last])
            reason = final.metadata["fallback_reason"]
            if kind == "residual":
                mean[mask] += final.mean[mask]
            else:
                mean[use_second] = final.mean[use_second]
        info.append(_info(last, elapsed, n, total, reason))
        mean[~mask] = image[~mask]
        return Prediction(mean, metadata={"kind": kind, "stages": info})

    return predict
