"""AR with a spatial constraint as one independent member on each probe."""

from examples import ar, janserial
from trustfill.api import Input, Prediction


def predict(x: Input) -> Prediction:
    if x.mask_kind != "cutoff":
        raise ValueError("Expected cutoff")
    return janserial.anchored(x, ar.predict(x).mean)
