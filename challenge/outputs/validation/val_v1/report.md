# Validation report `val_v1`

datasets: afm_height, pfm_amplitude, topography, kpfm, stem · draws per image: 3 · calibration: scale · methods: gp, interp, mean

All local metrics are on hidden visible pixels, normalised units, averaged per image, then per mask kind, then over kinds (like the server). **LOO** = std calibration fitted on the other images of the dataset (honest); **in-sample** = fitted on the same images (what gp_inpaint.py reports). 95 % intervals: bootstrap over images.


## afm_height (21 images)

### Methods, OVERALL (LOO-calibrated, 95 % interval)

| method | nrmse | crps | pearson | calib_error | coverage_90 | unc_err_corr |
|---|---|---|---|---|---|---|
| gp | 0.0340 [0.0254, 0.0433] | 0.0197 [0.0165, 0.0238] | 0.8811 [0.8412, 0.9191] | 0.0772 [0.0609, 0.0918] | 0.8674 [0.8364, 0.8994] | 0.3320 [0.2709, 0.3922] |
| interp | 0.0417 [0.0356, 0.0497] | 0.0226 [0.0183, 0.0284] | 0.8767 [0.8155, 0.9238] | 0.1289 [0.1001, 0.1585] | 0.8502 [0.7899, 0.9076] | 0.2448 [0.1917, 0.2963] |
| mean | 0.1254 [0.1095, 0.1411] | 0.0715 [0.0633, 0.0796] | -0.0000 [-0.0000, 0.0000] | 0.0703 [0.0552, 0.0834] | 0.8814 [0.8527, 0.9115] | -0.0000 [-0.0000, -0.0000] |


### Calibration optimism: raw vs in-sample vs LOO

| method | std | crps | calib_error | coverage_90 |
|---|---|---|---|---|
| gp | raw | 0.0190 | 0.0618 | 0.8923 |
| gp | insample | 0.0190 | 0.0578 | 0.8819 |
| gp | loo | 0.0197 | 0.0772 | 0.8674 |
| interp | raw | 0.0248 | 0.1862 | 0.8840 |
| interp | insample | 0.0223 | 0.0936 | 0.8712 |
| interp | loo | 0.0226 | 0.1289 | 0.8502 |
| mean | raw | 0.0706 | 0.0588 | 0.8995 |
| mean | insample | 0.0706 | 0.0567 | 0.8923 |
| mean | loo | 0.0715 | 0.0703 | 0.8814 |


### GP per mask kind (LOO) vs server (`gp_v1`)

local / server

| mask kind | n | nrmse | crps | coverage_90 | unc_err_corr |
|---|---|---|---|---|---|
| scan_lines | 4 | 0.0023 / 0.0021 | 0.0012 / 0.0010 | 0.8888 / 0.9093 | 0.4279 / 0.3781 |
| random_lines | 4 | 0.0136 / 0.0123 | 0.0067 / 0.0064 | 0.8743 / 0.8873 | 0.1675 / 0.1541 |
| lakes | 4 | 0.0273 / 0.0455 | 0.0138 / 0.0231 | 0.8756 / 0.8239 | 0.4059 / 0.5102 |
| blobs | 3 | 0.0086 / 0.0081 | 0.0044 / 0.0040 | 0.8495 / 0.8388 | 0.4435 / 0.3901 |
| dropped_pixels | 3 | 0.0028 / 0.0025 | 0.0014 / 0.0013 | 0.8808 / 0.8912 | 0.1879 / 0.1508 |
| cutoff | 3 | 0.1495 / 0.1296 | 0.0909 / 0.0744 | 0.8355 / 0.9105 | 0.3594 / 0.3177 |


### GP error and std vs distance to data (LOO)

