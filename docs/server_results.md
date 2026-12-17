# Ergebnisse vom Bewertungsserver

Stand 17.12.2026, 15:45 Uhr (Wien). Alle uns bekannten offiziellen Bewertungen auf den 122 Originalbildern, als Mittel über die fünf Datensätze. Jeder Datensatz zählt gleich. Einzelwerte je Datensatz und, soweit gespeichert, je Maskenart stehen in [server_results.csv](server_results.csv). Die Tabelle enthält nur Kennzahlen, keine Messwerte, Vorhersagen oder Fehlerkarten.

**Regionweight hat das genaueste Bild, Jans Fusion v3.1 die beste Unsicherheit.** Beim Kalibrierfehler liegen alle Verfahren mit der Kalibrierung `distance` weit hinter Jans Kalibrierung im Bild selbst.

| Verfahren | Von | NRMSE ↓ | CRPS ↓ | SSIM ↑ | Kalibrierfehler ↓ | Abdeckung 90 % | Korrelation σ/Fehler ↑ |
|---|---|---:|---:|---:|---:|---:|---:|
| Regionweight #76 | Tobias | 0,0541 | 0,0315 | 0,7159 | 0,1335 | 91,6 % | 0,167 |
| Regionprobe #93 | Tobias | 0,0544 | 0,0316 | 0,7155 | 0,1333 | 91,6 % | 0,170 |
| Strongweight #61 | Tobias | 0,0547 | 0,0318 | 0,7114 | 0,1324 | 91,6 % | 0,159 |
| GP-Kalman-Fusion v3.1 | Jan | 0,0548 | 0,0299 | 0,7112 | 0,0294 | 88,5 % | 0,292 |
| Fusion v1 | Jan | 0,0551 | 0,0302 | 0,7102 | 0,0327 | 88,5 % | 0,271 |
| Fusion, Versuch e19 | Jan | 0,0551 | 0,0302 | 0,7102 | 0,0357 | 88,6 % | 0,271 |
| Fusion, Versuch e25 | Jan | 0,0551 | 0,0302 | 0,7102 | 0,0311 | 88,4 % | 0,271 |
| Fusion, Versuch e27 | Jan | 0,0551 | 0,0302 | 0,7102 | 0,0309 | 88,4 % | 0,269 |
| Fusion v3 | Jan | 0,0551 | 0,0302 | 0,7102 | 0,0292 | 88,7 % | 0,292 |
| Gaußprozess v1 | Jan | 0,0586 | 0,0322 | 0,6948 | 0,0446 | 88,1 % | 0,227 |
| Gaußprozess, e01 | Jan | 0,0586 | 0,0320 | 0,6948 | 0,0310 | 88,4 % | 0,227 |
| Gaußprozess, e02 | Jan | 0,0586 | 0,0322 | 0,6948 | 0,0467 | 88,9 % | 0,227 |
| Gaußprozess, selfcal2 | Jan | 0,0586 | 0,0320 | 0,6948 | 0,0319 | 88,4 % | 0,227 |
| Harmonic #16 | Leonie | 0,0589 | 0,0341 | 0,6922 | 0,1273 | 91,4 % | 0,158 |
| U-Net e08 | Jan | 0,0605 | 0,0349 | 0,6949 | 0,0803 | 91,1 % | 0,332 |

## Nach Datensatz

| NRMSE / CRPS | AFM-Höhe | PFM-Amplitude | Topografie | KPFM | STEM |
|---|---:|---:|---:|---:|---:|
| Regionweight #76 | 0,0281 / 0,0164 | 0,0561 / 0,0336 | 0,0432 / 0,0240 | 0,0608 / 0,0334 | 0,0824 / 0,0502 |
| Regionprobe #93 | 0,0280 / 0,0163 | 0,0561 / 0,0336 | 0,0434 / 0,0241 | 0,0609 / 0,0334 | 0,0836 / 0,0504 |
| Strongweight #61 | 0,0287 / 0,0166 | 0,0566 / 0,0338 | 0,0439 / 0,0246 | 0,0617 / 0,0339 | 0,0826 / 0,0502 |
| GP-Kalman-Fusion v3.1 | 0,0275 / 0,0148 | 0,0573 / 0,0306 | 0,0413 / 0,0219 | 0,0625 / 0,0339 | 0,0854 / 0,0481 |
| Harmonic #16 | 0,0314 / 0,0178 | 0,0597 / 0,0356 | 0,0486 / 0,0274 | 0,0647 / 0,0356 | 0,0901 / 0,0541 |

## Noch nicht offiziell gemessen

DLBlend (#117), LaMa (#49), Residual-U-Net (#43), Diffusion (#23), Regionprobe mit dem Bildfaktor aus #106 oder mit AR und RTS, holeweight (#79), gmrfpair (#87), fixedweight (#39) und alle weiteren Einzelverfahren. Uns liegt dafür kein Nachweis vor. Lokale Ergebnisse auf 3.660 Testfällen stehen in [ensembles.md](ensembles.md) und [finalists.md](finalists.md).

## So sind die Werte entstanden

- **Harmonic, Strongweight, Regionweight und Regionprobe:** je Paket eine Bewertung pro Datensatz am 17.12. zwischen 02:46 und 05:39 Uhr. Die Bewertungen liefen vor dem vollständigen Kandidatenfeld ([#102](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/102#issuecomment-7802475258)). Kein Paket wurde danach geändert. Beim Entwurf von Regionprobe waren frühere Werte schon bekannt.
- **Jans Verfahren:** aus den Protokollen auf `notrain/gp_kalman_fusion`. Einstellungen wurden dort auch anhand früherer Serverwerte gewählt. Die Werte können deshalb zu günstig sein und sind keine unabhängige Prüfung. Die Batch-Fassung von v3.1 erreicht dieselben gerundeten Werte. Weitere Einzelversuche (e32, e36, v2) sind hier nicht aufgeführt.
- **Auswahl:** Laut [AGENTS.md](../AGENTS.md) dürfen die Werte der Wahl unter fertigen Verfahren dienen, nicht der Nachoptimierung. Zur Schlussbewertung siehe [#36](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/36).
