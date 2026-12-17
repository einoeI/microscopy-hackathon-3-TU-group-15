# Validation report `smoke`

datasets: kpfm · draws per image: 2 · calibration: scale · methods: gp, interp, mean, gp_leaky

All local metrics are on hidden visible pixels, normalised units, averaged per image, then per mask kind, then over kinds (like the server). **LOO** = std calibration fitted on the other images of the dataset (honest); **in-sample** = fitted on the same images (what gp_inpaint.py reports). 95 % intervals: bootstrap over images.


## kpfm (10 images)

### Methods, OVERALL (LOO-calibrated, 95 % interval)

| method | nrmse | crps | pearson | calib_error | coverage_90 | unc_err_corr |
|---|---|---|---|---|---|---|
| gp | 0.0641 [0.0596, 0.0686] | 0.0350 [0.0324, 0.0376] | 0.7555 [0.7288, 0.7822] | 0.0255 [0.0218, 0.0291] | 0.8913 [0.8790, 0.9035] | 0.2223 [0.1931, 0.2516] |
| interp | 0.0760 [0.0716, 0.0804] | 0.0420 [0.0396, 0.0446] | 0.7136 [0.6857, 0.7414] | 0.0585 [0.0555, 0.0615] | 0.8948 [0.8669, 0.9227] | 0.1844 [0.1571, 0.2118] |
| mean | 0.1244 [0.1153, 0.1334] | 0.0686 [0.0643, 0.0728] | -0.0000 [-0.0000, 0.0000] | 0.0339 [0.0307, 0.0370] | 0.8864 [0.8711, 0.9021] | -0.0000 [-0.0000, 0.0000] |
| gp_leaky | 0.0642 [0.0596, 0.0687] | 0.0350 [0.0324, 0.0376] | 0.7553 [0.7284, 0.7822] | 0.0271 [0.0231, 0.0310] | 0.8933 [0.8815, 0.9050] | 0.2147 [0.1871, 0.2423] |


### Calibration optimism: raw vs in-sample vs LOO

| method | std | crps | calib_error | coverage_90 |
|---|---|---|---|---|
| gp | raw | 0.0349 | 0.0295 | 0.8772 |
| gp | insample | 0.0349 | 0.0190 | 0.8916 |
| gp | loo | 0.0350 | 0.0255 | 0.8913 |
| interp | raw | 0.0420 | 0.0548 | 0.9135 |
| interp | insample | 0.0417 | 0.0268 | 0.8828 |
| interp | loo | 0.0420 | 0.0585 | 0.8948 |
| mean | raw | 0.0686 | 0.0244 | 0.9099 |
| mean | insample | 0.0684 | 0.0193 | 0.8911 |
| mean | loo | 0.0686 | 0.0339 | 0.8864 |
| gp_leaky | raw | 0.0350 | 0.0306 | 0.8790 |
| gp_leaky | insample | 0.0350 | 0.0183 | 0.8932 |
| gp_leaky | loo | 0.0350 | 0.0271 | 0.8933 |


### GP per mask kind (LOO) vs server (`gp_v1`)

local / server

| mask kind | n | nrmse | crps | coverage_90 | unc_err_corr |
|---|---|---|---|---|---|
| scan_lines | 2 | 0.0580 / 0.0553 | 0.0327 / 0.0305 | 0.8856 / 0.8852 | 0.2221 / 0.2444 |
| random_lines | 2 | 0.0295 / 0.0283 | 0.0164 / 0.0156 | 0.8925 / 0.8981 | 0.1319 / 0.2695 |
| lakes | 2 | 0.0881 / 0.0916 | 0.0448 / 0.0467 | 0.8826 / 0.8667 | 0.4276 / 0.4775 |
| blobs | 2 | 0.0433 / 0.0457 | 0.0239 / 0.0252 | 0.8967 / 0.8830 | 0.2503 / 0.2592 |
| dropped_pixels | 1 | 0.0381 / 0.0381 | 0.0213 / 0.0214 | 0.8949 / 0.8988 | 0.1622 / 0.0955 |
| cutoff | 1 | 0.1274 / 0.1303 | 0.0706 / 0.0719 | 0.8953 / 0.8905 | 0.1395 / 0.1795 |


**Leak check** (hyperparameters fitted with the hidden pixels visible, as in gp_inpaint.py), OVERALL LOO: nrmse 0.0642 vs strict 0.0641, crps 0.0350 vs strict 0.0350, coverage_90 0.8933 vs strict 0.8913


### GP error and std vs distance to data (LOO)

| distance (px) | RMSE | RMS std | ratio | pixels |
|---|---|---|---|---|
| 1.0 | 0.337 | 0.342 | 0.99 | 47628 |
| 2.0 | 0.514 | 0.667 | 0.77 | 9591 |
| 3.0 | 0.488 | 0.578 | 0.84 | 4320 |
| 4.0 | 0.632 | 0.675 | 0.94 | 3385 |
| 7.0 | 0.770 | 0.837 | 0.92 | 2947 |
| 11.0 | 0.952 | 0.892 | 1.07 | 3799 |
| 17.0 | 1.076 | 0.940 | 1.15 | 4654 |
| 28.0 | 0.936 | 1.004 | 0.93 | 6656 |
| 45.0 | 1.055 | 1.004 | 1.05 | 10752 |
| 66.5 | 1.003 | 1.004 | 1.00 | 11264 |


### Hide realism: distance to the nearest visible pixel (px)

| mask kind | missing frac (real) | hidden frac | d50 real / hide | d90 real / hide | max real / hide | distinct hides in 6 draws | flag |
|---|---|---|---|---|---|---|---|
| scan_lines | 0.50 | 0.07 | 1.0 / 1.0 | 2.0 / 2.0 | 5 / 4 | 6.0 |  |
| random_lines | 0.08 | 0.07 | 1.0 / 1.0 | 1.0 / 1.0 | 2 / 3 | 5.0 |  |
| lakes | 0.03 | 0.03 | 4.0 / 4.0 | 11.2 / 11.4 | 20 / 20 | 4.5 |  |
| blobs | 0.02 | 0.02 | 1.4 / 1.4 | 3.2 / 3.2 | 5 / 5 | 3.5 |  |
| dropped_pixels | 0.30 | 0.10 | 1.0 / 1.0 | 1.0 / 1.0 | 2 / 2 | 6.0 |  |
| cutoff | 0.30 | 0.30 | 39.0 / 39.0 | 70.0 / 70.0 | 77 / 77 | 1.0 |  |


![kpfm diagnostics](kpfm_diagnostics.png)


## Does local validation predict the server?

6 (dataset, mask kind) cells. Spearman rho: does the local number rank the cells like the server does?


| metric | local mean | server mean | local - server | Spearman rho |
|---|---|---|---|---|
| nrmse | 0.0641 | 0.0649 | -0.0008 | 1.00 |
| crps | 0.0350 | 0.0352 | -0.0002 | 1.00 |
| pearson | 0.7555 | 0.7693 | -0.0138 | 1.00 |
| coverage_90 | 0.8913 | 0.8870 | +0.0042 | 0.26 |
| calib_error | 0.0255 | 0.0145 | +0.0110 | 0.60 |
| unc_err_corr | 0.2223 | 0.2543 | -0.0320 | 0.37 |
