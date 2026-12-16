"""Calibration: turn a raw sigma into one whose intervals cover at the stated rate.

All calibrators are fitted on *calibration images* and applied to other images
(image-level split: pixels of one image are correlated, so they never land on
both sides). They are fitted per group = dataset x mask type, both known at
test time.

Two families:

* Rescaling (raw, scalar, per_kind, binned, crps_scalar, calerr_scalar) only
  multiplies sigma. The ranking of pixels by sigma stays the same, so they fix
  coverage and width but never the rank correlation between sigma and error.
* Feature-based (features) builds a new sigma from several per-pixel features,
  log sigma' = a + b . features, fitted by minimising CRPS (EMOS-style
  post-processing from weather forecasting). This one *can* change the ranking.

Interface: fit(cases) with cases having .group .err .sigma .feats .scale;
apply(sigma, group, feats=None, scale=None) -> calibrated sigma (data units).
"""

import numpy as np
from scipy import optimize, stats

Z90 = 1.6448536269514722
LEVELS = np.array([0.5, 0.8, 0.9, 0.95])
ZL = stats.norm.ppf(0.5 + LEVELS / 2)
MAX_PIXELS = 200_000          # per group, subsampled for speed when fitting


def _factor(z):
    return np.quantile(z, 0.9) / Z90 if len(z) else 1.0


def _by_group(cases, rng=None, max_pixels=MAX_PIXELS):
    """{group: (err, sigma, feats, scale-per-pixel)} pooled over cases, subsampled."""
    rng = rng or np.random.default_rng(0)
    out = {}
    for g in sorted({c.group for c in cases}):
        cs = [c for c in cases if c.group == g]
        e = np.concatenate([c.err for c in cs]).astype(np.float64)
        s = np.concatenate([c.sigma for c in cs]).astype(np.float64)
        f = np.concatenate([c.feats for c in cs]).astype(np.float64)
        sc = np.concatenate([np.full(len(c.err), c.scale) for c in cs])
        if len(e) > max_pixels:
            i = rng.choice(len(e), max_pixels, replace=False)
            e, s, f, sc = e[i], s[i], f[i], sc[i]
        out[g] = (e, np.maximum(s, 1e-30), f, sc)
    return out


class NoCalibration:
    name = "raw"

    def fit(self, cases):
        return self

    def apply(self, sigma, group, feats=None, scale=None):
        return sigma


class Scalar:
    """One factor for everything (all groups pooled)."""
    name = "scalar"

    def fit(self, cases):
        self.f = _factor(np.concatenate([np.abs(c.err) / np.maximum(c.sigma, 1e-30) for c in cases]))
        return self

    def apply(self, sigma, group, feats=None, scale=None):
        return sigma * self.f


class PerKind:
    """One factor per group, fitted for 90 % coverage."""
    name = "per_kind"

    def fit(self, cases):
        self.f = {g: _factor(np.abs(e) / s) for g, (e, s, _, _) in _by_group(cases).items()}
        return self

    def apply(self, sigma, group, feats=None, scale=None):
        return sigma * self.f[group]


class _GridFactor:
    """One factor per group, chosen on a grid around the 90 % factor to minimise `loss`."""

    def loss(self, e, s):
        raise NotImplementedError

    def fit(self, cases):
        self.f = {}
        for g, (e, s, _, _) in _by_group(cases, max_pixels=50_000).items():
            f0 = _factor(np.abs(e) / s)
            grid = f0 * np.exp(np.linspace(np.log(0.25), np.log(4), 81))
            self.f[g] = grid[np.argmin([self.loss(e, s * f) for f in grid])]
        return self

    def apply(self, sigma, group, feats=None, scale=None):
        return sigma * self.f[group]


class CRPSScalar(_GridFactor):
    """One factor per group, minimising CRPS."""
    name = "crps_scalar"

    def loss(self, e, s):
        return np.mean(_crps(e, s))


class CalErrScalar(_GridFactor):
    """One factor per group, minimising the server's calibration error
    (mean |coverage - nominal| at 50/80/90/95 %)."""
    name = "calerr_scalar"

    def loss(self, e, s):
        cov = (np.abs(e)[:, None] <= ZL[None, :] * s[:, None]).mean(0)
        return np.mean(np.abs(cov - LEVELS))


