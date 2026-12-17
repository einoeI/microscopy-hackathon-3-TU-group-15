"""STEM pilot. The local GP corrects residuals of the unclipped Fourier trend."""

import hashlib
import json
from dataclasses import replace
from pathlib import Path

import numpy as np

from examples import cascade, fourier
from examples.regionweight_probes import identity
from trustfill.api import Input, Prediction, Reconstructor


def residual(x: Input) -> Prediction:
    from examples import gp

    if x.dataset != "stem":
        raise ValueError("Fourier pilot is restricted to STEM")
    field = cascade.trend(replace(x, config=x.config["fourier"]))
    error = np.where(x.mask, np.nan, x.image - field.mean)
    error.flags.writeable = False
    correction = gp.predict(replace(x, image=error, config=x.config["gp"]))
    mean = np.where(x.mask, field.mean + correction.mean, x.image)
    return Prediction(
        mean,
        std_raw=correction.std_raw,
        metadata={
            "trend_fallback": field.metadata["fallback"],
            "residual_rms": float(np.sqrt(np.mean(error[~x.mask] ** 2))),
            "gp": correction.metadata,
        },
    )


def half(config: dict) -> Reconstructor:
    index = json.loads(Path(config["memo"]).read_text())
    if index["manifest"] != config["manifest"]:
        raise ValueError("Unexpected GP source")

    def predict(x: Input) -> Prediction:
        if x.dataset != "stem":
            raise ValueError("Expected STEM")
        row = index["inputs"][identity(x)]
        with np.load(row["path"], allow_pickle=False) as archive:
            gp = archive["mean"]
        if hashlib.sha256(gp.tobytes()).hexdigest() != row[
            "sha256"
        ] or not np.array_equal(gp[~x.mask], x.image[~x.mask]):
            raise ValueError("Changed GP estimate")
        first = fourier.predict(replace(x, config=config["fourier"]))
        mean = np.where(x.mask, 0.5 * (gp.astype(float) + first.mean), x.image)
        return Prediction(mean, metadata=first.metadata)

    return predict
