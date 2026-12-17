# Wann lohnt sich räumliche Kalibrierung? · #29

**`distance` erzielt unter 16 Pixeln Abstand in jeder Abstandsklasse für alle drei Verfahren den niedrigsten CRPS, bei den 95 STEM-Scanabbrüchen führt im Mittel `constant`.**

Bei STEM-Scanabbrüchen gewinnt `distance` in Fold 0 und 3 und verliert in Fold 2 und 4. Ohne Fold 4 bleibt `constant` bei allen drei Verfahren knapp vorn (strongweight 0,096030 gegenüber 0,096507). Fold 4 bestimmt also vor allem die Größe des Abstands. Die Aussage über die Abstandsklassen gilt im Mittel der Zellen und nicht für jeden Kanal einzeln.

Bei bitgleichen Mittelwerten in allen 3.660 Fällen gilt **ΔNRMSE = 0**. Die Maskenart allein bringt 85–91 % des Gewinns im normierten Gauß-CRPS, gemessen als (C − M) / (C − D).

Die [Kalibrierung](../trustfill/calibration.py) schätzt die relative Streuung je Kanal (**C**, `constant`), zusätzlich je Maskenart (**M**, `mask`) oder je Kanal, Maske und euklidischem Abstand zur nächsten Messung (**D**, `distance`).

| Mittelwert | NRMSE | CRPS C | CRPS M | CRPS D | D ggü. C | Anteil durch M |
|---|---:|---:|---:|---:|---:|---:|
| axes | 0,066813 | 0,043166 | 0,040647 | 0,040400 | −6,41 % | 91,1 % |
| harmonic | 0,060021 | 0,037980 | 0,036117 | 0,035791 | −5,76 % | 85,1 % |
| strongweight | 0,056302 | 0,036240 | 0,033999 | 0,033620 | −7,23 % | 85,5 % |

