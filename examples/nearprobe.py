"""Issue #78. Keep the #61 simplex, vary only the visible self-tests."""

import json
from dataclasses import dataclass, replace
from pathlib import Path

import numpy as np

from examples import equal, nearweight, regionweight, strongweight
from examples import nearprobe_masks as masks
from examples import nearprobe_memo as cache
from trustfill.api import Input, Prediction, Reconstructor

# Simplicity order, frozen before the first outer comparison.
GRID = {"two": (2, False), "two_r": (2, True), "four": (4, False), "four_r": (4, True)}
CONTROL = {key: ("strongweight" if key == "two" else "random_" + key) for key in GRID}
VARIANTS = ("nearprobe", "nearprobe_random")


@dataclass(frozen=True)
class Trial:
    fit: nearweight.Fit
    probes: list[cache.Probe]
    placement: list[dict]


class Checks:
    """One case only. Reuse an identical probe for both counts and both losses."""

    def __init__(self, x, count, active, *, memo=None, members=None):
        self.x, self.members, self.memo = x, members, memo
        self.names = nearweight.panel(x)
        initial, self.means = memo.inputs(x) if memo else ([], None)
        self.seen = {p.inner.tobytes(): p for p in initial}
        self.random = (
            [p.inner for p in initial]
            if len(initial) == count
            else masks.random_masks(x, count)
        )
        self.layout = (
            list(masks.ring_masks(x, self.random))
            if x.mask_kind in active
            else [(m, {"path": "unchanged"}) for m in self.random]
        )
        self.target_bins = None
        self.residuals = {}
        self.ratios = {}

    def evidence(self, inner, match):
        key = inner.tobytes()
        if key not in self.residuals:
            child = cache.hide(self.x, inner)
            if key not in self.seen:
                self.seen[key] = (
                    self.memo.extra(child, inner)
                    if self.memo
                    else cache.fresh(child, inner, self.members)
                )
            y = self.x.image[inner].astype(float)
            self.residuals[key] = (
                self.seen[key].values - y
            ) / regionweight.visible_span(child)
        error = self.residuals[key]
        if match and key not in self.ratios:
            if self.target_bins is None:
                self.target_bins = nearweight.bins(self.x, self.x.mask)
            child = cache.hide(self.x, inner)
            if self.target_bins.size:
                self.ratios[key] = nearweight.ratios(
                    self.target_bins, nearweight.bins(child, inner)
                )
        mass = self.ratios.get(key) if match else None
        return self.seen[key], error, np.ones(error.shape[1]) if mass is None else mass

    def trial(self, choice, *, random=False):
        count, match = GRID[choice]
        layout = (
            [(m, {"path": "control"}) for m in self.random[:count]]
            if random
            else self.layout[:count]
        )
        if not layout:
            # Fewer than two visible measurements. #61 uses uniform weights.
            size = len(self.names)
            fit = nearweight.Fit(
                np.zeros((size, size)), np.full(size, 1 / size), 0.0, "few"
            )
            return Trial(fit, [], [])
        probes, errors, masses = zip(
            *(self.evidence(m, match) for m, _ in layout), strict=True
        )
        fit = nearweight.estimate(errors, masses, self.x.seed)
        if fit.route == "few" and not (random and choice == "two"):
            # Preserve the measured n_eff, but use the actual #61 evidence.
            fallback = self.trial("two", random=True)
            fit = replace(fit, weights=fallback.fit.weights, gram=fallback.fit.gram)
            probes = fallback.probes
        return Trial(fit, list(probes), [meta for _, meta in layout])

    def prediction(self, choice, *, random=False):
        trial = self.trial(choice, random=random)
        if self.means is None:
            self.means = {
                n: p.mean for n, p in equal.run_candidates(self.members, self.x).items()
            }
        result = nearweight.mixture(
            self.x,
            self.means,
            trial.fit,
            [p.record for p in trial.probes],
            choice,
            False,
        )
        result.metadata.update(random=random, placement=trial.placement)
        return result


def build(config: dict) -> Reconstructor:
    variant = config["variant"]
    model = json.loads(Path(config["checkpoint"]).read_text())
    choice, active = model["choice"], model["active"]
    if (
        variant not in VARIANTS
        or choice not in GRID
        or active != [k for k in masks.SPATIAL if k in active]
    ):
        raise ValueError("Invalid frozen nearprobe configuration")
    random = variant == VARIANTS[1]
    memo = cache.Memo(config["memo"]) if "memo" in config else None
    members = None if memo else equal.load_candidates(strongweight.candidates(3, True))

    def predict(x: Input) -> Prediction:
        chosen = None if memo else {n: members[n] for n in nearweight.panel(x)}
        checks = Checks(
            x, GRID[choice][0], () if random else active, memo=memo, members=chosen
        )
        return checks.prediction(choice, random=random)

    return predict
