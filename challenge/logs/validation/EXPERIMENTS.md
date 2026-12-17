# Experiment log: challenge 1.27 "Trust the Fill"

Each entry: **hypothesis → experiment → result → evaluation & decision**. Decision rules are
written down before the result is seen.

**Conventions**
- *Local* = predicting extra hidden visible pixels (hide masks shaped like each image's own mask
  kind, `common.validation_hides`), metrics in normalised units, aggregated like the server (mean over
  images per mask kind, then over kinds). Comparisons are **paired** on the same hides, 95 % CI from
  a bootstrap over images within each kind (`experiments/harness.py`). ✅ / ❌ = CI excludes 0,
  in favour / against the new method.
- *Server* = the scoring server on the real missing pixels (rows in `outputs/results.csv`).
- Baseline is `gp_v1` (GP, per-kind std scale fitted in-sample). Server OVERALL of `gp_v1`:

| dataset | NRMSE | CRPS | CalErr | Cov90 | UncErr r |
|---|---|---|---|---|---|
| afm_height | 0.0334 | 0.0184 | 0.0590 | 0.877 | 0.317 |
| pfm_amplitude | 0.0584 | 0.0317 | 0.0732 | 0.863 | 0.179 |
| topography | 0.0427 | 0.0223 | 0.0473 | 0.878 | 0.326 |
| kpfm | 0.0649 | 0.0352 | 0.0145 | 0.887 | 0.254 |
| stem | 0.0938 | 0.0534 | 0.0288 | 0.899 | 0.061 |

- What the local check can be trusted for (validation run `val_v1`, see
  `outputs/validation/val_v1/report.md`): the error metrics rank the (dataset, kind) cells like the
  server (Spearman 0.98–0.99); Cov90 does not (0.38). So **mean-quality decisions can be taken
  locally; calibration decisions need the server.**

---

## E2: Is the per-kind std scale worth keeping? (server)
*2026-12-15* · `experiments/e02_raw_std_server.py` · results.csv tag `e02_raw_std`

**Hypothesis.** The local LOO check (val_v1) said the per-kind std scale makes calibration *worse*
in 4/5 datasets, so the raw GP std should score at least as well on the server.
**Decision rule.** Drop the per-kind scale if the server's mean CalErr over datasets is not worse without it.

**Result** (server, OVERALL; CRPS unchanged to 1e-4 in every dataset):

| dataset | CalErr gp_v1 (per-kind scale) | CalErr raw | Cov90 v1 / raw |
|---|---|---|---|
| afm_height | 0.0590 | 0.0594 | 0.877 / 0.892 |
| pfm_amplitude | 0.0732 | **0.0661** | 0.863 / 0.890 |
| topography | **0.0473** | 0.0488 | 0.878 / 0.895 |
| kpfm | **0.0145** | 0.0288 | 0.887 / 0.872 |
| stem | **0.0288** | 0.0305 | 0.899 / 0.896 |
| mean | **0.0446** | 0.0467 | |

**Evaluation.** Hypothesis rejected: the per-kind scale helps slightly overall (−0.002 CalErr);
it hurts PFM and helps KPFM. The local LOO estimate of calibration was wrong in direction for 3/5
datasets, which confirms that **calibration choices must be checked on the server**. Both effects are
tiny next to the mean-error terms. **Decision: keep the per-kind scale; calibration is not where
score is to be gained. Focus on the mean (cutoff, lakes, STEM).**

## E3: Why is STEM so poor? Noise floor (analysis)
**Hypothesis.** STEM pixels carry a large white-noise component, which no method can predict.
**Experiment.** Lag-1 / lag-2 correlation of neighbouring visible pixels per image (median over images).

| dataset | lag-1 along row | lag-1 across rows | lag-2 along / across |
|---|---|---|---|
| afm_height | 1.00 | 1.00 | 0.98 / 0.99 |
| pfm_amplitude | 0.90 | 0.94 | 0.78 / 0.81 |
| topography | 0.99 | 0.98 | 0.96 / 0.94 |
| kpfm | 0.96 | 0.88 | 0.89 / 0.81 |
| stem | **0.63** | **0.61** | 0.57 / 0.53 |

**Evaluation.** Confirmed. For STEM the correlation drops 1 → 0.63 at one pixel but only to 0.57 at
two: a nugget of ≈ 0.3–0.4 of the variance is white noise (worst image: lag-1 corr 0.17, ≈ 80 % noise).
The Pearson ceiling for STEM is ≈ 0.8 even for a perfect method. A non-local patch-matching
predictor (`experiments/nlpm.py`, copies the lattice from its repeats) gave essentially the same
error as the GP on 4 STEM spot checks (NRMSE 0.082/0.122/0.129/0.079 vs GP 0.082/0.124/0.130/0.075).
**Decision: do not invest in lattice-copying for the thin mask kinds of STEM.** The remaining STEM
headroom is in large regions (cutoff, see E5/E6).

## E5: Do column statistics carry into a cutoff? (analysis, no GP)
`experiments/e05_cutoff_columns.py` → `e05_cutoff_columns.json`

**Hypothesis.** Levelling removes row offsets but not column structure, so the column means of the
last visible rows predict the missing band better than a flat mean.
**Experiment.** Pseudo-cutoff on every image: the 77-row band above the cutoff row (or the bottom),
context = rows above. NRMSE of flat mean vs column means of the last k rows (optionally decaying
toward the flat mean with depth).

| dataset | flat mean | best column variant | Δ |
|---|---|---|---|
| afm_height | 0.119 | 0.101 (last 4 rows, decay 30 px) | −15 % |
| pfm_amplitude | 0.116 | 0.114 (last 4, decay 10) | −2 % |
| topography | 0.128 | 0.124 (last 4, decay 10) | −4 % |
| kpfm | 0.123 | 0.122 (last 4, decay 10) | −2 % |
| stem | 0.200 | 0.165 (last 16, no decay) | −17 % |

**Evaluation.** Supported against a flat mean, strongly for AFM height and STEM (vertically extended
structure), weakly elsewhere (gain only in the first ~10 rows). But the GP already uses the rows near the
boundary, so this is not yet evidence of a gain over the GP → tested properly in **E6**.

## E1: Per-image self-calibration (idea A) ✅ ADOPT
`experiments/e01_selfcal.py` · per-image rows `e01_selfcal_rows.csv` · server `e01_selfcal_server.json` · results.csv tag `e01_selfcal`

**Hypothesis.** Rescaling the GP std per image, from errors on that image's own re-hidden pixels
(hides shaped like its mask kind), calibrates better than one scale per mask kind fitted on other images.
**Decision rule.** Adopt if the server CalErr averaged over datasets drops and CRPS does not rise.
**Experiment.** 4 hide draws per image. Local: draw 0 is the test, draws 1–3 the image's own calibration
set (only draws with a different mask). Server: alpha per image fitted on all 4 draws, applied to the GP
std on the real holes.

**Local result** (draw 0; cutoff excluded: one possible hide per image, 18 images):

| std | CRPS | CalErr | Cov90 |
|---|---|---|---|
| raw GP | 0.0233 | 0.0432 | 0.894 |
| per-kind scale (LOO, current method) | 0.0233 | 0.0476 | 0.883 |
| **per-image scale** | 0.0233 | **0.0288** | 0.887 |
| sqrt(per-image × per-kind) | 0.0233 | 0.0344 | 0.886 |
| oracle per-image (fitted on draw 0 itself) | 0.0232 | 0.0154 | 0.887 |

Per-image wins in every dataset and every kind except lakes (0.054 vs 0.060 per-kind, ≈ raw).
Per-image alpha / oracle alpha: 10th–90th percentile 0.90–1.15.

**Server result** (all images, OVERALL):

| dataset | CalErr gp_v1 | CalErr self-cal | CRPS gp_v1 | CRPS self-cal | Cov90 self-cal |
|---|---|---|---|---|---|
| afm_height | 0.0590 | **0.0358** | 0.0184 | 0.0178 | 0.883 |
| pfm_amplitude | 0.0732 | **0.0416** | 0.0317 | 0.0314 | 0.875 |
| topography | 0.0473 | **0.0407** | 0.0223 | 0.0224 | 0.877 |
| kpfm | **0.0145** | 0.0170 | 0.0352 | 0.0352 | 0.884 |
| stem | 0.0288 | **0.0198** | 0.0534 | 0.0530 | 0.903 |
| **mean** | 0.0446 | **0.0310 (−30 %)** | 0.0322 | 0.0320 | |

**Evaluation.** Confirmed on the server, the decisive test (there are no training images with ground
truth; the server is the only check against the real holes). Self-calibration predicts the error on the
real holes well enough to cut calibration error by 30 %, in 4/5 datasets; KPFM (10 images) is slightly
worse. Per-image alphas stay within ±15 % of the oracle, so the gain is from adapting to each image
rather than from large corrections. Caveats: cutoff images have a single possible hide (alpha fitted
in-sample on it); lakes do not benefit locally. **Decision: adopt per-image self-calibration as the
calibration step for the final method.** It is the main novelty claim, and now has server evidence.
Next: apply it on top of whatever mean predictor wins (E4/E6/E8/E10).

**E1 addendum: uncertainty of the gain** (`e01_bootstrap.json`; paired bootstrap over images within
each (dataset, kind), local draw-0 test; the server reports only per-kind aggregates, so an image-level
CI is only possible locally):
- per-image vs per-kind: CalErr −0.0188 (−39 %), 95 % CI [−0.0239, −0.0136]; CRPS −0.0001 [−0.0001, 0.0000]
- per-image vs raw: CalErr −0.0144 (−33 %), CI [−0.0200, −0.0086]
- by kind (CalErr, per-image vs per-kind): blobs −0.022 [−0.034, −0.008] · dropped_pixels −0.029 [−0.041, −0.018]
  · random_lines −0.024 [−0.035, −0.013] · scan_lines −0.013 [−0.020, −0.008] · **lakes −0.005 [−0.019, +0.009] (n.s.)**
- cutoff: not testable per image (a single possible hide). Note: the distance-to-data concern does not
  apply — cutoff hides have the same depth as the real band (val_v1 realism: median 39 px, max 77 px for
  both); the real limitation is n = 1 hide per image → router/final method pools cutoff calibration across images.

## E4: Row-median prior (levelling) ❌ REJECT
`experiments/rowmedian.py`, `e04_rowmedian.py` → `e04_rowmedian.{md,json}`

**Hypothesis.** The images were levelled with a per-line median *before* masking (verified: every complete
visible row of PFM and KPFM, and all but 3 AFM-height/topography images, has median exactly 0; STEM is not
levelled). Shifting each row's unknown pixels so the full row has median 0 should lower NRMSE, mostly where
whole rows are missing (scan_lines, cutoff). Guard: per image, only if its complete rows are zero-median;
only rows > 50 % unknown (otherwise the shift is not unique).
**Decision rule.** Adopt if ALL-dataset NRMSE improves with CI excluding 0.

**Result** (paired, 2 draws, LOO per-kind calibration): Δ NRMSE afm +0.0001, pfm +0.0002, topo +0.0005,
kpfm +0.0000; ALL +0.0003 [−0.0000, +0.0006]. Per kind: scan_lines −0.0003, random_lines +0.0013,
cutoff +0.0006; CRPS unchanged.

**Evaluation.** Rejected: no gain, slight harm on cutoff and random lines. The GP mean already sits at
the row median almost everywhere (the median is the normalisation centre); where it doesn't, the median
constraint moves the whole row by one constant, which a skewed row does not want (squared error rewards
the mean, not the median). The prior is real but carries almost no information the GP lacks.

## E9a: Biharmonic baseline (P0) ❌ (baseline only)
`experiments/e09_biharmonic_lattice.py` → `e09_biharmonic_lattice.{md,json}`

**Hypothesis.** The classical biharmonic fill (std ∝ √(1 + distance to data), per-kind LOO scale) is a
fair reference; the GP should beat it.
**Result** (paired, ALL): NRMSE 0.0560 → 0.0785 (+0.0225 [+0.014, +0.031]), CRPS +0.0156, CalErr +0.067
(all significant against biharmonic). Thin masks are about equal (±0.002); the loss is cutoff (+0.11 NRMSE:
biharmonic extrapolates gradients into the stopped region) and lakes (+0.012).
**Evaluation.** As expected: the GP beats the standard baseline everywhere it matters. Kept as a reference row.