Ohne STEM verbessert D den CRPS gegenüber C um 8,87 % (axes), 8,31 % (harmonic) und 9,96 % (strongweight). Bei zufälligen Pixellücken reicht M. Bei Scanabbrüchen mit axes gewinnt C. [patch_smooth](finalists_tables.md#kalibrierung) mit C erreicht 0,062635 NRMSE und 0,040655 CRPS.

## Wo die 90-%-Intervalle versagen

Ab 32 Pixeln Abstand bleiben nur Scanabbrüche (488 Fälle). [Zwischenstand](midterm.md) und [Finalistenvergleich](finalists.md) grenzen stattdessen ab Zeile 33 ab (484 Fälle, 67,45 % auf 84,35 %). Bei strongweight verbessert D die Abdeckung von 67,61 % auf 84,51 %, verschlechtert aber den CRPS. Hier führt M bei harmonic und strongweight, C bei axes. [Globale Abdeckung](https://www.mdpi.com/1424-8220/22/15/5540) kann lokale Abweichungen verdecken. Den kleinsten Kalibrierfehler erreicht insgesamt jeweils M.

Die [vorab festgelegten Grenzen](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/29#issuecomment-7793353327) sind ≤ 80 % Abdeckung für zu sicher und ≥ 99 % für zu unsicher. Gezählt sind je 3.660 Fälle einschließlich Wiederholungen.

| Mittelwert | Zu sicher C / M / D | Zu unsicher C / M / D | Zu sicher D | Zu unsicher D |
|---|---:|---:|---:|---:|
| axes | 633 / 654 / 655 | 1.748 / 908 / 927 | 17,9 % | 25,3 % |
| harmonic | 622 / 704 / 733 | 1.725 / 1.013 / 989 | 20,0 % | 27,0 % |
| strongweight | 635 / 715 / 750 | 1.840 / 1.177 / 1.179 | 20,5 % | 32,2 % |

Für die lokalen Bilder gelten strongweight mit D, kein STEM, mindestens 1.024 Prüfwerte und räumlich variierendes σ. Je Richtung entscheidet die Nähe zur medianen Abdeckung der geeigneten Fälle, danach die kleinste Fall-ID.

| D | Fall-ID | Fold | H-Pixel | Geeignet | Abdeckung C / M / D in % | CRPS C / M / D |
|---|---|---:|---:|---:|---:|---:|
| Zu sicher | `afm_height/afm_height_0013/dropped_pixels/1` | 3 | 18.103 | 456 | 98,18 / 64,20 / 64,20 | 0,014797 / 0,014092 / 0,014092 |
| Zu unsicher | `topography/topography_0035/cutoff/3` | 3 | 4.608 | 829 | 81,03 / 99,96 / 99,80 | 0,044664 / 0,048549 / 0,045170 |

## Native Streuung aus dem GMRF

[#59 und PR #67](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/67) belegen bitgleiche biharmonische Mittelwerte auf 720 Standardfällen (NRMSE 0,06782). Ein globaler Faktor für die native Streuung ergibt die höchste Fehlerkorrelation und den schlechtesten CRPS. Die anisotrope Variante ändert den Mittelwert.

| Streuung | CRPS | Kalibrierfehler | 90-%-Abdeckung | r |
|---|---:|---:|---:|---:|
| C | 0,04544 | 0,176 | 90,1 % | 0 |
| M | 0,04213 | 0,174 | 86,7 % | 0 |
| D | 0,04179 | 0,180 | 85,3 % | 0,140 |
| GMRF · `scale` | 0,05929 | 0,179 | 98,1 % | 0,215 |

Vergleichbare Full-Werte fehlen. Die Hochrechnung unter damaliger Last überschreitet mit 87 Minuten (1,43 s × 3.660) das 20-Minuten-Limit.

## Wie die Tabellen zu lesen sind

Auf zusätzlich verdeckten Messwerten H mittelt die [Auswertung](EVALUATION.md) Wiederholungen, dann Bilder, dann vertretene Kanal-Masken-Zellen gleich. Full umfasst 122 Bilder und 30 Zellen. Fold (k + 1) mod 5 kalibriert Validation k. Kein Training.

Fold 0 (Standard) ist für STEM untypisch. Basisresultate auf Fold 0/1 und [#32](finalists.md) waren bekannt. Folds 2–4 enthalten Bilder der Parameterwahl und sind beschreibend. STEM bleibt explorativ (19 Kacheln, zwei Frames). Weitere AFM/PFM-Abhängigkeiten sind möglich.

[Kalibrierfehler](../trustfill/metrics.py) mittelt absolute Abweichungen bei 50, 80, 90 und 95 %. Abdeckung zählt Treffer in μ ± 1,645 σ. **r** ist die Pearson-Korrelation von σ und absolutem Fehler pro Fall (`unc_err_corr`). Bei konstantem σ ist r undefiniert. Hier meldet das Framework 0 für C und M sowie für D innerhalb einer Abstandsklasse. Fett markiert die einfachste Variante bis 0,1 % über dem CRPS-Minimum, ohne Nachwahl.

### Nach Maskenart

Je Maskenart 610 Fälle in fünf Zellen.

| Maske | Mittelwert | CRPS C / M / D | Kalibrierfehler C / M / D | Abdeckung in % C / M / D | r D |
|---|---|---:|---:|---:|---:|
| scan_lines | axes | 0,032744 / 0,029332 / **0,029148** | 0,1551 / 0,1587 / 0,1628 | 96,21 / 89,77 / 89,22 | 0,1723 |
| scan_lines | harmonic | 0,029904 / 0,027536 / **0,027354** | 0,1493 / 0,1541 / 0,1587 | 96,09 / 89,73 / 89,18 | 0,1665 |
| scan_lines | strongweight | 0,028501 / 0,025841 / **0,025672** | 0,1523 / 0,1605 / 0,1647 | 96,23 / 89,59 / 89,09 | 0,1645 |
| random_lines | axes | 0,031350 / 0,027204 / **0,027109** | 0,1655 / 0,1581 / 0,1588 | 97,03 / 92,19 / 91,96 | 0,0665 |
| random_lines | harmonic | 0,028069 / 0,024749 / **0,024647** | 0,1640 / 0,1671 / 0,1680 | 97,28 / 90,22 / 89,89 | 0,0952 |
| random_lines | strongweight | 0,026523 / 0,022765 / **0,022655** | 0,1677 / 0,1712 / 0,1719 | 97,46 / 90,38 / 90,05 | 0,0857 |
| lakes | axes | 0,047709 / 0,047241 / **0,046636** | 0,1334 / 0,1341 / 0,1367 | 88,50 / 86,81 / 86,33 | 0,2083 |
| lakes | harmonic | 0,043374 / 0,043552 / **0,043002** | 0,1274 / 0,1341 / 0,1374 | 88,71 / 86,97 / 86,44 | 0,2123 |
| lakes | strongweight | 0,040417 / 0,040157 / **0,039349** | 0,1282 / 0,1301 / 0,1365 | 89,58 / 87,80 / 86,88 | 0,2413 |
| blobs | axes | 0,033930 / 0,030982 / **0,030775** | 0,1540 / 0,1513 / 0,1546 | 96,00 / 89,66 / 89,48 | 0,1717 |
| blobs | harmonic | 0,031252 / 0,029270 / **0,029051** | 0,1490 / 0,1509 / 0,1549 | 95,79 / 89,59 / 89,31 | 0,1827 |
| blobs | strongweight | 0,028710 / 0,026038 / **0,025816** | 0,1597 / 0,1610 / 0,1651 | 96,45 / 90,03 / 89,61 | 0,1895 |
| dropped_pixels | axes | 0,028032 / **0,022295** / 0,022297 | 0,1799 / 0,1799 / 0,1800 | 98,40 / 90,29 / 90,28 | 0,0192 |
| dropped_pixels | harmonic | 0,025882 / **0,021402** / 0,021400 | 0,1769 / 0,1806 / 0,1806 | 98,13 / 90,05 / 90,03 | 0,0225 |
| dropped_pixels | strongweight | 0,024271 / **0,019354** / 0,019353 | 0,1817 / 0,1858 / 0,1858 | 98,35 / 90,04 / 90,02 | 0,0211 |
| cutoff | axes | **0,085230** / 0,086830 / 0,086433 | 0,1949 / 0,1320 / 0,1313 | 70,95 / 84,19 / 84,25 | -0,0046 |
| cutoff | harmonic | 0,069399 / 0,070192 / **0,069290** | 0,1756 / 0,1246 / 0,1196 | 73,21 / 86,08 / 85,59 | 0,1196 |
| cutoff | strongweight | 0,069017 / 0,069838 / **0,068873** | 0,1796 / 0,1243 / 0,1198 | 72,55 / 85,94 / 85,53 | 0,1310 |
| Alle | axes | 0,043166 / 0,040647 / **0,040400** | 0,1638 / 0,1523 / 0,1540 | 91,18 / 88,82 / 88,59 | 0,1056 |
| Alle | harmonic | 0,037980 / 0,036117 / **0,035791** | 0,1570 / 0,1519 / 0,1532 | 91,54 / 88,77 / 88,41 | 0,1331 |
| Alle | strongweight | 0,036240 / 0,033999 / **0,033620** | 0,1615 / 0,1555 / 0,1573 | 91,77 / 88,96 / 88,53 | 0,1388 |

### Nach Abstand

Grenzen zählen zum höheren Bereich. Ursprüngliche Lücken können den Abstand gegenüber der [Zeilentiefe](midterm.md) vergrößern. H-Pixel sind innerhalb eines Bereichs identisch, Fälle und Zellen wechseln zwischen Bereichen. Bei Einzelpixeln entfällt nur r.

| Abstand (px) | Zellen | Fälle | H-Pixel | Fälle mit 1 Pixel | Cutoff-Fälle |
|---|---:|---:|---:|---:|---:|
| < 2 | 30 | 3.581 | 23.686.008 | 0 | 531 |
| 2 bis < 4 | 30 | 3.576 | 5.455.444 | 62 | 559 |
| 4 bis < 8 | 29 | 2.389 | 1.618.108 | 21 | 603 |
| 8 bis < 16 | 17 | 1.290 | 1.391.828 | 6 | 610 |
| 16 bis < 32 | 11 | 826 | 1.968.481 | 4 | 610 |
| ≥ 32 | 5 | 488 | 5.714.118 | 0 | 488 |

| Abstand (px) | Mittelwert | CRPS C / M / D | Kalibrierfehler C / M / D | Abdeckung in % C / M / D | r D |
|---|---|---:|---:|---:|---:|
| < 2 | axes | 0,038818 / 0,036076 / **0,034960** | 0,1747 / 0,1633 / 0,1625 | 93,03 / 91,28 / 89,43 | 0,0000 |
| < 2 | harmonic | 0,027961 / 0,027203 / **0,024753** | 0,1629 / 0,1698 / 0,1637 | 97,27 / 93,21 / 89,90 | 0,0000 |
| < 2 | strongweight | 0,026366 / 0,025317 / **0,022704** | 0,1676 / 0,1742 / 0,1697 | 97,44 / 93,28 / 89,96 | 0,0000 |
| 2 bis < 4 | axes | 0,043475 / 0,041597 / **0,041413** | 0,1608 / 0,1580 / 0,1536 | 90,89 / 86,87 / 88,52 | 0,0000 |
| 2 bis < 4 | harmonic | 0,033521 / 0,033251 / **0,032136** | 0,1427 / 0,1602 / 0,1501 | 94,33 / 88,21 / 88,96 | 0,0000 |
| 2 bis < 4 | strongweight | 0,031061 / 0,030411 / **0,029128** | 0,1498 / 0,1665 / 0,1565 | 94,93 / 89,05 / 89,28 | 0,0000 |
| 4 bis < 8 | axes | 0,049285 / 0,048467 / **0,048306** | 0,1664 / 0,1840 / 0,1725 | 88,01 / 82,41 / 85,29 | 0,0000 |
| 4 bis < 8 | harmonic | 0,040818 / 0,040840 / **0,040200** | 0,1535 / 0,1848 / 0,1710 | 90,00 / 83,83 / 86,00 | 0,0000 |
| 4 bis < 8 | strongweight | 0,037311 / 0,036705 / **0,036105** | 0,1565 / 0,1790 / 0,1645 | 90,72 / 85,58 / 87,14 | 0,0000 |
| 8 bis < 16 | axes | 0,062195 / 0,062034 / **0,061325** | 0,1917 / 0,1858 / 0,1722 | 80,69 / 81,28 / 83,98 | 0,0000 |
| 8 bis < 16 | harmonic | 0,052426 / 0,052795 / **0,051926** | 0,1763 / 0,1730 / 0,1551 | 82,63 / 82,41 / 84,95 | 0,0000 |
| 8 bis < 16 | strongweight | 0,052654 / 0,053323 / **0,052438** | 0,1748 / 0,1929 / 0,1767 | 81,63 / 79,03 / 81,49 | 0,0000 |
| 16 bis < 32 | axes | **0,076019** / 0,077104 / 0,076501 | 0,2053 / 0,2042 / 0,1931 | 74,42 / 77,70 / 79,83 | 0,0000 |
| 16 bis < 32 | harmonic | 0,065018 / 0,065595 / **0,064937** | 0,1979 / 0,1918 / 0,1804 | 75,50 / 79,51 / 81,92 | 0,0000 |
| 16 bis < 32 | strongweight | 0,066127 / 0,066752 / **0,065889** | 0,2030 / 0,2040 / 0,1888 | 74,33 / 77,70 / 80,61 | 0,0000 |
| ≥ 32 | axes | **0,087258** / 0,088772 / 0,089735 | 0,2000 / 0,1375 / 0,1381 | 70,34 / 83,51 / 83,78 | 0,0000 |
| ≥ 32 | harmonic | 0,079022 / **0,078220** / 0,079530 | 0,2153 / 0,1364 / 0,1379 | 68,41 / 83,02 / 84,73 | 0,0000 |
| ≥ 32 | strongweight | 0,079017 / **0,078184** / 0,079544 | 0,2214 / 0,1383 / 0,1390 | 67,61 / 82,78 / 84,51 | 0,0000 |

<details>
<summary>Folds und Teilmengen mit NRMSE · CRPS C → D</summary>

| Auswahl | Fold | Fälle | axes | harmonic | strongweight |
|---|---|---:|---:|---:|---:|
| Alle | 0 | 720 | 0,071539 · 0,047561 → 0,044106 | 0,059568 · 0,038448 → 0,035713 | 0,056679 · 0,037009 → 0,033770 |
| Alle | 1 | 720 | 0,066604 · 0,041742 → 0,038503 | 0,060851 · 0,038191 → 0,035336 | 0,057136 · 0,036305 → 0,032967 |
| Alle | 2 | 720 | 0,062139 · 0,040065 → 0,037408 | 0,057926 · 0,036916 → 0,034576 | 0,054160 · 0,035272 → 0,032639 |
| Alle | 3 | 720 | 0,072279 · 0,045182 → 0,042913 | 0,065361 · 0,040435 → 0,038564 | 0,060712 · 0,038317 → 0,036200 |
| Alle | 4 | 780 | 0,062456 · 0,041630 → 0,039344 | 0,057751 · 0,036640 → 0,035375 | 0,054072 · 0,035007 → 0,033111 |
| Alle | Full | 3.660 | 0,066813 · 0,043166 → 0,040400 | 0,060021 · 0,037980 → 0,035791 | 0,056302 · 0,036240 → 0,033620 |
| Ohne STEM | 0 | 600 | 0,063318 · 0,039632 → 0,036213 | 0,059178 · 0,036950 → 0,034016 | 0,055537 · 0,035383 → 0,031888 |
| Ohne STEM | 1 | 600 | 0,055309 · 0,035686 → 0,031777 | 0,050527 · 0,032828 → 0,029323 | 0,047677 · 0,031487 → 0,027449 |
| Ohne STEM | 2 | 630 | 0,050249 · 0,033260 → 0,029989 | 0,047239 · 0,031018 → 0,028216 | 0,043771 · 0,029660 → 0,026523 |
| Ohne STEM | 3 | 600 | 0,062611 · 0,038880 → 0,036135 | 0,057707 · 0,035881 → 0,033638 | 0,053393 · 0,034025 → 0,031486 |
| Ohne STEM | 4 | 660 | 0,053839 · 0,034112 → 0,031259 | 0,049900 · 0,031799 → 0,029232 | 0,047120 · 0,030484 → 0,027574 |
| Ohne STEM | Full | 3.090 | 0,056866 · 0,036178 → 0,032968 | 0,052715 · 0,033574 → 0,030785 | 0,049331 · 0,032091 → 0,028894 |
| Ohne Cutoff | 0 | 600 | 0,049659 · 0,033431 → 0,029826 | 0,045535 · 0,030742 → 0,027766 | 0,042110 · 0,029088 → 0,025501 |
| Ohne Cutoff | 1 | 600 | 0,053579 · 0,034095 → 0,030908 | 0,049375 · 0,031844 → 0,028828 | 0,044898 · 0,029636 → 0,026097 |
| Ohne Cutoff | 2 | 600 | 0,050687 · 0,034466 → 0,030586 | 0,046892 · 0,031310 → 0,028444 | 0,042161 · 0,029246 → 0,025969 |
| Ohne Cutoff | 3 | 600 | 0,056562 · 0,035612 → 0,033416 | 0,052141 · 0,032842 → 0,031123 | 0,046808 · 0,030462 → 0,028459 |
| Ohne Cutoff | 4 | 650 | 0,052596 · 0,036876 → 0,031837 | 0,048956 · 0,032363 → 0,029829 | 0,044876 · 0,030586 → 0,027300 |
| Ohne Cutoff | Full | 3.050 | 0,052334 · 0,034753 → 0,031193 | 0,048329 · 0,031696 → 0,029091 | 0,043950 · 0,029684 → 0,026569 |
| STEM-Cutoff | 0 | 20 | 0,407477 · 0,301285 → 0,290085 | 0,177198 · 0,108159 → 0,106767 | 0,181716 · 0,111261 → 0,109183 |
| STEM-Cutoff | 1 | 20 | 0,144370 · 0,086008 → 0,084157 | 0,128846 · 0,073817 → 0,073839 | 0,131770 · 0,073932 → 0,073074 |
| STEM-Cutoff | 2 | 15 | 0,148754 · 0,084033 → 0,103658 | 0,140832 · 0,081411 → 0,088119 | 0,145618 · 0,083317 → 0,092099 |
| STEM-Cutoff | 3 | 20 | 0,219161 · 0,156054 → 0,154785 | 0,170926 · 0,109340 → 0,107973 | 0,171629 · 0,112432 → 0,110569 |
| STEM-Cutoff | 4 | 20 | 0,107954 · 0,074791 → 0,134608 | 0,103414 · 0,062038 → 0,088543 | 0,097052 · 0,059205 → 0,086542 |
| STEM-Cutoff | Full | 95 | 0,208532 · 0,143403 → 0,156080 | 0,144423 · 0,087244 → 0,093308 | 0,145554 · 0,088277 → 0,094409 |

</details>

<details>
<summary>Rückfälle und Sonderpfade gegen axes auf denselben H-Pixeln</summary>

Unter zwei Kalibriergruppen fällt D auf die Maskenart, dann den Kanal zurück. Bei KPFM gilt C = M = D. Pixel zählen je Tabelle einmal, Fälle können sich überschneiden. NRMSE / CRPS der letzten zwei Spalten und weitere [Pfade der Mittelwerte stammen aus #32](finalists_tables.md#rückfälle-und-sonderpfade).

| Quelle von σ in D | Fälle | H-Pixel | axes C | axes D | harmonic D | strongweight D |
|---|---:|---:|---:|---:|---:|---:|
| Abstand | 3.360 | 36.437.209 | 0,066371 / 0,043982 | 0,066371 / 0,040523 | 0,058569 / 0,035115 | 0,054732 / 0,032827 |
| Rückfall auf Maskenart | 79 | 25.767 | 0,059345 / 0,041635 | 0,059345 / 0,039789 | 0,051453 / 0,035832 | 0,046496 / 0,032018 |
| Rückfall auf Kanal | 300 | 3.371.011 | 0,068470 / 0,039870 | 0,068470 / 0,039870 | 0,065727 / 0,038459 | 0,062492 / 0,036761 |

| Quelle von σ in M | Fälle | H-Pixel | axes C | axes M | harmonic M | strongweight M |
|---|---:|---:|---:|---:|---:|---:|
| Maskenart | 3.360 | 36.462.976 | 0,066399 / 0,043990 | 0,066399 / 0,040841 | 0,058595 / 0,035531 | 0,054755 / 0,033308 |
| Rückfall auf Kanal | 300 | 3.371.011 | 0,068470 / 0,039870 | 0,068470 / 0,039870 | 0,065727 / 0,038459 | 0,062492 / 0,036761 |

Ohne Stütze oder bei Scanabbruch nutzt [axes](../trustfill/reference.py) den sichtbaren Median.

| Achsenstütze | Fälle | H-Pixel | NRMSE | CRPS C | CRPS M | CRPS D |
|---|---:|---:|---:|---:|---:|---:|
| Beide Achsen | 2.434 | 11.913.483 | 0,051300 | 0,034794 | 0,031398 | 0,031137 |
| Eine Achse | 1.220 | 18.269.017 | 0,045117 | 0,031688 | 0,027845 | 0,027714 |
| Keine, Median | 610 | 45.438 | 0,129862 | 0,078577 | 0,082665 | 0,082550 |
| Cutoff, Median | 610 | 9.606.049 | 0,139209 | 0,085230 | 0,086830 | 0,086433 |

</details>

<details>
<summary>Nachweis und lokale Reproduktion</summary>

[Offline-Umgebung](OFFLINE.md) ab Projektstamm. [Zusatzpakete](../configs/spread-requirements.txt) nur für methodenübergreifende Tests. `D` enthält Challenge-Daten, `R` eigene Ausgaben, `F` [beide Vergleiche aus #32](finalists.md#lokal-reproduzieren) samt `calibration-*.json`, `H` den Lauf `full-b39ae599e4d11d88` (harmonic, `f0fd88e`), `A` den Lauf `full-58d8efdf085e8c1f` (axes und strongweight, `9d70708`) samt Achsen-Rohcache.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 CUDA_VISIBLE_DEVICES=""
local_args=(--source "$D" --root "$R")
python -m trustfill prepare "${local_args[@]}"
for mode in quick standard; do
  python -m trustfill run "${local_args[@]}" --config configs/spread.json \
    --mode "$mode" --workers 1 --no-plots
done
python -m research.spread "${local_args[@]}" --runs "$H" "$A" \
  --finalists "$F" --standard "$R"/standard-*
python -m pytest -q
```

Manifest `a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615`. [Fall-IDs](finalists_tables.md#nachweis) und Mittelwert-Hashes entsprechen #32. Der [Abgleich](../research/spread.py) prüft 2.160 Standard-Ergebnisse gegen Fold 0 und rekonstruiert NRMSE², CRPS und Abdeckung pixelgewichtet je Fall. Alle fünf Kennzahlen der 10.980 Achsenergebnisse weichen vom v3-Bericht `full-0126b5e0d037098f` absolut weniger als 5 × 10⁻¹⁰ ab.

Ein CPU-Thread benötigte 4,43 s für Quick (30 Fälle), 36,90 s für Standard (720) und 719,69 s für den Full-Abgleich gespeicherter Vorhersagen. Spitze 738,3 MiB RSS, Zeiten durch Parallelbetrieb möglicherweise verzerrt. Zahlen und Bilder bleiben lokal unter `$R/spread/`. Kein Serverkontakt.

</details>