| distance (px) | RMSE | RMS std | ratio | pixels |
|---|---|---|---|---|
| 1.0 | 0.138 | 0.120 | 1.15 | 172260 |
| 2.0 | 0.205 | 0.186 | 1.10 | 28912 |
| 3.0 | 0.304 | 0.294 | 1.03 | 13130 |
| 4.0 | 0.399 | 0.379 | 1.05 | 14801 |
| 7.0 | 0.574 | 0.463 | 1.24 | 12608 |
| 11.0 | 0.680 | 0.514 | 1.32 | 14089 |
| 17.0 | 0.804 | 0.802 | 1.00 | 20349 |
| 28.0 | 0.966 | 1.137 | 0.85 | 30134 |
| 45.0 | 0.906 | 1.140 | 0.80 | 48384 |
| 66.5 | 0.960 | 1.140 | 0.84 | 50688 |


### Hide realism: distance to the nearest visible pixel (px)

| mask kind | missing frac (real) | hidden frac | d50 real / hide | d90 real / hide | max real / hide | distinct hides in 6 draws | flag |
|---|---|---|---|---|---|---|---|
| scan_lines | 0.50 | 0.08 | 1.0 / 1.0 | 2.0 / 3.0 | 4 / 5 | 6.0 |  |
| random_lines | 0.08 | 0.07 | 1.0 / 1.0 | 1.0 / 1.0 | 2 / 2 | 5.2 |  |
| lakes | 0.04 | 0.04 | 4.0 / 3.6 | 12.7 / 10.8 | 26 / 26 | 5.0 |  |
| blobs | 0.02 | 0.02 | 1.4 / 1.4 | 3.2 / 3.2 | 8 / 8 | 4.7 |  |
| dropped_pixels | 0.30 | 0.11 | 1.0 / 1.0 | 1.0 / 1.0 | 2 / 2 | 6.0 |  |
| cutoff | 0.30 | 0.30 | 39.0 / 39.0 | 70.0 / 70.0 | 77 / 77 | 1.0 |  |


![afm_height diagnostics](afm_height_diagnostics.png)


## pfm_amplitude (21 images)

### Methods, OVERALL (LOO-calibrated, 95 % interval)

| method | nrmse | crps | pearson | calib_error | coverage_90 | unc_err_corr |
|---|---|---|---|---|---|---|
| gp | 0.0587 [0.0477, 0.0714] | 0.0317 [0.0253, 0.0388] | 0.7664 [0.7219, 0.8090] | 0.0668 [0.0523, 0.0800] | 0.8709 [0.8441, 0.8973] | 0.1681 [0.1388, 0.1987] |
| interp | 0.0689 [0.0549, 0.0838] | 0.0400 [0.0328, 0.0480] | 0.7290 [0.6803, 0.7735] | 0.1102 [0.0823, 0.1412] | 0.8527 [0.7910, 0.9005] | 0.1272 [0.1038, 0.1501] |
| mean | 0.1117 [0.1006, 0.1224] | 0.0622 [0.0556, 0.0687] | 0.0000 [-0.0000, 0.0000] | 0.0596 [0.0490, 0.0706] | 0.8905 [0.8644, 0.9123] | 0.0000 [-0.0000, 0.0000] |


### Calibration optimism: raw vs in-sample vs LOO

| method | std | crps | calib_error | coverage_90 |
|---|---|---|---|---|
| gp | raw | 0.0317 | 0.0560 | 0.8991 |
| gp | insample | 0.0316 | 0.0535 | 0.8765 |
| gp | loo | 0.0317 | 0.0668 | 0.8709 |
| interp | raw | 0.0392 | 0.1158 | 0.9326 |
| interp | insample | 0.0384 | 0.0802 | 0.8698 |
| interp | loo | 0.0400 | 0.1102 | 0.8527 |
| mean | raw | 0.0621 | 0.0547 | 0.9257 |
| mean | insample | 0.0620 | 0.0485 | 0.8948 |
| mean | loo | 0.0622 | 0.0596 | 0.8905 |


### GP per mask kind (LOO) vs server (`gp_v1`)

local / server

