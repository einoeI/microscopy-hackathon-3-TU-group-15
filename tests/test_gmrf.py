import numpy as np
import pytest
from scipy import ndimage as ndi

from examples import biharmonic, gmrf
from trustfill.api import Input
from trustfill.reference import axes

BIHARMONIC = {"max_region_pixels": 65536, "max_depth": 8.0, "max_excursion": 1.0, "clip": False}
ADAPTERS = [gmrf.predict, gmrf.predict_aniso]


def make(truth, mask, kind="blobs", **config):
    image = np.where(mask, np.nan, truth)
    return Input(image, mask, "afm_height", kind, {**BIHARMONIC, **config}, 7)


def textured(shape=(48, 56), seed=0):
    rng = np.random.default_rng(seed)
    i, j = np.indices(shape, dtype=np.float64)
    smooth = np.sin(i / 7.0) + 0.5 * np.cos(j / 5.0) + 0.02 * i
    return smooth + 0.05 * rng.normal(size=shape)


def holes(shape=(48, 56)):
    mask = np.zeros(shape, dtype=bool)
    mask[10:18, 12:22] = True  # interior hole
    mask[24:30, :4] = True  # touches the left border
    mask[36, :] = True  # fully missing row
    mask[:, 46] = True  # fully missing column
    mask[np.random.default_rng(3).random(shape) < 0.1] = True  # dropped pixels
    return mask


def cutoff(shape=(48, 56), row=30):
    mask = np.zeros(shape, dtype=bool)
    mask[row:] = True
    return mask


def test_mean_is_biharmonic():
    for kind, mask in [("blobs", holes()), ("cutoff", cutoff())]:
        x = make(textured(), mask, kind)
        expected = biharmonic.predict(make(textured(), mask, kind)).mean
        np.testing.assert_array_equal(gmrf.predict(x).mean, expected)


@pytest.mark.parametrize("adapter", ADAPTERS)
@pytest.mark.parametrize("n_exact", [0, 1000])
@pytest.mark.parametrize("kind", ["blobs", "cutoff"])
def test_std_raw_positive_on_mask_and_measured_pixels_unchanged(adapter, n_exact, kind):
    truth = textured()
    mask = holes() if kind == "blobs" else cutoff()
    p = adapter(make(truth, mask, kind, n_exact=n_exact, mc_samples=32))
    assert np.all(np.isfinite(p.std_raw[mask])) and np.all(p.std_raw[mask] > 0)
    np.testing.assert_array_equal(p.std_raw[~mask], 0.0)
    np.testing.assert_array_equal(p.mean[~mask], truth[~mask])
    assert np.all(np.isfinite(p.mean))


def test_sigma_grows_towards_centre_of_large_hole():
    mask = np.zeros((64, 64), dtype=bool)
    mask[16:48, 16:48] = True  # 1024 pixels, depth up to 16 > max_depth
    p = gmrf.predict(make(textured((64, 64)), mask, max_depth=None, n_exact=2000))
    depth = ndi.distance_transform_edt(mask)
    by_depth = [p.std_raw[mask & (depth == d)].mean() for d in range(1, 17)]
    assert np.all(np.diff(by_depth) > 0)
    assert p.metadata["regions_mc"] == 0


def test_single_pixel_hole_matches_analytic_variance():
    mask = np.zeros((20, 20), dtype=bool)
    mask[9, 11] = True
    ridge = 1e-4
    p = gmrf.predict(make(textured((20, 20)), mask, ridge=ridge))
    # Interior: diag(LᵀL) = 4² + 4·1² = 20, so Var = s² / (20 + ε).
    expected = p.metadata["s"] / np.sqrt(20 + ridge)
    np.testing.assert_allclose(p.std_raw[9, 11], expected, rtol=1e-12)
    posterior = gmrf.Posterior(gmrf.operator(mask.shape), mask, ridge)
    np.testing.assert_allclose(posterior.Q.diagonal(), [20 + ridge])


def test_exact_and_monte_carlo_variance_agree():
    truth, mask = textured(), np.zeros((48, 56), dtype=bool)
    mask[10:20, 15:27] = True
    mask[30:33, 5:40] = True
    exact = gmrf.predict(make(truth, mask, n_exact=10_000))
    draws = 4000
    mc = gmrf.predict(make(truth, mask, n_exact=0, mc_samples=draws))
    assert exact.metadata["pixels_mc"] == 0
    assert mc.metadata["pixels_exact"] == 0 and mc.metadata["mc_samples"] == draws
    ratio = mc.std_raw[mask] / exact.std_raw[mask]
    # Relative error of σ per pixel is about 1/√(2K) ≈ 1.1 %.
    assert abs(ratio.mean() - 1) < 0.01
    assert np.abs(ratio - 1).max() < 0.06