## E9b: STEM unit-cell averaging (P3 / G) ❌ REJECT as a general STEM method; per-kind candidate for the router
**Hypothesis.** Averaging the visible copies of a missing pixel one or more lattice vectors away (vectors from
the masked autocorrelation; std = spread of copies) beats the GP on STEM. Images without a detected lattice
(8/19 at peak > 0.08) fall back to the GP.
**Result** (STEM, paired): NRMSE +0.0060 [−0.0004, +0.0130], CRPS +0.0035 (significantly worse),
UncErr r −0.015 (worse). Per kind: lakes −0.0030, blobs −0.0048 (better), scan/random lines and dropped
pixels +0.010…+0.016 (worse).
**Evaluation.** Rejected overall. Consistent with E3: STEM pixels are ≈ ⅓ white noise, so the copy spread is
dominated by noise and the GP's local smoothing already reaches the floor on thin masks. Lattice copying helps
only where there is no nearby data (inside blobs/lakes), which is where periodicity carries information the GP
lacks. The detected period is the ~17 px hexagonal moiré/superlattice, not the atomic spacing. **Decision:
leave it to the router (E12) to use it for STEM lakes/blobs if it wins there on non-lockbox images.**

## E6: Cutoff = GP pulled toward column means, depth-dependent (E5 vs the GP) ◐ PARTIAL
`experiments/e06_cutoff_colgp.py` → `e06_cutoff_colgp.{json,txt}`

**Hypothesis.** mu = gp + a(depth)·(column mean of last k rows − gp), sd = gp_sd·s(depth), with a, s fitted per
dataset and depth bin (leave-one-image-out), beats the GP in the stopped band.
**Decision rule.** Adopt per dataset where the pooled pseudo-band NRMSE improves with CI excluding 0.

| dataset | pseudo bands n | GP | GP+col (k=4) | Δ [95 % CI] | real cutoff n | Δ on real cutoff |
|---|---|---|---|---|---|---|
| afm_height | 21 | 0.1101 | 0.0965 | **−0.0136 [−0.025, −0.003]** | 3 | +0.0001 (n.s.) |
| pfm_amplitude | 21 | 0.1126 | 0.1124 | −0.0002 (n.s.) | 3 | +0.0003 |
| topography | 51 | 0.1226 | 0.1221 | −0.0004 (n.s.) | 8 | +0.0002 |
| kpfm | 10 | 0.1215 | 0.1207 | −0.0009 (n.s.) | 1 | +0.0006 |
| stem | 19 | 0.1714 | 0.1622 | −0.0091 [−0.022, +0.001] | 3 | −0.0254 [−0.060, +0.008] |

Fitted pull a(depth) for AFM height, k=4: 0.31 (0–4 rows), 0.33, 0.55, 0.56, 0.44 (40–77 rows): the GP
under-uses column information beyond ~10 rows, where its tile context runs out.
**Evaluation.** Supported for AFM height (−12 %, significant on pseudo bands) and suggestive for STEM
(−5 % pseudo, −12 % on the 3 real cutoff images, CI touches 0); no effect for PFM, topography, KPFM
(amplitude/potential images have no vertical persistence). **Decision: candidate for the router on
cutoff of AFM height and STEM; the principled version (mean-reverting whole-image smoother) is E10.**

## E11: The organisers' UTK Kalman/RTS model as a baseline ❌ (baseline only)
Code: github.com/SergeiVKalinin/spm-reconstruction (cloned to `~/external/spm-reconstruction`, commit b8a45b1),
adapter `experiments/utk_adapter.py`, runner `e11_utk.py` → `e11_utk.{md,json}`

**Adaptation.** Their library repairs artifacts (crash, oscillation, tip change) in full scans and builds a
per-pixel quality map with a classifier; it has no notion of a known missing mask. We run their own
`kalman_forward`/`kalman_backward` (model M01 = S2, C0, G0, P1: per-column state [height, drift], constant
drift dynamics) with OUR mask as the quality map (1 visible, 0 → ignored), data scaled to [0, 1] with the
visible range (their defaults and state clipping assume this). Their std = √Ps[0,0] as in their code.
The M09-style variant with their edge-aware GP stage broke on masks (NRMSE 0.27–0.41 on KPFM spot checks), dropped.
**Hypothesis.** It wins on scan_lines (its design case) and loses where whole regions are missing.

**Result** (paired vs GP, per-kind LOO calibration for both): worse in every dataset. ALL NRMSE
0.056 → 0.101 (+0.045 [+0.037, +0.054]), CRPS +0.047. Per kind Δ NRMSE: scan_lines +0.007 (KPFM −0.002),
random_lines +0.065, lakes +0.055, blobs +0.018, dropped_pixels +0.017, cutoff +0.110.
Raw (their) Cov90: afm 0.987, pfm 0.856, topography 0.916, kpfm 0.798, **stem 0.700** (GP raw 0.88–0.90).

**Evaluation.** As designed, it is competitive only on full missing lines; independent columns cannot use
information along the line (random lines, blobs, lakes), and the constant-drift state extrapolates a straight
line into a cutoff. Its uncertainty is miscalibrated in both directions depending on the data (0.70–0.99),
i.e. the hand-set noise parameters do not transfer. Their spot-check overconfidence (0.64–0.78 on KPFM)
matches the ~74 % they report. **Decision: baseline row only. Whether self-calibration rescues its coverage
is E13.** The whole-line, mean-reverting version of the same idea is E10.

## E10: Whole-line Kalman/RTS smoother with mean-reverting (OU) slow axis ◐ PARTIAL → router candidate
`experiments/kalman.py`, `e10_kalman.py` → `e10_kalman.{md,json}`

**Model.** State = a whole scan line; line to line x_{r+1} = φ x_r + w, w ~ N(0, (1−φ²)·sf2·K_Matern52(lx)),
y = visible pixels + N(0, sn2). This is exactly a separable GP (exponential = Ornstein–Uhlenbeck along the slow
axis, i.e. mean-reverting; Matern-5/2 along the line), solved exactly over the whole image (no tiles).
lx, sf2, sn2 from the per-image GP fit; φ = exp(−1/ly) by maximum marginal likelihood over ly ∈ {1…128}.
**Verified exact**: matches a brute-force GP with the same kernel to 1e-8 (mean) and 4e-9 (std).
CPU, 5 s per image per thread. Answers the advice "make E10 mean-reverting": it is by construction (φ < 1).

**Hypothesis.** Whole-image context + mean reversion beats the tiled GP where the GP runs out of context
(cutoff, large holes) and matches it elsewhere.
**Result** (paired vs GP, per-kind LOO calibration):

| dataset | Δ NRMSE [95 % CI] | Δ CRPS | Δ CalErr | notable kinds (Δ NRMSE) |
|---|---|---|---|---|
| afm_height | −0.0007 [−0.007, +0.004] | −0.0010 | +0.037 ❌ | cutoff −0.0081 |
| pfm_amplitude | +0.0013 | +0.0010 ❌ | +0.005 | cutoff +0.0053 |
| topography | +0.0026 ❌ | +0.0016 ❌ | +0.025 ❌ | all kinds slightly worse |
| kpfm | **−0.0024 ✅** | **−0.0010 ✅** | +0.052 ❌ | scan_lines −0.0047, dropped −0.0061 |
| stem | −0.0029 | −0.0015 | +0.010 | **cutoff −0.0212** |
| ALL | +0.0005 (n.s.) | +0.0005 (n.s.) | +0.028 ❌ | cutoff −0.0021 |

Fitted slow-axis length ly: AFM height mostly 64–128 rows (strong vertical persistence, matching E5/E6),
topography/PFM/KPFM 8–16, STEM bimodal (1 = noise-like images, 128 = extended regions).
**Evaluation.** The exact mean-reverting smoother ties the tiled GP overall with 4 parameters, wins
significantly on KPFM and on cutoff of STEM/AFM height (where the GP's tiles run out of context and the
long fitted ly carries the column information E5/E6 found), loses on topography. Its raw std is worse
calibrated (separable kernel, one φ per image) — a job for per-image self-calibration. **Decision: router
candidate (alone and fused with the GP); it is also the engine for joint posterior samples (E14).**

## E13: Does per-image self-calibration fix the UTK model's uncertainty? ✅ YES
`experiments/e13_selfcal_utk.py` → `e13_selfcal_utk.{md,json}` (local, 2 hide draws; per-image = calibrated on the
other draw of the same image; cutoff falls back to the per-kind scale of other images)

**Hypothesis.** E1 is method-agnostic: applied to the organisers' Kalman model (raw Cov90 0.70–0.99) it
brings coverage near nominal without touching its mean.
**Decision rule.** Supported if CalErr drops by ≥ 50 % and Cov90 moves into 0.86–0.92 in every dataset.

| dataset | UTK Cov90 raw → per-kind → **per-image** | UTK CalErr raw → per-kind → **per-image** |
|---|---|---|
| afm_height | 0.987 → 0.809 → **0.862** | 0.189 → 0.218 → **0.092** |
| pfm_amplitude | 0.856 → 0.822 → **0.867** | 0.154 → 0.163 → **0.058** |
| topography | 0.916 → 0.858 → **0.870** | 0.131 → 0.123 → **0.056** |
| kpfm | 0.798 → 0.850 → **0.900** | 0.144 → 0.135 → **0.067** |
| stem | 0.700 → 0.859 → **0.883** | 0.227 → 0.099 → **0.036** |
| **mean** | 0.852 → 0.839 → **0.877** | **0.169 → 0.148 → 0.062 (−63 % vs raw)** |

Same table for our GP (whose raw std is already good): CalErr 0.043 raw → 0.049 per-kind → **0.038** per-image.
**Evaluation.** Supported. Self-calibration cuts the UTK model's calibration error by 63 % and removes
the dataset dependence of its coverage (0.70–0.99 → 0.86–0.90), while a per-kind scale barely helps (−12 %):
its miscalibration is image-specific (hand-set noise parameters), exactly what per-image calibration targets.
Its mean error is unchanged (CRPS 0.103 → 0.093 only through the std). **For the write-up: "the method is
model-agnostic — it repairs the organisers' own published method's uncertainty without retraining."**
Remaining gap to nominal (0.88 vs 0.90) is the in-image correlation of errors (one image = few effective samples).

## E8: Does a trained U-Net ensemble beat the per-image GP? ❌ NO
`experiments/e08_unet.py` → `e08_unet.md` (U-Net ensemble trained by `unet_inpaint.py --datasets all`; compared
**only on its 34 holdout images** because its training images are leaky; GP cached on same hides; paired bootstrap)

**Hypothesis.** Learned priors across images fill large structures (blobs, lakes, cutoff) better than a stationary GP.
**Decision rule.** Router candidate if NRMSE/CRPS significantly better than GP in any dataset or kind.

| holdout ALL (n=34) | GP | U-Net | Δ (95 % CI) |
|---|---|---|---|
| NRMSE | 0.0629 | 0.0729 | +0.0101 [+0.0046, +0.0164] ❌ |
| CRPS | 0.0340 | 0.0410 | +0.0069 [+0.0038, +0.0109] ❌ |
| CalErr | 0.0452 | 0.0872 | +0.0419 ❌ |
| UncErr r | 0.247 | 0.318 | +0.071 ✅ |

Per kind ΔNRMSE: cutoff +0.11 on STEM, +0.04 on AFM height; small (±0.01) elsewhere; it wins only a few
cells (STEM blobs/dropped −0.008/−0.005, KPFM scan_lines −0.008) on n = 4–6 images (not significant).
**Evaluation.** Rejected. With ~120 images a network cannot learn a better prior than a per-image fitted GP;
it extrapolates badly into cutoff. Its only strength is the *shape* of its std (higher UncErr r) — but CRPS
and CalErr are worse. **Decision: not in the router; GPU freed.**

