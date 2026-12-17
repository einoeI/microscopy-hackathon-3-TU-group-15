"""gp adapter: contract, determinism, latent vs measurement std and metadata on a synthetic image."""

import numpy as np
import pytest

pytest.importorskip("torch")

from examples import gp  # noqa: E402
from trustfill.adapters import checked_prediction  # noqa: E402
from trustfill.api import Input  # noqa: E402


def case(config=None, n=48, kind="lakes"):
    rng = np.random.default_rng(5)
    yy, xx = np.mgrid[:n, :n]
    image = 1.0 + np.sin(yy / 4) * np.cos(xx / 6) + 0.05 * rng.standard_normal((n, n))
    mask = np.zeros((n, n), bool)
    mask[16:28, 12:30] = True
    mask[rng.random((n, n)) < 0.05] = True
    return Input(np.where(mask, np.nan, image), mask, "kpfm", kind, config or {}, 11), image


def test_contract_and_accuracy():
    x, truth = case()
    p = checked_prediction(x, gp.predict(x))
    assert np.isfinite(p.mean[x.mask]).all() and (p.std_raw[x.mask] > 0).all()
    np.testing.assert_array_equal(p.mean[~x.mask], x.image[~x.mask].astype(np.float32))
    rmse = np.sqrt(np.mean((p.mean[x.mask] - truth[x.mask]) ** 2))
    assert rmse < 0.5 * truth[x.mask].std()


def test_deterministic():
    x, _ = case()
    a, b = gp.predict(x), gp.predict(x)
    np.testing.assert_array_equal(a.mean, b.mean)
    np.testing.assert_array_equal(a.std_raw, b.std_raw)


def test_latent_below_measurement_same_mean():
    x, _ = case()
    m = gp.predict(x)
    lat = gp.predict(Input(x.image, x.mask, x.dataset, x.mask_kind, {"noise": "latent"}, x.seed))
    np.testing.assert_array_equal(m.mean, lat.mean)
    assert (lat.std_raw[x.mask] <= m.std_raw[x.mask] + 1e-12).all()
    assert lat.std_raw[x.mask].mean() < m.std_raw[x.mask].mean()


def test_metadata_and_std_grows_with_distance():
    x, _ = case()
    p = gp.predict(x)
    for key in ("ly", "lx", "sf2", "sn2", "sc2", "noise_share", "prior_fallback_share", "tile", "margin"):
        assert key in p.metadata
    assert p.metadata["ly"] > 0 and 0 < p.metadata["noise_share"] < 1
    # the lake centre is farther from data than its rim
    assert p.std_raw[22, 21] > p.std_raw[16, 12]


def test_rejects_bad_options():
    x, _ = case({"noise": "both"})
    with pytest.raises(ValueError):
        gp.predict(x)


def test_report_distance_bins():
    from examples.gp_report import EDGES, bin_label
    assert [bin_label(i) for i in range(len(EDGES))] == ["1-1", "2-3", "4-7", "8-15", "16-31", "32+"]
