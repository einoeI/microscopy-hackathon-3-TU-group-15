"""Toy sampler demonstrating the shape contract. Use calibration 'scale'."""

import numpy as np

from trustfill.api import Input, Prediction


def predict(x: Input) -> Prediction:
    observed = x.image[~x.mask].astype(float)
    rng = np.random.default_rng(x.seed)
    k = x.config.get("draws", 8)
    draws = np.tile(x.image.astype(float), (k, 1, 1))
    draws[:, x.mask] = rng.normal(
        observed.mean(), observed.std() or 1.0, size=(k, int(x.mask.sum()))
    )
    # Or provide a positive std_raw directly and omit the draws.
    return Prediction(draws.mean(axis=0), samples=draws, metadata={"draws": k})
