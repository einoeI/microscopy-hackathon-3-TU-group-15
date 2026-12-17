"""
Tests of the validation methodology in common.py (and the GP in gp_inpaint.py).

The scoring server holds the only ground truth, so every local number we trust comes from
"hide" masks: extra visible pixels removed and predicted. These tests check that this
machinery is sound:

  1. metrics      - the local metrics behave like proper scores on cases with a known answer
  2. calibration  - the std rescaling recovers a known miscalibration
  3. splits       - the holdout split is deterministic, stratified and never empty / complete
  4. hide masks   - only visible pixels, shaped like the image's own mask kind, never the
                    image's own mask (no leak), deterministic across scripts
  5. packaging    - predictions keep the observed pixels and pass the server's checks
  6. GP           - no leak from hidden pixels; calibrated on data drawn from its own prior;
                    uncertainty grows with distance from the data

Run from challenge/:
    /opt/sw/sci/2026.10/bin/python -m pytest tests -q
"""

import math

import numpy as np
import pytest

import common as C
import scoring_client as ch


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------

def _sample(mask, kind="blobs", ds="afm_height", sid="afm_height_9999", seed=0):
    rng = np.random.default_rng(seed)
    img = rng.normal(5.0, 2.0, mask.shape)
    img[mask] = np.nan
    v = img[~mask]
    return C.Sample(sid, ds, kind, img, mask, float(np.median(v)), float(v.std()))


def _hetero(rng, n=200_000, sd_scale=1.0):
    """Truth drawn from N(mu, sd) with per-pixel sd; the predicted sd is sd * sd_scale."""
    mu = rng.normal(0, 1, n)
    sd = rng.uniform(0.05, 0.5, n)
    y = mu + sd * rng.normal(size=n)
    return y, mu, sd * sd_scale


# ---------------------------------------------------------------------------
# 1. metrics
# ---------------------------------------------------------------------------

class TestMetrics:
    def test_perfect_prediction(self, rng):
        y = rng.normal(size=1000)
        m = C.image_metrics(y, y.copy(), np.full_like(y, 1e-9), data_range=4.0)
        assert m["nrmse"] == 0 and m["nmae"] == 0
        assert m["pearson"] == pytest.approx(1.0)
        assert m["crps"] < 1e-9
        assert m["psnr"] > 200

    def test_normalisation_by_range(self, rng):
        y = rng.normal(size=1000)
        mu = y + 0.1
        a = C.image_metrics(y, mu, np.ones_like(y), 1.0)
        b = C.image_metrics(y, mu, np.ones_like(y), 2.0)
        assert b["nrmse"] == pytest.approx(a["nrmse"] / 2)
        assert b["psnr"] == pytest.approx(a["psnr"] + 20 * math.log10(2))

    def test_crps_closed_form(self):
        # CRPS(N(0,1), 0) = 2*phi(0) - 1/sqrt(pi)
        expected = 2 / math.sqrt(2 * math.pi) - 1 / math.sqrt(math.pi)
        assert float(C.gaussian_crps(np.array(0.0), 0.0, 1.0)) == pytest.approx(expected, rel=1e-6)

    def test_crps_matches_monte_carlo(self, rng):
        mu, sd, y = 0.3, 0.7, 1.1
        x = rng.normal(mu, sd, 400_000)
        x2 = rng.normal(mu, sd, 400_000)
        mc = np.mean(np.abs(x - y)) - 0.5 * np.mean(np.abs(x - x2))
        assert float(C.gaussian_crps(np.array(y), mu, sd)) == pytest.approx(mc, rel=0.02)

    def test_crps_is_proper(self, rng):
        """The expected CRPS is lowest for the true std: neither over- nor under-confidence pays."""
        y, mu, sd = _hetero(rng)
        crps = {s: np.mean(C.gaussian_crps(y, mu, sd * s)) for s in (0.5, 0.8, 1.0, 1.25, 2.0)}
        assert min(crps, key=crps.get) == 1.0

    def test_calibrated_prediction(self, rng):
        y, mu, sd = _hetero(rng)
        m = C.image_metrics(y, mu, sd, 4.0)
        assert m["coverage_90"] == pytest.approx(0.90, abs=0.005)
        assert m["calib_error"] < 0.005
        assert m["unc_err_corr"] > 0.3          # sd tracks the error

    @pytest.mark.parametrize("s, cov_lo, cov_hi", [(1 / 3, 0.0, 0.55), (3.0, 0.999, 1.0)])
    def test_miscalibration_detected(self, rng, s, cov_lo, cov_hi):
        y, mu, sd = _hetero(rng, sd_scale=s)
        m = C.image_metrics(y, mu, sd, 4.0)
        assert cov_lo <= m["coverage_90"] <= cov_hi
        assert m["calib_error"] > 0.15

    def test_constant_std_has_no_unc_err_corr(self, rng):
        y, mu, _ = _hetero(rng)
        assert abs(C.image_metrics(y, mu, np.full_like(y, 0.3), 4.0)["unc_err_corr"]) < 1e-9

    def test_summary_averages_kinds_not_images(self):
        """Like the server: average per mask kind, then over kinds."""
        recs = [("blobs", {m: 1.0 for m in C.LOCAL_METRICS})] * 3 + \
               [("lakes", {m: 3.0 for m in C.LOCAL_METRICS})]
        s = C.summarize(recs, "test")
        assert s["overall"]["nrmse"] == pytest.approx(2.0)
        assert s["by_kind"]["blobs"]["n"] == 3

    def test_local_metric_names_exist_on_server(self):
        assert set(C.LOCAL_METRICS) <= set(ch.METRICS)


