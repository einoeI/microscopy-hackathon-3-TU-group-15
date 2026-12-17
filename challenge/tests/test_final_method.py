"""
Tests of the components of the final method (experiments/: kalman.py, the fusion, per-image self-calibration).
Run: /opt/sw/sci/2026.10/bin/python -m pytest tests -q
"""
import math
import os
import sys

import numpy as np
import pytest

torch = pytest.importorskip("torch")

EXP = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "experiments")
if EXP not in sys.path:
    sys.path.insert(0, EXP)

import common as C  # noqa: E402
from kalman import kalman_rows, kalman_sample, matern52_1d  # noqa: E402
from e12_router import fuse  # noqa: E402

PHI, SF2, LX, SN2, MEAN = 0.7, 1.3, 2.5, 0.05, 0.4


def _brute(z, vis):
    """Exact GP posterior with the separable kernel phi^|dr| x Matern52(dc) (what the smoother must equal)."""
    H, W = z.shape
    P = PHI ** np.abs(np.subtract.outer(np.arange(H), np.arange(H)))
    Kc = SF2 * matern52_1d(W, LX, "cpu").numpy()
    K = np.kron(P, Kc)
    o = vis.ravel()
    S = K[np.ix_(o, o)] + SN2 * np.eye(o.sum())
    A = K[:, o] @ np.linalg.inv(S)
    mu = A @ (z.ravel()[o] - MEAN) + MEAN
    var = np.diag(K - A @ K[o, :]) + SN2
    return mu.reshape(H, W), np.sqrt(var).reshape(H, W)


@pytest.fixture
def small(rng):
    H, W = 9, 11
    z = rng.normal(size=(H, W))
    vis = rng.random((H, W)) > 0.35
    vis[4] = False            # a whole missing scan line
    vis[-2:] = False          # a cutoff band
    return z, vis


def test_kalman_equals_exact_gp(small):
    z, vis = small
    mu, sd, _ = kalman_rows(z, vis, PHI, SF2, LX, SN2, MEAN, "cpu")
    bmu, bsd = _brute(z, vis)
    assert np.abs(mu - bmu).max() < 1e-6
    assert np.abs(sd - bsd).max() < 1e-6


def test_kalman_likelihood_prefers_true_phi(rng):
    """Data drawn from the prior with phi=0.9: the marginal likelihood should rank 0.9 above 0.1."""
    H, W = 40, 12
    Kc = SF2 * matern52_1d(W, LX, "cpu").numpy() + 1e-9 * np.eye(W)
    Lc = np.linalg.cholesky(Kc)
    x = np.zeros((H, W))
    x[0] = Lc @ rng.normal(size=W)
    for r in range(1, H):
        x[r] = 0.9 * x[r - 1] + math.sqrt(1 - 0.81) * (Lc @ rng.normal(size=W))
    z = x + math.sqrt(SN2) * rng.normal(size=x.shape)
    vis = np.ones_like(z, bool)
    ll = {p: kalman_rows(z, vis, p, SF2, LX, SN2, 0.0, "cpu", smooth=False)[2] for p in (0.1, 0.9)}
    assert ll[0.9] > ll[0.1]


def test_ffbs_samples_match_smoother(small):
    z, vis = small
    mu, sd, _ = kalman_rows(z, vis, PHI, SF2, LX, SN2, MEAN, "cpu")
    X = kalman_sample(z, vis, PHI, SF2, LX, SN2, MEAN, n=3000, device="cpu", seed=0)
    assert np.abs(X.mean(0) - mu).max() < 0.1
    assert np.median(X.std(0) / sd) == pytest.approx(1.0, abs=0.05)


def test_ffbs_samples_are_jointly_correlated(small):
    """Neighbouring missing pixels on the missing scan line must co-vary (the point of joint samples)."""
    z, vis = small
    X = kalman_sample(z, vis, PHI, SF2, LX, SN2, MEAN, n=3000, device="cpu", seed=1, noise=False)
    a, b = X[:, 4, 5], X[:, 4, 6]
    assert np.corrcoef(a, b)[0, 1] > 0.5


def _rec(mu, sd):
    return dict(id="x", draw=0, mu=np.asarray(mu, float), sd=np.asarray(sd, float))


def test_fusion_of_identical_experts_halves_variance():
    r = fuse([_rec([1.0, 2.0], [0.4, 0.4])], [_rec([1.0, 2.0], [0.4, 0.4])])[0]
    assert np.allclose(r["mu"], [1.0, 2.0])
    assert np.allclose(r["sd"], 0.4 / math.sqrt(2))


def test_fusion_weights_by_precision_and_keeps_disagreement():
    r = fuse([_rec([0.0], [0.1])], [_rec([1.0], [1.0])])[0]
    w = 100 / 101
    assert r["mu"][0] == pytest.approx(w * 0.0 + (1 - w) * 1.0)
    # disagreement 1.0 -> extra variance 0.25: the fused std can never be overconfident about a conflict
    assert r["sd"][0] == pytest.approx(math.sqrt(1 / 101 + 0.25))
    assert r["sd"][0] > 0.1


@pytest.mark.parametrize("true_scale", [0.5, 1.0, 2.0])
def test_self_calibration_recovers_scale(rng, true_scale):
    """Errors are N(0, true_scale^2) but the model says sd=1: the fitted scale must be ~true_scale."""
    abs_z = np.abs(true_scale * rng.normal(size=20000))
    assert C.fit_std_scale(abs_z) == pytest.approx(true_scale, rel=0.05)


@pytest.mark.parametrize("nu", ["1/2", "3/2", "5/2"])
def test_state_space_smoother_equals_exact_gp(nu, rng):
    """kalman_ss (OU / Matern-3/2 / Matern-5/2 across scan lines) = brute-force separable GP to 1e-6."""
    from kalman_ss import smoother, matern_t
    Hh, W = 9, 7
    z = rng.normal(size=(Hh, W))
    vis = rng.random((Hh, W)) > 0.3
    vis[3] = False
    vis[-2:] = False
    sf2, lx, sn2, mean, ell = 1.1, 2.0, 0.05, 0.2, 2.5
    Kc = sf2 * matern52_1d(W, lx, "cpu").numpy()
    K = np.kron(matern_t(nu, np.subtract.outer(np.arange(Hh), np.arange(Hh)).astype(float), ell), Kc)
    o = vis.ravel()
    S = K[np.ix_(o, o)] + sn2 * np.eye(o.sum())
    A = K[:, o] @ np.linalg.inv(S)
    bmu = (A @ (z.ravel()[o] - mean) + mean).reshape(Hh, W)
    bsd = np.sqrt(np.diag(K - A @ K[o]) + sn2).reshape(Hh, W)
    y = z.ravel()[o] - mean
    bll = -0.5 * y @ np.linalg.solve(S, y) - 0.5 * np.linalg.slogdet(S)[1] - 0.5 * o.sum() * math.log(2 * math.pi)
    mu, sd, ll = smoother(z, vis, nu, ell, sf2, lx, sn2, mean)
    assert np.abs(mu - bmu).max() < 1e-6
    assert np.abs(sd - bsd).max() < 1e-6
    assert abs(ll - bll) < 1e-6
