# trustfill: baseline for challenge 1.27

Fill → raw σ → calibration, scored locally with the server's metrics on pixels whose true value we know.

```bash
source .venv/bin/activate
python -m trustfill.baseline                      # all methods, all datasets (~5 min on 14 cores)
python -m trustfill.baseline --datasets kpfm --methods biharmonic kalman
python -m trustfill.baseline --kinds cutoff --methods constant analog   # one mask type only
python -m trustfill.submit                        # current best (analog + features_cov): predictions saved locally, server not contacted
python -m trustfill.submit --send                 # final submission only
```

| Module | What it does |
|---|---|
| `data.py` | Loads `challenge/data/`; per-image robust scaling (1st–99th percentile → 0–1) |
| `masks.py` | Our own six mask types, copied from the organizers' geometry; `holdout()` hides extra *visible* pixels |
| `methods.py` | Fill methods returning mean and raw σ: `constant`, `biharmonic`, `kalman`, `kalman_level`, `kalman_2d`, `analog`, `analog_raw` |
| `analog.py` | Analog forecasting with skill blending for stopped scans (explorative) |
| `submit.py` + `scoring_client.py` | Predict the real images and save them locally; `--send` submits them (unchanged copy of the challenge client) |
| `calibrate.py` | Fitted per dataset × mask type. Rescaling: `raw`, `scalar`, `per_kind`, `binned`, `crps_scalar`, `calerr_scalar`. Feature-based: `features`, `features_cov` |
| `features.py` | Per-pixel difficulty features for feature-based σ: method σ, distance to nearest visible pixel, local roughness (9×9, 33×33) |
| `metrics.py` | NRMSE, NMAE, PSNR, Pearson, CRPS, calibration error, coverage at 50/80/90/95 %, σ–error correlation (Pearson and Spearman), 90 % interval width |
| `baseline.py` | Runs everything with two image-level folds; writes per-case results to `results/baseline.csv` |

## Protocol

- **Methods are chosen on local held-out pixels only (`baseline.py`), never on server scores.** The server holds the test ground truth; picking whatever scores best there overfits the test set. `submit.py` contacts it only with `--send`, for the final submission, and without error maps (they show ground truth).
- Each of the 122 images gets one extra mask of each of the six types, on visible pixels only: 732 cases. The method sees original mask + extra mask and is scored on the extra pixels.
- Images, with all six of their cases, are split into two folds per dataset. Calibration is fitted on one fold and scored on the other, so all numbers are out-of-fold.
- Averaging as on the server: over cases per mask type, then over mask types.
- Not reproduced locally: SSIM (needs complete windows of true values). The data range is that of the visible pixels, not of the hidden true image.

## The Kalman model and the paper

`methods.kalman_rts` is the S2 state (height + line-to-line rate) of the primary model M07 in Reddy & Kalinin, arXiv:2609.10638 (`paper/`). Since we know the masks, the line-quality detector is replaced by "no measurement update on missing pixels", i.e. the paper's q → 0 limit. Noise defaults are the paper's `DEFAULTS_S2`.

Checked against the authors' `kalman_forward` / `kalman_backward` (dev repo `1996suryamandalreddy-maker/spm-reconstruction`, commit `83f381f`) on a topography scan-lines image:
- Means agree to a median of 6·10⁻⁵ and smoothed σ to 9·10⁻⁵, in units where the image spans ~1.
- The only larger differences are in columns where the reference clips its state to [−0.3, 1.4], a limit our robust scaling exceeds. We don't clip.
- Ours is vectorised over columns: 0.3 s vs 9.4 s per image.

Our σ is the predictive σ of a *measurement*: √(P_height + r²). It includes the measurement-noise floor.

## First results (all datasets, seed 0, out-of-fold)

Overall, averaged over the six mask types:

| Method | Calibration | NRMSE | CRPS | cov_90 | calib_error | Spearman(σ, \|e\|) |
|---|---|---|---|---|---|---|
| constant (starter notebook) | per_kind | 0.131 | 0.074 | 0.90 | 0.048 | 0.00 |
| **biharmonic + √distance** | binned | **0.073** | **0.044** | 0.89 | 0.154 | 0.24 |
| kalman (paper S2) | binned | 0.173 | 1.105 | 0.89 | 0.135 | 0.32 |
| kalman_level | binned | 0.084 | 0.080 | 0.89 | 0.118 | 0.21 |
| kalman_2d | per_kind | 0.155 | 0.201 | 0.90 | 0.152 | 0.26 |

NRMSE per held-out mask type (calibration doesn't change the mean):

| Method | scan_lines | random_lines | lakes | blobs | dropped_pixels | cutoff |
|---|---|---|---|---|---|---|
| constant | 0.132 | 0.131 | 0.124 | 0.130 | 0.131 | **0.135** |
| biharmonic | **0.041** | **0.033** | **0.071** | **0.043** | **0.027** | 0.222 |
| kalman | 0.048 | 0.098 | 0.106 | 0.062 | 0.042 | 0.679 |
| kalman_level | 0.054 | 0.098 | 0.090 | 0.066 | 0.049 | 0.148 |
| kalman_2d | 0.048 | 0.045 | 0.078 | 0.049 | 0.034 | 0.677 |

What this says:

1. **Biharmonic is the best fill on five of six mask types, including `scan_lines`.** This agrees with the paper's own known-mask benchmark (Table S5: TV 0.071, CS 0.080 vs Kalman+RTS 0.086). The Kalman model's advantage there came from *detecting* bad lines, and we are given the masks.
2. **`cutoff`: nothing beats the image mean yet.** The paper's constant-rate state extrapolates the last trend linearly into 77 unmeasured rows and runs away (0.68). The level-only state does better (0.148) but still loses to the constant (0.135). Far from the last measured row, the best guess is the image mean; near it, the last rows. That is a mean-reverting (AR(1) / Ornstein–Uhlenbeck) state, the obvious next model.
3. **Columns are independent in the paper's model, so it fails on vertical lines.** `random_lines` contains ~7–10 full-length vertical lines per image, where a column has no data at all (0.098 vs 0.033 biharmonic). Running a second pass along the rows (`kalman_2d`) fixes most of it (0.045).
4. **The Kalman σ ranks errors best** (Spearman 0.32 vs 0.24), even where its mean is worse. Pairing the biharmonic mean with a Kalman- or distance-based σ is a cheap next step.
5. **Errors have heavier tails than a Gaussian.** With σ fitted for 90 %, coverage is 0.71 at 50 % and 0.92 at 95 % (targets 0.50 and 0.95). One σ per pixel can't fit all four levels, so `calib_error` stays at ~0.15.
6. **Calibration must be per dataset, not pooled.** With pooled per-kind calibration, biharmonic's cov_90 is 0.97 on AFM height, 0.96 topography, 0.87 PFM, 0.86 KPFM, and **0.70 on STEM**. The dataset is known at test time, so fit per dataset × mask type.

## First server check (biharmonic + per_kind, fitted per dataset)

> Earlier server checks, kept as a record. From now on we don't compare methods on the server (see Protocol).

`submit.py --send` uses `trustfill/scoring_client.py`, an unchanged copy of `challenge/scoring_client.py`.

| Dataset | NRMSE server | NRMSE local | CRPS | CalErr | Cov90 | UncErr r |
|---|---|---|---|---|---|---|
| afm_height | 0.035 | 0.035 | 0.023 | 0.209 | 0.91 | 0.27 |
| pfm_amplitude | 0.080 | 0.084 | 0.049 | 0.160 | 0.90 | 0.17 |
| topography | 0.058 | 0.063 | 0.034 | 0.158 | 0.91 | 0.27 |
| kpfm | 0.114 | 0.098 | 0.064 | 0.072 | 0.88 | 0.26 |
| stem | 0.115 | 0.118 | 0.074 | 0.151 | 0.88 | 0.10 |

For reference, the starter notebook's constant fill on PFM scores NRMSE 0.115, CRPS 0.064, CalErr 0.054, Cov90 0.92 and UncErr r 0.00.

- **The local protocol predicts the server well.** NRMSE agrees within ~0.01 except KPFM (only 10 images).
- **Per-dataset calibration works.** Cov90 is 0.88–0.91 on every dataset, instead of 0.70–0.97 when pooled.
- **CalErr is worse than the constant fill.** This is the heavy-tail problem (finding 5): σ is right at 90 % but too wide at 50 %.
- **STEM error maps:**
  - Biharmonic smears the atoms in lakes, blobs and scan lines.
  - Its σ (distance only) is constant for dropped pixels and lines, so the UncErr r is ≈ 0 there.
  - The `cutoff` extrapolation produces smooth streaks.

## Explorative: analog forecasting for `cutoff` (`analog.py`)

Borrowed from weather prediction (Lorenz's method of analogues). To continue a scan that stopped:

1. Take the last 8 measured rows as the template.
2. Search the measured part of the same image for blocks that look like it: every earlier block, shifted sideways by up to ±24 px, after removing its mean level.
3. Use the rows that followed the 20 best matches as an ensemble forecast. Its mean is the fill, its spread the raw σ, plus a noise floor estimated from within-row pixel differences.
4. **Skill blending.** Far from the cutoff the analogs lose their skill, so each image measures its own skill. Pretend cutoffs earlier in the measured part are forecast and compared with what was really measured. That gives a weight w(h) per distance h, and the forecast blends toward the image mean as w drops. σ blends the same way, toward the image's own spread.

No training data, no tuning on the test set. Everything is estimated from the measured part of each image.

Local results on held-out `cutoff` (122 cases, per_kind calibration, out-of-fold):

| Method | NRMSE | CRPS | calib_error |
|---|---|---|---|
| constant (image mean) | 0.135 | 0.078 | 0.073 |
| biharmonic | 0.222 | 0.133 | 0.134 |
| kalman_level | 0.148 | 0.085 | 0.076 |
| analog without blending (`analog_raw`) | 0.142 | 0.090 | 0.135 |
| **analog with skill blending (`analog`)** | **0.127** | **0.072** | 0.079 |

NRMSE (CRPS) per dataset:

| Dataset | constant | analog_raw | analog |
|---|---|---|---|
| afm_height | 0.118 (0.067) | 0.120 (0.072) | **0.102 (0.058)** |
| pfm_amplitude | 0.116 (0.064) | 0.125 (0.079) | **0.113 (0.062)** |
| topography | 0.129 (0.073) | 0.153 (0.095) | **0.127 (0.071)** |
| kpfm | 0.124 (0.069) | 0.142 (0.089) | **0.124 (0.069)** |
| stem | 0.199 (0.124) | **0.156** (0.108) | 0.170 (**0.103**) |

What we learned:

- **The analogs are strong close to the cutoff and harmful far from it.** Raw analogs halve the error in the first 5 rows (AFM 0.105 → 0.053, STEM 0.159 → 0.094) but lose to the image mean beyond ~15 rows (STEM ~55 rows). Skill blending keeps the near-field gain and falls back to the mean far away.
- **It's the first method that beats the image mean on `cutoff`,** on NRMSE and CRPS.
- **Open: STEM.** Raw analogs fill STEM better than the blended version (0.156 vs 0.170), so the skill estimate is too pessimistic for lattices. It also switches to the mean abruptly about 30 rows past the cutoff. Pooling neighbouring horizons instead of a running minimum didn't help (0.168).
- **Its σ ranks errors weakly** (Spearman 0.10). Most of the σ variation is distance from the cutoff, and that's the same along a whole row.

`analog` is identical to `biharmonic` for every other mask type. It only takes over for ≥ 10 fully missing rows at the bottom of an image.

## Feature-based σ (`features_cov`), current best

Rescaling σ can fix coverage but never which pixels σ marks as hard. So `features` builds a new σ per dataset × mask type,

σ' = scale · exp(a + b · features),

from four per-pixel features: log method σ, log distance to the nearest visible pixel, and log local roughness in 9×9 and 33×33 windows. It is fitted by minimising CRPS on our held-out pixels (EMOS-style post-processing, as in weather forecasting). CRPS-optimal σ came out too narrow (cov_90 0.85), so `features_cov` adds one factor per group that restores 90 % coverage.

Local, `analog` fill, all 732 cases, out-of-fold:

| Calibration | CRPS | calib_error | cov_90 | Spearman(σ, \|e\|) |
|---|---|---|---|---|
| per_kind | 0.0339 | 0.150 | 0.894 | 0.204 |
| binned | 0.0327 | 0.120 | 0.907 | 0.179 |
| crps_scalar | 0.0336 | 0.194 | 0.761 | 0.204 |
| calerr_scalar | 0.0333 | 0.156 | 0.855 | 0.204 |
| features | **0.0321** | 0.105 | 0.848 | **0.219** |
| **features_cov** | 0.0328 | **0.099** | **0.893** | **0.219** |

`calerr_scalar` underperforms even though it minimises calibration error. It is fitted on pooled pixels, while the metric is averaged per image, so large-hole images dominate the fit.

Server, `analog` fill, `per_kind` → `features_cov`:

| Dataset | CRPS | CalErr | Cov90 | UncErr r |
|---|---|---|---|---|
| afm_height | 0.0175 → **0.0158** | 0.193 → **0.124** | 0.920 → 0.926 | 0.243 → **0.277** |
| pfm_amplitude | 0.0341 → **0.0325** | 0.139 → **0.083** | 0.910 → 0.917 | 0.145 → **0.284** |
| topography | 0.0239 → **0.0234** | 0.141 → **0.105** | 0.915 → 0.913 | 0.232 → **0.251** |
| kpfm | 0.0370 → **0.0368** | 0.064 → **0.059** | 0.887 → 0.890 | 0.206 → 0.191 |
| stem | 0.0673 → **0.0637** | 0.147 → **0.048** | 0.885 → 0.894 | 0.068 → 0.069 |

## Server history (record only, not used to choose methods any more)

Overall NRMSE / CRPS / CalErr per dataset:

| Submission | afm_height | pfm_amplitude | topography | kpfm | stem |
|---|---|---|---|---|---|
| biharmonic + per_kind | 0.035 / 0.023 / 0.209 | 0.080 / 0.049 / 0.160 | 0.058 / 0.034 / 0.158 | 0.114 / 0.064 / 0.072 | 0.115 / 0.074 / 0.151 |
| analog + per_kind | 0.027 / 0.018 / 0.193 | 0.059 / 0.034 / 0.139 | 0.043 / 0.024 / 0.141 | 0.067 / 0.037 / 0.064 | 0.106 / 0.067 / 0.147 |
| **analog + features_cov** | **0.027 / 0.016 / 0.124** | **0.059 / 0.033 / 0.083** | **0.043 / 0.023 / 0.105** | **0.067 / 0.037 / 0.059** | **0.106 / 0.064 / 0.048** |

## Next steps

1. ~~Per-dataset × per-kind calibration~~ done. ~~σ from features~~ done (`features_cov`). Remaining: CalErr on AFM height (0.12) and topography (0.10).
2. More σ features: Kalman σ (ranked errors best, finding 4), noise floor, local gradient of the fill.
3. `cutoff`: done with analog forecasting (see above); open: STEM skill estimate.
4. STEM: Fourier/lattice fill; it's the worst dataset for both fill and calibration.
5. Judge every change locally with `baseline.py`; send to the server once, at the end.
