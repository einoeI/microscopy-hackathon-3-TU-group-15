"""Small synthetic controls for the fixed, local provenance screen."""

from itertools import product

import numpy as np
import pytest

from research import provenance as p


def test_surface_on_unequal_masks_and_at_the_border():
    rng = np.random.default_rng(28)
    a, b = rng.normal(size=(2, 9, 11))
    a[2:4], b[::3, 1::2] = np.nan, np.nan
    a += 1e5
    b *= 1e-8
    r = p.surface(a, b, 8)
    for y, x in product(range(-8, 9), range(-10, 11)):
        aligned = p.paired(a, b, (y, x))
        expected = p.pearson(*aligned, 8)
        found = r[y + 8, x + 10]
        if expected is None:
            assert np.isnan(found)
        else:
            assert found == pytest.approx(expected, abs=1e-9)
    assert np.isnan(p.surface(a, np.ones_like(b), 8)).all()


def test_overlap_keeps_common_pixels_and_checks_noise():
    raw = np.random.default_rng(8).normal(size=(144, 130))
    a = raw[:100, 30:].copy()
    b = raw[44:, :100].copy()
    a[::6] = np.nan
    b[:, ::8] = np.nan
    (record,) = p.overlaps({"a": a, "b": b})["pairs"]
    assert record["match"] and record["shift"] == [44, -30]
    assert record["dx"] == pytest.approx(1)


def test_inverted_contrast_needs_spatial_confirmation():
    a, other = np.random.default_rng(3).normal(size=(2, 256, 256))
    b = -a.copy()
    b[::5] = np.nan
    a[:, ::6] = np.nan
    matches, unrelated = p.probes({"a": a, "b": b, "c": other}, [("a", "b"), ("a", "c")], 0.55)[
        "pairs"
    ]
    assert matches["match"] and matches["shift"] == [0, 0]
    assert matches["r"] == pytest.approx(-1)
    assert not unrelated["match"]
    b[:128, :128] = other[:128, :128]
    assert not p.probes({"a": a, "b": b}, [("a", "b")], 0.55)["pairs"][0]["match"]


def test_seam_requires_a_closed_rectangle():
    tiles = dict(zip("abcd", np.random.default_rng(1).normal(size=(4, 256, 256))))
    a, b, c, d = tiles.values()
    b[:, 0] = a[:, -1]
    c[0] = a[-1]
    d[0] = b[-1]
    assert not p.seams(tiles)["squares"]
    d[:, 0] = c[:, -1]
    assert p.seams(tiles)["squares"] == [["a", "c", "b", "d"]]


def test_texture_needs_an_independent_intensity_signature():
    rng = np.random.default_rng(16)
    y, x = np.indices((64, 128))
    images = {}
    four = {1, 4, 10, 11}
    for i in reversed(range(19)):
        a = np.sin((y if i in four else x) * 0.7) + 0.1 * rng.normal(size=x.shape)
        a[rng.random(x.shape) < 0.2] = np.nan
        images[i] = a
    assert not p.signatures(images)["candidate"]
    for i in four:
        images[i] += 10
    result = p.signatures(images)
    assert result["candidate"] and result["full"][1] == sorted(four)


def test_possible_frame_sharing_does_not_require_assigning_tiles():
    assert p.role_bounds([0, 1, 2, 3, 4] * 3 + [0, 1, 3, 4]) == {
        "train": [15, 19],
        "calibration": [11, 18],
        "both": [11, 18],
    }
