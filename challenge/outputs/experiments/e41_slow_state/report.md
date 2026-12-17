# E47 — low-rank slow-state Kalman (expert B) vs final_v3 (fast benchmark)

### 1. Master table — 30-image stratified benchmark (kind mean over datasets, equal over 6 kinds)

| variant | nrmse | nmae | psnr | ssim | pearson | crps | calib_error | coverage_90 | unc_err_corr | sec/img |
|---|---|---|---|---|---|---|---|---|---|---|
| B0 | 0.0589 | 0.0442 | 29.34 | 0.6861 | 0.7286 | 0.0318 | 0.0289 | 0.8878 | 0.3010 | 18.7 |
| B1 | 0.0589 | 0.0442 | 29.35 | 0.6858 | 0.7296 | 0.0318 | 0.0298 | 0.8879 | 0.3020 | 61.7 |
| B0k | 0.0596 | 0.0443 | 28.94 | 0.6838 | 0.7247 | 0.0323 | 0.0340 | 0.8931 | 0.2492 | 0.0 |
| B1k | 0.0594 | 0.0443 | 28.98 | 0.6853 | 0.7271 | 0.0323 | 0.0354 | 0.8908 | 0.2487 | 9.8 |

### 2. Per mask kind, B1 vs B0 (all benchmark images incl. the extra cutoff ones)

| kind (n) | ΔNRMSE | ΔSSIM | ΔPearson | ΔCRPS | ΔCalErr | Cov90 B0 → B1 | ΔUncErr r |
|---|---|---|---|---|---|---|---|
| scan_lines (5) | -0.6% | +0.001 | +0.004 | -0.6% | +1% | 0.878 → 0.877 | -0.005 |
| random_lines (5) | -0.0% | -0.000 | -0.000 | -0.0% | -3% | 0.875 → 0.877 | +0.001 |
| lakes (5) | +0.7% | -0.002 | -0.004 | +0.9% | +1% | 0.910 → 0.911 | +0.002 |
| blobs (5) | -0.2% | +0.002 | +0.000 | -0.2% | -1% | 0.891 → 0.890 | +0.003 |
| dropped_pixels (5) | +0.1% | -0.000 | -0.000 | +0.1% | +1% | 0.892 → 0.892 | -0.004 |
| cutoff (10) | +0.0% | +0.009 | +0.008 | +0.1% | -2% | 0.876 → 0.872 | +0.001 |

### 3. Per dataset, B1 vs B0 (all benchmark images)

| dataset (n) | ΔNRMSE | ΔSSIM | ΔPearson | ΔCRPS | ΔCalErr | Cov90 B0 → B1 | ΔUncErr r |
|---|---|---|---|---|---|---|---|
| kpfm (6) | -0.5% | +0.001 | +0.009 | -0.6% | -4% | 0.902 → 0.904 | +0.002 |
| stem (6) | -0.1% | -0.000 | +0.002 | -0.1% | -3% | 0.897 → 0.898 | -0.002 |
| afm_height (7) | +0.8% | -0.001 | -0.001 | +0.9% | +5% | 0.882 → 0.882 | +0.000 |
| pfm_amplitude (7) | -0.2% | +0.001 | +0.002 | -0.2% | -1% | 0.899 → 0.898 | +0.000 |
| topography (9) | +0.5% | +0.002 | -0.002 | +0.7% | +2% | 0.863 → 0.862 | -0.003 |

### 4. Cutoff focus (all cutoff images): per dataset

| cutoff, dataset (n) | ΔNRMSE | ΔSSIM | ΔPearson | ΔCRPS | ΔCalErr | Cov90 B0 → B1 | ΔUncErr r |
|---|---|---|---|---|---|---|---|
| kpfm (1) | -1.3% | +0.002 | +0.056 | -1.3% | +5% | 0.914 → 0.916 | -0.003 |
| stem (1) | +0.0% | +0.000 | +0.000 | +0.0% | +0% | 0.905 → 0.905 | +0.000 |
| afm_height (2) | +1.1% | -0.003 | -0.005 | +1.2% | +17% | 0.849 → 0.845 | +0.009 |
| pfm_amplitude (2) | -0.2% | +0.005 | +0.010 | -0.2% | -8% | 0.917 → 0.915 | -0.016 |
| topography (4) | -0.1% | +0.021 | +0.002 | -0.2% | -9% | 0.853 → 0.846 | +0.005 |

slow state activated (Δll > 3 nats) on 22/35 test hides; ws [0.15, 0.35, 0.6], ly_s [32, 64, 128]; median Δll 84.9
per image Δcrps: -0.0 % [-0.3, +0.3], better on 13/35
per image Δnrmse: -0.1 % [-0.3, +0.2], better on 12/35

Ablation, Kalman expert alone (30 stratified): CRPS 0.0323 → 0.0323, NRMSE 0.0596 → 0.0594