E43 / Phase 6 — cutoff realisations on 26 synthetic 77-row holdout bands (13 non-lockbox cutoff images × 2 orientations). 64 realisations per method; mean = Kalman mean fill (plug-in).

### Metrology of the band

| quantity | method | rel. error of estimate | ensemble / truth (median) | raw 5–95 % coverage | conformal 90 % coverage | conformal rel. width |
|---|---|---|---|---|---|---|
| Rq | mean fill | 0.74 | 0.26 | – | – | – |
| Rq | ffbs | 0.05 | 0.99 | 0.65 | 0.92 | 2.19 |
| Rq | quilt | 0.22 | 0.98 | 0.31 | 0.92 | 1.49 |
| Rdq | mean fill | 0.85 | 0.15 | – | – | – |
| Rdq | ffbs | 0.47 | 1.47 | 0.04 | 0.92 | 1.71 |
| Rdq | quilt | 0.07 | 0.95 | 0.31 | 0.92 | 0.81 |
| p95-p5 | mean fill | 0.79 | 0.21 | – | – | – |
| p95-p5 | ffbs | 0.06 | 1.02 | 0.46 | 0.92 | 1.73 |
| p95-p5 | quilt | 0.19 | 1.01 | 0.27 | 0.96 | 1.66 |

### Realism of the band (median over cases; lower is better except seam ratio → truth value)

| method | log-PSD dist. to truth band (dB) | log-PSD dist. to context (dB) | Wasserstein / context std | seam ratio |
|---|---|---|---|---|
| mean | 41.9 | 41.8 | 0.658 | 0.20 |
| ffbs | 5.6 | 5.6 | 0.210 | 3.34 |
| quilt | 2.2 | 2.2 | 0.340 | 0.80 |
| truth band (reference) | 0 | – | 0 | 1.00 |

### Per dataset: log-PSD distance to truth (dB) mean / ffbs / quilt; Rdq ensemble/truth ffbs / quilt

- afm_height (4 cases): 24.6 / 11.9 / 2.7; Rdq 2.55 / 0.99
- kpfm (2 cases): 56.3 / 3.2 / 1.2; Rdq 1.28 / 0.95
- pfm_amplitude (4 cases): 25.4 / 3.3 / 4.8; Rdq 1.32 / 0.74
- stem (4 cases): 49.7 / 6.7 / 3.4; Rdq 1.36 / 0.85
- topography (12 cases): 41.9 / 7.9 / 2.0; Rdq 1.52 / 0.97