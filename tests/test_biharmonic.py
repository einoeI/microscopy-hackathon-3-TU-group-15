import numpy as np
import pytest
from skimage.restoration import inpaint_biharmonic

from examples import biharmonic
from trustfill.api import Input
from trustfill.reference import axes


def make(truth, mask, kind="blobs", **config):
    image = np.where(mask, np.nan, truth)
    return Input(image, mask, "afm_height", kind, config, 7)


def ramp(shape=(40, 50)):
    i, j = np.indices(shape, dtype=np.float64)
    return 0.3 * i - 0.2 * j + 5.0


def textured(shape=(40, 50), seed=0):
    rng = np.random.default_rng(seed)
    return ramp(shape) + rng.normal(size=shape).cumsum(axis=1) * 0.1


def holes(shape=(40, 50)):
    mask = np.zeros(shape, dtype=bool)
    mask[10:16, 12:20] = True  # interior hole
    mask[20:26, :4] = True  # touches the left border
    mask[30, :] = True  # fully missing row
    mask[:, 40] = True  # fully missing column
    return mask


def test_measured_pixels_unchanged_and_finite():
    truth, mask = textured(), holes()
    mask[np.random.default_rng(1).random(mask.shape) < 0.3] = True
    p = biharmonic.predict(make(truth, mask))
    assert p.mean.shape == truth.shape
    np.testing.assert_array_equal(p.mean[~mask], truth[~mask])
    assert np.all(np.isfinite(p.mean))


def test_constant_image_stays_constant():
    truth = np.full((40, 50), -2.5)
    p = biharmonic.predict(make(truth, holes()))
    np.testing.assert_allclose(p.mean, -2.5, rtol=0, atol=1e-12)


def test_linear_ramp_is_reproduced_in_interior_hole():
    truth, mask = ramp(), np.zeros((40, 50), dtype=bool)
    mask[10:16, 12:20] = True
    p = biharmonic.predict(make(truth, mask))
    np.testing.assert_allclose(p.mean, truth, rtol=0, atol=1e-9)
    assert p.metadata["fallback_regions"] == 0


@pytest.mark.parametrize(
    "where",
    [
        (slice(20, 26), slice(0, 4)),  # hole at the image border
        (slice(30, 31), slice(None)),  # fully missing row
        (slice(None), slice(40, 41)),  # fully missing column
        (slice(0, 3), slice(0, 3)),  # image corner
    ],
)
def test_ramp_at_image_border_bends_only_near_the_border(where):
    # skimage truncates the stencil at the border: a free, nearly flat edge.
    # A ramp deviates by at most half a pixel step there, decaying inwards.
    truth, mask = ramp(), np.zeros((40, 50), dtype=bool)
    mask[where] = True
    p = biharmonic.predict(make(truth, mask))
    error = np.abs(p.mean - truth)
    i, j = np.indices(truth.shape)
    to_border = np.minimum.reduce([i, j, 39 - i, 49 - j])
    assert error.max() <= 0.5 * 0.3
    assert error[to_border >= 3].max() <= 0.01
    assert p.metadata["fallback_regions"] == 0
    assert p.metadata["overshoot_pixels"] == 0


def test_same_input_gives_same_output():
    truth, mask = textured(seed=3), holes()
    a = biharmonic.predict(make(truth, mask))
    b = biharmonic.predict(make(truth, mask))
    np.testing.assert_array_equal(a.mean, b.mean)
    assert a.metadata["regions"] == b.metadata["regions"] == 3


def test_visible_clip_matches_public_skimage():
    truth, mask = textured(seed=4), holes()
    x = make(truth, mask, clip="visible", max_depth=None, max_excursion=None)
    expected = inpaint_biharmonic(
        np.where(mask, 0.0, truth), mask, split_into_regions=True
    )
    np.testing.assert_allclose(biharmonic.predict(x).mean, expected, atol=1e-9)


def test_overshoot_at_step_is_reported_not_clipped():
    # Step between columns 20 and 21; the hole starts right after it, so the
    # measured ring carries the steep slope into the hole.
    truth = np.where(np.indices((40, 40))[1] <= 20, 0.0, 1.0)
    mask = np.zeros_like(truth, dtype=bool)
    mask[15:25, 22:30] = True
    raw = biharmonic.predict(make(truth, mask))
    assert raw.metadata["overshoot_pixels"] > 0
    assert raw.metadata["local_overshoot_pixels"] > 0
    assert raw.mean[mask].min() < 0 or raw.mean[mask].max() > 1
    clipped = biharmonic.predict(make(truth, mask, clip="visible"))
    assert clipped.metadata["clipped_pixels"] == raw.metadata["overshoot_pixels"]
    assert clipped.mean.min() >= 0 and clipped.mean.max() <= 1


