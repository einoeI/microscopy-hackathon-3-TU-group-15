# Decisions

| time | exp | round | variant | decision | primary | Δ (oriented) | 95% CI | p (Holm) | note |
|---|---|---|---|---|---|---|---|---|---|
| 2026-12-17 04:28 | C1 | 0 | lam0.5 | **ADOPT** | calib_error | -0.01668 | [-0.01721, -0.01561] | 0.006 |  |
| 2026-12-17 04:29 | C2 | 0 | dist_weights | **ADOPT** | cov90_dev | -0.00841 | [-0.00894, -0.00797] | 0.004 |  |
| 2026-12-17 04:29 | C3 | 0 | tau0.25 | **ADOPT** | unc_err_corr | -0.01743 | [-0.01844, -0.01703] | 0.006 |  |
| 2026-12-17 04:29 | C7 | 0 | col_shrunk | **ADOPT_GATED** | nrmse | -0.03178 | [-0.03196, -0.03158] | 0.002 | datasets: afm_height |
| 2026-12-17 04:29 | C7b | 0 | col_shrunk | **REJECT** | nrmse | +0.00000 | [+0.00000, +0.00000] | 1.000 |  |
| 2026-12-17 04:29 | C8 | 0 | shrink1 | **REJECT** | calib_error | -0.00135 | [-0.00540, +0.00176] | 1.000 |  |
| 2026-12-17 04:29 | C9c | 0 | - | **SKIP** | nrmse | | | | pre-check {'rel_gain': 0.0015, 'err_corr': 0.9} -> fail |
| 2026-12-17 04:30 | C4q | 0 | quilt_pool | **REJECT** | crps | +0.00000 | [+0.00000, +0.00000] | 1.000 |  |
