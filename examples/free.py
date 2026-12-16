"""Copy this module and point 'predict' to e.g. 'examples.my_method:predict'."""

import numpy as np

from trustfill.api import Input, Prediction


def predict(x: Input) -> Prediction:
    # Normalize or initialize only from these pixels. Never load the original scan.
    observed = x.image[~x.mask]
    q = x.config.get("quantile", 0.5)
    result = x.image.copy()
    result[x.mask] = np.quantile(observed, q)
    return Prediction(result, metadata={"quantile": q})
