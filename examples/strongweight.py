"""Issue #61. Dispatch to the unchanged #34 rule with a STEM-only specialist."""

from examples import equal, selfweight
from trustfill.api import Input, Prediction, Reconstructor

BASE = ("harmonic", "nlm")
PANELS = {
    1: BASE,
    2: (*BASE, "patch"),
    3: (*BASE, "biharmonic"),
    4: (*BASE, "patch", "biharmonic"),
}
FILES = {
    "harmonic": "configs/harmonic.json",
    "nlm": "configs/lookup_candidates.json",
    "patch": "configs/lookup_candidates.json",
    "biharmonic": "configs/biharmonic.json",
    "fourier": "configs/fourier.json",
}


def candidates(panel, stem):
    if type(panel) is not int or panel not in PANELS:
        raise ValueError("Expected one of panels 1 to 4")
    names = (*PANELS[panel], "fourier") if stem else PANELS[panel]
    return {n: FILES[n] for n in sorted(names)}


def build(config: dict) -> Reconstructor:
    """Resolve both panels once. Every prediction uses only its current Input."""
    panel, rule = config["panel"], config["rule"]
    if rule not in {"mix", "hard", "equal"}:
        raise ValueError("Expected mix, hard or equal")
    if type(config["checks"]) is not int or not 1 <= config["checks"] <= 3:
        raise ValueError("Expected 1 to 3 checks")
    factory = equal.build if rule == "equal" else selfweight.build
    predictors = {
        stem: factory(dict(config, candidates=candidates(panel, stem)))
        for stem in (False, True)
    }

    def predict(x: Input) -> Prediction:
        return predictors[x.dataset == "stem"](x)

    return predict