## E14 (P4): Do joint posterior samples give honest uncertainty on science quantities? ◐ PARTLY
`experiments/e14_science.py` → `e14_science.md`, `e14_science_rows.csv` (draw 0 hides, all 122 images; 64 FFBS
samples of the Kalman/OU posterior vs 64 independent per-pixel samples with the same mean/std vs plug-in)

**Hypothesis.** Microscopists report image-level quantities (RMS roughness Rq, RMS slope Rdq, range p95–p5,
correlation length). Their uncertainty needs *joint* samples; per-pixel std (all the challenge metric sees)
gives intervals that are far too narrow because pixel errors are correlated.
**Decision rule.** Joint coverage closer to 0.90 than independent coverage for every quantity.

| quantity | cov joint | cov indep | cov plug-in | median abs z joint / indep |
|---|---|---|---|---|
| Rq | 0.63 | 0.23 | 0.00 | 1.18 / 3.73 |
| Rdq | 0.07 | 0.01 | 0.00 | 10.2 / 22.2 |
| p95−p5 | 0.62 | 0.30 | 0.01 | 1.10 / 2.81 |
| Lcorr (integer lag) | 0.91 | 0.82 | 0.92 | 0 / 0 |

**Evaluation.** Supported in direction: joint samples triple coverage over independent samples, which
confirms that a per-pixel std alone cannot answer science questions. But they still under-cover (0.6),
and Rdq is strongly biased (samples rougher than truth, z ≈ −10). → E15.

## E15: Does per-image self-calibration of joint samples fix science-quantity coverage? ❌ (centres, doesn't cover)
`experiments/e15_science_cal.py` → `e15_science_cal.md` (X_cal = mu + c·(X − mu), c = per-image scale fitted on the
*other* hide draw; also a variant without the white-noise term)

| quantity | cov joint / cal / cal-no-noise | median z joint / cal / cal-no-noise |
|---|---|---|
| Rq | 0.63 / 0.51 / 0.43 | −0.80 / +0.34 / +1.44 |
| Rdq | 0.07 / 0.08 / 0.07 | −10.1 / −3.6 / +3.4 |
| p95−p5 | 0.62 / 0.61 / 0.49 | −0.89 / +0.03 / +0.87 |

Median scale c = 0.80 (raw Kalman posterior over-dispersed, as E13 found).
**Evaluation.** Calibration removes the bias (median z → 0 for Rq, p95−p5; Rdq truth lies between the
with-noise and without-noise samples → the fitted noise level is too high), but coverage does not improve:
the sample spread of a global statistic is ~0.3 % while its error is set by model misspecification
(non-stationarity), which no posterior of a stationary model represents. → calibrate the quantity itself (E16).

## E16: Do conformal intervals give honest uncertainty on science quantities? ✅ YES
`experiments/e16_science_conformal.py` → `e16_science_conformal.md` (both hide draws; interval = sample mean ±
q·sample std, q = finite-sample 90 % quantile of |z| over draw 1 of the **other** images of the same dataset;
evaluated on draw 0)

**Decision rule.** Coverage within 0.85–0.95 for every quantity and dataset ≥ 0.8.

| quantity | coverage E15 | **coverage conformal** | median q | median rel. width | median rel. error |
|---|---|---|---|---|---|
| Rq | 0.53 | **0.93** | 8.0 | 1.4 % | 0.11 % |
| Rdq | 0.06 | **0.91** | 20.7 | 5.4 % | 0.79 % |
| p95−p5 | 0.62 | **0.93** | 7.8 | 1.5 % | 0.14 % |

Per dataset: 0.90–1.00 everywhere except AFM-height Rdq 0.81.
**Evaluation.** Supported. Joint samples + per-image calibration + leave-image-out conformal scaling of
the *derived* quantity gives honest 90 % intervals on roughness, slope and height range — something no
per-pixel-std method can provide. The intervals are a few % wide: they say "the inpainting changes Rq by
at most ~1 %", a direct answer to *can I trust the fill for my analysis*. Heavy-tailed |z| (q ≈ 8)
shows the stationary posterior is the shape, the conformal step is the honesty. **Part of the final method ("and more").**

## E12: Does a per-(dataset, mask kind) router beat the GP? ◐ NO meaningful gain
`experiments/e12_router.py` → `e12_router.{md,json}`, `router_choice.json` (candidates: gp, kalman, biharmonic,
gp_rowmed, utk_m01, lattice (STEM), 4 inverse-variance fusions; all per-image self-calibrated; choice by CRPS on
non-lockbox images; nested leave-one-image-out; lockbox check. U-Net excluded — trained on these images)

| lockbox (34 img) CRPS | router+selfcal | gp+selfcal | gp+kind-cal |
|---|---|---|---|
| afm_height | 0.0131 | 0.0135 | 0.0135 |
| pfm_amplitude | 0.0318 | 0.0321 | 0.0323 |
| topography | 0.0251 | 0.0254 | 0.0254 |
| kpfm | 0.0310 | 0.0312 | 0.0312 |
| stem | 0.0541 | 0.0542 | 0.0542 |

**Evaluation.** Gains of 0.0001–0.0004 CRPS with 1–2 lockbox images per cell are noise; the AFM cutoff pick
(kalman) even loses +0.02 NRMSE on its single lockbox image. Selection over 9 candidates × 30 cells
overfits. But one candidate is picked far more often than chance: **fuse(gp, kalman) (11/30 cells)** → test it
as a fixed rule without selection (E17). **Decision: no router.**

## E17: Is a fixed fusion fuse(gp, kalman) everywhere better than the GP? ✅ YES (local + server)
`experiments/e17_fuse_global.py` → `e17_fuse_global.md` (all 122 images × 2 draws, no selection; both arms per-image
self-calibrated; paired bootstrap). Fusion: product of the two Gaussian experts, disagreement kept in the variance:
mu = (mu_g/sd_g² + mu_k/sd_k²)/(1/sd_g² + 1/sd_k²), sd² = 1/(1/sd_g² + 1/sd_k²) + ¼(mu_g − mu_k)².

Local ALL: ΔNRMSE −0.0011 [−0.0028, +0.0001], ΔCRPS −0.0008 [−0.0019, +0.0001], ΔUncErr r **+0.056 [+0.043, +0.070]**;
significant NRMSE/CRPS wins on AFM height and KPFM; no dataset significantly worse on error; KPFM CalErr worse locally.

**Server (final_v1 = fuse + per-image self-cal vs gp_selfcal2 = GP + same self-cal), `final_v1_server.json`:**

| dataset | NRMSE gp → fuse | CRPS gp → fuse | CalErr gp → fuse | Cov90 gp → fuse | UncErr r gp → fuse |
|---|---|---|---|---|---|
| afm_height | 0.0334 → **0.0275** | 0.0178 → **0.0146** | 0.0380 → 0.0442 | 0.880 → 0.876 | 0.317 → **0.380** |
| pfm_amplitude | 0.0584 → **0.0573** | 0.0314 → **0.0308** | 0.0450 → **0.0428** | 0.871 → 0.875 | 0.179 → **0.260** |
| topography | 0.0427 → **0.0413** | 0.0224 → **0.0220** | 0.0416 → 0.0436 | 0.879 → 0.881 | 0.326 → **0.392** |
| kpfm | 0.0649 → **0.0625** | 0.0352 → **0.0339** | 0.0166 → **0.0137** | 0.884 → 0.889 | 0.254 → **0.270** |
| stem | 0.0938 → **0.0867** | 0.0530 → **0.0496** | 0.0182 → 0.0191 | 0.906 → 0.904 | 0.061 → 0.054 |
| **mean** | **0.0586 → 0.0551 (−6 %)** | **0.0320 → 0.0302 (−6 %)** | 0.0319 → 0.0327 | 0.884 → 0.885 | **0.227 → 0.271 (+19 %)** |

(gp_selfcal2 reproduces e01_selfcal: NRMSE identical, CalErr 0.0319 vs 0.0310 — 2 vs 4 calibration draws.)
**Evaluation.** Supported, and the server gain is larger than the local one (local hides under-represent
cutoff, where the whole-line smoother carries column information the tiled GP lacks: AFM −18 % NRMSE).
Every dataset improves on NRMSE, CRPS, Pearson, PSNR, SSIM; calibration unchanged. Two models with different
inductive biases (local 2-D Matérn tiles vs exact whole-image separable OU×Matérn) are complementary,
and the variance term keeps their disagreement honest. **Decision: final_v1 = fuse(gp, kalman) + per-image
self-calibration is the current best submission** (`outputs/final/final_v1/`).

## E18: Can the fusion be tuned (disagreement weight λ, pre-calibrated experts, third expert)? ❌ NO
`experiments/e18_fuse_variants.py` → `e18_fuse_variants.md` (local, all images × 2 draws, all end-self-calibrated; paired vs E17)

| variant | NRMSE | CRPS | CalErr | UncErr r | ΔCRPS vs E17 |
|---|---|---|---|---|---|
| gp+kalman λ=0 | 0.0549 | 0.0296 | 0.0425 | 0.252 | +0.00002 (n.s.) |
| **gp+kalman λ=0.25 (E17)** | 0.0549 | 0.0296 | 0.0410 | 0.294 | – |
| gp+kalman λ=1 | 0.0549 | 0.0296 | 0.0387 | 0.304 | +0.00003 (n.s.) |
| pre-calibrated experts, λ=0.25 | 0.0550 | 0.0300 | 0.0590 | 0.298 | +0.00035 ❌ |
| + biharmonic (3 experts) | 0.0572 | 0.0310 | 0.0444 | 0.326 | +0.00136 ❌ |
| + UTK M01 (3 experts) | 0.0563 | 0.0310 | 0.0455 | 0.251 | +0.00144 ❌ |

**Evaluation.** The disagreement term matters for UncErr r (0.25 → 0.29 from λ=0 to 0.25) but CRPS is flat in λ;
pre-calibrating the experts hurts (raw variances carry the relative-reliability information the weights need,
per-image scales destroy it); a weaker third expert pulls the mean toward itself. **Keep E17 as is.**

## E19: Do pooled / shrunk scales fix final_v1's cutoff and lakes calibration? ❌ NO (server)
`experiments/e19_cutoff_lakes_cal.py` → `e19_server.json` (one submission; cutoff → per-kind leave-image-out scale,
lakes → sqrt(per-image × per-kind); other kinds unchanged so per-kind groups are a clean A/B)

| kind | CalErr final_v1 → e19 | Cov90 final_v1 → e19 |
|---|---|---|
| cutoff | 0.0617 → 0.0706 ❌ | 0.912 → 0.922 |
| lakes | 0.0521 → 0.0614 ❌ | 0.849 → 0.848 |

**Evaluation.** Rejected again (as E1 found): per-image scales beat pooled ones even where the image's own
calibration set is weak. Cutoff calibration error is dominated by single images (AFM cutoff 0.069 → 0.129;
topography 0.081 → 0.050) — with 3–4 images per cell the server cell is noisy. **Keep per-image self-cal everywhere.**

## E20: Does a forecast-tuned smoother (ly and reversion target chosen by pseudo-cutoff) improve cutoff? ◐ n.s.
`experiments/e20_cutoff_forecast.py` → `e20_cutoff_forecast.md` (all 18 cutoff images; every cutoff = bottom 77 rows (30 %).
Validation hide rows 102–178; per-image selection of ly ∈ {2…1024} × target ∈ {flat mean, column mean} by CRPS of a
nested pseudo-cutoff inside rows 0–101 (same 43 % depth ratio); raw std)

| arm | NRMSE | CRPS | ΔNRMSE vs fuse(gp,kalman) |
|---|---|---|---|
| gp | 0.1467 | 0.0812 | +0.0048 [−0.0028, +0.0153] |
| kalman (likelihood ly) | 0.1446 | 0.0799 | +0.0027 [−0.0011, +0.0068] |
| kalman forecast-tuned | 0.1424 | 0.0776 | +0.0005 [−0.0071, +0.0083] |
| fuse(gp, kalman) = final_v1 | 0.1419 | 0.0797 | – |
| fuse(gp, kalman forecast-tuned) | **0.1396** | **0.0772** | −0.0022 [−0.0084, +0.0032] |
| fixed column-mean target (ly 16/128/1024) | 0.163–0.171 | 0.091–0.108 | +0.021…+0.029 ❌ |

