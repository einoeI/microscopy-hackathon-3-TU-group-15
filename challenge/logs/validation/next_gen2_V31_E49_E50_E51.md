# Next-gen screen 2 — V31, E49, E50, E51 (30-image benchmark, h_test, kind-mean over datasets, then over kinds)

| method | nrmse | nmae | psnr | ssim | pearson | crps | calib_error | coverage_90 | unc_err_corr | sec/img |
|---|---|---|---|---|---|---|---|---|---|---|
| V31 | 0.0581 | 0.0429 | 29.39 | 0.6933 | 0.7418 | 0.0313 | 0.0300 | 0.8874 | 0.2953 | 16.3 |
| E49 | 0.0580 | 0.0428 | 29.30 | 0.6934 | 0.7425 | 0.0312 | 0.0292 | 0.8898 | 0.2973 | 19.1 |
| E50 | 0.0586 | 0.0439 | 29.33 | 0.6868 | 0.7354 | 0.0316 | 0.0281 | 0.8878 | 0.3133 | 17.9 |
| E51 | 0.0601 | 0.0445 | 29.16 | 0.6876 | 0.7360 | 0.0320 | 0.0362 | 0.8832 | 0.3334 | 19.9 |

### E49 vs V31, per dataset (kind mean) and paired per-image CI

| dataset | ΔNRMSE | ΔSSIM | ΔPearson | ΔCRPS | ΔCalErr | Cov90 ref → new | ΔUncErr r |
|---|---|---|---|---|---|---|---|
| kpfm | -0.5% | +0.002 | +0.010 | -0.4% | +9% | 0.902 → 0.905 | -0.007 |
| stem | -0.1% | -0.002 | -0.000 | -0.1% | -1% | 0.895 → 0.895 | +0.002 |
| afm_height | -3.2% | +0.004 | +0.003 | -4.9% | -28% | 0.881 → 0.892 | -0.007 |
| pfm_amplitude | +1.0% | -0.002 | -0.007 | +1.2% | -2% | 0.898 → 0.901 | +0.000 |
| topography | +1.0% | -0.001 | -0.002 | +0.3% | +7% | 0.861 → 0.856 | +0.022 |
| ALL | -0.2% | +0.000 | +0.001 | -0.5% | -3% | 0.887 → 0.890 | +0.002 |
per image Δcrps: +0.60 % [-0.89, +2.48], better on 17/30
per image Δnrmse: +1.16 % [-0.77, +4.16], better on 20/30

selected per image: kpfm_0006: s=0, q=0, dnll=0; kpfm_0001: s=8, q=0.5, dnll=5.26; kpfm_0002: s=3, q=0.5, dnll=5.81; kpfm_0009: s=8, q=0.5, dnll=5.29; kpfm_0004: s=3, q=0.5, dnll=3.88; kpfm_0005: s=3, q=0.5, dnll=5.34; stem_0000: s=3, q=0.5, dnll=0.187; stem_0001: s=8, q=0, dnll=8.21; stem_0008: s=8, q=0.5, dnll=0.738; stem_0003: s=8, q=0.5, dnll=0.434; stem_0010: s=8, q=0, dnll=1.19; stem_0011: s=3, q=0.5, dnll=9.3; afm_height_0000: s=0, q=0, dnll=0; afm_height_0001: s=0, q=0, dnll=0; afm_height_0002: s=1, q=0.5, dnll=5.99; afm_height_0003: s=1, q=0, dnll=5.96; afm_height_0010: s=1, q=0.5, dnll=118; afm_height_0005: s=1, q=0, dnll=10.7; pfm_amplitude_0006: s=1, q=0, dnll=0.972; pfm_amplitude_0001: s=3, q=0.5, dnll=8.5; pfm_amplitude_0002: s=3, q=0.5, dnll=10.4; pfm_amplitude_0009: s=8, q=0.5, dnll=25.9; pfm_amplitude_0004: s=1, q=0.5, dnll=1.44; pfm_amplitude_0005: s=1, q=0.5, dnll=37.5; topography_0000: s=3, q=0, dnll=6.6; topography_0001: s=1, q=0.5, dnll=20.3; topography_0002: s=3, q=0.5, dnll=3.25; topography_0003: s=3, q=0.5, dnll=56.9; topography_0004: s=1, q=0, dnll=15; topography_0005: s=3, q=0.5, dnll=27.7

### E50 vs V31, per dataset (kind mean) and paired per-image CI