# ---------------------------------------------------------------------------
# 2. calibration
# ---------------------------------------------------------------------------

class TestCalibration:
    @pytest.mark.parametrize("true_alpha", [0.4, 1.0, 2.5])
    def test_scale_recovered(self, rng, true_alpha):
        y, mu, sd = _hetero(rng, n=50_000, sd_scale=1 / true_alpha)
        alpha = C.fit_std_scale(np.abs(y - mu) / sd)
        assert alpha == pytest.approx(true_alpha, rel=0.05)

    def test_scales_per_kind(self, rng):
        y1, mu1, sd1 = _hetero(rng, n=30_000, sd_scale=0.5)
        y2, mu2, sd2 = _hetero(rng, n=30_000, sd_scale=2.0)
        a = C.fit_scales([("blobs", y1, mu1, sd1), ("lakes", y2, mu2, sd2)])
        assert a["blobs"] == pytest.approx(2.0, rel=0.05)
        assert a["lakes"] == pytest.approx(0.5, rel=0.05)

    def test_affine_fixes_offset(self, rng):
        """True std = 0.2 + raw std: a pure scale cannot fix this, alpha*sd + beta can."""
        n = 40_000
        raw = rng.uniform(0.01, 0.5, n)
        e = (0.2 + raw) * rng.normal(size=n)
        a, b = C.fit_affine(np.abs(e), raw)
        cal = C.image_metrics(e, np.zeros(n), C.apply_cal(raw, (a, b)), 4.0)
        scaled = C.image_metrics(e, np.zeros(n), C.apply_cal(raw, C.fit_std_scale(np.abs(e) / raw)), 4.0)
        assert cal["calib_error"] < 0.02
        assert cal["crps"] <= scaled["crps"]
        assert b > 0

    def test_calibration_generalises_to_new_draws(self, rng):
        """A scale fitted on one draw keeps the coverage on an independent draw."""
        y, mu, sd = _hetero(rng, n=50_000, sd_scale=0.5)
        alpha = C.fit_std_scale(np.abs(y - mu) / sd)
        y2, mu2, sd2 = _hetero(np.random.default_rng(99), n=50_000, sd_scale=0.5)
        m = C.image_metrics(y2, mu2, alpha * sd2, 4.0)
        assert m["coverage_90"] == pytest.approx(0.90, abs=0.01)


# ---------------------------------------------------------------------------
# 3. holdout split
# ---------------------------------------------------------------------------