| mask kind | n | nrmse | crps | coverage_90 | unc_err_corr |
|---|---|---|---|---|---|
| scan_lines | 4 | 0.0304 / 0.0284 | 0.0145 / 0.0132 | 0.8654 / 0.8613 | 0.1688 / 0.2173 |
| random_lines | 4 | 0.0459 / 0.0471 | 0.0247 / 0.0258 | 0.8702 / 0.8764 | 0.1020 / 0.0821 |
| lakes | 4 | 0.0576 / 0.0673 | 0.0314 / 0.0372 | 0.8672 / 0.8030 | 0.2634 / 0.2671 |
| blobs | 3 | 0.0578 / 0.0655 | 0.0310 / 0.0354 | 0.8753 / 0.8342 | 0.2208 / 0.2934 |
| dropped_pixels | 3 | 0.0430 / 0.0413 | 0.0232 / 0.0223 | 0.8717 / 0.8796 | 0.0702 / 0.0585 |
| cutoff | 3 | 0.1178 / 0.1007 | 0.0654 / 0.0563 | 0.8757 / 0.9247 | 0.1835 / 0.1531 |


### GP error and std vs distance to data (LOO)

| distance (px) | RMSE | RMS std | ratio | pixels |
|---|---|---|---|---|
| 1.0 | 0.368 | 0.329 | 1.12 | 164029 |
| 2.0 | 0.448 | 0.368 | 1.22 | 30671 |
| 3.0 | 0.516 | 0.479 | 1.08 | 14039 |
| 4.0 | 0.590 | 0.631 | 0.93 | 13868 |
| 7.0 | 0.714 | 0.745 | 0.96 | 11592 |
| 11.0 | 0.846 | 0.825 | 1.02 | 12668 |
| 17.0 | 1.088 | 0.917 | 1.19 | 18546 |
| 28.0 | 1.198 | 1.013 | 1.18 | 29952 |
| 45.0 | 1.021 | 1.013 | 1.01 | 48384 |
| 66.5 | 0.846 | 1.013 | 0.84 | 50688 |


### Hide realism: distance to the nearest visible pixel (px)

| mask kind | missing frac (real) | hidden frac | d50 real / hide | d90 real / hide | max real / hide | distinct hides in 6 draws | flag |
|---|---|---|---|---|---|---|---|
| scan_lines | 0.50 | 0.08 | 1.0 / 1.0 | 2.0 / 3.0 | 8 / 4 | 6.0 |  |
| random_lines | 0.08 | 0.07 | 1.0 / 1.0 | 1.0 / 1.0 | 2 / 2 | 5.0 |  |
| lakes | 0.03 | 0.03 | 3.0 / 3.0 | 7.1 / 6.7 | 16 / 16 | 5.8 |  |
| blobs | 0.02 | 0.02 | 1.4 / 1.4 | 3.2 / 3.2 | 5 / 5 | 5.3 |  |
| dropped_pixels | 0.30 | 0.10 | 1.0 / 1.0 | 1.0 / 1.0 | 2 / 2 | 6.0 |  |
| cutoff | 0.30 | 0.30 | 39.0 / 39.0 | 70.0 / 70.0 | 77 / 77 | 1.0 |  |


![pfm_amplitude diagnostics](pfm_amplitude_diagnostics.png)


## topography (51 images)

### Methods, OVERALL (LOO-calibrated, 95 % interval)

| method | nrmse | crps | pearson | calib_error | coverage_90 | unc_err_corr |
|---|---|---|---|---|---|---|
| gp | 0.0450 [0.0399, 0.0499] | 0.0237 [0.0209, 0.0263] | 0.8237 [0.8064, 0.8396] | 0.0544 [0.0466, 0.0638] | 0.8784 [0.8640, 0.8910] | 0.3213 [0.2915, 0.3499] |
| interp | 0.0589 [0.0526, 0.0650] | 0.0347 [0.0313, 0.0380] | 0.7768 [0.7492, 0.8023] | 0.0887 [0.0707, 0.1085] | 0.8645 [0.8323, 0.8919] | 0.2390 [0.2152, 0.2652] |
| mean | 0.1318 [0.1239, 0.1397] | 0.0738 [0.0691, 0.0785] | 0.0000 [-0.0000, 0.0000] | 0.0455 [0.0370, 0.0555] | 0.8858 [0.8712, 0.8982] | -0.0000 [-0.0000, 0.0000] |


