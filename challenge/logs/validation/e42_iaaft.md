# E42 — conditioned IAAFT surrogate ensembles vs final_v2 (rapid feasibility screen)

Local only (0 server calls, 0 lockbox images). One non-lockbox image per (dataset, mask kind) × 2 real-geometry hides; all methods per-image self-calibrated (cross-draw). Mean over images → kinds (equal) → datasets (equal).

### Step 1 — spectral identifiability screen (intact rows of each dataset's non-lockbox cutoff image)

| dataset | image | intact block | PNR literal (max non-DC / HF floor) | top-1 % energy share | bins flagged by literal floor+3MAD rule | prominent peaks (P > 14.4× local 9×9 median) | max prominence | masked vs unmasked deconv PSD, radial RMS dB (scan_lines / lakes) | peaks only in deconv (leakage) |
|---|---|---|---|---|---|---|---|---|---|
| kpfm | kpfm_0005 | 179×256 | 7.7e+04 | 0.82 | 9730 | 6 | 19 | 4.6 / 0.1 | 4566 / 274 |
| stem | stem_0011 | 179×256 | 5.1e+05 | 0.98 | 4726 | 128 | 58 | 4.7 / 0.6 | 7424 / 282 |
| afm_height | afm_height_0005 | 179×256 | 3.3e+08 | 1.00 | 12839 | 609 | 3680 | 2.8 / 1.4 | 7368 / 176 |
| pfm_amplitude | pfm_amplitude_0005 | 179×256 | 1.6e+06 | 0.93 | 11679 | 200 | 530 | 4.7 / 1.1 | 9144 / 1789 |
| topography | topography_0005 | 179×256 | 1.7e+06 | 0.95 | 12404 | 26 | 23 | 9.5 / 2.4 | 9802 / 2850 |

### Table 1 — overall (5-dataset mean)

| method | nrmse | nmae | psnr | ssim | pearson | crps | calib_error | coverage_90 | unc_err_corr |
|---|---|---|---|---|---|---|---|---|---|
| final_v2 | 0.0601 | 0.0459 | 29.3939 | 0.6739 | 0.7185 | 0.0331 | 0.0495 | 0.8607 | 0.2819 |
| iaaft_peaks | 0.1759 | 0.1402 | 17.3375 | 0.3571 | 0.4586 | 0.1051 | 0.1213 | 0.7989 | -0.0104 |
| iaaft_full | 0.1281 | 0.1020 | 18.3732 | 0.3432 | 0.2889 | 0.0743 | 0.0598 | 0.8589 | 0.1197 |
| fused_v2_iaaft | 0.0744 | 0.0569 | 27.8459 | 0.6108 | 0.6762 | 0.0431 | 0.1239 | 0.7931 | 0.2132 |


best IAAFT variant by CRPS: **fused_v2_iaaft**

### Table 2 — per dataset (final_v2 vs best)


**kpfm**

| method | nrmse | nmae | psnr | ssim | pearson | crps | calib_error | coverage_90 | unc_err_corr |
|---|---|---|---|---|---|---|---|---|---|
| final_v2 | 0.0605 | 0.0456 | 25.6752 | 0.6315 | 0.7669 | 0.0332 | 0.0499 | 0.8697 | 0.2690 |
| fused_v2_iaaft | 0.0737 | 0.0556 | 23.9220 | 0.5620 | 0.6772 | 0.0421 | 0.1178 | 0.7903 | 0.2856 |

**stem**

| method | nrmse | nmae | psnr | ssim | pearson | crps | calib_error | coverage_90 | unc_err_corr |
|---|---|---|---|---|---|---|---|---|---|
| final_v2 | 0.1078 | 0.0865 | 21.1438 | 0.4601 | 0.2790 | 0.0615 | 0.0332 | 0.8582 | 0.0628 |
| fused_v2_iaaft | 0.1375 | 0.1098 | 18.7973 | 0.3677 | 0.2796 | 0.0795 | 0.0953 | 0.8242 | 0.2467 |

**afm_height**

| method | nrmse | nmae | psnr | ssim | pearson | crps | calib_error | coverage_90 | unc_err_corr |
|---|---|---|---|---|---|---|---|---|---|
| final_v2 | 0.0373 | 0.0285 | 39.4307 | 0.8395 | 0.9405 | 0.0203 | 0.0601 | 0.8620 | 0.4761 |
| fused_v2_iaaft | 0.0425 | 0.0318 | 38.6116 | 0.8048 | 0.9193 | 0.0263 | 0.1353 | 0.7935 | 0.1440 |

**pfm_amplitude**

| method | nrmse | nmae | psnr | ssim | pearson | crps | calib_error | coverage_90 | unc_err_corr |
|---|---|---|---|---|---|---|---|---|---|
| final_v2 | 0.0485 | 0.0345 | 27.2916 | 0.7235 | 0.8172 | 0.0255 | 0.0479 | 0.8618 | 0.2309 |
| fused_v2_iaaft | 0.0681 | 0.0505 | 24.8908 | 0.6236 | 0.7470 | 0.0378 | 0.1297 | 0.7797 | 0.2450 |