class Binned:
    """Per group and per sigma bin (10 quantile bins of the raw sigma), then forced
    monotone so a larger raw sigma never gets a smaller calibrated sigma.
    Close in spirit to posterior-variance-binned conformal calibration."""
    name = "binned"

    def __init__(self, n_bins=10):
        self.n_bins = n_bins

    def fit(self, cases):
        self.maps = {}
        for g, (e, s, _, _) in _by_group(cases).items():
            z = np.abs(e) / s
            edges = np.unique(np.quantile(s, np.linspace(0, 1, self.n_bins + 1)))
            if len(edges) < 3:                                   # sigma (almost) constant
                self.maps[g] = (np.array([s.min(), s.max() + 1e-30]), np.full(2, _factor(z) * s.mean()))
                continue
            idx = np.clip(np.searchsorted(edges, s, side="right") - 1, 0, len(edges) - 2)
            centers, cal = [], []
            for b in range(len(edges) - 1):
                sel = idx == b
                if sel.any():
                    centers.append(np.median(s[sel]))
                    cal.append(np.median(s[sel]) * _factor(z[sel]))
            self.maps[g] = (np.array(centers), np.maximum.accumulate(cal))
        return self

    def apply(self, sigma, group, feats=None, scale=None):
        centers, cal = self.maps[group]
        out = np.interp(sigma, centers, cal)
        out = np.where(sigma < centers[0], sigma * cal[0] / centers[0], out)
        return np.where(sigma > centers[-1], sigma * cal[-1] / centers[-1], out)


class Features:
    """New sigma from per-pixel features (features.py), per group:

        sigma' = scale * exp(a + b . features)

    fitted by minimising the mean CRPS of the normalised error (EMOS-style).
    Features: log of the method's sigma, log distance to the nearest visible
    pixel, log local roughness (9x9 and 33x33 windows).
    """
    name = "features"

    def fit(self, cases):
        self.params = {}
        for g, (e, s, f, sc) in _by_group(cases, max_pixels=60_000).items():
            en = e / sc
            mu, sd = f.mean(0), f.std(0) + 1e-9
            F = (f - mu) / sd
            a0 = np.log(_factor(np.abs(e) / s) * np.median(s / sc))

            def loss(p):
                return np.mean(_crps(en, np.exp(np.clip(p[0] + F @ p[1:], -30, 30))))

            p0 = np.r_[a0, np.zeros(F.shape[1])]
            res = optimize.minimize(loss, p0, method="L-BFGS-B")
            self.params[g] = (res.x, mu, sd)
        return self

    def apply(self, sigma, group, feats=None, scale=None):
        p, mu, sd = self.params[group]
        F = (feats - mu) / sd
        return scale * np.exp(np.clip(p[0] + F @ p[1:], -30, 30))


class FeaturesCovered(Features):
    """`features`, then one factor per group so 90 % intervals cover 90 % again.
    CRPS-optimal sigma tends to be too narrow for the coverage target; the factor
    fixes coverage without changing the ranking the features learned."""
    name = "features_cov"

    def fit(self, cases):
        super().fit(cases)
        self.f = {}
        for g in {c.group for c in cases}:
            cs = [c for c in cases if c.group == g]
            z = np.concatenate([np.abs(c.err) / super(FeaturesCovered, self).apply(
                c.sigma, g, c.feats.astype(np.float64), c.scale) for c in cs])
            self.f[g] = _factor(z)
        return self

    def apply(self, sigma, group, feats=None, scale=None):
        return super().apply(sigma, group, feats, scale) * self.f[group]


def _crps(e, s):
    z = e / s
    return s * (z * (2 * stats.norm.cdf(z) - 1) + 2 * stats.norm.pdf(z) - 1 / np.sqrt(np.pi))


CALIBRATORS = {c.name: c for c in (NoCalibration, Scalar, PerKind, Binned, CRPSScalar, CalErrScalar, Features, FeaturesCovered)}
