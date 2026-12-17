### Master table (30-image benchmark, h_test pixels; mean over datasets per kind, then over the 6 kinds)

| method | n | nrmse | nmae | psnr | ssim | pearson | crps | calib_error | coverage_90 | unc_err_corr | sec/img (median) |
|---|---|---|---|---|---|---|---|---|---|---|---|
| M0 | 30 | 0.0589 | 0.0442 | 29.34 | 0.6861 | 0.7286 | 0.0318 | 0.0289 | 0.8878 | 0.3010 | 18.7 |
| M1a | 30 | 0.0586 | 0.0432 | 29.08 | 0.6890 | 0.7455 | 0.0314 | 0.0299 | 0.8908 | 0.2654 | 1.9 |
| M1b | 30 | 0.0580 | 0.0428 | 29.35 | 0.6945 | 0.7427 | 0.0311 | 0.0284 | 0.8916 | 0.2910 | 16.3 |
| M2 | 30 | 0.0689 | 0.0534 | 27.76 | 0.6137 | 0.7006 | 0.0381 | 0.0430 | 0.8711 | 0.2507 | 10.9 |

### Per-dataset deltas (vs M0)

| method | kpfm | stem | afm_height | pfm_amplitude | topography |
|---|---|---|---|---|---|
| M1a | NRMSE +3.0% · CRPS +3.4% · SSIM -0.010 · CalErr +7% · UncR -0.041 | NRMSE -4.7% · CRPS -5.9% · SSIM +0.041 · CalErr +21% · UncR -0.017 | NRMSE -0.5% · CRPS -2.9% · SSIM -0.004 · CalErr -3% · UncR -0.057 | NRMSE +3.4% · CRPS +3.2% · SSIM -0.012 · CalErr -7% · UncR +0.023 | NRMSE +0.8% · CRPS +0.7% · SSIM +0.001 · CalErr +6% · UncR -0.086 |
| M1b | NRMSE -0.1% · CRPS -0.2% · SSIM +0.001 · CalErr +2% · UncR -0.003 | NRMSE -3.7% · CRPS -4.1% · SSIM +0.036 · CalErr +28% · UncR -0.028 | NRMSE -3.9% · CRPS -5.5% · SSIM +0.007 · CalErr -28% · UncR -0.003 | NRMSE +1.5% · CRPS +1.7% · SSIM -0.003 · CalErr +3% · UncR -0.000 | NRMSE -0.0% · CRPS -0.5% · SSIM +0.002 · CalErr -4% · UncR -0.016 |
| M2 | NRMSE +17.3% · CRPS +16.0% · SSIM -0.055 · CalErr +40% · UncR -0.056 | NRMSE +13.3% · CRPS +17.1% · SSIM -0.165 · CalErr +50% · UncR +0.034 | NRMSE +52.6% · CRPS +60.1% · SSIM -0.083 · CalErr +166% · UncR -0.077 | NRMSE +8.7% · CRPS +10.3% · SSIM -0.027 · CalErr -14% · UncR +0.004 | NRMSE +8.2% · CRPS +11.9% · SSIM -0.032 · CalErr +24% · UncR -0.157 |

### Per-mask-kind deltas (vs M0)

| method | scan_lines | random_lines | lakes | blobs | dropped_pixels | cutoff |
|---|---|---|---|---|---|---|
| M1a | NRMSE -0.7% · CRPS -0.7% · SSIM +0.001 · CalErr -1% · UncR -0.013 | NRMSE +0.8% · CRPS +0.7% · SSIM -0.001 · CalErr +4% · UncR -0.093 | NRMSE +1.2% · CRPS +1.5% · SSIM -0.005 · CalErr +19% · UncR +0.010 | NRMSE +3.1% · CRPS +2.7% · SSIM -0.013 · CalErr -16% · UncR -0.043 | NRMSE +0.7% · CRPS +0.7% · SSIM +0.001 · CalErr -5% · UncR -0.078 | NRMSE -2.4% · CRPS -4.2% · SSIM +0.034 · CalErr +5% · UncR +0.003 |
| M1b | NRMSE -1.7% · CRPS -1.9% · SSIM +0.005 · CalErr -7% · UncR +0.002 | NRMSE -0.6% · CRPS -0.7% · SSIM +0.001 · CalErr +4% · UncR -0.003 | NRMSE +0.4% · CRPS +0.3% · SSIM +0.002 · CalErr -11% · UncR -0.007 | NRMSE -0.5% · CRPS -0.9% · SSIM +0.003 · CalErr -7% · UncR -0.021 | NRMSE -1.3% · CRPS -1.4% · SSIM +0.002 · CalErr -11% · UncR +0.002 | NRMSE -2.6% · CRPS -3.4% · SSIM +0.038 · CalErr +10% · UncR -0.033 |
| M2 | NRMSE +14.1% · CRPS +13.3% · SSIM -0.025 · CalErr -3% · UncR -0.021 | NRMSE +16.1% · CRPS +22.4% · SSIM -0.017 · CalErr +82% · UncR -0.037 | NRMSE +53.7% · CRPS +54.7% · SSIM -0.210 · CalErr +56% · UncR -0.034 | NRMSE +14.7% · CRPS +13.7% · SSIM -0.037 · CalErr +72% · UncR -0.074 | NRMSE -1.2% · CRPS -1.3% · SSIM +0.001 · CalErr +35% · UncR -0.068 | NRMSE +12.3% · CRPS +18.2% · SSIM -0.146 · CalErr +53% · UncR -0.067 |