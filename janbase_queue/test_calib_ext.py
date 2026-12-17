"""Self-tests for calib_ext.py. Run: python janbase_queue/test_calib_ext.py (or via pytest)."""
import os
import sys

import numpy as np
from scipy import integrate, stats

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import calib_ext as ce  # noqa: E402

rng = np.random.default_rng(0)


def test_crps_closed_form():
    for e, s in [(0.3, 1.0), (-1.7, 0.5), (0.0, 2.0)]:
        f = lambda x: (stats.norm.cdf(x, e, s) - (x >= 0)) ** 2  # noqa: E731
        num = integrate.quad(f, -40, 0, limit=200)[0] + integrate.quad(f, 0, 40, limit=200)[0]
        assert abs(num - ce.gaussian_crps(e, s)) < 1e-6, (num, ce.gaussian_crps(e, s))


def test_alpha_recovery():
    sigma = rng.uniform(0.5, 2, 20000)
    e = rng.normal(0, 1.3 * sigma)
    for obj in ("coverage", "crps_cal"):
        a, _, _ = ce.fit_alpha_gamma(e, sigma, objective=obj)
        assert abs(a - 1.3) < 0.08, (obj, a)


def test_gamma_recovery():
    sigma = np.ones(30000)
    act = rng.uniform(0, 1, 30000)
    e = rng.normal(0, 0.8 * (1 + 1.0 * act))
    a, g, _ = ce.fit_alpha_gamma(e, sigma, act, objective="crps_cal")
    assert abs(a - 0.8) < 0.12 and abs(g - 1.0) < 0.35, (a, g)


def test_loo_matches_brute_force():
    x = np.sort(rng.uniform(0, 10, 40))
    K = np.exp(-0.5 * (x[:, None] - x[None, :]) ** 2) + 0.1 * np.eye(40)
    y = rng.multivariate_normal(np.zeros(40), K)
    r = ce.loo_residuals(K, y)
    for i in (0, 7, 39):
        m = np.arange(40) != i
        mu_i = K[i, m] @ np.linalg.solve(K[np.ix_(m, m)], y[m])
        assert abs((y[i] - mu_i) - r[i]) < 1e-8


def test_fuse_k_reduces_to_v31():
    muA, muB = rng.normal(size=100), rng.normal(size=100)
    sA, sB = rng.uniform(0.5, 2, 100), rng.uniform(0.5, 2, 100)
    mu, s = ce.fuse_k([muA, muB], [sA, sB])
    var_ref = 1 / (1 / sA ** 2 + 1 / sB ** 2) + 0.25 * (muA - muB) ** 2
    mu_ref = (muA / sA ** 2 + muB / sB ** 2) / (1 / sA ** 2 + 1 / sB ** 2)
    assert np.allclose(mu, mu_ref) and np.allclose(s ** 2, var_ref)


def test_distance_ratio():
    vis = np.ones((20, 20), bool)
    vis[10:, :] = False
    z = ce.distance_ratio(vis, ell_y=2.0, ell_x=1.0)
    assert z[9, 5] == 0 and abs(z[10, 5] - 0.5) < 1e-9 and abs(z[15, 5] - 3.0) < 1e-9


def test_shift_weights_correct_coverage():
    z_hidden = 4 * rng.beta(1, 3, 20000)
    z_real = rng.uniform(0, 4, 20000)
    sigma = np.ones_like(z_hidden)
    e_hidden = rng.normal(0, 0.5 + 0.5 * z_hidden)
    e_real = rng.normal(0, 0.5 + 0.5 * z_real)
    w = ce.shift_weights(z_hidden, z_real)
    a_unw, _, _ = ce.fit_alpha_gamma(e_hidden, sigma, objective="coverage", levels=(0.9,))
    a_w, _, _ = ce.fit_alpha_gamma(e_hidden, sigma, objective="coverage", levels=(0.9,), weights=w)
    cov_unw = ce.coverage_levels(e_real, a_unw * sigma, (0.9,))[0]
    cov_w = ce.coverage_levels(e_real, a_w * sigma, (0.9,))[0]
    assert abs(cov_w - 0.9) < abs(cov_unw - 0.9), (cov_unw, cov_w)


def test_hetero_finds_feature():
    n = 20000
    f = rng.normal(size=n)
    sigma = np.ones(n)
    e = rng.normal(0, np.exp(0.5 * f))
    F, _, _ = ce.standardise(f[:, None])
    a, b = ce.fit_hetero(e, sigma, F, tau=1.0)
    assert 0.35 < b[0] < 0.65, b


def test_oracle_bound():
    truth = rng.normal(size=5000)
    mb = truth + rng.normal(0, 1, 5000)
    mc = truth + rng.normal(0, 1, 5000)
    r = ce.oracle_fusion_bound(mb, mc, truth)
    assert 0.4 < r["w_star"] < 0.6 and 0.25 < r["rel_gain"] < 0.33


def test_column_target():
    img = np.tile(np.linspace(-1, 1, 30), (50, 1)) + rng.normal(0, 0.1, (50, 30))
    vis = np.ones_like(img, bool)
    vis[35:] = False
    m = ce.column_reversion_target(img, vis, phi=0.5)
    assert np.corrcoef(m, np.linspace(-1, 1, 30))[0, 1] > 0.99


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok ", name)
    print("all calib_ext tests passed")
