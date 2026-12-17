Pseudo-cutoffs, 122 images; per-image α fitted on inner blocks of rows 0-101 only; depth shape pooled over the OTHER images of the dataset. Server-style aggregation. Δ vs 'fuse × per-image α (inner blocks)' with 95 % bootstrap CI (Cov90: Δ|cov−0.9|).

| variant | NRMSE | CRPS | Pearson | CalErr | Cov90 | UncErr r | ΔCRPS [CI] | ΔCalErr [CI] |
|---|---|---|---|---|---|---|---|---|
| fuse raw | 0.1168 | 0.0650 | 0.310 | 0.1068 | 0.799 | 0.191 | +0.0006 [+0.0002, +0.0010] | +0.0533 [+0.0383, +0.0678] |
| fuse × per-image α (inner blocks) | 0.1168 | 0.0644 | 0.310 | 0.0535 | 0.881 | 0.191 | +0.0000 [+0.0000, +0.0000] | +0.0000 [+0.0000, +0.0000] |
| fuse × per-image α × pooled depth shape | 0.1168 | 0.0644 | 0.310 | 0.0542 | 0.880 | 0.198 | -0.0000 [-0.0000, +0.0000] | +0.0007 [-0.0001, +0.0012] |
| fade raw | 0.1214 | 0.0674 | 0.269 | 0.0526 | 0.900 | 0.176 | +0.0030 [+0.0021, +0.0041] | -0.0009 [-0.0084, +0.0065] |
| fade × per-image α (inner blocks) | 0.1214 | 0.0676 | 0.269 | 0.0584 | 0.877 | 0.176 | +0.0032 [+0.0021, +0.0044] | +0.0048 [-0.0007, +0.0099] |
| fade × per-image α × pooled depth shape | 0.1214 | 0.0676 | 0.269 | 0.0587 | 0.876 | 0.177 | +0.0032 [+0.0022, +0.0044] | +0.0052 [+0.0000, +0.0097] |

Cov90 by depth bin (all images pooled):

| variant | 1-5 | 6-10 | 11-20 | 21-40 | 41-77 |
|---|---|---|---|---|---|
| fuse raw | 0.837 | 0.795 | 0.769 | 0.794 | 0.787 |
| fuse × per-image α (inner blocks) | 0.909 | 0.876 | 0.858 | 0.882 | 0.876 |
| fuse × per-image α × pooled depth shape | 0.872 | 0.870 | 0.876 | 0.879 | 0.877 |
| fade raw | 0.956 | 0.918 | 0.898 | 0.894 | 0.887 |
| fade × per-image α (inner blocks) | 0.944 | 0.897 | 0.879 | 0.868 | 0.864 |
| fade × per-image α × pooled depth shape | 0.866 | 0.875 | 0.877 | 0.876 | 0.873 |