Chosen target was "flat" for 16/18 images. **Evaluation.** Direction right, not significant with 18 images;
reverting to the column profile (E5's winner as a *plain fill*) is clearly worse inside a dynamic model — the
last rows already carry the column information and the profile double-counts it. Long ly (flat1024 = "copy the
last row") is worst: cutoff is genuinely unpredictable beyond ~16–64 rows. **Not adopted** (extra machinery for n.s. gain).

## E22 (application of E14–E16): science-quantity report for the 122 real challenge images
`experiments/science_report.py` → `outputs/final/science_report.csv` (per image: Rq, Rdq, p95−p5 of the final_v1 fill,
the 90 % interval from self-calibrated joint samples + per-dataset conformal q (E16), and the value from visible pixels only)

| median relative 90 % width | Rq | Rdq | p95−p5 |
|---|---|---|---|
| dropped_pixels | 0.1 % | 2.0 % | 0.5 % |
| blobs | 0.5 % | 1.5 % | 0.6 % |
| random_lines | 0.7 % | 3.9 % | 0.8 % |
| lakes | 2.9 % | 5.0 % | 2.0 % |
| scan_lines | 3.0 % | 7.8 % | 3.3 % |
| **cutoff** | **28 %** | **49 %** | **18 %** |

**Finding.** The statistic computed on the *mean* fill (what one gets from any point-estimate inpainting)
falls **below** the 90 % interval for 61 % of images for Rdq and 26 % for Rq/p95−p5 (above: ≤ 3 %): the posterior
mean is smoother than any plausible image, so roughness/slope measured on an inpainted image is biased low.
For dropped pixels or blobs the fill changes analysis by < 1 % (trust it); for cutoff the fill cannot support
a roughness measurement (±14–25 %). This is the per-image, per-quantity answer to "can I trust the fill?".

## E21: Does the GP expert gain from a wider context ring (margin 12 → 24, max_ctx 2500 → 5000)? ❌ NO
`experiments/e21_gp_margin.py` → `e21_gp_margin.md` (same gp_v1 hyperparameters, only the tiling changes; ~8× cost)

GP alone: ΔNRMSE −0.0004 [−0.0014, +0.0004], ΔCRPS −0.0004 n.s. (cutoff −0.0021, all other kinds 0.0000).
In the fusion: ΔNRMSE +0.0000, ΔCRPS −0.0001 n.s. **Evaluation.** Rejected: the fitted Matérn length scales
are short, so pixels beyond 12 px carry ~no weight; the long-range information is already supplied by the
whole-line smoother. Tile 24 / margin 12 stays.

## E23: Does a second whole-line expert along columns (transposed Kalman) help the fusion? ❌ NO (only UncErr r)
`experiments/e23_kalman_cols.py` → `e23_kalman_cols.md` (kalman_T: same exact smoother on the transposed image, OU along x,
Matérn along y with the GP's ly; cached as `cache/kalman_T`; all self-calibrated; paired vs fuse(gp,kalman))

| arm | ΔNRMSE vs fuse(gp,kalman) | ΔCRPS | ΔUncErr r |
|---|---|---|---|
| kalman alone | +0.0017 ❌ | +0.0010 ❌ | −0.056 |
| kalman_T alone | +0.0029 ❌ | +0.0020 ❌ | −0.079 |
| fuse(kalman, kalman_T) | +0.0006 ❌ | +0.0005 ❌ | +0.006 |
| fuse(gp, kalman, kalman_T) | +0.0001 n.s. | +0.0001 n.s. | **+0.023 ✅** |

3-way per dataset: PFM −0.0004 NRMSE ✅, KPFM +0.0007 ❌, STEM +0.0014 ❌, others n.s.
**Evaluation.** Rejected. The column smoother is weaker (rows are the scan direction: line-to-line OU is the right
physics, column-wise is not) and the fusion is saturated at two experts. It only sharpens the std's shape.
Confirms the design: one local 2-D expert + one scan-physics expert.

## E24: Is the server's lakes under-coverage (0.85) a hide-realism problem? ❌ NO
Distance of hidden pixels to the nearest context pixel, hide vs real mask (median / p90, mean over images):
lakes 3.54 / 9.45 vs 3.50 / 9.31; blobs 1.41 / 3.16 vs 1.41 / 3.14; cutoff 39 / 70 both; scan_lines 1.13 / 2.65 vs 1.00 / 2.09.
**Evaluation.** The hides reproduce the real geometry, so a distance-matched calibration has nothing to correct;
the lakes under-coverage is an image-specific misspecification (and noise of 3–4 images per server cell).

## E25: Does fitting the per-image scale on 6 instead of 2 re-hide draws improve server calibration? ✅ YES (small)
`experiments/e25_more_caldraws.py` → `e25_server.json`, `outputs/final/final_v2/` (4 extra hide draws, seed 1, for gp and
kalman, cached as `*_d4_s1.npz`; mean identical to final_v1, only the per-image scale changes)

| dataset | CalErr final_v1 (2 draws) → **final_v2 (6 draws)** | Cov90 |
|---|---|---|
| afm_height | 0.0442 → 0.0473 | 0.876 → 0.871 |
| pfm_amplitude | 0.0428 → **0.0374** | 0.875 → 0.881 |
| topography | 0.0436 → **0.0375** | 0.881 → 0.882 |
| kpfm | 0.0137 → 0.0140 | 0.889 → 0.887 |
| stem | 0.0191 → 0.0192 | 0.904 → 0.902 |
| **mean** | **0.0327 → 0.0311 (−5 %)** | 0.885 → 0.885 |

**Evaluation.** Supported (as E1: 4 draws beat 2). More calibration data per image steadies the scale where
one draw is unrepresentative; the two datasets with the most images gain most. **final_v2 is the submission.**

---------------------------------------------------------------------------------------------------------
## STATUS after E25: server scoreboard (mean over the 5 datasets)

| submission | NRMSE | CRPS | Pearson | CalErr | Cov90 | UncErr r |
|---|---|---|---|---|---|---|
| gp_v1 (start: tiled GP + per-kind scale) | 0.0586 | 0.0322 | 0.748 | 0.0446 | 0.881 | 0.227 |
| e02 raw GP std | 0.0586 | 0.0322 | 0.748 | 0.0467 | 0.889 | 0.227 |
| e08 U-Net ensemble | 0.0605 | 0.0349 | 0.749 | 0.0803 | 0.911 | 0.332 |
| e01 GP + per-image self-cal (4 draws) | 0.0586 | 0.0320 | 0.748 | 0.0310 | 0.884 | 0.227 |
| final_v1 fuse(GP, Kalman) + self-cal (2 draws) | 0.0551 | 0.0302 | 0.768 | 0.0327 | 0.885 | 0.271 |
| **final_v2 fuse(GP, Kalman) + self-cal (6 draws)** | **0.0551** | **0.0302** | **0.768** | **0.0311** | **0.885** | **0.271** |

vs the starting point: NRMSE −6 %, CRPS −6 %, Pearson +0.020, CalErr −30 %, UncErr r +19 %.

**The method ("Trust the Fill" = two complementary experts + per-image self-calibration + joint samples):**
1. *Local expert*: per-image anisotropic Matérn-5/2 GP, tiled (24 px tiles, 12 px ring).
2. *Scan-physics expert*: exact whole-image Kalman/RTS smoother, separable GP = OU (mean-reverting AR(1)) from
   scan line to scan line × Matérn-5/2 along the line; φ by marginal likelihood; O(H·W²) exact.
3. *Fusion*: product of Gaussian experts with the experts' disagreement kept in the variance (¼Δμ²).
4. *Per-image self-calibration*: re-hide visible pixels in the shape of the image's own mask (6 draws), fit
   one std scale per image so the 50/80/90/95 % intervals hold — model-agnostic (repairs the UTK model too, E13).
5. *"And more"*: FFBS joint posterior samples → science quantities (Rq, Rdq, p95−p5) with conformal 90 %
   intervals (E14–E16, E22): tells the user per image whether the fill changes their analysis.
Rejected along the way (with evidence): U-Net, NLPM, biharmonic, lattice, row-median, column-mean fill, router,
3-expert fusions, wider GP context, pooled cutoff calibration, forecast-tuned cutoff.
---------------------------------------------------------------------------------------------------------

## E26: Lockbox confirmation of the final method ✅
34 lockbox images (seed 2026, never used for any selection in E1–E25), 2 hide draws, both arms per-image self-calibrated:

| metric | GP | final (fuse) | Δ [95 % CI] |
|---|---|---|---|
| NRMSE | 0.0563 | 0.0555 | −0.0008 [−0.0012, −0.0004] ✅ |
| CRPS | 0.0310 | 0.0303 | −0.0007 [−0.0013, −0.0003] ✅ |
| Pearson | 0.743 | 0.753 | +0.010 ✅ |
| CalErr | 0.0446 | 0.0448 | +0.0002 n.s. |
| UncErr r | 0.233 | 0.274 | +0.041 ✅ |

**Evaluation.** The gain holds on untouched images with CIs excluding 0 → not a selection artefact.

> **Correction to E18 / E23 (found while writing E27).** `fuse_n` in `e18_fuse_variants.py` adds λ·Δμ²/2 (two experts) to
> the variance, not λ·Δμ²/4 as labelled. So E18's rows "λ = 0 / 0.25 / 1" are disagreement coefficients
> **0 / 0.125 / 0.5** on Δμ², and E18's reference row was 0.125, not E17's 0.25 (`e12_router.fuse`, used by final_v1/v2 and
> the unit tests). The conclusions stand: CRPS was flat across 0–0.5, and E17's 0.25 lies inside the tested range. E23's
> 3-expert fusion used fuse_n at "0.25" (between-expert variance × 0.5).

## E27: Does a larger disagreement term (0.5·Δμ² instead of 0.25·Δμ²) improve server calibration? ❌ NO (wash)
`experiments/e27_lambda_server.py` → `e27_server.json` (also saves the raw expert test predictions,
`outputs/final/experts/experts_test.npz`; means reproduce final_v1 exactly)

Server mean: CalErr 0.0311 → 0.0309, UncErr r 0.271 → 0.269, CRPS 0.0302 → 0.0302; per dataset ±0.002 both ways
(PFM better, STEM worse). **Evaluation.** Within server noise → keep 0.25 (final_v2; covered by unit tests).

## Tests
`tests/test_final_method.py` (9 tests, all pass; full suite 54 passed in 24 s): Kalman smoother = brute-force exact GP
(mean and std < 1e-6), likelihood ranks the true φ higher, FFBS samples reproduce the smoother's mean/std and are jointly
correlated along a missing line, fusion halves variance for identical experts / weights by precision / keeps
disagreement, self-calibration recovers a known std scale (0.5, 1, 2).

## E28: Does refitting the Kalman expert's own noise/length (instead of borrowing the GP's) help? ✅ tiny
`experiments/e28_kalman_refit.py` → `e28_kalman_refit.md` (after the φ grid, 3×3 grid sn2×{0.5,1,2}, lx×{0.7,1,1.4} by the
Kalman marginal likelihood on context pixels; cached as `cache/kalman_refit`)

Picks: (sn2×0.5, lx×0.7) 106/244, (0.5, 1) 53, (1, 1) 29 … → the smoother wants **less noise and a shorter line
length** than the tiled GP (consistent with E15's too-rough samples). fuse(gp, kalman_refit) vs fuse(gp, kalman):
ΔNRMSE −0.0001 [−0.0003, −0.0000], ΔCRPS −0.0001 [−0.0001, −0.0001], UncErr r +0.010; same sign in all 5 datasets.
**Evaluation.** Real but tiny; the optimum is at the grid edge → E28b widens the grid.

## E28b: wider refit grid (sn2 × {1/16 … 1}, lx × {0.35 … 1}) ◐ same tiny gain → not adopted
`experiments/e28b_kalman_refit2.py` → `e28b_kalman_refit2.md`. Picks now spread over the interior (sn2 ×0.5/×1/×0.25,
lx ×0.7/×1) → plateau reached. fuse(gp, kalman_refit2) vs fuse(gp, kalman): ΔNRMSE −0.0002 [−0.0004, −0.0001],
ΔCRPS −0.0001 [−0.0002, −0.0001], UncErr r +0.017; all 5 datasets same sign.
**Evaluation.** Consistent but ~0.3 % of CRPS, below the server's resolution (E27: ±0.002 per dataset from a
std-only change). Not worth a new submission; **optional refinement** (each expert fits its own hyperparameters)
if the method is rerun from scratch. **The method is at a plateau: the last six experiments (E21, E23, E27, E28,
E28b, E20) each moved CRPS by ≤ 0.0002.**

## E29: Final method vs the UTK (Kalinin group) Kalman model M01, head to head (local, all 122 images × 2 draws)
| | NRMSE | CRPS | Pearson | CalErr | Cov90 | UncErr r |
|---|---|---|---|---|---|---|
| UTK M01 raw | 0.1014 | 0.1006 | 0.639 | 0.161 | 0.875 | 0.315 |
| UTK M01 + our per-image self-cal | 0.1014 | 0.0841 | 0.639 | 0.060 | 0.872 | 0.315 |
| **ours (final)** | **0.0549** | **0.0296** | **0.767** | **0.040** | **0.883** | 0.302 |
Ours − UTK+self-cal: NRMSE −0.047 [−0.054, −0.039], CRPS −0.054, Pearson +0.128, CalErr −0.020 (all significant);
UncErr r −0.013 n.s. Ours wins every dataset and every mask kind (largest: cutoff −0.115 NRMSE, random_lines −0.065, lakes −0.056).
Caveat: UTK run through our adapter with its default hand-set parameters (not tuned to this data); their GP stage (M09)
failed on these masks; local hides only (UTK not submitted to the server).

## E32: Does a variance-stabilising sqrt transform help STEM (counting noise)? ✅ calibration (local)
`experiments/e32_stem_sqrt.py` → `e32_stem_sqrt.md` (diagnostic first: noise variance ∝ intensity^b, median b = 1.02 over the
19 STEM images → Poisson-like; GP and Kalman refitted on √x, back-transformed exactly: E[x] = m² + s², Var = 4m²s² + 2s⁴;
cached as `gp_sqrt`, `kalman_sqrt`; both arms self-calibrated)

| STEM | ΔNRMSE | ΔCRPS | ΔCalErr | ΔUncErr r |
|---|---|---|---|---|
| GP √ vs GP | −0.0000 | −0.0001 | −0.0009 | **+0.063 ✅** |
| Kalman √ vs Kalman | −0.0007 | **−0.0008 ✅** | **−0.0039 ✅** | **+0.053 ✅** |
| **fusion √ vs fusion** | +0.0000 | −0.0002 | **−0.0037 ✅ (0.0169 → 0.0132, −22 %)** | +0.040 (n.s.) |

**Evaluation.** Supported for the uncertainty: the std now follows the intensity (bright columns are noisier), so
calibration improves 22 % and UncErr r doubles for each expert; the mean is unchanged (the GP was already fine on the
linear scale). It also removes negative fills by construction (final_v2 had STEM pixels with up to 19 % predicted
mass below 0). Local calibration does not rank like the server → **candidate for STEM; needs one server A/B.**

## E30: Which kernel along the slow (line-to-line) axis does the data support? ✅ smoother kernels win on AFM / PFM / topography
`experiments/e30_slow_kernel_ll.py` → `e30_slow_kernel_ll.{md,csv}` (exact separable GP k_t(row) × Matérn-5/2(col) via a state-space
Kalman filter with 1 / 2 / 3 states per pixel; verified = brute-force GP likelihood for ν = 1/2, 3/2, 5/2; real masks, max over
slow length ∈ {0.5 … 256}; same free-parameter count → Δll is a log Bayes factor)

| dataset | best ν: 1/2 / 3/2 / 5/2 | median Δll 3/2 − OU | median Δll 5/2 − OU | smoother kernel wins by > 10 |
|---|---|---|---|---|
| afm_height | 3 / 9 / 9 | +9 709 | +12 290 | 86 % |
| pfm_amplitude | 3 / 9 / 9 | +2 186 | +1 665 | 86 % |
| topography | 6 / 16 / 29 | +2 389 | +2 645 | 88 % |
| kpfm | 7 / 3 / 0 | −634 | −1 234 | 30 % |
| stem | 10 / 5 / 4 | −12 | −46 | 47 % |

Fitted slow length: OU 16 rows, Matérn-3/2 and 5/2 4 rows. **Evaluation.** Decisive for AFM height, PFM and topography: the surface is
smooth across lines too, and the OU (Matérn-1/2) slow axis of the current smoother is misspecified there. KPFM and STEM are
genuinely rough line to line (OU stays). Gate passed: a Matérn-3/2 / 5/2 smoother is worth building for those three datasets
(per-image kernel choice by likelihood). Caveat: likelihood ≠ held-out error; E10's OU smoother still wins on cutoff by carrying
long memory (OU length 16 vs 4 rows), so the held-out test must decide.

## E31: Does a per-scan-line offset term (AFM levelling / drift) help? ❌ NO — the data are already line-levelled
`experiments/e31_row_offset.py`, `experiments/kalman_off.py` → `e31_row_offset.md` (exact: offset = extra state with no dynamics;
verified = brute-force GP mean/std/likelihood; σ_off² ∈ {0 … 0.3}·sf2 by likelihood)

The likelihood picks σ_off² = 0 for 236 / 244 hides (all AFM, topography, KPFM hides); all Δ = 0.0000.
**Evaluation.** Rejected, consistently with E4: the clean images were line-levelled before masking, so there is no offset left to
model. The expert prior is right for raw AFM data, not for this dataset.

## E33: Do expert length-scale priors (KPFM "intrinsically smooth", AFM tip-size minimum length) beat maximum likelihood? ❌ NO
`experiments/e33_length_prior.py` → `e33_length_prior.md` (GP expert with ML lengths × {0.5, 2, 4}, self-calibrated, paired vs ×1)

| | ×0.5 | ×2 | ×4 |
|---|---|---|---|
| KPFM ΔNRMSE | +0.0035 ❌ | +0.0035 ❌ | +0.0130 ❌ |
| AFM height ΔNRMSE | +0.0015 ❌ | +0.0010 ❌ | +0.0051 ❌ |

**Evaluation.** Maximum likelihood is at the held-out optimum in both directions. KPFM images here are not smooth at the pixel scale
(fitted 3–6 px), and neither a longer (smoothness) nor a shorter (tip) prior helps AFM. Without pixel sizes (no metadata in the
files) physical-unit priors are not possible anyway.

## Checks for the other expert-knowledge proposals
- **No metadata** in the data files (only masked image + mask): pixel sizes, materials, lattice constants unavailable → priors in physical units need the challenge author.
- **Non-negativity / sqrt for PFM:** invalid: every PFM image has negative values (median minimum −181); AFM, topography, KPFM too. STEM is positive (≥ 3 000 counts) → E32.
- **Sample rejection (negative values):** only STEM qualifies; final_v2 had STEM pixels with up to 19 % predicted mass below 0 (deep cutoff) → solved by E32's transform rather than rejection.

## E34 (cutoff lab, proposal 1 diagnostic): how much of the cutoff band is predictable at all? → almost nothing, except AFM height
`experiments/cutoff_lab.py predict|diagnose` → `cutoff_lab/diagnose.{md,_rows.csv}`. **Pseudo-cutoffs on all 122 images**: context =
visible rows 0–101, target = visible rows 102–178 (the real cutoff geometry: 77 rows, depth 1–77) → n = 122 instead of 18.
Fill = final method (fuse(GP, Kalman)). skill_deep = 1 − MSE(fill)/MSE(context mean) for depth > 20.

| dataset | Pearson depth ≤ 20 | Pearson depth > 20 | skill deep (median) | images with skill deep > 0.1 |
|---|---|---|---|---|
| afm_height | 0.90 | **0.65** | **+0.23** | **67 %** |
| pfm_amplitude | 0.51 | 0.07 | +0.00 | 5 % |
| topography | 0.49 | 0.02 | +0.00 | 0 % |
| kpfm | 0.42 | 0.00 | +0.00 | 0 % |
| stem | 0.20 | −0.00 | +0.00 | 37 % |

Predictability measured from the context rows only, vs realised deep skill (Spearman): slow-axis trend share ρ = +0.30 (p = 8e-4),
long-lag autocorrelation ρ = +0.16 (p = 0.07), periodic share (3 strongest periodogram bins) ρ = +0.03 (n.s.).
**Evaluation.** Below ~20 rows the fill equals the image mean for PFM, topography, KPFM and STEM: no information survives, and no
fill method can change that (Wold: the deterministic share is ≈ 0). Only AFM height keeps real skill (slow trends / long columns),
and what predicts skill is *trend*, not periodicity. → Oscillator states (proposal 1), edge tracking (2), Chronos (3) and dataset
priors (4) have no measurable headroom for the scored mean outside AFM height, where the smoother already captures it. **Not built.**

## E35 (cutoff lab, proposal 5): can the cutoff uncertainty be improved (depth-dependent α, fade to the image's own distribution)? ❌ NO
`experiments/cutoff_lab.py calibrate` → `cutoff_lab/calibrate.md`, `cutoff_lab/varfade.md`. Same 122 pseudo-cutoffs; per-image α fitted on
two inner blocks of rows 0–101 only (bottom 58–101, top 0–43); depth shape pooled over the OTHER images of the dataset. Server
format is Gaussian (mean, std), so the empirical-distribution fade enters through its mean and variance (moment-matched mixture,
weight w = Kalman posterior var / prior var).

| variant | NRMSE | CRPS | CalErr | Cov90 | ΔCRPS vs current | ΔCalErr vs current |
|---|---|---|---|---|---|---|
| fuse raw | 0.1168 | 0.0650 | 0.1068 | 0.799 | +0.0006 ❌ | +0.053 ❌ |
| **fuse × per-image α (current method)** | 0.1168 | 0.0644 | 0.0535 | 0.881 | – | – |
| × pooled depth shape | 0.1168 | 0.0644 | 0.0542 | 0.880 | −0.0000 | +0.0007 n.s. |
| fade mean + variance | 0.1214 | 0.0674 | 0.0526 | 0.900 | +0.0030 ❌ | −0.0009 n.s. |
| fade variance only (raw) | 0.1168 | 0.0649 | 0.0528 | 0.911 | +0.0005 ❌ | −0.0007 n.s. |
| fade variance only × α | 0.1168 | 0.0647 | 0.0569 | 0.874 | +0.0003 ❌ | +0.0034 n.s. |

Cov90 by depth: current 0.91 / 0.88 / 0.86 / 0.88 / 0.88 (depth 1–5 / 6–10 / 11–20 / 21–40 / 41–77); with the depth shape 0.87–0.88 flat.
**Evaluation.** Rejected. The current per-image α already gives near-uniform coverage with depth (the predicted std grows correctly
by itself), so a depth curve only redistributes ±0.02. Fading the mean throws away the real near-edge skill. Fading the variance
reaches the same calibration *without any calibration step* (Cov90 0.91 raw: the image's own variance is the right asymptote —
a nice sanity check of the model), but it is not better than the calibrated fusion. **Conclusion for cutoff: the mean is at the
information limit (E34) and the uncertainty is at its calibration limit (E35); no further cutoff work is justified for the score.**

## E36 (proposal 1): data-dependent uncertainty σ = α·σ_fused·(1 + γ·a(x,y)) ✅ (local) → server candidate
`experiments/e36_activity_std.py` → `e36_activity_std.md`. a(x,y) = local std of the observed context in a 9×9 window around each
hidden pixel (wider windows if empty), normalised by its median over the image. Per image, γ ∈ {0, .25, .5, 1, 2} is chosen on
the image's OTHER hide draw by CRPS and α refitted for that γ (same protocol as per-image self-calibration; γ = 0 = final_v2).
(Calibration pixels subsampled to 8 000 for speed in both arms.)

| all images | final_v2 (γ = 0) | γ per image | Δ [95 % CI] |
|---|---|---|---|
| NRMSE | 0.0549 | 0.0549 | 0 (mean unchanged) |
| CRPS | 0.0296 | 0.0295 | −0.0001 [−0.0001, −0.0000] ✅ |
| CalErr | 0.0385 | 0.0346 | **−0.0039 [−0.0060, −0.0019] ✅ (−10 %)** |
| UncErr r | 0.302 | 0.332 | **+0.029 [+0.019, +0.040] ✅** |

Per dataset ΔCalErr: AFM −0.0043 ✅, PFM −0.0083 ✅, topography −0.0031 ✅, KPFM −0.0023 ✅, STEM −0.0011 (n.s.); ΔUncErr r: PFM
**+0.110** ✅, STEM +0.024 ✅, topography +0.010 ✅, AFM +0.017, KPFM −0.001. Chosen γ: 0 for 118 / 244 hides, > 0 for the rest.
**Evaluation.** Supported: the stationary posterior std ignores whether the surroundings are flat or busy; scaling it by the
observed local activity puts uncertainty on domain walls and grain edges (PFM gains most) and fixes part of the per-image
calibration. Mean unchanged, so error metrics are untouched. Local calibration does not rank like the server → **server A/B next.**

---------------------------------------------------------------------------------------------------------
## final_v3 plan — CHECKPOINT A (Phases 1–2, server). Runner: `experiments/run_queue.py` (restart-proof units,
atomic writes to `outputs/queue/<exp>/<dataset>{.npz,_scores.json}`)

### Phase 1 — E36 server check (activity-modulated std, γ and α per image on 6 hide draws; mean = final_v2) ✅ GATE PASSED
| dataset | CalErr v2 → e36 | UncErr r v2 → e36 | CRPS v2 → e36 | Cov90 v2 → e36 |
|---|---|---|---|---|
| kpfm | 0.0140 → 0.0148 | 0.270 → 0.268 | 0.0339 → 0.0339 | 0.887 → 0.887 |
| stem | 0.0192 → 0.0221 ❌ | 0.054 → 0.063 | 0.0496 → 0.0496 | 0.902 → 0.899 |
| afm_height | 0.0473 → **0.0455** | 0.380 → 0.370 | 0.0147 → 0.0148 | 0.871 → 0.871 |
| pfm_amplitude | 0.0374 → **0.0329** | 0.260 → **0.343** | 0.0308 → 0.0306 | 0.881 → 0.889 |
| topography | 0.0375 → **0.0356** | 0.392 → **0.405** | 0.0219 → 0.0219 | 0.882 → 0.883 |
| **mean** | **0.0311 → 0.0302** | **0.271 → 0.290** | 0.0302 → 0.0302 | 0.885 → 0.886 |
NRMSE unchanged (0.0551, same mean). Gate (CalErr < 0.0311, UncErr r > 0.271, CRPS ≤ 0.0302, NRMSE unchanged): **pass**.
Helps PFM / topography / AFM; slightly hurts STEM and KPFM calibration.

### Phase 2 — E32 √-transform ablation on STEM (server)
| STEM | NRMSE | CRPS | CalErr | Cov90 | UncErr r |
|---|---|---|---|---|---|
| final_v2 | 0.0867 | 0.0496 | 0.0192 | 0.902 | 0.054 |
| E36 alone | 0.0867 | 0.0496 | 0.0221 | 0.899 | 0.063 |
| **E32 alone** | 0.0870 | 0.0496 | **0.0175** | 0.903 | 0.074 |
| E32 + E36 | 0.0870 | 0.0496 | 0.0181 | 0.903 | 0.074 |
(√ back-transform: exact moments E[x] = m² + s², Var = 4m²s² + 2s⁴ — closed form, no quadrature needed.)
Gate as written (E32 + E36 clearly beats E36 alone on CalErr AND CRPS): CalErr −0.0040 ✓, CRPS tie ✗ → **strictly not passed**.
Observation: on STEM the √ transform captures the heteroscedasticity better than the activity field (E36 makes STEM worse
than final_v2), and E32 alone is the best STEM configuration (CalErr −9 % vs final_v2, UncErr r +0.02). Decision → user.

## E40 (final_v3 plan, Phase 3): Matérn-3/2 / 5/2 scan-line Kalman instead of OU (Matérn-1/2)? ❌ GATE FAILS (calibration-only signal)
`experiments/kalman_ss.py`, `experiments/e40_slow_kernels.py` → `e40_slow_kernels.md`. Non-lockbox images, 150 hides × 2 variants
(kpfm, afm_height, pfm_amplitude, topography), full pipeline GP + Kalman variant + fusion + per-image self-calibration; slow length ℓ
per hide by likelihood on its context (median ℓ = 4 rows for both), `sel` = per-image ν from the E30 likelihood.

| AFM+PFM+topo, Δ vs OU | ΔNRMSE | ΔCRPS | ΔCalErr | Δ\|Cov90−0.9\| | AFM cutoff ΔNRMSE |
|---|---|---|---|---|---|
| m32 | −0.0001 [−0.0008, +0.0007] | −0.0001 [−0.0006, +0.0003] | **−0.0033** [−0.0064, −0.0008] | **−0.0035** | +0.0078 |
| m52 | +0.0003 [−0.0008, +0.0017] | +0.0001 [−0.0006, +0.0009] | **−0.0031** | **−0.0032** | +0.0164 |
| sel | −0.0001 [−0.0009, +0.0007] | −0.0001 [−0.0006, +0.0003] | **−0.0035** | **−0.0036** | +0.0078 |

**Evaluation.** The likelihood prefers the smoother kernels (E30), but in the fused pipeline the mean does not move (all NRMSE/CRPS CIs
straddle 0; AFM is slightly worse and its cutoff clearly worse: +0.008 / +0.016 NRMSE, the smooth slow axis extrapolates trends too
far). Gate (better NRMSE and CRPS on AFM/PFM/topo, no cutoff damage) **fails**; OU stays the Kalman expert and the Phase 4 coarse field.
Side signal: CalErr −0.003 and |Cov90−0.9| −0.0035 (significant) — the fused std gets a better shape. Not adopted on its own
(E36 already targets the std shape on the server); noted as a candidate if Phase 5 has room for a calibration-only change on PFM/topo.

## E41 (final_v3 plan, Phase 4): scale-separated additive model (OU Kalman coarse + GP on the residual, sc² = 0)? ❌ GATE FAILS (1/5)
`experiments/e41_scale_split.py` → `e41_scale_split.md`. 176 non-lockbox hides, 5 datasets. μ = μ_Kalman + μ_GP(residual),
σ² = (σ²_Kalman − sn²) + σ²_GP(residual), per-image self-calibration; vs fuse(GP, Kalman) (= final_v2 mean/std, same calibration).

| ALL (5 datasets) | fuse | split | Δ [95 % CI] |
|---|---|---|---|
| NRMSE | 0.0546 | 0.0561 | **+0.0015** [+0.0007, +0.0022] |
| CRPS | 0.0293 | 0.0303 | **+0.0010** [+0.0005, +0.0016] |
| Pearson | 0.772 | 0.763 | −0.009 |
| CalErr | 0.0377 | 0.0448 | +0.0072 |
| UncErr r | 0.314 | 0.263 | **−0.051** |

NRMSE and CRPS both better on 1/5 datasets (kpfm, by 0.0001/0.0004); significantly worse on PFM and topography; worse in every mask kind.
**Evaluation.** Refuted. The residual GP finds no structure left (fitted lengths ≈ 0.5 px: the residual is white noise), so the split
mean ≈ the Kalman mean alone and loses the GP's within-line detail that the fusion keeps. The additive variance also loses the
disagreement term ¼Δμ², which is where much of final_v2's UncErr r comes from (−0.05). Post-hoc precision fusion stays.

## E42 (requested as "E40_iaaft"): frequency-budget conditioned IAAFT surrogate ensembles, 9 official metrics? ❌ KILL
`experiments/e42_iaaft_9metrics.py` → `outputs/feasibility/e42_iaaft/e42_iaaft.md` (also `logs/validation/e42_iaaft.md`). 0 server calls,
0 lockbox images. Deviation from the request: no raw complete example images exist locally (server PNG only), so ground truth = real-geometry
hides on one non-lockbox image per (dataset, kind), 2 draws (≈ 60 hides); SSIM computed locally over hidden pixels.

Step 1 (intact rows of each cutoff image): every spectrum is red and anisotropic, so the literal "floor + 3 MAD" rule flags 5–13 k bins;
with a local-median prominence test (P > 14.4× local 9×9 median) real peaks exist in AFM (609 bins), PFM (200), STEM (128), hardly in
KPFM (6) / topography (26). The mask-deconvolved PSD is reliable under lakes (0.1–2.4 dB from the unmasked estimate) but not under
scan_lines (2.8–9.5 dB, thousands of spurious comb peaks).

| overall (5 datasets) | NRMSE | SSIM | Pearson | CRPS | CalErr | Cov90 | UncErr r |
|---|---|---|---|---|---|---|---|
| final_v2 | **0.0601** | **0.674** | **0.719** | **0.0331** | **0.0495** | 0.861 | **0.282** |
| iaaft_peaks | 0.1759 | 0.357 | 0.459 | 0.1051 | 0.1213 | 0.799 | −0.010 |
| iaaft_full | 0.1281 | 0.343 | 0.289 | 0.0743 | 0.0598 | 0.859 | 0.120 |
| fused_v2_iaaft | 0.0744 | 0.611 | 0.676 | 0.0431 | 0.1239 | 0.793 | 0.213 |

final_v2 wins NRMSE, CRPS and SSIM in every dataset and for every variant (KILL gate met); no uncertainty-only signal (fusion lowers
UncErr r overall; it only rises on STEM, where CRPS gets worse). **Evaluation.** For these near-Gaussian, red-spectrum fields the
GP/Kalman conditional mean is already the optimal linear predictor; random-phase surrogates that match amplitudes add variance without
information, and the peak budget cannot be estimated under scan-line masks. Compute stays on the final_v3 queue.

---------------------------------------------------------------------------------------------------------
## Checkpoint B (Phases 3–4): no structural change passes → final_v3 = final_v2 mean + E36 std (AFM/PFM/topo/KPFM) + E32 (STEM)
E40 (Matérn slow kernels) ✗, E41 (scale split) ✗, E42 (IAAFT) KILL. Calibration-only side signal from E40 (m32/sel CalErr −0.003) noted, not adopted.

## Phase 5: final_v3 frozen, server check, single lockbox pass ✅
`experiments/final_v3.py` (`build` / `server` / `lockbox`) → `outputs/final/final_v3/` (+ `final_v3_params.json`: per-image γ, α),
`final_v3_server.json/.md`, `final_v3_lockbox.md`.

**Server (all 122 images), mean of 5 datasets, final_v2 → final_v3:** NRMSE 0.0551 → 0.0551, CRPS 0.0302 → 0.0302,
Pearson 0.7682 → 0.7687, SSIM 0.7102 → 0.7102, **CalErr 0.0311 → 0.0292 (−6 %)**, Cov90 0.8845 → 0.8866,
**UncErr r 0.271 → 0.292**. Per dataset CalErr: AFM 0.0473 → 0.0455, PFM 0.0374 → 0.0329, topo 0.0375 → 0.0356, KPFM 0.0140 → 0.0148,
STEM 0.0192 → 0.0175 (exactly the Checkpoint A expectation).

**Lockbox (34 images, touched once; 2 target hides each, both arms calibrated on the image's other hide draws):**
NRMSE 0.0555 = 0.0555, CRPS 0.0302 → 0.0302 (−0.0001 [−0.0001, +0.0000]), CalErr 0.0355 → 0.0345 (−0.0010 [−0.0046, +0.0028]),
|Cov90−0.9| 0.0221 → 0.0254 (n.s.), **UncErr r 0.274 → 0.312 (+0.037 [+0.020, +0.056])**. Per dataset UncErr r rises everywhere
(PFM +0.11, AFM +0.05, STEM +0.02, topo +0.01, KPFM +0.01); CalErr better on AFM/PFM/topo, worse on KPFM (+0.001) and STEM (+0.004,
6 images; the server shows the opposite for STEM, −0.0017).
**Evaluation.** The mean is unchanged by design; the uncertainty map tracks the error better on untouched images (CI excludes 0) without
costing CRPS. CalErr is a wash on the lockbox (CI straddles 0), better on the server. **final_v3 is the submission.**
(One code fix before any lockbox metric was computed: the cutoff calibration fallback had no lockbox image of the same kind for KPFM.)

## E43 (final_v3 plan, Phase 6): realistic cutoff realisations by stochastic patch quilting ✅ (analysis only, not scored)
`experiments/quilting.py`, `experiments/e43_cutoff_quilting.py` → `e43_cutoff_quilting.md`, `e43_cutoff_quilting/rows.csv`,
`outputs/final/science_report.csv` (band_* columns for all 18 cutoff images), figures `outputs/final/view/cutoff_quilting/`.
Method: 24×24 patches from the intact rows (8 px overlap), overlap SSD with a free level offset + precision-weighted guidance
to the Kalman mean (1/σ²_Kalman: strong at the boundary, fading with depth), top-10 stochastic choice, min-cut seams between
patches, observed rows never overwritten; boundary mismatch carried down each column as exp(−d/ℓy) (ℓy = the image's Kalman
row length; added after the first run showed a seam ratio of 5.4). Validation: 26 synthetic 77-row holdout bands (13 non-lockbox
cutoff images × 2 orientations), 64 realisations each, vs Kalman FFBS (self-calibrated, as science_report) and the mean fill.

| band metrology (median) | mean fill | FFBS | quilting |
|---|---|---|---|
| Rq: rel. error / ensemble÷truth | 0.74 / 0.26 | **0.05** / 0.99 | 0.22 / 0.98 |
| Rdq: rel. error / ensemble÷truth | 0.85 / 0.15 | 0.47 / 1.47 | **0.07** / 0.95 |
| p95−p5: rel. error / ensemble÷truth | 0.79 / 0.21 | **0.06** / 1.02 | 0.19 / 1.01 |
| raw 5–95 % coverage Rq / Rdq / p95−p5 | – | 0.65 / 0.04 / 0.46 | 0.31 / 0.31 / 0.27 |
| conformal 90 % coverage (LOO, pooled) | – | 0.92 / 0.92 / 0.92 | 0.92 / 0.92 / 0.96 |
| conformal rel. width | – | 2.19 / 1.71 / 1.73 | **1.49 / 0.81 / 1.66** |

| band realism (median) | log-PSD dist. to truth | Wasserstein / ctx std | seam ratio (truth 1.00) |
|---|---|---|---|
| mean fill | 41.9 dB | 0.66 | 0.20 |
| FFBS | 5.6 dB | **0.21** | 3.34 |
| quilting | **2.2 dB** | 0.34 | **0.80** |

**Evaluation.** The mean fill underestimates roughness, slope and range by 75–85 % (as expected of a conditional mean, why it is
never used for metrology). Quilting gives the most realistic texture (spectrum 2.2 vs 5.6 dB, better on 4/5 datasets; PFM worse,
4.8 vs 3.3 dB) and the only unbiased slope (Rdq 0.95× vs FFBS 1.47×, too rough as in E15), with the narrowest calibrated intervals.
FFBS stays better for amplitude quantities (Rq, p95−p5: its global variance is right; patches copy local amplitude). Both ensembles
are under-dispersed raw and need the conformal factor. Seam fixed by the OU boundary continuation (5.44 → 0.80). Deep in the band
quilted samples can drift in level (guidance fades) — realistic but uncertain, reflected in the intervals.

## Checkpoint C: final_v3 is the submission (server CalErr 0.0292, UncErr r 0.292; lockbox UncErr r +0.037 [+0.020, +0.056],
NRMSE/CRPS unchanged); cutoff metrology: quilted realisations for slope / texture, FFBS for amplitude, both conformal.

## E44: choose the E36 γ on a random 4000-pixel subsample instead of the first 4000 (row-major) pixels? ❌ NO (wash)
`experiments/e44_gamma_subsample.py` → `e44_gamma_subsample.md`. Review finding: `choose_gamma` scores CRPS on `[:4000]` of each
calibration hide, i.e. only the top ~15 of 77 rows of a cutoff hide. Protocol as the final_v3 lockbox pass on the 75 non-lockbox
images of AFM/PFM/topo/KPFM (targets = seed-0 hides, γ/α chosen on the other draws). Δ = random − slice:
NRMSE 0, CRPS +0.0000 [−0.0000, +0.0000], CalErr −0.0004 [−0.0013, +0.0001], |Cov90−0.9| −0.0003 (n.s.), UncErr r +0.0003 (n.s.);
cutoff CRPS +0.00008 (PFM +0.00046), cutoff CalErr −0.0022. Submission γ would change on 10/75 images (cutoff 6/11), mostly by one
grid step. **Evaluation.** The bias is real in principle but does not matter in practice: γ only reshapes the std and neighbouring γ
give near-identical CRPS. Gate (cutoff CRPS improves) fails → final_v3 stays frozen; the slice stays in both twins for parity.

---------------------------------------------------------------------------------------------------------
## Next-gen feasibility screen, Checkpoint 1 (M0, M1a, M1b, M2) — `experiments/bench_next_gen.py`
Benchmark: 30 non-lockbox images (first sorted per dataset × mask kind), 1 test hide (seed 42) each, hyperparameters fitted
without the test pixels, 2 calibration hides inside the remaining context, γ by random-subsample CRPS (E44 fix), STEM α only
and √ model for GP-type experts. 9 metrics on the test hide (SSIM local), kind-mean then equal mean over 6 kinds.
Report: `outputs/feasibility/next_gen/report_M0_M1a_M1b_M2.md`. 0 server calls.

| method | NRMSE | NMAE | PSNR | SSIM | Pearson | CRPS | CalErr | Cov90 | UncErr r | s/img |
|---|---|---|---|---|---|---|---|---|---|---|
| M0 final_v3 (fast) | 0.0589 | 0.0442 | 29.34 | 0.686 | 0.729 | 0.0318 | 0.0289 | 0.888 | 0.301 | 18.7 |
| M1a rotated NN-GP alone | 0.0586 | 0.0432 | 29.08 | 0.689 | 0.746 | 0.0314 | 0.0299 | 0.891 | 0.265 | 1.9 |
| **M1b rotated NN-GP + Kalman** | **0.0580** | **0.0428** | 29.35 | **0.695** | 0.743 | **0.0311** | **0.0284** | 0.892 | 0.291 | 16.3 |
| M2 anisotropic SPDE-GMRF | 0.0689 | 0.0534 | 27.76 | 0.614 | 0.701 | 0.0381 | 0.0430 | 0.871 | 0.251 | 10.9 |

Paired per image (relative to M0): M1b CRPS −0.4 % [−1.6, +0.8], better on 21/30 images; NRMSE −0.0 % [−1.4, +1.6], 20/30.
M1a CRPS +3.3 % [+0.7, +6.1] (12/30). M2 CRPS +26.5 % [+13.5, +43.0] (5/30).
M1b per dataset ΔCRPS: AFM −5.5 %, STEM −4.1 %, topo −0.5 %, KPFM −0.2 %, PFM +1.7 %; per kind: cutoff −3.4 %, scan_lines −1.9 %,
dropped_pixels −1.4 %, blobs −0.9 %, random_lines −0.7 %, lakes +0.3 %.

**Verdicts.** M1b **PROMOTE** (aggregate gate met: CRPS −2.2 %, NRMSE −1.5 %, CalErr not worse, runtime 0.9× M0; but the
per-image CI includes 0 → the gain sits in the large-error images (AFM/STEM, cutoff); needs the full non-lockbox validation).
M1a **PARTIAL** (10× faster, gains on STEM / cutoff, worse per image, lower UncErr r; useful only as a fast GP).
M2 **KILL** (worse everywhere except dropped_pixels; the ν = 1 lattice prior is too rough and its variance scale off).
M4 (TabPFN) blocked: model weights require the user's Prior Labs licence acceptance and API key (TABPFN_TOKEN).

## Next-gen feasibility screen, Checkpoint 2 (M3, M4, M5) — same 30-image benchmark
Report: `outputs/feasibility/next_gen/report_M0_M1a_M1b_M2_M3_M5.md`.

| method | NRMSE | NMAE | PSNR | SSIM | Pearson | CRPS | CalErr | Cov90 | UncErr r | s/img |
|---|---|---|---|---|---|---|---|---|---|---|
| M0 final_v3 (fast) | 0.0589 | 0.0442 | 29.34 | 0.686 | 0.729 | 0.0318 | 0.0289 | 0.888 | 0.301 | 18.7 |
| M3 NL-Bayes patches + Kalman | 0.0597 | 0.0444 | 28.82 | 0.687 | 0.729 | 0.0324 | 0.0481 | 0.875 | 0.283 | 14.4 |
| M5 Bayesian AR(2) MF (rank 16) + GP | 0.0718 | 0.0548 | 27.85 | 0.631 | 0.674 | 0.0399 | 0.0640 | 0.843 | 0.339 | 10.2 |

Per image vs M0: M3 CRPS +7.3 % [+3.8, +11.1] (better on 7/30), SSIM +0.001 n.s.; M5 CRPS +23.8 % [+12.0, +37.9] (4/30),
worst on AFM (+67 %), lakes (+58 %) and cutoff (+36 %); M5 UncErr r +0.13/+0.14 on STEM/PFM but with a much worse mean.
**Verdicts.** M3 **KILL** (no SSIM gain, CalErr +66 %, worse on PFM/topo; patch spread is a poorly shaped std).
M5 **KILL** (rank-16 structure cannot represent the images; fusion passes its errors through).
M4 (TabPFN in-context) **SKIPPED** — environment: weights need the user's Prior Labs licence + API key; package installed
outside the shared env (`~/external/pylibs_tabpfn`), runnable with TABPFN_TOKEN set.
**Screen outcome:** only M1b (rotated-anisotropy NN-GP replacing the tiled GP, fused with the Kalman) goes to full
non-lockbox validation; M1a is a 10× faster fallback GP. M2, M3, M5 killed.

## E45: full non-lockbox validation of M1b (rotated NN-GP replacing the tiled GP, fused with the Kalman) ❌ GATE FAILS (STEM-only signal)
`experiments/e45_m1b_full.py` → `e45_m1b_full.md` (cache `cache/vecchia_rot/`). 88 non-lockbox images, 2 target hides each,
calibration on the other draws (final_v3 calibration for both arms). Δ = M1b − final_v3, paired bootstrap 95 % CI.

| dataset | ΔNRMSE | ΔCRPS (rel.) | ΔCalErr | ΔUncErr r |
|---|---|---|---|---|
| kpfm (6) | −0.0004 | −0.0002 (−0.5 %) | −0.0011 | −0.001 |
| **stem (13)** | **−0.0083** [−0.0089, −0.0077] | **−0.0052 (−9.7 %)** [−0.0056, −0.0049] | +0.0046 [+0.0012, +0.0080] | −0.045 [−0.066, −0.024] |
| afm_height (15) | −0.0004 [−0.0019, +0.0011] | −0.0001 (−0.5 %) | +0.0053 [+0.0024, +0.0083] | +0.025 [+0.006, +0.050] |
| pfm_amplitude (15) | +0.0005 [+0.0001, +0.0008] | +0.0003 (+1.0 %) [+0.0001, +0.0005] | +0.0030 | +0.000 |
| topography (39) | +0.0003 [−0.0003, +0.0013] | +0.0004 (+1.8 %) [−0.0002, +0.0015] | +0.0055 [+0.0015, +0.0120] | −0.001 |
| **ALL** | −0.0011 [−0.0028, +0.0002] | −0.0006 [−0.0017, +0.0004] | **+0.0045** [+0.0022, +0.0078] | −0.003 |

Per kind ΔCRPS: cutoff −0.0027, others −0.0001 to −0.0002. Fitted rotation |θ|: median 6°, 30/88 images > 10°.
**Evaluation.** The screen's −2.2 % (30 images, 1 hide) does not generalise: overall CRPS CI includes 0, CalErr is significantly worse
in 4/5 datasets (the NN-GP's raw std is shaped worse than the tiled GP's, which the per-image α cannot fix), and PFM is significantly
worse. Gate fails → no v4. The one robust effect is **STEM: −9.7 % CRPS, −0.0083 NRMSE** (CI far from 0), most of it on cutoff; STEM's
atomic lattice is tilted relative to the scan axes, which the rotated kernel captures. Candidate: STEM-only swap (v3.1), at the cost of
STEM CalErr +0.005 and UncErr r −0.045; would need a server check (1 call).

## E46 / final_v3.1: STEM-only swap to the rotated NN-GP — server check ✅ (8 of 9 metrics better on STEM)
`experiments/e46_v31_stem.py` → `outputs/final/final_v3_1/` (STEM recomputed, other datasets = final_v3 files), `final_v3_1_server.json/.md`.
One server call (STEM). Fitted rotations on STEM: up to ±39°.

| STEM (server) | NRMSE | NMAE | PSNR | SSIM | Pearson | CRPS | CalErr | Cov90 | UncErr r |
|---|---|---|---|---|---|---|---|---|---|
| final_v3 | 0.0870 | 0.0687 | 22.44 | 0.6590 | 0.5309 | 0.0496 | **0.0175** | 0.9033 | 0.0739 |
| final_v3.1 | **0.0854** | **0.0669** | **22.57** | **0.6638** | **0.5488** | **0.0481** | 0.0183 | **0.8951** | **0.0770** |

CRPS and NRMSE better in all 6 mask kinds (cutoff CRPS 0.0762 → 0.0712); CalErr +0.0008 (blobs/lakes worse, scan_lines better).
5-dataset server mean v3 → v3.1: NRMSE 0.0551 → 0.0548, CRPS 0.0302 → 0.0299, Pearson 0.7687 → 0.7723, CalErr 0.0292 → 0.0294,
UncErr r 0.2919 → 0.2925. **Evaluation.** The local STEM gain (−9.7 % CRPS) shrinks on the server to −3.0 %, but holds in every mask
kind; the CalErr cost predicted by E45 is small (+0.0008). Candidate submission final_v3.1 (no lockbox re-check possible: lockbox spent).

## E47 (requested as "E41: low-rank slow-state Kalman smoother"): fast + 16-dim slow state in expert B ❌ KILL
`experiments/e41_slow_state.py`; cache `outputs/experiments/e41_slow_state/`; report `logs/validation/e47_slow_state.md`.
Phase A (exactness vs brute-force GP, 16×16, 5-row cutoff): max|Δμ| 4e-11, max|Δσ| 1e-12, |Δll| 1e-12 ✅.
Phase B: 30 stratified + 5 extra non-lockbox cutoff images (no more exist for KPFM), test hide seed 42, 2 calibration hides,
γ by random subsample in both arms; only expert B swapped; 0 server calls, 0 lockbox images.

| variant (30 stratified) | NRMSE | SSIM | Pearson | CRPS | CalErr | Cov90 | UncErr r | sec/img |
|---|---|---|---|---|---|---|---|---|
| B0 final_v3 | 0.0589 | 0.6861 | 0.7286 | 0.0318 | 0.0289 | 0.888 | 0.301 | 18.7 |
| B1 slow state | 0.0589 | 0.6858 | 0.7296 | 0.0318 | 0.0298 | 0.888 | 0.302 | 61.7 (3.3×) |

Per image (35): ΔCRPS −0.0 % [−0.3, +0.3], ΔNRMSE −0.1 % [−0.3, +0.2]. Cutoff (10): ΔCRPS +0.1 %; the main target, AFM
cutoff, got worse (CRPS +1.2 %, CalErr +17 %). The slow state is selected on 22/35 test hides (median Δll 85 nats), i.e. the
likelihood wants it, but the extra row-to-row memory does not translate into better predictions in the gaps. Kalman-only
ablation: CRPS 0.0323 = 0.0323. **Verdict: KILL** (no metric gain, CalErr +3 %, runtime 3.3× > 1.5× budget).
Side result: B1k ran on the batched engine (`kalman_batched.py`): identical slow-state selection on 35/35 images, 9.4 s vs ~50 s
per image (both while sharing the GPU).

## Next-gen screen 2 (E49–E51) vs final_v3.1 — `experiments/next_gen2.py`, report `logs/validation/next_gen2_V31_E49_E50_E51.md`
Same 30-image stratified benchmark and calibration as M0–M5 (2 hides, γ by random subsample); reference V31 = M1b on STEM,
M0 elsewhere. Gate (user): ≥ 1.5–2 % overall or a clean multi-metric win on PFM / topography. 0 server calls, 0 lockbox images.
Runtimes measured while E47 / E48 shared the GPU.

| method | NRMSE | SSIM | Pearson | CRPS | CalErr | Cov90 | UncErr r | sec/img |
|---|---|---|---|---|---|---|---|---|
| V31 final_v3.1 | 0.0581 | 0.6933 | 0.7418 | 0.0313 | 0.0300 | 0.887 | 0.295 | 16.3 |
| E49 locally oriented NS-NNGP | 0.0580 | 0.6934 | 0.7425 | 0.0312 | 0.0292 | 0.890 | 0.297 | 19.1 |
| E50 Yeo–Johnson warp | 0.0586 | 0.6868 | 0.7354 | 0.0316 | 0.0281 | 0.888 | 0.313 | 17.9 |
| E51 TabICL meta-fusion | 0.0601 | 0.6876 | 0.7360 | 0.0320 | 0.0362 | 0.883 | 0.333 | 19.9 |

**E49 (Paciorek–Schervish Matérn-5/2, Σ(x) = (1 − qκ)Σ₀ + sκ l̄² e∥e∥ᵀ, (s, q) by window likelihood, s = q = 0 = M1b kernel)**
◐ AFM-only signal, below gate. ALL CRPS −0.5 %, CalErr −3 %; per image ΔCRPS +0.6 % [−0.9, +2.5]. AFM height CRPS −4.9 %,
NRMSE −3.2 %, CalErr −28 %; PFM (the target) CRPS +1.2 %; topography +0.3 %. Oriented kernel chosen on 27/30, often at the grid
edge (s = 8). Unit checks: s = q = 0 equals the rotated kernel to 6e-16; orientation recovered (|cos| 0.9999) inside 40 px holes.
**E50 (per-image YJ warp, λ by warped-GP likelihood incl. Jacobian, 7-point Gauss–Hermite back-transform per expert, λ = 1 → V31)**
❌ calibration-only signal. CRPS +0.8 %, NRMSE per image +0.6 % [+0.1, +1.2]; CalErr −6 %, UncErr r +0.018 (topography CRPS
−0.5 %, CalErr −10 %; PFM CRPS +0.3 %). λ ≠ 1 chosen on 4/6 PFM, 4/6 topography, 1 STEM, 1 AFM. Bug found and fixed before the
verdict: for λ < 0 the inverse warp has a finite asymptote → quadrature nodes now clipped to the visible range ± its width
(one PFM image had blown up to 1e17); λ = 1 initially fell back to final_v3 instead of V31 on STEM.
**E51 (TabICL 2.2.1 in-context regressor on the standardised fused residual; features: both experts, fused μ/σ, normalised
disagreement, activity, distance to visible, position; calibration hides cross-fitted)** ❌ KILL. CRPS +2.3 %, NRMSE per image
+2.9 % [+0.6, +5.5], CalErr +21 %; only UncErr r rises (+0.038, PFM +0.11): the learned std ranks errors better but is mis-scaled
with 2 calibration hides of context. (Kalman-innovation rim feature not included.)
**Checkpoint:** no candidate clears the gate → no server call; final_v3.1 stays the submission. Recurring pattern (E45, E49): per-
dataset kernel upgrades win on one dataset (STEM, AFM) and lose elsewhere; E50 / E51 / E40 move only uncertainty ranking.

## E48 (requested as "E42_dmd_slow"): DMD-driven slow states (fbDMD / Hankel fbDMD) for cutoff ❌ KILL
`experiments/e42_dmd_feasibility.py`; cache `outputs/feasibility/e42_dmd/`; report `logs/validation/e48_dmd.md`.
Phase A ✅: exactness vs brute-force GP (non-symmetric A, complex eigenvalues, r_s = 4): Δμ 1e-11, Δσ 1e-12, Δll 3e-10 (the
spec's 1e-7 smoother jitter biased the gain by 1e-5 → jitter only on Cholesky failure); 77-row open-loop forecast on a real AFM
image bounded (‖m_slow‖ 12.7 → 4.0 fbDMD, 22.7 → 4.8 Hankel), P_u SPD at every step, radii clipped at 0.985.
Testbed (deviations): no complete example images exist locally (ground truth is server-side) → Set 1' = first non-lockbox blobs
image per dataset (rows 179:256 held out, visible pixels scored); Set 2 = first ≤ 3 non-lockbox cutoff images per dataset
(KPFM / STEM have fewer), ctx rows 0:129, test rows 129:179 → 15 images. r_s and ws selected out of sample (refit on rows
0:T−25, forecast T−25:T); DMD replaced by the 1-state model when it loses there. Variants D0 final_v3, D1 = E47, D2 fbDMD, D3 Hankel.

| variant | NRMSE | SSIM | CRPS | CalErr | Cov90 | UncErr r | Kalman-only CRPS | sec/img |
|---|---|---|---|---|---|---|---|---|
| D0 final_v3 | 0.1358 | 0.109 | 0.0754 | 0.0741 | 0.876 | 0.293 | 0.0751 | 26 |
| D1 diagonal slow | 0.1367 | 0.111 | 0.0758 | 0.0748 | 0.876 | 0.297 | 0.0752 | 52 |
| D2 fbDMD | 0.1383 | 0.130 | 0.0764 | 0.0703 | 0.881 | 0.316 | 0.0813 | 76 |
| D3 Hankel fbDMD | 0.1375 | 0.102 | 0.0767 | 0.0791 | 0.874 | 0.292 | 0.0773 | 57 |

Paired per image vs D0: D2 ΔCRPS −0.3 % [−5.1, +4.2] (4/15 better), D3 +1.3 % [−0.1, +3.6] (1/15). DMD passes the out-of-sample
check on 5/15 (D2) and 3/15 (D3) bands; wins on AFM 0011 (−4 %) and topography, but one STEM band extrapolates badly (+21 % CRPS):
oscillatory modes fitted on the visible rows do not persist over a 50–77-row horizon. **Verdict: KILL** (gate: ≥ 3 % cutoff CRPS
gain over both D0 and D1 without calibration regressions — not met; D2's CalErr −5 % / UncErr r +0.02 is a side signal only).

## Batched Kalman engine → gp_kalman_fusion_v3_1_batched.py ✅ (same results, faster)
`experiments/kalman_batched.py`: one pass over the rows for many (context, hyperparameter) configurations; rows with different
observed pixels padded with inert dummy observations (exact). Extended to full transitions, per-member loadings / noise, several
images per batch and mixed slow ranks (`pad_slow`); verified ~1e-14 vs kalman_rows, E47 slow, E48 DMD and a brute-force GP.
12-image check (quiet GPU, 3 hides each): final_v3 Kalman expert 146 s → 36 s (4.1×), float32 search 23 s (6.4×); E47 slow
expert 367 s → 68 s (5.4×), float32 31 s (11.7×); max Δ 2.1e-13, Δll ≤ 8e-10; float32 search picks the same configuration
12/12 (outputs bit-identical, smoothing stays float64).
`gp_kalman_fusion_v3_1_batched.py` (v3.1 with the 7 contexts' Kalman experts of an image batched): all 122 images vs final_v3.1
max |Δmean|/range 2.7e-8, max rel. |Δstd| 1.2e-7, γ 122/122 identical, α ratio 1.0000; server scores identical (MEAN_5 NRMSE
0.0548, CRPS 0.0299, CalErr 0.0294, UncErr r 0.2925; `outputs/scores/gp_kalman_fusion_v3_1_batched_all.csv`). 15.5 s / image
(31 min for 122 images; hyperparameter fit and GP now dominate). `experiments/score_all.py` writes such CSVs for any prediction set.