### Calibration optimism: raw vs in-sample vs LOO

| method | std | crps | calib_error | coverage_90 |
|---|---|---|---|---|
| gp | raw | 0.0237 | 0.0566 | 0.8918 |
| gp | insample | 0.0237 | 0.0500 | 0.8795 |
| gp | loo | 0.0237 | 0.0544 | 0.8784 |
| interp | raw | 0.0338 | 0.1412 | 0.8729 |
| interp | insample | 0.0341 | 0.0817 | 0.8693 |
| interp | loo | 0.0347 | 0.0887 | 0.8645 |
| mean | raw | 0.0738 | 0.0426 | 0.8954 |
| mean | insample | 0.0737 | 0.0421 | 0.8876 |
| mean | loo | 0.0738 | 0.0455 | 0.8858 |


### GP per mask kind (LOO) vs server (`gp_v1`)

local / server

| mask kind | n | nrmse | crps | coverage_90 | unc_err_corr |
|---|---|---|---|---|---|
| scan_lines | 9 | 0.0366 / 0.0310 | 0.0184 / 0.0158 | 0.8748 / 0.8714 | 0.3275 / 0.3032 |
| random_lines | 9 | 0.0121 / 0.0109 | 0.0060 / 0.0055 | 0.8756 / 0.8856 | 0.3230 / 0.3436 |
| lakes | 9 | 0.0604 / 0.0677 | 0.0293 / 0.0325 | 0.8861 / 0.8380 | 0.5218 / 0.5447 |
| blobs | 8 | 0.0141 / 0.0152 | 0.0070 / 0.0073 | 0.8719 / 0.8742 | 0.3839 / 0.3929 |
| dropped_pixels | 8 | 0.0088 / 0.0079 | 0.0047 / 0.0042 | 0.8752 / 0.8808 | 0.1930 / 0.1720 |
| cutoff | 8 | 0.1381 / 0.1236 | 0.0769 / 0.0688 | 0.8870 / 0.9185 | 0.1784 / 0.2000 |


### GP error and std vs distance to data (LOO)

| distance (px) | RMSE | RMS std | ratio | pixels |
|---|---|---|---|---|
| 1.0 | 0.181 | 0.174 | 1.04 | 405159 |
| 2.0 | 0.340 | 0.387 | 0.88 | 60471 |
| 3.0 | 0.492 | 0.524 | 0.94 | 32534 |
| 4.0 | 0.583 | 0.582 | 1.00 | 35726 |
| 7.0 | 0.747 | 0.732 | 1.02 | 33817 |
| 11.0 | 0.867 | 0.839 | 1.03 | 41013 |
| 17.0 | 0.948 | 0.950 | 1.00 | 54855 |
| 28.0 | 1.031 | 1.065 | 0.97 | 80729 |
| 45.0 | 1.069 | 1.068 | 1.00 | 129024 |
| 66.5 | 1.089 | 1.068 | 1.02 | 135168 |


### Hide realism: distance to the nearest visible pixel (px)

| mask kind | missing frac (real) | hidden frac | d50 real / hide | d90 real / hide | max real / hide | distinct hides in 6 draws | flag |
|---|---|---|---|---|---|---|---|
| scan_lines | 0.50 | 0.08 | 1.0 / 1.0 | 2.0 / 3.0 | 5 / 8 | 6.0 |  |
| random_lines | 0.08 | 0.07 | 1.0 / 1.0 | 1.0 / 1.0 | 2 / 2 | 6.0 |  |
| lakes | 0.04 | 0.04 | 4.1 / 4.1 | 11.7 / 12.1 | 27 / 27 | 6.0 |  |
| blobs | 0.02 | 0.02 | 1.4 / 1.4 | 3.2 / 3.2 | 5 / 5 | 5.8 |  |
| dropped_pixels | 0.30 | 0.10 | 1.0 / 1.0 | 1.0 / 1.0 | 2 / 2 | 6.0 |  |
| cutoff | 0.30 | 0.30 | 39.0 / 39.0 | 70.0 / 70.0 | 77 / 77 | 1.0 |  |


