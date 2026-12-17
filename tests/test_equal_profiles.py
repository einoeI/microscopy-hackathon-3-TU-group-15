"""Synthetic amplitude troughs exercise the offline profile diagnostic."""

from dataclasses import replace

import numpy as np

from research.equal_profiles import profile_counts, profiles
from trustfill.api import Case


def _profile_case():
    truth = np.ones((17, 17))
    truth[8, 8] = 0
    return Case("p", "pfm_amplitude", "i", "g", 0, "blobs", 0, 42, truth, truth == 0)


def test_separated_estimates_can_create_a_double_trough():
    case = _profile_case()
    axes = np.roll(case.truth, -2, axis=1)
    nlm = np.roll(case.truth, 2, axis=1)
    means = {"axes": axes, "nlm": nlm, "equal_axes": (axes + nlm) / 2}
    counts = profile_counts(replace(case, holdout=np.ones_like(case.holdout)), means)
    assert counts["profiles"] == 2  # one horizontal, one vertical
    assert counts["equal_axes.multiple"] == counts["new_multiple"] == 1
    assert counts["equal_axes.missing"] == 1


def test_broadening_requires_a_known_reference_and_hidden_centre():
    case = _profile_case()
    broad = case.truth.copy()
    broad[8, 7:10] = 0
    truth = case.truth.copy()
    truth[4, 8] = np.nan  # invalidate only the vertical profile
    case = replace(case, truth=truth, holdout=broad == 0)
    means = {"broad": broad, "same": case.truth}
    assert list(profiles(case, means)) == [{"broad": "broad", "same": "single"}]
    visible = replace(case, holdout=~case.holdout)
    assert not list(profiles(visible, means))