**topography**

| method | nrmse | nmae | psnr | ssim | pearson | crps | calib_error | coverage_90 | unc_err_corr |
|---|---|---|---|---|---|---|---|---|---|
| final_v2 | 0.0465 | 0.0343 | 33.4281 | 0.7150 | 0.7887 | 0.0250 | 0.0565 | 0.8520 | 0.3706 |
| fused_v2_iaaft | 0.0503 | 0.0371 | 33.0077 | 0.6963 | 0.7577 | 0.0299 | 0.1412 | 0.7778 | 0.1448 |

### Table 3 — per mask kind (final_v2 vs best; mean over datasets)


**scan_lines**

| method | nrmse | nmae | psnr | ssim | pearson | crps | calib_error | coverage_90 | unc_err_corr |
|---|---|---|---|---|---|---|---|---|---|
| final_v2 | 0.0413 | 0.0289 | 30.9427 | 0.8427 | 0.7556 | 0.0213 | 0.0312 | 0.8825 | 0.2608 |
| fused_v2_iaaft | 0.0417 | 0.0293 | 30.8790 | 0.8396 | 0.7480 | 0.0217 | 0.0512 | 0.8689 | 0.1409 |

**random_lines**

| method | nrmse | nmae | psnr | ssim | pearson | crps | calib_error | coverage_90 | unc_err_corr |
|---|---|---|---|---|---|---|---|---|---|
| final_v2 | 0.0273 | 0.0202 | 34.0250 | 0.9302 | 0.9692 | 0.0147 | 0.0228 | 0.8812 | 0.2623 |
| fused_v2_iaaft | 0.0282 | 0.0209 | 33.8300 | 0.9253 | 0.9662 | 0.0169 | 0.0558 | 0.8588 | 0.0709 |

**lakes**

| method | nrmse | nmae | psnr | ssim | pearson | crps | calib_error | coverage_90 | unc_err_corr |
|---|---|---|---|---|---|---|---|---|---|
| final_v2 | 0.0539 | 0.0390 | 26.3597 | 0.5135 | 0.6995 | 0.0285 | 0.0608 | 0.8844 | 0.3370 |
| fused_v2_iaaft | 0.0846 | 0.0607 | 22.3685 | 0.3561 | 0.5672 | 0.0443 | 0.0639 | 0.8789 | 0.4061 |

**blobs**

| method | nrmse | nmae | psnr | ssim | pearson | crps | calib_error | coverage_90 | unc_err_corr |
|---|---|---|---|---|---|---|---|---|---|
| final_v2 | 0.0427 | 0.0332 | 32.1015 | 0.7364 | 0.7968 | 0.0236 | 0.0259 | 0.8893 | 0.3077 |
| fused_v2_iaaft | 0.0935 | 0.0726 | 27.1822 | 0.5466 | 0.6634 | 0.0488 | 0.0662 | 0.8853 | 0.4831 |

**dropped_pixels**

| method | nrmse | nmae | psnr | ssim | pearson | crps | calib_error | coverage_90 | unc_err_corr |
|---|---|---|---|---|---|---|---|---|---|
| final_v2 | 0.0397 | 0.0309 | 36.4607 | 0.9396 | 0.8317 | 0.0220 | 0.0160 | 0.8883 | 0.2562 |
| fused_v2_iaaft | 0.0400 | 0.0311 | 36.4378 | 0.9389 | 0.8332 | 0.0224 | 0.0413 | 0.8837 | 0.0443 |

**cutoff**

| method | nrmse | nmae | psnr | ssim | pearson | crps | calib_error | coverage_90 | unc_err_corr |
|---|---|---|---|---|---|---|---|---|---|
| final_v2 | 0.1558 | 0.1230 | 16.4737 | 0.0811 | 0.2579 | 0.0885 | 0.1404 | 0.7387 | 0.2674 |
| fused_v2_iaaft | 0.1585 | 0.1270 | 16.3778 | 0.0585 | 0.2792 | 0.1046 | 0.4647 | 0.3830 | 0.1339 |

### Gates

- iaaft_peaks: CRPS -217.7 %, better on 0/4 of (nrmse, ssim, pearson, unc_err_corr), CalErr 0.0495→0.1213, Cov90 0.861→0.799 → no promote
- iaaft_full: CRPS -124.5 %, better on 0/4 of (nrmse, ssim, pearson, unc_err_corr), CalErr 0.0495→0.0598, Cov90 0.861→0.859 → no promote
- fused_v2_iaaft: CRPS -30.4 %, better on 0/4 of (nrmse, ssim, pearson, unc_err_corr), CalErr 0.0495→0.1239, Cov90 0.861→0.793 → no promote
- uncertainty-only signal (fused: ΔUncErr r ≥ +0.02 and lower CRPS): no
- KILL (final_v2 wins or ties CRPS, NRMSE, SSIM in every dataset, every variant): YES