class TestSplit:
    def test_deterministic(self, real_samples):
        assert C.split_holdout(real_samples, 0.2, 0) == C.split_holdout(real_samples, 0.2, 0)
        assert C.split_holdout(real_samples, 0.2, 0) != C.split_holdout(real_samples, 0.2, 1)

    def test_stratified(self, real_samples):
        held = C.split_holdout(real_samples, 0.2, 0)
        groups = {}
        for s in real_samples:
            groups.setdefault((s.dataset, s.kind), []).append(s.id)
        for key, ids in groups.items():
            n = sum(i in held for i in ids)
            if len(ids) >= 2:
                assert 1 <= n < len(ids), f"{key}: {n}/{len(ids)} held out"
            else:
                assert n == 0, f"{key}: the only image is held out, nothing left to train on"

    def test_no_holdout(self, real_samples):
        assert C.split_holdout(real_samples, 0.0, 0) == set()


# ---------------------------------------------------------------------------
# 4. hide masks
# ---------------------------------------------------------------------------

class TestHideMasks:
    def test_real_samples(self, real_samples):
        """Every hide mask: visible pixels only, enough of them, deterministic."""
        for ds in C.DATASETS:
            S = [s for s in real_samples if s.dataset == ds]
            pool = C.build_pool(S)
            nd = 6
            a = C.validation_hides(S, pool, seed=0, n_draws=nd)
            b = C.validation_hides(S, pool, seed=0, n_draws=nd)
            for (s, h), (_, h2) in zip(a, b):
                assert h.shape == s.mask.shape and h.dtype == bool
                assert not (h & s.mask).any(), f"{s.id}: hides already-missing pixels"
                assert h.sum() >= 20, f"{s.id}: only {h.sum()} pixels hidden"
                assert (h == h2).all(), f"{s.id}: not deterministic"
            # repeated draws give different masks (otherwise n_draws adds nothing). Single pairs
            # may repeat: with one other real mask of that kind there are only 8 dihedral variants.
            for i in range(0, len(a), nd):
                if a[i][0].kind != "cutoff":
                    distinct = {a[j][1].tobytes() for j in range(i, i + nd)}
                    assert len(distinct) >= 3, f"{a[i][0].id}: {len(distinct)} distinct masks in {nd} draws"

    def test_scan_lines_hide_whole_rows(self, real_samples):
        for s in real_samples:
            if s.kind != "scan_lines":
                continue
            h = C.make_hide_mask(s, np.random.default_rng(0), {})
            vis = ~s.mask
            for r in np.nonzero(h.any(1))[0]:
                assert (h[r] == vis[r]).all(), f"{s.id}: row {r} only partly hidden"

    def test_cutoff_hides_band_above_cutoff(self, real_samples):
        for s in real_samples:
            if s.kind != "cutoff":
                continue
            c = C.cutoff_row(s.mask)
            assert c < s.mask.shape[0], f"{s.id}: cutoff image without fully missing bottom rows"
            h = C.make_hide_mask(s, np.random.default_rng(0), {})
            rows = np.nonzero(h.any(1))[0]
            assert rows.max() == c - 1, f"{s.id}: hidden band does not touch the cutoff row"
            assert (np.diff(rows) == 1).all(), f"{s.id}: hidden band not contiguous"

    def test_cutoff_row(self):
        m = np.zeros((10, 8), bool)
        assert C.cutoff_row(m) == 10
        m[7:] = True
        m[2, :] = True     # a full missing row above the cutoff does not count
        assert C.cutoff_row(m) == 7

    @pytest.mark.parametrize("kind", ["lakes", "blobs", "random_lines"])
    def test_never_uses_own_mask(self, kind):
        """Hiding an image's own mask again would hide nothing (all already missing)."""
        own = np.zeros((64, 64), bool)
        own[10:30, 10:30] = True
        other = np.zeros((64, 64), bool)
        other[40:50, 5:60] = True
        s = _sample(own, kind=kind, ds="kpfm", sid="kpfm_0000")
        pool = {("kpfm", kind): [("kpfm_0000", own)], ("stem", kind): [("stem_0000", other)]}
        for seed in range(10):
            h = C.make_hide_mask(s, np.random.default_rng(seed), pool)
            variants = [np.rot90(other, k) for k in range(4)]
            variants += [v[:, ::-1] for v in variants]
            assert any((h == (v & ~own)).all() for v in variants)

    @pytest.mark.parametrize("kind", ["lakes", "blobs", "random_lines"])
    def test_synthetic_fallback(self, kind):
        s = _sample(np.zeros((64, 64), bool), kind=kind)
        h = C.make_hide_mask(s, np.random.default_rng(0), {})
        assert 20 <= h.sum() < h.size

    def test_hide_fraction_is_moderate(self, real_samples):
        """Validation must leave context like the real input: hide well under half the visible pixels."""
        for ds in C.DATASETS:
            S = [s for s in real_samples if s.dataset == ds]
            for s, h in C.validation_hides(S, C.build_pool(S)):
                frac = h.sum() / (~s.mask).sum()
                assert frac < 0.6, f"{s.id} ({s.kind}): hides {frac:.0%} of the visible pixels"


