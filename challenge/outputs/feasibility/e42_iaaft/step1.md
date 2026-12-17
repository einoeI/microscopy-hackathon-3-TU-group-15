### Step 1 — spectral identifiability screen (intact rows of each dataset's non-lockbox cutoff image)

| dataset | image | intact block | PNR literal (max non-DC / HF floor) | top-1 % energy share | bins flagged by literal floor+3MAD rule | prominent peaks (P > 14.4× local 9×9 median) | max prominence | masked vs unmasked deconv PSD, radial RMS dB (scan_lines / lakes) | peaks only in deconv (leakage) |
|---|---|---|---|---|---|---|---|---|---|
| kpfm | kpfm_0005 | 179×256 | 7.7e+04 | 0.82 | 9730 | 6 | 19 | 4.6 / 0.1 | 4566 / 274 |
| stem | stem_0011 | 179×256 | 5.1e+05 | 0.98 | 4726 | 128 | 58 | 4.7 / 0.6 | 7424 / 282 |
| afm_height | afm_height_0005 | 179×256 | 3.3e+08 | 1.00 | 12839 | 609 | 3680 | 2.8 / 1.4 | 7368 / 176 |
| pfm_amplitude | pfm_amplitude_0005 | 179×256 | 1.6e+06 | 0.93 | 11679 | 200 | 530 | 4.7 / 1.1 | 9144 / 1789 |
| topography | topography_0005 | 179×256 | 1.7e+06 | 0.95 | 12404 | 26 | 23 | 9.5 / 2.4 | 9802 / 2850 |