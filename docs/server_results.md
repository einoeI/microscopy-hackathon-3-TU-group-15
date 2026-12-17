# Ergebnisse vom Bewertungsserver

Stand 17.12.2026. Für 16 Varianten liegen Ergebnisse auf allen 122 Originalbildern vor. Jeder der fünf Datensätze trägt gleich viel zum Mittelwert bei. Zwei zusätzliche Protokolle enthalten ausschließlich STEM-Werte. Eines davon ist auch in Fusion v3 enthalten.

**Regionweight hat die niedrigste NRMSE, Jans Fusion v3.1 den niedrigsten CRPS.** Die Fusion v3 erreicht den niedrigsten Kalibrierfehler. Bei der Korrelation zwischen Unsicherheit und Fehler liegt Jans U-Net e08 vorne. Diese Übersicht dokumentiert frühere Messungen. Für die Entwicklung und Vorauswahl gelten die [lokalen Vergleiche](ensembles.md).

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
| Fusion, Versuch e36 | Jan | 0,0551 | 0,0302 | 0,7102 | 0,0302 | 88,6 % | 0,290 |
| Gaußprozess v1 | Jan | 0,0586 | 0,0322 | 0,6948 | 0,0446 | 88,1 % | 0,227 |
| Gaußprozess, e01 | Jan | 0,0586 | 0,0320 | 0,6948 | 0,0310 | 88,4 % | 0,227 |
| Gaußprozess, e02 | Jan | 0,0586 | 0,0322 | 0,6948 | 0,0467 | 88,9 % | 0,227 |
| Gaußprozess, selfcal2 | Jan | 0,0586 | 0,0320 | 0,6948 | 0,0319 | 88,4 % | 0,227 |
| Harmonic #16 | Leonie | 0,0589 | 0,0341 | 0,6922 | 0,1273 | 91,4 % | 0,158 |
| U-Net e08 | Jan | 0,0605 | 0,0349 | 0,6949 | 0,0803 | 91,1 % | 0,332 |

## Fünf Verfahren nach Datensatz

| NRMSE / CRPS | AFM-Höhe | PFM-Amplitude | Topografie | KPFM | STEM |
|---|---:|---:|---:|---:|---:|
| Regionweight #76 | 0,0281 / 0,0164 | 0,0561 / 0,0336 | 0,0432 / 0,0240 | 0,0608 / 0,0334 | 0,0824 / 0,0502 |
| Regionprobe #93 | 0,0280 / 0,0163 | 0,0561 / 0,0336 | 0,0434 / 0,0241 | 0,0609 / 0,0334 | 0,0836 / 0,0504 |
| Strongweight #61 | 0,0287 / 0,0166 | 0,0566 / 0,0338 | 0,0439 / 0,0246 | 0,0617 / 0,0339 | 0,0826 / 0,0502 |
| GP-Kalman-Fusion v3.1 | 0,0275 / 0,0148 | 0,0573 / 0,0306 | 0,0413 / 0,0219 | 0,0625 / 0,0339 | 0,0854 / 0,0481 |
| Harmonic #16 | 0,0314 / 0,0178 | 0,0597 / 0,0356 | 0,0486 / 0,0274 | 0,0647 / 0,0356 | 0,0901 / 0,0541 |

## Nur auf STEM gemessen

Diese zwei Protokolle umfassen je 19 Bilder. Ihre Kennzahlen lassen sich mit der STEM-Spalte vergleichen. Nur e32 ist zugleich der STEM-Anteil einer vollständigen Variante, nämlich Fusion v3.

| Verfahren | Von | NRMSE ↓ | CRPS ↓ | SSIM ↑ | Kalibrierfehler ↓ | Abdeckung 90 % | Korrelation σ/Fehler ↑ |
|---|---|---:|---:|---:|---:|---:|---:|
| Fusion, e32 | Jan | 0,0870 | 0,0496 | 0,6590 | 0,0175 | 90,3 % | 0,074 |
| Fusion, e32 + e36 | Jan | 0,0870 | 0,0496 | 0,6590 | 0,0181 | 90,3 % | 0,074 |

## Quellen und Zählweise

Die [CSV mit neun Kennzahlen und Bildanzahl](server_results.csv) enthält die gespeicherten Werte je Datensatz und, soweit vorhanden, je Maskenart. Die Zeile `alle` übernimmt den Datensatzwert direkt vom Server. Dort zählen die sechs Maskenarten gleich, unabhängig von ihrer Bildanzahl. Die CSV enthält ausschließlich aggregierte Kennzahlen und Bezeichnungen.

- Für Harmonic, Strongweight, Regionweight und Regionprobe belegen die lokalen Protokolle je fünf abgeschlossene Bewertungen am 17.12. zwischen 02:46 und 05:39 Uhr. Diese Bewertungen fanden [vor dem vollständigen Kandidatenfeld](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/102#issuecomment-7802475258) statt. Beim Entwurf von Regionprobe waren frühere Werte bereits bekannt.
- Jans Ergebnisse stammen aus den gespeicherten Antworten und Versuchsprotokollen auf `notrain/gp_kalman_fusion` (Stand `f2d342b`). Frühere Serverwerte beeinflussten die Wahl einzelner Einstellungen. Die Zahlen sind deshalb nur eingeschränkt mit einer unabhängigen Schlussbewertung vergleichbar.
- **e25 entspricht Fusion v2.** Die CSV führt die gesonderten STEM-Protokolle zu v2 und v3.1 sowie die Batch-Ausführung von v3.1 zusätzlich auf. Diese Protokolle zählen in der Übersicht nicht als weitere Varianten. Für e36 liegen alle fünf Datensätze vor.
- **Fusion v3 kombiniert vorhandene Ergebnisse.** Für AFM, PFM, Topografie und KPFM sind alle Kennzahlen von e36, Fusion v3 und v3.1 identisch. Für STEM übernimmt v3 die Ergebnisse von e32. Der Unterschied zwischen v3 und v3.1 stammt allein aus STEM. Die Zahl der Varianten lässt daher keinen Rückschluss auf die Zahl unabhängiger Messungen zu.
- Für DLBlend, Philipps LaMa, Residual-U-Net und Diffusion sowie Regionprobe mit Bildfaktor oder mit AR und RTS liegt uns bisher kein Serverbeleg vor. Jans U-Net e08 ist ein anderes Modell. Weitere lokale Ergebnisse stehen in [Finalisten](finalists.md).

Über die Schlussbewertung entscheidet das Team in [#36](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/36). Die Übersicht löst keine neue Bewertung aus.