# ---------------------------------------------------------------------------
# 5. data and packaging
# ---------------------------------------------------------------------------

class TestData:
    def test_manifest_matches_masks(self, real_samples):
        for ds in C.DATASETS:
            _, man = ch.load_data(ds, C.DEFAULT_DATA_DIR)
            for s in (s for s in real_samples if s.dataset == ds):
                assert np.isnan(s.image[s.mask]).all() and np.isfinite(s.image[~s.mask]).all()
                assert s.mask.mean() == pytest.approx(man[s.id]["missing_fraction"], abs=0.01)
                assert s.kind == man[s.id]["mask_kind"]

    def test_normalisation(self, real_samples):
        for s in real_samples:
            v = s.z[~s.mask]
            assert abs(np.median(v)) < 1e-9 and v.std() == pytest.approx(1.0)

    def test_dataset_sizes(self, real_samples):
        n = {d: sum(s.dataset == d for s in real_samples) for d in C.DATASETS}
        assert n == {"afm_height": 21, "pfm_amplitude": 21, "topography": 51, "kpfm": 10, "stem": 19}


class TestPackaging:
    def test_to_prediction(self, rng):
        mask = rng.random((32, 32)) < 0.3
        s = _sample(mask)
        p = C.to_prediction(s, np.zeros(mask.shape), np.ones(mask.shape))
        assert (p["mean"][~mask] == s.image[~mask]).all()
        assert (p["std"][~mask] == 0).all()
        assert np.allclose(p["mean"][mask], s.center) and np.allclose(p["std"][mask], s.scale)

    def test_std_floor(self, rng):
        mask = rng.random((16, 16)) < 0.5
        p = C.to_prediction(_sample(mask), np.zeros(mask.shape), np.zeros(mask.shape))
        assert (p["std"][mask] > 0).all()

    def test_roundtrip_and_server_format(self, tmp_path, rng):
        mask = rng.random((32, 32)) < 0.3
        s = _sample(mask, sid="kpfm_0000")
        preds = {s.id: C.to_prediction(s, rng.normal(size=mask.shape), np.ones(mask.shape))}
        C.save_predictions(preds, str(tmp_path / "p.npz"))
        back = C.load_predictions(str(tmp_path / "p.npz"))
        assert np.allclose(back[s.id]["mean"], preds[s.id]["mean"], rtol=1e-6)
        payload = ch.pack_predictions(back, {s.id: {"mask": mask}})
        assert payload[f"{s.id}__mean"].size == mask.sum()

    def test_server_format_rejects_nan(self, rng):
        mask = rng.random((8, 8)) < 0.5
        bad = {"x": {"mean": np.full((8, 8), np.nan), "std": np.ones((8, 8))}}
        with pytest.raises(ValueError):
            ch.pack_predictions(bad, {"x": {"mask": mask}})

    def test_saved_gp_predictions_are_valid(self, real_samples):
        """The submitted GP predictions: right ids, observed pixels untouched, positive std."""
        import glob
        files = sorted(glob.glob(f"{C.DEFAULT_OUT_DIR}/gp/*/predictions_*.npz"))
        if not files:
            pytest.skip("no saved GP predictions")
        by_id = {s.id: s for s in real_samples}
        for f in files:
            for sid, p in C.load_predictions(f).items():
                s = by_id[sid]
                assert np.allclose(p["mean"][~s.mask], s.image[~s.mask], rtol=1e-5, atol=1e-5)
                assert (p["std"][s.mask] > 0).all() and np.isfinite(p["mean"]).all()


# ---------------------------------------------------------------------------
# 6. GP
# ---------------------------------------------------------------------------

