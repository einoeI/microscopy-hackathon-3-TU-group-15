
#### kalman: afm_height

| metric | gp | kalman | kalman - gp | 95% CI |
|---|---|---|---|---|
| nrmse | 0.0338 | 0.0331 | -0.0007 | [-0.0069, +0.0042] |
| crps | 0.0189 | 0.0179 | -0.0010 | [-0.0035, +0.0004] |
| pearson | 0.8798 | 0.8947 | +0.0148 | [-0.0023, +0.0466] |
| calib_error | 0.0707 | 0.1081 | +0.0374 ❌ | [+0.0184, +0.0548] |
| |cov90-0.9| | 0.0577 | 0.0867 | +0.0289 ❌ | [+0.0126, +0.0474] |
| unc_err_corr | 0.3271 | 0.3132 | -0.0139 | [-0.0606, +0.0298] |

per kind Δnrmse (kalman - gp): scan_lines +0.0006, random_lines -0.0003, lakes +0.0026, blobs +0.0012, dropped_pixels -0.0000, cutoff -0.0081

#### kalman: pfm_amplitude

| metric | gp | kalman | kalman - gp | 95% CI |
|---|---|---|---|---|
| nrmse | 0.0585 | 0.0598 | +0.0013 | [-0.0003, +0.0030] |
| crps | 0.0315 | 0.0325 | +0.0010 ❌ | [+0.0001, +0.0020] |
| pearson | 0.7655 | 0.7580 | -0.0075 | [-0.0240, +0.0066] |
| calib_error | 0.0680 | 0.0728 | +0.0048 | [-0.0100, +0.0189] |
| |cov90-0.9| | 0.0531 | 0.0555 | +0.0024 | [-0.0164, +0.0208] |
| unc_err_corr | 0.1787 | 0.1339 | -0.0448 ❌ | [-0.0713, -0.0196] |

per kind Δnrmse (kalman - gp): scan_lines +0.0007, random_lines +0.0020, lakes -0.0003, blobs -0.0020, dropped_pixels +0.0020, cutoff +0.0053

#### kalman: topography

| metric | gp | kalman | kalman - gp | 95% CI |
|---|---|---|---|---|
| nrmse | 0.0456 | 0.0482 | +0.0026 ❌ | [+0.0014, +0.0039] |
| crps | 0.0238 | 0.0255 | +0.0016 ❌ | [+0.0009, +0.0026] |
| pearson | 0.8208 | 0.8019 | -0.0189 ❌ | [-0.0392, -0.0050] |
| calib_error | 0.0479 | 0.0727 | +0.0248 ❌ | [+0.0151, +0.0348] |
| |cov90-0.9| | 0.0329 | 0.0552 | +0.0223 ❌ | [+0.0109, +0.0330] |
| unc_err_corr | 0.3214 | 0.3377 | +0.0163 ✅ | [+0.0024, +0.0302] |

per kind Δnrmse (kalman - gp): scan_lines +0.0032, random_lines +0.0015, lakes +0.0034, blobs +0.0024, dropped_pixels +0.0008, cutoff +0.0043

#### kalman: kpfm

| metric | gp | kalman | kalman - gp | 95% CI |
|---|---|---|---|---|
| nrmse | 0.0642 | 0.0618 | -0.0024 ✅ | [-0.0034, -0.0014] |
| crps | 0.0350 | 0.0340 | -0.0010 ✅ | [-0.0015, -0.0004] |
| pearson | 0.7553 | 0.7661 | +0.0108 ✅ | [+0.0024, +0.0193] |
| calib_error | 0.0271 | 0.0791 | +0.0520 ❌ | [+0.0406, +0.0635] |
| |cov90-0.9| | 0.0209 | 0.0679 | +0.0470 ❌ | [+0.0259, +0.0679] |
| unc_err_corr | 0.2147 | 0.2410 | +0.0263 ✅ | [+0.0214, +0.0312] |

per kind Δnrmse (kalman - gp): scan_lines -0.0047, random_lines -0.0014, lakes -0.0013, blobs -0.0009, dropped_pixels -0.0061, cutoff -0.0001

#### kalman: stem

| metric | gp | kalman | kalman - gp | 95% CI |
|---|---|---|---|---|
| nrmse | 0.1001 | 0.0971 | -0.0029 | [-0.0145, +0.0048] |
| crps | 0.0561 | 0.0546 | -0.0015 | [-0.0094, +0.0042] |
| pearson | 0.4758 | 0.4971 | +0.0212 | [-0.0057, +0.0628] |
| calib_error | 0.0314 | 0.0410 | +0.0096 | [-0.0058, +0.0244] |
| |cov90-0.9| | 0.0280 | 0.0304 | +0.0024 | [-0.0131, +0.0141] |
| unc_err_corr | 0.0495 | 0.0544 | +0.0048 | [-0.0270, +0.0445] |

