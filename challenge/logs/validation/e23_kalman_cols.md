
#### kalman vs fuse(gp,kalman)

| metric | fuse | kalman | kalman - fuse | 95% CI |
|---|---|---|---|---|
| nrmse | 0.0549 | 0.0566 | +0.0017 ❌ | [+0.0010, +0.0024] |
| crps | 0.0296 | 0.0306 | +0.0010 ❌ | [+0.0006, +0.0014] |
| pearson | 0.7667 | 0.7587 | -0.0080 ❌ | [-0.0113, -0.0046] |
| calib_error | 0.0399 | 0.0471 | +0.0072 ❌ | [+0.0028, +0.0110] |
| |cov90-0.9| | 0.0243 | 0.0293 | +0.0049 ❌ | [+0.0011, +0.0085] |
| unc_err_corr | 0.3024 | 0.2464 | -0.0560 ❌ | [-0.0711, -0.0418] |

per kind: {'scan_lines': {'nrmse': 0.0017, 'crps': 0.0009}, 'random_lines': {'nrmse': 0.0011, 'crps': 0.0008}, 'lakes': {'nrmse': 0.0025, 'crps': 0.0015}, 'blobs': {'nrmse': 0.0014, 'crps': 0.0007}, 'dropped_pixels': {'nrmse': 0.0007, 'crps': 0.0004}, 'cutoff': {'nrmse': 0.0027, 'crps': 0.0018}}

#### kalman_T vs fuse(gp,kalman)

| metric | fuse | kalman_T | kalman_T - fuse | 95% CI |
|---|---|---|---|---|
| nrmse | 0.0549 | 0.0578 | +0.0029 ❌ | [+0.0014, +0.0048] |
| crps | 0.0296 | 0.0316 | +0.0020 ❌ | [+0.0010, +0.0032] |
| pearson | 0.7667 | 0.7581 | -0.0086 | [-0.0208, +0.0045] |
| calib_error | 0.0399 | 0.0455 | +0.0056 ❌ | [+0.0009, +0.0102] |
| |cov90-0.9| | 0.0243 | 0.0284 | +0.0041 | [-0.0001, +0.0082] |
| unc_err_corr | 0.3024 | 0.2232 | -0.0792 ❌ | [-0.0984, -0.0610] |

per kind: {'scan_lines': {'nrmse': 0.0008, 'crps': 0.0005}, 'random_lines': {'nrmse': 0.0012, 'crps': 0.0012}, 'lakes': {'nrmse': 0.0044, 'crps': 0.0028}, 'blobs': {'nrmse': 0.0025, 'crps': 0.0013}, 'dropped_pixels': {'nrmse': 0.0015, 'crps': 0.0009}, 'cutoff': {'nrmse': 0.0072, 'crps': 0.005}}

#### fuse(gp,kalman) vs fuse(gp,kalman)

| metric | fuse | fuse(gp,kalman) | fuse(gp,kalman) - fuse | 95% CI |
|---|---|---|---|---|
| nrmse | 0.0549 | 0.0549 | +0.0000 | [+0.0000, +0.0000] |
| crps | 0.0296 | 0.0296 | +0.0000 | [+0.0000, +0.0000] |
| pearson | 0.7667 | 0.7667 | +0.0000 | [+0.0000, +0.0000] |
| calib_error | 0.0399 | 0.0399 | +0.0000 | [+0.0000, +0.0000] |
| |cov90-0.9| | 0.0243 | 0.0243 | +0.0000 | [+0.0000, +0.0000] |
| unc_err_corr | 0.3024 | 0.3024 | +0.0000 | [+0.0000, +0.0000] |

per kind: {'scan_lines': {'nrmse': 0.0, 'crps': 0.0}, 'random_lines': {'nrmse': 0.0, 'crps': 0.0}, 'lakes': {'nrmse': 0.0, 'crps': 0.0}, 'blobs': {'nrmse': 0.0, 'crps': 0.0}, 'dropped_pixels': {'nrmse': 0.0, 'crps': 0.0}, 'cutoff': {'nrmse': 0.0, 'crps': 0.0}}

#### fuse(gp,kalman,kalman_T) vs fuse(gp,kalman)

| metric | fuse | fuse(gp,kalman,kalman_T) | fuse(gp,kalman,kalman_T) - fuse | 95% CI |
|---|---|---|---|---|
| nrmse | 0.0549 | 0.0550 | +0.0001 | [-0.0003, +0.0005] |
| crps | 0.0296 | 0.0297 | +0.0001 | [-0.0001, +0.0004] |
| pearson | 0.7667 | 0.7676 | +0.0008 | [-0.0013, +0.0028] |
| calib_error | 0.0399 | 0.0413 | +0.0014 | [-0.0007, +0.0040] |
| |cov90-0.9| | 0.0243 | 0.0249 | +0.0005 | [-0.0014, +0.0028] |
| unc_err_corr | 0.3024 | 0.3254 | +0.0230 ✅ | [+0.0112, +0.0355] |

per kind: {'scan_lines': {'nrmse': 0.0, 'crps': 0.0}, 'random_lines': {'nrmse': -0.0002, 'crps': -0.0001}, 'lakes': {'nrmse': -0.0, 'crps': -0.0}, 'blobs': {'nrmse': -0.0001, 'crps': -0.0}, 'dropped_pixels': {'nrmse': -0.0, 'crps': 0.0}, 'cutoff': {'nrmse': 0.0008, 'crps': 0.0007}}
- afm_height: Δnrmse -0.0005 [-0.0017, +0.0005], Δcrps -0.0001 [-0.0005, +0.0004]
- pfm_amplitude: Δnrmse -0.0004 [-0.0007, -0.0001], Δcrps -0.0003 [-0.0004, -0.0001]
- topography: Δnrmse -0.0001 [-0.0004, +0.0001], Δcrps -0.0001 [-0.0002, +0.0001]
- kpfm: Δnrmse +0.0007 [+0.0005, +0.0009], Δcrps +0.0006 [+0.0005, +0.0007]
- stem: Δnrmse +0.0014 [+0.0000, +0.0035], Δcrps +0.0009 [+0.0001, +0.0017]

#### fuse(kalman,kalman_T) vs fuse(gp,kalman)

| metric | fuse | fuse(kalman,kalman_T) | fuse(kalman,kalman_T) - fuse | 95% CI |
|---|---|---|---|---|
| nrmse | 0.0549 | 0.0555 | +0.0006 ❌ | [+0.0003, +0.0011] |
| crps | 0.0296 | 0.0301 | +0.0005 ❌ | [+0.0002, +0.0008] |
| pearson | 0.7667 | 0.7646 | -0.0022 | [-0.0052, +0.0019] |
| calib_error | 0.0399 | 0.0424 | +0.0025 | [-0.0002, +0.0055] |
| |cov90-0.9| | 0.0243 | 0.0261 | +0.0018 | [-0.0005, +0.0046] |
| unc_err_corr | 0.3024 | 0.3081 | +0.0057 | [-0.0063, +0.0183] |

per kind: {'scan_lines': {'nrmse': 0.0003, 'crps': 0.0001}, 'random_lines': {'nrmse': -0.0, 'crps': -0.0}, 'lakes': {'nrmse': 0.0011, 'crps': 0.0007}, 'blobs': {'nrmse': 0.0007, 'crps': 0.0003}, 'dropped_pixels': {'nrmse': 0.0003, 'crps': 0.0001}, 'cutoff': {'nrmse': 0.0016, 'crps': 0.0015}}