![topography diagnostics](topography_diagnostics.png)


## kpfm (10 images)

### Methods, OVERALL (LOO-calibrated, 95 % interval)

| method | nrmse | crps | pearson | calib_error | coverage_90 | unc_err_corr |
|---|---|---|---|---|---|---|
| gp | 0.0639 [0.0592, 0.0680] | 0.0349 [0.0322, 0.0374] | 0.7565 [0.7314, 0.7816] | 0.0279 [0.0259, 0.0298] | 0.8925 [0.8805, 0.9064] | 0.2152 [0.1844, 0.2461] |
| interp | 0.0753 [0.0711, 0.0792] | 0.0416 [0.0393, 0.0440] | 0.7149 [0.6885, 0.7398] | 0.0545 [0.0496, 0.0593] | 0.8975 [0.8740, 0.9210] | 0.1848 [0.1566, 0.2139] |
| mean | 0.1239 [0.1152, 0.1327] | 0.0684 [0.0644, 0.0725] | -0.0000 [-0.0000, 0.0000] | 0.0336 [0.0303, 0.0367] | 0.8868 [0.8731, 0.9011] | 0.0000 [-0.0000, 0.0000] |


### Calibration optimism: raw vs in-sample vs LOO

| method | std | crps | calib_error | coverage_90 |
|---|---|---|---|---|
| gp | raw | 0.0349 | 0.0309 | 0.8782 |
| gp | insample | 0.0349 | 0.0200 | 0.8937 |
| gp | loo | 0.0349 | 0.0279 | 0.8925 |
| interp | raw | 0.0417 | 0.0531 | 0.9138 |
| interp | insample | 0.0414 | 0.0283 | 0.8858 |
| interp | loo | 0.0416 | 0.0545 | 0.8975 |
| mean | raw | 0.0684 | 0.0253 | 0.9111 |
| mean | insample | 0.0683 | 0.0207 | 0.8913 |
| mean | loo | 0.0684 | 0.0336 | 0.8868 |


### GP per mask kind (LOO) vs server (`gp_v1`)

local / server

| mask kind | n | nrmse | crps | coverage_90 | unc_err_corr |
|---|---|---|---|---|---|
| scan_lines | 2 | 0.0595 / 0.0553 | 0.0329 / 0.0305 | 0.8872 / 0.8852 | 0.2471 / 0.2444 |
| random_lines | 2 | 0.0296 / 0.0283 | 0.0165 / 0.0156 | 0.8916 / 0.8981 | 0.1165 / 0.2695 |
| lakes | 2 | 0.0830 / 0.0916 | 0.0431 / 0.0467 | 0.8828 / 0.8667 | 0.4016 / 0.4775 |
| blobs | 2 | 0.0446 / 0.0457 | 0.0245 / 0.0252 | 0.8943 / 0.8830 | 0.2407 / 0.2592 |
| dropped_pixels | 1 | 0.0393 / 0.0381 | 0.0220 / 0.0214 | 0.9039 / 0.8988 | 0.1461 / 0.0955 |
| cutoff | 1 | 0.1274 / 0.1303 | 0.0706 / 0.0719 | 0.8953 / 0.8905 | 0.1395 / 0.1795 |


### GP error and std vs distance to data (LOO)

