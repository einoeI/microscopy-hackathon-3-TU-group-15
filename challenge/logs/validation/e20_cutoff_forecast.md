| arm (18 cutoff images, raw std) | NRMSE | CRPS | Cov90 | ΔNRMSE vs fuse(gp,kalman) [95% CI] |
|---|---|---|---|---|
| gp | 0.1467 | 0.0812 | 0.892 | +0.0048 [-0.0028, +0.0153] |
| kalman(lik ly) | 0.1446 | 0.0799 | 0.885 | +0.0027 [-0.0011, +0.0068] |
| kalman_fc | 0.1424 | 0.0776 | 0.869 | +0.0005 [-0.0071, +0.0083] |
| fuse(gp,kalman) | 0.1419 | 0.0797 | 0.770 | +0.0000 [+0.0000, +0.0000] |
| fuse(gp,kalman_fc) | 0.1396 | 0.0772 | 0.782 | -0.0022 [-0.0084, +0.0032] |
| fixed flat16 | 0.1503 | 0.0846 | 0.893 | +0.0085 [+0.0001, +0.0209] |
| fixed flat128 | 0.1582 | 0.0899 | 0.716 | +0.0164 [+0.0060, +0.0257] |
| fixed flat1024 | 0.1702 | 0.1075 | 0.418 | +0.0283 [+0.0133, +0.0418] |
| fixed col16 | 0.1627 | 0.0906 | 0.872 | +0.0208 [+0.0095, +0.0381] |
| fixed col128 | 0.1641 | 0.0932 | 0.704 | +0.0222 [+0.0099, +0.0347] |
| fixed col1024 | 0.1712 | 0.1082 | 0.418 | +0.0293 [+0.0141, +0.0433] |

chosen (ly, target): {"afm_height_0005": [64, "flat"], "afm_height_0011": [16, "flat"], "afm_height_0017": [256, "flat"], "pfm_amplitude_0005": [32, "flat"], "pfm_amplitude_0011": [4, "flat"], "pfm_amplitude_0017": [16, "flat"], "topography_0005": [4, "flat"], "topography_0011": [256, "flat"], "topography_0017": [32, "flat"], "topography_0023": [8, "flat"], "topography_0029": [8, "flat"], "topography_0035": [8, "flat"], "topography_0041": [2, "flat"], "topography_0047": [8, "flat"], "kpfm_0005": [8, "col"], "stem_0005": [4, "flat"], "stem_0011": [256, "flat"], "stem_0017": [1024, "col"]}