torch = pytest.importorskip("torch")
G = pytest.importorskip("gp_inpaint")
CPU = torch.device("cpu")


def _matern_field(n=64, ly=5.0, lx=5.0, sn=0.03, seed=0):
    """An image drawn from the GP's own prior (Matern-5/2), plus white noise."""
    rr, cc = np.mgrid[:n, :n]
    X = torch.tensor(np.stack([rr.ravel(), cc.ravel()], -1), dtype=torch.float64)
    K = G.matern52(X, X, ly, lx) + 1e-8 * torch.eye(n * n, dtype=torch.float64)
    L = torch.linalg.cholesky(K).numpy()
    rng = np.random.default_rng(seed)
    f = (L @ rng.normal(size=n * n)).reshape(n, n)
    return f + sn * rng.normal(size=(n, n))


@pytest.fixture(scope="module")
def field():
    return _matern_field()


class TestGP:
    def test_no_leak_from_hidden_pixels(self, field):
        """Changing the values of hidden pixels must not change the prediction."""
        rng = np.random.default_rng(0)
        hide = rng.random(field.shape) < 0.2
        hp = G.Hyper(4.0, 4.0, 1.0, 0.01, 0.1, 0.0)
        z2 = field.copy()
        z2[hide] = 1e3
        a = G.gp_predict(field, ~hide, hide, hp, CPU, rng=np.random.default_rng(1))
        b = G.gp_predict(z2, ~hide, hide, hp, CPU, rng=np.random.default_rng(1))
        assert np.allclose(a[0], b[0]) and np.allclose(a[1], b[1])

    def test_only_targets_predicted(self, field):
        hide = np.zeros(field.shape, bool)
        hide[20:30, 20:30] = True
        mu, sd = G.gp_predict(field, ~hide, hide, G.Hyper(4, 4, 1, 0.01, 0.1, 0), CPU)
        assert (mu[~hide] == 0).all() and (sd[~hide] == 0).all() and (sd[hide] > 0).all()

    def test_hyperparameters_recovered(self, field):
        hp = G.fit_hyper(field, np.ones(field.shape, bool), np.random.default_rng(0), CPU,
                         n_windows=4, steps=150)
        assert 2.5 < hp.ly < 10 and 2.5 < hp.lx < 10, hp
        assert hp.sn2 < 0.05, hp

    def test_calibrated_on_its_own_prior(self, field):
        """With the right model the raw GP std should already be calibrated (no rescaling)."""
        rng = np.random.default_rng(0)
        hide = rng.random(field.shape) < 0.3
        hp = G.fit_hyper(field, ~hide, rng, CPU, n_windows=4, steps=150)
        mu, sd = G.gp_predict(field, ~hide, hide, hp, CPU, rng=rng)
        m = C.image_metrics(field[hide], mu[hide], sd[hide], np.ptp(field))
        assert 0.80 < m["coverage_90"] < 0.97, m
        assert m["calib_error"] < 0.08, m
        assert m["pearson"] > 0.95, m

    def test_beats_mean_fill(self, field):
        rng = np.random.default_rng(0)
        hide = np.zeros(field.shape, bool)
        hide[24:40, 24:40] = True
        hp = G.fit_hyper(field, ~hide, rng, CPU, n_windows=4, steps=150)
        mu, sd = G.gp_predict(field, ~hide, hide, hp, CPU, rng=rng)
        y = field[hide]
        assert np.mean((mu[hide] - y) ** 2) < np.mean((field[~hide].mean() - y) ** 2)

    def test_uncertainty_grows_into_cutoff(self, field):
        """Deeper into a stopped scan the std must grow and approach the prior std."""
        hide = np.zeros(field.shape, bool)
        hide[40:] = True
        hp = G.Hyper(5.0, 5.0, 1.0, 1e-3, 0.2, 0.0)
        _, sd = G.gp_predict(field, ~hide, hide, hp, CPU, tile=8, margin=12)
        row_sd = sd[40:].mean(1)
        assert row_sd[0] < 0.5 * row_sd[-1]
        assert np.all(np.diff(row_sd[:10]) > 0)
        assert row_sd[-1] == pytest.approx(math.sqrt(hp.sf2 + hp.sc2 + hp.sn2), rel=0.05)