| distance (px) | RMSE | RMS std | ratio | pixels |
|---|---|---|---|---|
| 1.0 | 0.349 | 0.358 | 0.98 | 71490 |
| 2.0 | 0.491 | 0.608 | 0.81 | 12826 |
| 3.0 | 0.504 | 0.567 | 0.89 | 6107 |
| 4.0 | 0.671 | 0.709 | 0.95 | 5490 |
| 7.0 | 0.792 | 0.828 | 0.96 | 4432 |
| 11.0 | 0.926 | 0.885 | 1.05 | 5698 |
| 17.0 | 1.047 | 0.936 | 1.12 | 6972 |
| 28.0 | 0.936 | 1.004 | 0.93 | 9984 |
| 45.0 | 1.055 | 1.004 | 1.05 | 16128 |
| 66.5 | 1.003 | 1.004 | 1.00 | 16896 |


### Hide realism: distance to the nearest visible pixel (px)

| mask kind | missing frac (real) | hidden frac | d50 real / hide | d90 real / hide | max real / hide | distinct hides in 6 draws | flag |
|---|---|---|---|---|---|---|---|
| scan_lines | 0.50 | 0.07 | 1.0 / 1.0 | 2.0 / 2.0 | 5 / 5 | 6.0 |  |
| random_lines | 0.08 | 0.07 | 1.0 / 1.0 | 1.0 / 1.0 | 2 / 3 | 5.0 |  |
| lakes | 0.03 | 0.03 | 4.0 / 4.0 | 11.2 / 11.4 | 20 / 20 | 4.5 |  |
| blobs | 0.02 | 0.02 | 1.4 / 1.4 | 3.2 / 3.2 | 5 / 5 | 3.5 |  |
| dropped_pixels | 0.30 | 0.10 | 1.0 / 1.0 | 1.0 / 1.0 | 2 / 2 | 6.0 |  |
| cutoff | 0.30 | 0.30 | 39.0 / 39.0 | 70.0 / 70.0 | 77 / 77 | 1.0 |  |


![kpfm diagnostics](kpfm_diagnostics.png)


## stem (19 images)

### Methods, OVERALL (LOO-calibrated, 95 % interval)

| method | nrmse | crps | pearson | calib_error | coverage_90 | unc_err_corr |
|---|---|---|---|---|---|---|
| gp | 0.1045 [0.0837, 0.1231] | 0.0591 [0.0477, 0.0693] | 0.4712 [0.3464, 0.5900] | 0.0419 [0.0285, 0.0560] | 0.8876 [0.8544, 0.9135] | 0.0568 [0.0156, 0.0963] |
| interp | 0.1058 [0.0932, 0.1195] | 0.0585 [0.0514, 0.0662] | 0.4940 [0.3676, 0.6173] | 0.0308 [0.0249, 0.0375] | 0.8888 [0.8749, 0.9082] | 0.0182 [-0.0405, 0.0738] |
| mean | 0.1608 [0.1320, 0.1883] | 0.0932 [0.0759, 0.1097] | 0.0000 [-0.0000, 0.0000] | 0.0691 [0.0553, 0.0839] | 0.8878 [0.8465, 0.9211] | -0.0000 [-0.0000, 0.0000] |


### Calibration optimism: raw vs in-sample vs LOO

| method | std | crps | calib_error | coverage_90 |
|---|---|---|---|---|
| gp | raw | 0.0592 | 0.0386 | 0.8812 |
| gp | insample | 0.0586 | 0.0307 | 0.8947 |
| gp | loo | 0.0591 | 0.0419 | 0.8876 |
| interp | raw | 0.0612 | 0.0829 | 0.9493 |
| interp | insample | 0.0581 | 0.0253 | 0.8873 |
| interp | loo | 0.0585 | 0.0308 | 0.8888 |
| mean | raw | 0.0934 | 0.0597 | 0.8967 |
| mean | insample | 0.0928 | 0.0585 | 0.8931 |
| mean | loo | 0.0932 | 0.0691 | 0.8878 |


### GP per mask kind (LOO) vs server (`gp_v1`)

local / server

