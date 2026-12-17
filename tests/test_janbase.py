"""janbase adapter: contract, determinism and switches on a small synthetic image (CPU or GPU)."""

import numpy as np
import pytest

pytest.importorskip("torch")

from examples import janbase  # noqa: E402
from trustfill.adapters import checked_prediction  # noqa: E402
from trustfill.api import Input  # noqa: E402


def case(dataset="afm_height", kind="blobs", config=None, n=48):
    rng = np.random.default_rng(3)
    yy, xx = np.mgrid[:n, :n]
    image = 2.0 + np.sin(yy / 5) + np.cos(xx / 7) + 0.05 * rng.standard_normal((n, n))
    mask = np.zeros((n, n), bool)
    mask[18:26, 10:20] = True
    mask[rng.random((n, n)) < 0.05] = True
    if dataset == "stem":
        image = np.abs(image)
    return Input(np.where(mask, np.nan, image), mask, dataset, kind, config or {}, 7)


@pytest.mark.parametrize("experts", ["fused", "gp", "kalman"])
def test_contract(experts):
    x = case(config={"experts": experts})
    p = checked_prediction(x, janbase.predict(x))
    assert np.isfinite(p.mean[x.mask]).all() and (p.std_raw[x.mask] > 0).all()
    np.testing.assert_array_equal(p.mean[~x.mask], x.image[~x.mask].astype(np.float32))
    assert abs(float(p.mean[x.mask].mean()) - 2.0) < 1.0


def test_selfcal_deterministic():
    x = case(config={"selfcal": 2})
    a, b = janbase.predict(x), janbase.predict(x)
    np.testing.assert_array_equal(a.mean, b.mean)
    np.testing.assert_array_equal(a.std_raw, b.std_raw)
    assert a.metadata["hides"] == 2 and a.metadata["alpha"] > 0


def test_stem_switches():
    for cfg in ({}, {"stem_sqrt": False}, {"stem_rotated": False}):
        x = case("stem", config=cfg)
        p = checked_prediction(x, janbase.predict(x))
        assert np.isfinite(p.mean[x.mask]).all()


def test_rejects_unknown_expert():
    with pytest.raises(ValueError):
        janbase.predict(case(config={"experts": "unet"}))