def test_equal_weights_give_isotropic_gmrf(monkeypatch):
    truth, mask = textured(), holes()
    monkeypatch.setattr(
        gmrf, "anisotropy", lambda work, mask, cfg: (1.0, 1.0, {"ratio": 1.0})
    )
    aniso = gmrf.predict_aniso(make(truth, mask, n_exact=0, mc_samples=16))
    iso = gmrf.predict(make(truth, mask, n_exact=0, mc_samples=16))
    np.testing.assert_array_equal(aniso.std_raw, iso.std_raw)
    # Its mean is the isotropic GMRF conditional mean.
    x = make(truth, mask)
    visible = truth[~mask]
    work = np.where(mask, 0.0, (truth - visible.mean()) / visible.std())
    posterior = gmrf.Posterior(gmrf.operator(mask.shape), mask, 1e-4)
    expected = np.where(mask, 0.0, truth)
    expected.ravel()[posterior.missing] = (
        posterior.mean(work) * visible.std() + visible.mean()
    )
    deep = mask & (ndi.distance_transform_edt(mask) > 8)
    expected[deep] = axes(x).mean[deep]
    np.testing.assert_allclose(aniso.mean, expected, rtol=0, atol=1e-10)


def test_isotropic_gmrf_mean_is_biharmonic_inside_the_image():
    # Away from the border LᵀL is the 13-point biharmonic stencil of #17.
    truth, mask = textured(), np.zeros((48, 56), dtype=bool)
    mask[12:20, 14:24] = True
    visible = truth[~mask]
    work = np.where(mask, 0.0, (truth - visible.mean()) / visible.std())
    posterior = gmrf.Posterior(gmrf.operator(mask.shape), mask, 1e-12)
    mean = posterior.mean(work) * visible.std() + visible.mean()
    expected = biharmonic.predict(make(truth, mask)).mean[mask]
    np.testing.assert_allclose(mean, expected, rtol=0, atol=1e-8)


def test_anisotropy_follows_the_smooth_scan_axis():
    rng = np.random.default_rng(5)
    rows = np.cumsum(rng.normal(size=(48, 1)), axis=0)  # jumps between rows
    truth = rows + np.linspace(0, 1, 56)[None, :] + 1e-3 * rng.normal(size=(48, 56))
    mask = np.zeros(truth.shape, dtype=bool)
    mask[20:24, 10:30] = True
    p = gmrf.predict_aniso(make(truth, mask, kind="scan_lines"))
    assert p.metadata["w_x"] > p.metadata["w_y"]
    assert p.metadata["ratio"] == pytest.approx(10.0)  # clipped at max_ratio
    assert p.metadata["w_x"] + p.metadata["w_y"] == pytest.approx(2.0)
    flat = gmrf.predict_aniso(make(textured(), mask))
    assert 0.5 < flat.metadata["ratio"] < 2.0


@pytest.mark.parametrize("adapter", ADAPTERS)
def test_deterministic(adapter):
    truth, mask = textured(), holes()
    first = adapter(make(truth, mask, n_exact=0, mc_samples=16))
    second = adapter(make(truth, mask, n_exact=0, mc_samples=16))
    np.testing.assert_array_equal(first.mean, second.mean)
    np.testing.assert_array_equal(first.std_raw, second.std_raw)


@pytest.mark.parametrize("adapter", ADAPTERS)
def test_deep_pixels_copy_sigma_at_capped_depth(adapter):
    truth, mask = textured(), cutoff(row=20)
    p = adapter(make(truth, mask, "cutoff"))
    depth = ndi.distance_transform_edt(mask)
    deep = mask & (depth > 8)
    cap = p.std_raw[27]  # last row within the depth limit (depth 8)
    np.testing.assert_array_equal(p.std_raw[deep].reshape(-1, 56), np.tile(cap, (20, 1)))
    assert p.metadata["depth_capped_pixels"] == deep.sum()
    np.testing.assert_array_equal(p.mean[deep], np.median(truth[~mask]))


def test_increment_variance_uses_only_fully_measured_stencils():
    rng = np.random.default_rng(5)
    work = rng.normal(size=(20, 24))
    mask = np.zeros(work.shape, bool)
    mask[5:9, 6:11] = True
    mask[14, :] = True
    cfg = {"min_stencils": 32, "max_ratio": 10}
    w_x, w_y = 1.3, 0.7
    expected = []
    for i in range(1, 19):
        for j in range(1, 23):
            if mask[i - 1:i + 2, j].any() or mask[i, j - 1:j + 2].any():
                continue
            dxx = work[i, j - 1] - 2 * work[i, j] + work[i, j + 1]
            dyy = work[i - 1, j] - 2 * work[i, j] + work[i + 1, j]
            expected.append((w_x * dxx + w_y * dyy) ** 2)
    s2, meta = gmrf.increment_variance(work, mask, w_x, w_y, cfg)
    assert meta == {"s2_source": "five_point", "s2_stencils": len(expected)}
    assert s2 == pytest.approx(np.mean(expected), rel=1e-12)
    for fill in (0.0, 1e6, -1e6):
        placed = np.where(mask, fill, work)
        assert gmrf.increment_variance(placed, mask, w_x, w_y, cfg)[0] == s2
        assert gmrf.anisotropy(placed, mask, cfg)[:2] == gmrf.anisotropy(work, mask, cfg)[:2]
