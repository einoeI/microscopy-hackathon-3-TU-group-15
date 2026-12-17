"""Small, synthetic checks for the serial pilots. No microscope data needed."""

from dataclasses import replace

import numpy as np
import pytest

from examples import harmonic, janlattice, janserial, kalman_rts
from trustfill.api import Input, Prediction


def synthetic(kind):
    yy, xx = np.mgrid[:24, :20]
    field = (np.sin(yy / 3) + np.cos(xx / 4) + 0.02 * yy).astype(np.float32)
    missing = np.zeros(field.shape, bool)
    if kind == "cutoff":
        missing[18:] = True
        missing[4, 3] = True
    else:
        missing[[4, 6, 9, 10, 15, 19]] = True
    return Input(
        np.where(missing, np.nan, field),
        missing,
        "topography",
        kind,
        {"mode": "serial"},
        123,
    )


def test_soft_anchor_preserves_measurements_and_does_not_count_an_interior_hole():
    x = synthetic("cutoff")
    prior = np.where(x.mask, 7.0, x.image)
    result = janserial.anchored(x, prior)
    assert result.metadata["anchors"] == 6 * 20
    assert np.isfinite(result.mean).all()
    np.testing.assert_array_equal(result.mean[~x.mask], x.image[~x.mask])
    # Each free pixel in the unobserved suffix sees one additional neighbour.
    lhs, rhs = harmonic.laplace_system(x.image, x.mask)
    difference = lhs @ result.mean[x.mask] - rhs
    outside = np.nonzero(x.mask)[0] >= 18
    np.testing.assert_allclose(
        difference,
        np.where(outside, prior[x.mask] - result.mean[x.mask], 0),
        atol=1e-10,
    )
    dirty = replace(x, image=np.where(x.mask, -998.0, x.image))
    np.testing.assert_array_equal(janserial.anchored(dirty, prior).mean, result.mean)


def test_rts_raw_state_is_before_measurement_replacement():
    x = synthetic("scan_lines")
    trend = janserial.rts_field(janserial.clean(x))
    direct = kalman_rts.predict(replace(x, config={}))
    np.testing.assert_allclose(trend[x.mask], direct.mean[x.mask], rtol=0, atol=1e-12)
    assert np.max(np.abs(trend[~x.mask] - x.image[~x.mask])) > 0
    corrected = janserial.scan(x)
    assert corrected.metadata["visible_rms"] > 0
    assert not np.allclose(corrected.mean[x.mask], trend[x.mask])
    np.testing.assert_array_equal(corrected.mean[~x.mask], x.image[~x.mask])
    dirty = replace(x, image=np.where(x.mask, 1e6, x.image))
    np.testing.assert_array_equal(janserial.scan(dirty).mean, corrected.mean)


def test_singular_filter_falls_back_to_harmonic():
    x = synthetic("scan_lines")
    x = replace(x, image=np.where(x.mask, np.nan, 2.0))
    p = janserial.scan(x)
    assert p.metadata["fallback"] == "harmonic"
    np.testing.assert_allclose(p.mean, 2.0)


def test_lattice_second_stage_only_sees_measured_residuals(monkeypatch):
    pytest.importorskip("torch")
    from examples import gp

    x = replace(
        synthetic("scan_lines"),
        dataset="stem",
        config={"fourier": {}, "gp": {"noise": "measurement"}},
    )
    trend = janlattice.cascade.trend(replace(x, config={})).mean

    def spy(child):
        assert child.config == {"noise": "measurement"} and child.seed == x.seed
        np.testing.assert_array_equal(child.mask, x.mask)
        assert np.isnan(child.image[x.mask]).all()
        assert not child.image.flags.writeable
        np.testing.assert_allclose(child.image[~x.mask], (x.image - trend)[~x.mask])
        return Prediction(np.full_like(trend, 0.2), np.ones_like(trend))

    monkeypatch.setattr(gp, "predict", spy)
    result = janlattice.residual(x)
    np.testing.assert_array_equal(result.mean[~x.mask], x.image[~x.mask])
    np.testing.assert_allclose(result.mean[x.mask], trend[x.mask] + 0.2)
