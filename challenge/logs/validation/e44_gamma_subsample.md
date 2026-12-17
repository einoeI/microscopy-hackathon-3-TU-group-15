E44 — gamma chosen on a random 4000-pixel subsample (B) vs the first 4000 pixels (A); non-lockbox images, targets = seed-0 hides, gamma/alpha from the other draws. Δ = B − A.

| dataset | images | ΔCRPS | ΔCalErr | Δ\|Cov90−0.9\| | ΔUncErr r | cutoff ΔCRPS / ΔCalErr |
|---|---|---|---|---|---|---|
| kpfm | 6 | +0.0000 [+0.0000, +0.0000] | +0.0000 [+0.0000, +0.0000] | +0.0000 [+0.0000, +0.0000] | +0.0000 [+0.0000, +0.0000] | +0.00000 / +0.0000 |
| afm_height | 15 | -0.0000 [-0.0000, +0.0000] | -0.0001 [-0.0002, +0.0000] | +0.0000 [+0.0000, +0.0000] | -0.0005 [-0.0015, +0.0000] | +0.00000 / +0.0000 |
| pfm_amplitude | 15 | +0.0001 [+0.0000, +0.0001] | -0.0021 [-0.0048, +0.0007] | -0.0016 [-0.0051, +0.0018] | +0.0010 [-0.0010, +0.0029] | +0.00046 / -0.0121 |
| topography | 39 | -0.0000 [-0.0000, +0.0000] | -0.0000 [-0.0000, +0.0000] | -0.0000 [-0.0001, +0.0000] | +0.0004 [+0.0000, +0.0012] | +0.00000 / +0.0000 |

#### ALL (4 datasets)

| metric | slice (A) | random (B) | random (B) - slice (A) | 95% CI |
|---|---|---|---|---|
| nrmse | 0.0466 | 0.0466 | +0.0000 | [+0.0000, +0.0000] |
| crps | 0.0245 | 0.0245 | +0.0000 | [-0.0000, +0.0000] |
| calib_error | 0.0311 | 0.0307 | -0.0004 | [-0.0013, +0.0001] |
| |cov90-0.9| | 0.0256 | 0.0253 | -0.0003 | [-0.0014, +0.0004] |
| unc_err_corr | 0.3824 | 0.3827 | +0.0003 | [-0.0003, +0.0010] |

per kind ΔCRPS / ΔCalErr: blobs +0.00000 / +0.0000, cutoff +0.00008 / -0.0022, dropped_pixels -0.00000 / -0.0000, lakes +0.00000 / +0.0000, random_lines -0.00000 / -0.0001, scan_lines -0.00000 / -0.0001

submission gamma (6 draws) changes A → B: 10 / 75 non-lockbox images; by kind blobs 0/11, cutoff 6/11, dropped_pixels 1/11, lakes 0/14, random_lines 2/14, scan_lines 1/14
afm_height_0011 0→0.25; afm_height_0019 0.5→1; pfm_amplitude_0005 0.5→0.25; pfm_amplitude_0011 0.25→0.5; pfm_amplitude_0012 1→0.5; topography_0001 1→0.5; topography_0005 0→0.25; topography_0016 1→0.5; topography_0017 0.5→0.25; topography_0029 0.25→0