| dataset | ΔNRMSE | ΔSSIM | ΔPearson | ΔCRPS | ΔCalErr | Cov90 ref → new | ΔUncErr r |
|---|---|---|---|---|---|---|---|
| kpfm | +0.0% | +0.000 | +0.000 | +0.0% | +0% | 0.902 → 0.902 | +0.000 |
| stem | +2.3% | -0.030 | -0.030 | +2.4% | -34% | 0.895 → 0.899 | +0.047 |
| afm_height | +0.0% | -0.000 | -0.000 | +0.0% | +4% | 0.881 → 0.880 | -0.010 |
| pfm_amplitude | +1.0% | -0.002 | -0.005 | +0.3% | +5% | 0.898 → 0.895 | +0.025 |
| topography | -0.2% | -0.000 | +0.003 | -0.5% | -10% | 0.861 → 0.863 | +0.028 |
| ALL | +0.9% | -0.006 | -0.006 | +0.8% | -6% | 0.887 → 0.888 | +0.018 |
per image Δcrps: +0.36 % [-0.22, +1.09], better on 5/30
per image Δnrmse: +0.62 % [+0.13, +1.21], better on 3/30

selected per image: kpfm_0006: lam=1, dnll=0; kpfm_0001: lam=1, dnll=0; kpfm_0002: lam=1, dnll=0; kpfm_0009: lam=1, dnll=0; kpfm_0004: lam=1, dnll=0; kpfm_0005: lam=1, dnll=0; stem_0000: lam=1, dnll=0; stem_0001: lam=1, dnll=0; stem_0008: lam=1, dnll=0; stem_0003: lam=1, dnll=0; stem_0010: lam=1, dnll=0; stem_0011: lam=0.5, dnll=31; afm_height_0000: lam=1, dnll=0; afm_height_0001: lam=1, dnll=0; afm_height_0002: lam=1, dnll=0; afm_height_0003: lam=1, dnll=0; afm_height_0010: lam=0.5, dnll=0.223; afm_height_0005: lam=1, dnll=0; pfm_amplitude_0006: lam=-0.5, dnll=191; pfm_amplitude_0001: lam=0.5, dnll=36.5; pfm_amplitude_0002: lam=1, dnll=0; pfm_amplitude_0009: lam=1, dnll=0; pfm_amplitude_0004: lam=0.5, dnll=69.8; pfm_amplitude_0005: lam=0.5, dnll=77.1; topography_0000: lam=1, dnll=0; topography_0001: lam=1.5, dnll=42.8; topography_0002: lam=1, dnll=0; topography_0003: lam=1.5, dnll=72.1; topography_0004: lam=1.5, dnll=17.3; topography_0005: lam=1.5, dnll=34

### E51 vs V31, per dataset (kind mean) and paired per-image CI

| dataset | ΔNRMSE | ΔSSIM | ΔPearson | ΔCRPS | ΔCalErr | Cov90 ref → new | ΔUncErr r |
|---|---|---|---|---|---|---|---|
| kpfm | +4.6% | -0.002 | -0.023 | +3.2% | +36% | 0.902 → 0.895 | +0.034 |
| stem | +0.0% | +0.003 | +0.003 | -2.9% | -11% | 0.895 → 0.891 | +0.030 |
| afm_height | +4.3% | -0.005 | -0.008 | +5.6% | +57% | 0.881 → 0.864 | -0.027 |
| pfm_amplitude | +7.9% | -0.014 | +0.008 | +8.7% | +36% | 0.898 → 0.904 | +0.113 |
| topography | +4.3% | -0.010 | -0.009 | +3.7% | -7% | 0.861 → 0.862 | +0.041 |
| ALL | +3.5% | -0.006 | -0.006 | +2.3% | +21% | 0.887 → 0.883 | +0.038 |
per image Δcrps: +1.87 % [-0.71, +4.73], better on 14/30
per image Δnrmse: +2.90 % [+0.60, +5.45], better on 12/30

selected per image: kpfm_0006: ; kpfm_0001: ; kpfm_0002: ; kpfm_0009: ; kpfm_0004: ; kpfm_0005: ; stem_0000: ; stem_0001: ; stem_0008: ; stem_0003: ; stem_0010: ; stem_0011: ; afm_height_0000: ; afm_height_0001: ; afm_height_0002: ; afm_height_0003: ; afm_height_0010: ; afm_height_0005: ; pfm_amplitude_0006: ; pfm_amplitude_0001: ; pfm_amplitude_0002: ; pfm_amplitude_0009: ; pfm_amplitude_0004: ; pfm_amplitude_0005: ; topography_0000: ; topography_0001: ; topography_0002: ; topography_0003: ; topography_0004: ; topography_0005: 