| mask kind | n | nrmse | crps | coverage_90 | unc_err_corr |
|---|---|---|---|---|---|
| scan_lines | 4 | 0.0781 / 0.0760 | 0.0439 / 0.0428 | 0.8978 / 0.8919 | 0.0399 / 0.0289 |
| random_lines | 3 | 0.0555 / 0.0549 | 0.0314 / 0.0310 | 0.8964 / 0.8979 | 0.0251 / 0.0074 |
| lakes | 3 | 0.0619 / 0.0603 | 0.0346 / 0.0341 | 0.8913 / 0.8906 | -0.0222 / 0.0382 |
| blobs | 3 | 0.1183 / 0.1214 | 0.0668 / 0.0688 | 0.8937 / 0.8936 | 0.0092 / -0.0259 |
| dropped_pixels | 3 | 0.0803 / 0.0796 | 0.0454 / 0.0449 | 0.8961 / 0.8969 | 0.0047 / -0.0014 |
| cutoff | 3 | 0.2326 / 0.1708 | 0.1325 / 0.0986 | 0.8503 / 0.9205 | 0.2840 / 0.3195 |


### GP error and std vs distance to data (LOO)

| distance (px) | RMSE | RMS std | ratio | pixels |
|---|---|---|---|---|
| 1.0 | 0.644 | 0.625 | 1.03 | 152216 |
| 2.0 | 0.764 | 0.782 | 0.98 | 22923 |
| 3.0 | 0.749 | 0.785 | 0.95 | 11651 |
| 4.0 | 0.720 | 0.817 | 0.88 | 11570 |
| 7.0 | 0.601 | 0.877 | 0.69 | 9570 |
| 11.0 | 0.996 | 0.968 | 1.03 | 12419 |
| 17.5 | 1.202 | 1.163 | 1.03 | 18432 |
| 28.0 | 0.981 | 1.381 | 0.71 | 29952 |
| 45.0 | 1.178 | 1.381 | 0.85 | 48384 |
| 66.5 | 1.277 | 1.381 | 0.92 | 50688 |


### Hide realism: distance to the nearest visible pixel (px)

| mask kind | missing frac (real) | hidden frac | d50 real / hide | d90 real / hide | max real / hide | distinct hides in 6 draws | flag |
|---|---|---|---|---|---|---|---|
| scan_lines | 0.50 | 0.07 | 1.0 / 1.0 | 2.0 / 2.0 | 4 / 4 | 6.0 |  |
| random_lines | 0.07 | 0.07 | 1.0 / 1.0 | 1.0 / 1.0 | 2 / 2 | 5.0 |  |
| lakes | 0.03 | 0.03 | 2.8 / 3.0 | 6.3 / 6.7 | 13 / 13 | 5.3 |  |
| blobs | 0.02 | 0.02 | 1.4 / 1.4 | 3.2 / 3.2 | 5 / 5 | 5.0 |  |
| dropped_pixels | 0.30 | 0.10 | 1.0 / 1.0 | 1.0 / 1.0 | 2 / 2 | 6.0 |  |
| cutoff | 0.30 | 0.30 | 39.0 / 39.0 | 70.0 / 70.0 | 77 / 77 | 1.0 |  |


![stem diagnostics](stem_diagnostics.png)


## Does local validation predict the server?

30 (dataset, mask kind) cells. Spearman rho: does the local number rank the cells like the server does?


| metric | local mean | server mean | local - server | Spearman rho |
|---|---|---|---|---|
| nrmse | 0.0612 | 0.0586 | +0.0026 | 0.99 |
| crps | 0.0338 | 0.0322 | +0.0016 | 0.98 |
| pearson | 0.7398 | 0.7479 | -0.0082 | 0.99 |
| coverage_90 | 0.8794 | 0.8807 | -0.0014 | 0.38 |
| calib_error | 0.0536 | 0.0446 | +0.0091 | 0.89 |
| unc_err_corr | 0.2187 | 0.2274 | -0.0087 | 0.93 |