def test_size_fallback_uses_axes_and_is_flagged():
    truth, mask = textured(seed=5), holes()
    x = make(truth, mask, max_region_pixels=30)
    p = biharmonic.predict(x)
    reference = axes(x).mean
    big = mask.copy()
    big[20:26, :4] = False  # the 24-pixel border hole stays biharmonic
    # interior hole (48 px) and the joined row and column (89 px) fall back
    assert p.metadata["fallback_reasons"] == {"size": 2}
    assert p.metadata["fallback_regions"] == 2
    assert p.metadata["fallback_pixels"] == int(big.sum()) == 48 + 89
    np.testing.assert_allclose(p.mean[big], reference[big], rtol=0, atol=1e-12)
    assert not np.allclose(p.mean[mask & ~big], reference[mask & ~big])


def test_solver_error_falls_back(monkeypatch):
    def broken(*args):
        raise RuntimeError("singular")

    monkeypatch.setattr(biharmonic, "_solve_region", broken)
    truth, mask = textured(seed=6), holes()
    x = make(truth, mask)
    p = biharmonic.predict(x)
    assert p.metadata["fallback_reasons"] == {"error": 3}
    np.testing.assert_allclose(p.mean, axes(x).mean, rtol=0, atol=1e-12)


def test_nonfinite_solution_falls_back(monkeypatch):
    def nan_solver(work, roi, region):
        return np.full(int(region.sum()), np.nan)

    monkeypatch.setattr(biharmonic, "_solve_region", nan_solver)
    truth, mask = textured(seed=8), holes()
    x = make(truth, mask)
    p = biharmonic.predict(x)
    assert p.metadata["fallback_reasons"] == {"nonfinite": 3}
    assert np.all(np.isfinite(p.mean))
    np.testing.assert_allclose(p.mean, axes(x).mean, rtol=0, atol=1e-12)


def test_excursion_guard_falls_back_and_can_be_disabled(monkeypatch):
    def blown_up(work, roi, region):
        return np.full(int(region.sum()), 1e3)  # far outside the visible range

    monkeypatch.setattr(biharmonic, "_solve_region", blown_up)
    truth, mask = textured(seed=9), holes()
    x = make(truth, mask, max_depth=None)
    p = biharmonic.predict(x)
    assert p.metadata["fallback_reasons"] == {"excursion": 3}
    np.testing.assert_allclose(p.mean, axes(x).mean, rtol=0, atol=1e-12)
    unguarded = biharmonic.predict(make(truth, mask, max_depth=None, max_excursion=None))
    assert unguarded.metadata["fallback_regions"] == 0
    assert unguarded.mean[mask].max() > truth.max() + 100


def test_excursion_guard_on_real_step_overshoot():
    # Same step as above: the true solve overshoots, so a zero tolerance
    # must reject the region and use axes there.
    truth = np.where(np.indices((40, 40))[1] <= 20, 0.0, 1.0)
    mask = np.zeros_like(truth, dtype=bool)
    mask[15:25, 22:30] = True
    x = make(truth, mask, max_excursion=0.0)
    p = biharmonic.predict(x)
    assert p.metadata["fallback_reasons"] == {"excursion": 1}
    np.testing.assert_allclose(p.mean, axes(x).mean, rtol=0, atol=1e-12)
    assert p.metadata["overshoot_pixels"] == 0


def test_cutoff_block_beyond_depth_takes_axes_median():
    truth, mask = textured((60, 40), seed=7), np.zeros((60, 40), dtype=bool)
    mask[30:, :] = True  # cutoff: everything below row 30 is missing
    x = make(truth, mask, kind="cutoff")
    p = biharmonic.predict(x)
    depth = np.arange(60) - 29  # distance of each row to the last measured row
    deep = depth > 8
    np.testing.assert_allclose(p.mean[deep], np.median(truth[~mask]), atol=1e-12)
    assert p.metadata["depth_fallback_pixels"] == int(deep.sum()) * 40
    assert p.metadata["fallback_regions"] == 0
    assert np.all(np.isfinite(p.mean))
    pure = biharmonic.predict(make(truth, mask, kind="cutoff", max_depth=None))
    assert pure.metadata["depth_fallback_pixels"] == 0
    assert np.all(np.isfinite(pure.mean))


def test_rejects_unknown_clip():
    truth, mask = ramp(), holes()
    with pytest.raises(ValueError):
        biharmonic.predict(make(truth, mask, clip="yes"))
