Pseudo-cutoffs on all images (context rows 0-101, target 102-178). 'deep' = depth > 20 rows.
skill_deep = 1 - MSE(fill) / MSE(context mean): > 0 means the fill beats a flat mean deep in the band.

| dataset | n | median Pearson near (≤20) | median Pearson deep | median skill deep | images with skill deep > 0.1 | median acf_far | median periodic | median trend |
|---|---|---|---|---|---|---|---|---|
| afm_height | 21 | 0.90 | 0.65 | +0.232 | 67% | 0.21 | 0.64 | 0.25 |
| kpfm | 10 | 0.42 | 0.00 | +0.000 | 0% | 0.12 | 0.59 | 0.08 |
| pfm_amplitude | 21 | 0.51 | 0.07 | +0.001 | 5% | 0.12 | 0.42 | 0.13 |
| stem | 19 | 0.20 | -0.00 | +0.001 | 37% | 0.06 | 0.17 | 0.05 |
| topography | 51 | 0.49 | 0.02 | +0.000 | 0% | 0.16 | 0.66 | 0.16 |
| ALL | 122 | 0.52 | 0.05 | +0.001 | 18% | 0.14 | 0.58 | 0.14 |

Spearman correlation of each predictability measure (context only) with the realised deep-band skill / Pearson:
- acf_far: vs skill_deep rho = +0.16 (p = 7.1e-02), vs pearson_deep rho = +0.24 (p = 6.9e-03)
- periodic: vs skill_deep rho = +0.03 (p = 7.0e-01), vs pearson_deep rho = +0.11 (p = 2.5e-01)
- trend: vs skill_deep rho = +0.30 (p = 8.1e-04), vs pearson_deep rho = +0.37 (p = 2.5e-05)