per kind Δnrmse (kalman - gp): scan_lines +0.0008, random_lines +0.0001, lakes +0.0018, blobs +0.0002, dropped_pixels +0.0007, cutoff -0.0212

#### kalman: ALL

| metric | gp | kalman | kalman - gp | 95% CI |
|---|---|---|---|---|
| nrmse | 0.0560 | 0.0566 | +0.0005 | [-0.0016, +0.0024] |
| crps | 0.0303 | 0.0308 | +0.0005 | [-0.0010, +0.0016] |
| pearson | 0.7613 | 0.7587 | -0.0025 | [-0.0153, +0.0107] |
| calib_error | 0.0488 | 0.0765 | +0.0276 ❌ | [+0.0192, +0.0367] |
| |cov90-0.9| | 0.0343 | 0.0568 | +0.0225 ❌ | [+0.0138, +0.0313] |
| unc_err_corr | 0.2465 | 0.2464 | -0.0002 | [-0.0148, +0.0136] |

per kind Δnrmse (kalman - gp): scan_lines +0.0012, random_lines +0.0008, lakes +0.0019, blobs +0.0008, dropped_pixels +0.0005, cutoff -0.0021

chosen slow-axis length ly (rows, phi=exp(-1/ly)) per image: {"afm_height_0000": 128, "afm_height_0001": 64, "afm_height_0002": 8, "afm_height_0003": 64, "afm_height_0004": 32, "afm_height_0005": 128, "afm_height_0006": 128, "afm_height_0007": 32, "afm_height_0008": 4, "afm_height_0009": 64, "afm_height_0010": 128, "afm_height_0011": 8, "afm_height_0012": 128, "afm_height_0013": 4, "afm_height_0014": 64, "afm_height_0015": 4, "afm_height_0016": 128, "afm_height_0017": 128, "afm_height_0018": 128, "afm_height_0019": 64, "afm_height_0020": 64, "pfm_amplitude_0000": 32, "pfm_amplitude_0001": 8, "pfm_amplitude_0002": 64, "pfm_amplitude_0003": 4, "pfm_amplitude_0004": 8, "pfm_amplitude_0005": 64, "pfm_amplitude_0006": 8, "pfm_amplitude_0007": 16, "pfm_amplitude_0008": 8, "pfm_amplitude_0009": 32, "pfm_amplitude_0010": 16, "pfm_amplitude_0011": 8, "pfm_amplitude_0012": 16, "pfm_amplitude_0013": 4, "pfm_amplitude_0014": 4, "pfm_amplitude_0015": 32, "pfm_amplitude_0016": 4, "pfm_amplitude_0017": 16, "pfm_amplitude_0018": 8, "pfm_amplitude_0019": 64, "pfm_amplitude_0020": 8, "topography_0000": 1, "topography_0001": 8, "topography_0002": 8, "topography_0003": 32, "topography_0004": 16, "topography_0005": 16, "topography_0006": 32, "topography_0007": 4, "topography_0008": 16, "topography_0009": 16, "topography_0010": 8, "topography_0011": 128, "topography_0012": 16, "topography_0013": 8, "topography_0014": 16, "topography_0015": 8, "topography_0016": 16, "topography_0017": 2, "topography_0018": 8, "topography_0019": 2, "topography_0020": 16, "topography_0021": 16, "topography_0022": 32, "topography_0023": 16, "topography_0024": 4, "topography_0025": 8, "topography_0026": 8, "topography_0027": 8, "topography_0028": 32, "topography_0029": 8, "topography_0030": 32, "topography_0031": 16, "topography_0032": 32, "topography_0033": 16, "topography_0034": 32, "topography_0035": 16, "topography_0036": 4, "topography_0037": 8, "topography_0038": 2, "topography_0039": 16, "topography_0040": 2, "topography_0041": 4, "topography_0042": 16, "topography_0043": 32, "topography_0044": 8, "topography_0045": 8, "topography_0046": 32, "topography_0047": 16, "topography_0048": 8, "topography_0049": 16, "topography_0050": 16, "kpfm_0000": 4, "kpfm_0001": 8, "kpfm_0002": 8, "kpfm_0003": 8, "kpfm_0004": 8, "kpfm_0005": 8, "kpfm_0006": 8, "kpfm_0007": 16, "kpfm_0008": 8, "kpfm_0009": 8, "stem_0000": 1, "stem_0001": 32, "stem_0002": 1, "stem_0003": 1, "stem_0004": 128, "stem_0005": 16, "stem_0006": 8, "stem_0007": 32, "stem_0008": 16, "stem_0009": 1, "stem_0010": 1, "stem_0011": 16, "stem_0012": 128, "stem_0013": 8, "stem_0014": 128, "stem_0015": 1, "stem_0016": 8, "stem_0017": 128, "stem_0018": 1}