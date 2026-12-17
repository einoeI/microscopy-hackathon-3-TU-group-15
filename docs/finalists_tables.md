# Vergleichstabellen zu den Finalisten · #32

[Entscheidung und Abgabe](finalists.md) · [Abweichungen zu fixedweight](#gepaarter-vergleich-mit-fixedweight) · [Streuung](#kalibrierung) · [Rückfälle](#rückfälle-und-sonderpfade)

Jedes Fehlerpaar zeigt NRMSE / normierten Gauß-CRPS. Kleiner ist besser. Die vier Kandidaten verwenden die vorab gewählte Streuung `distance`, die beiden Kontrollen `constant`. Alle fünf Wiederholungen eines Bildes je Lückenart, danach die Bilder je Zelle und zuletzt die vertretenen Zellen zählen jeweils gleich. Full fasst die Bilder vor der Zellmittelung zusammen. Abweichungen sind vor der Rundung berechnet.

## Alle 30 Zellen

| Fold | Fälle | axes | patch_smooth | harmonic | wavelet | fixedweight | strongweight |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0 | 720 | 0,071539 / 0,047561 | 0,066786 / 0,044577 | 0,059568 / 0,035713 | 0,058764 / 0,035245 | 0,059428 / 0,035641 | 0,056679 / 0,033770 |
| 1 | 720 | 0,066604 / 0,041742 | 0,062341 / 0,039236 | 0,060851 / 0,035336 | 0,060136 / 0,034943 | 0,058061 / 0,033469 | 0,057136 / 0,032967 |
| 2 | 720 | 0,062139 / 0,040065 | 0,058252 / 0,037716 | 0,057926 / 0,034576 | 0,057135 / 0,034194 | 0,054335 / 0,032718 | 0,054160 / 0,032639 |
| 3 | 720 | 0,072279 / 0,045182 | 0,067707 / 0,042462 | 0,065361 / 0,038564 | 0,064425 / 0,038123 | 0,062479 / 0,036971 | 0,060712 / 0,036200 |
| 4 | 780 | 0,062456 / 0,041630 | 0,058911 / 0,039587 | 0,057751 / 0,035375 | 0,057113 / 0,035001 | 0,054524 / 0,033827 | 0,054072 / 0,033111 |
| Full | 3.660 | 0,066813 / 0,043166 | 0,062635 / 0,040655 | 0,060021 / 0,035791 | 0,059252 / 0,035382 | 0,057541 / 0,034431 | 0,056302 / 0,033620 |

## Ohne STEM

| Fold | Fälle | axes | patch_smooth | harmonic | wavelet | fixedweight | strongweight |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0 | 600 | 0,063318 / 0,039632 | 0,059493 / 0,037384 | 0,059178 / 0,034016 | 0,058293 / 0,033507 | 0,056134 / 0,032274 | 0,055537 / 0,031888 |
| 1 | 600 | 0,055309 / 0,035686 | 0,051949 / 0,033766 | 0,050527 / 0,029323 | 0,049861 / 0,028960 | 0,047891 / 0,027550 | 0,047677 / 0,027449 |
| 2 | 630 | 0,050249 / 0,033260 | 0,047483 / 0,031493 | 0,047239 / 0,028216 | 0,046458 / 0,027857 | 0,043809 / 0,026524 | 0,043771 / 0,026523 |
| 3 | 600 | 0,062611 / 0,038880 | 0,058859 / 0,036732 | 0,057707 / 0,033638 | 0,056758 / 0,033222 | 0,054880 / 0,032060 | 0,053393 / 0,031486 |
| 4 | 660 | 0,053839 / 0,034112 | 0,051214 / 0,032499 | 0,049900 / 0,029232 | 0,049337 / 0,028909 | 0,047516 / 0,027823 | 0,047120 / 0,027574 |
| Full | 3.090 | 0,056866 / 0,036178 | 0,053626 / 0,034253 | 0,052715 / 0,030785 | 0,051956 / 0,030395 | 0,049868 / 0,029153 | 0,049331 / 0,028894 |

## Ohne Cutoff

| Fold | Fälle | axes | patch_smooth | harmonic | wavelet | fixedweight | strongweight |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0 | 600 | 0,049659 / 0,033431 | 0,045710 / 0,031265 | 0,045535 / 0,027766 | 0,044578 / 0,027211 | 0,042819 / 0,025993 | 0,042110 / 0,025501 |
| 1 | 600 | 0,053579 / 0,034095 | 0,049562 / 0,031896 | 0,049375 / 0,028828 | 0,048523 / 0,028363 | 0,046195 / 0,026749 | 0,044898 / 0,026097 |
| 2 | 600 | 0,050687 / 0,034466 | 0,046941 / 0,032259 | 0,046892 / 0,028444 | 0,045949 / 0,027991 | 0,043047 / 0,026467 | 0,042161 / 0,025969 |
| 3 | 600 | 0,056562 / 0,035612 | 0,052267 / 0,033282 | 0,052141 / 0,031123 | 0,051026 / 0,030603 | 0,048475 / 0,029231 | 0,046808 / 0,028459 |
| 4 | 650 | 0,052596 / 0,036876 | 0,049130 / 0,034960 | 0,048956 / 0,029829 | 0,048195 / 0,029384 | 0,045248 / 0,027531 | 0,044876 / 0,027300 |
| Full | 3.050 | 0,052334 / 0,034753 | 0,048473 / 0,032605 | 0,048329 / 0,029091 | 0,047413 / 0,028607 | 0,044923 / 0,027092 | 0,043950 / 0,026569 |

## Nur STEM-Cutoff

| Fold | Fälle | axes | patch_smooth | harmonic | wavelet | fixedweight | strongweight |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0 | 20 | 0,407477 / 0,301285 | 0,385442 / 0,280119 | 0,177198 / 0,106767 | 0,177196 / 0,106754 | 0,245426 / 0,152028 | 0,181716 / 0,109183 |
| 1 | 20 | 0,144370 / 0,086008 | 0,140633 / 0,083353 | 0,128846 / 0,073839 | 0,128831 / 0,073824 | 0,129371 / 0,073874 | 0,131770 / 0,073074 |
| 2 | 15 | 0,148754 / 0,084033 | 0,144989 / 0,081148 | 0,140832 / 0,088119 | 0,140804 / 0,088096 | 0,136407 / 0,086407 | 0,145618 / 0,092099 |
| 3 | 20 | 0,219161 / 0,156054 | 0,212807 / 0,149123 | 0,170926 / 0,107973 | 0,170884 / 0,107941 | 0,171995 / 0,110210 | 0,171629 / 0,110569 |
| 4 | 20 | 0,107954 / 0,074791 | 0,106495 / 0,072939 | 0,103414 / 0,088543 | 0,103352 / 0,088508 | 0,099875 / 0,101873 | 0,097052 / 0,086542 |
| Full | 95 | 0,208532 / 0,143403 | 0,200867 / 0,136083 | 0,144423 / 0,093308 | 0,144393 / 0,093284 | 0,157678 / 0,105851 | 0,145554 / 0,094409 |

## Gepaarter Vergleich mit fixedweight

Alle Differenzen sind strongweight minus fixedweight. Negative Werte sprechen für strongweight. Die Teilmenge 0+1 enthält die ersten zwei zusammengefassten äußeren Folds. Die Kontroll- und Sichtbarkeitsmasken sind je Paar identisch.

| Fold | Fälle | Δ NRMSE / Δ CRPS | Fälle ohne STEM | Δ NRMSE / Δ CRPS ohne STEM |
|---|---:|---:|---:|---:|
| 0 | 720 | −0,002748 / −0,001870 | 600 | −0,000597 / −0,000386 |
| 1 | 720 | −0,000925 / −0,000502 | 600 | −0,000214 / −0,000101 |
| 2 | 720 | −0,000175 / −0,000079 | 630 | −0,000038 / −0,000001 |
| 3 | 720 | −0,001767 / −0,000771 | 600 | −0,001487 / −0,000573 |
| 4 | 780 | −0,000452 / −0,000715 | 660 | −0,000396 / −0,000249 |
| 0+1 | 1.440 | −0,001836 / −0,001186 | 1.200 | −0,000406 / −0,000244 |
| Full | 3.660 | −0,001239 / −0,000811 | 3.090 | −0,000537 / −0,000259 |

Jeweils eine komplette Herkunftsgruppe entfällt, die Gewichte und Kalibrierungen bleiben unverändert. Alle Auslassungen behalten den Zellensatz der jeweiligen Teilmenge bei. Die Spannweite beschreibt die Empfindlichkeit gegenüber einzelnen Gruppen. Sie gibt keine statistische Sicherheit an.

| Folds | STEM | Gruppen | Δ NRMSE min … max | Breite | Δ CRPS min … max | Breite |
|---|---|---:|---:|---:|---:|---:|
| 0+1 | mit | 37 | −0,002017 … −0,001601 | 0,000416 | −0,001305 … −0,000965 | 0,000340 |
| 0+1 | ohne | 29 | −0,000480 … −0,000278 | 0,000202 | −0,000282 … −0,000146 | 0,000137 |
| Full | mit | 94 | −0,001332 … −0,001108 | 0,000224 | −0,000868 … −0,000704 | 0,000164 |
| Full | ohne | 75 | −0,000631 … −0,000465 | 0,000166 | −0,000310 … −0,000223 | 0,000087 |

## Neun Kennzahlen im Vergleich

Full mit 3.660 Fällen je Kandidat und vorab gewählter Kalibrierung. Je Zeile ist der beste ungerundete Wert unter den vier Kandidaten fett hervorgehoben. Die Anzahl der Bestwerte fließt nicht in die Auswahlregel ein.

| Kennzahl | Ziel | strongweight | fixedweight | wavelet | harmonic |
|---|---|---:|---:|---:|---:|
| NRMSE | kleiner | **0,056302** | 0,057541 | 0,059252 | 0,060021 |
| NMAE | kleiner | **0,041888** | 0,042761 | 0,044260 | 0,044919 |
| PSNR (dB) | größer | **28,8927** | 28,6837 | 27,9528 | 27,6223 |
| SSIM | größer | **0,6961** | 0,6922 | 0,6795 | 0,6756 |
| Pearson-Korrelation | größer | **0,7800** | 0,7732 | 0,7571 | 0,7547 |
| Normierter CRPS | kleiner | **0,033620** | 0,034431 | 0,035382 | 0,035791 |
| Kalibrierfehler | kleiner | 0,1573 | 0,1570 | 0,1551 | **0,1532** |
| Abdeckung | näher an 90 % | 88,53 % | **88,55 %** | 88,47 % | 88,41 % |
| Korrelation von σ und absolutem Fehler | größer | 0,1388 | **0,1412** | 0,1317 | 0,1331 |

## Sichtbare Spannweite

Pro Bild und Zusatzmaske vergleichen wir die sichtbare Spannweite mit und ohne H. Der Faktor für σ bei einem festen relativen Fehler ist `Spannweite(nur M verdeckt) / Spannweite(M ∪ H verdeckt)`. Die Tabelle zeigt die prozentuale Änderung durch diesen Faktor allein. Jede Zeile fasst die 610 Einzelfälle der jeweiligen Zusatzmaske zusammen (122 Bilder × 5 Wiederholungen). Die Kennzahlen des Methodenvergleichs verwenden weiterhin gleiche Zellgewichte.

| Zusatzmaske | Median | Mittel | Unverändert |
|---|---:|---:|---:|
| `scan_lines` | 1,06 % | 2,75 % | 140 |
| `random_lines` | 0,00 % | 0,42 % | 496 |
| `lakes` | 0,00 % | 0,25 % | 560 |
| `blobs` | 0,00 % | 0,06 % | 583 |
| `dropped_pixels` | 0,00 % | 0,74 % | 319 |
| `cutoff` | 0,91 % | 9,40 % | 284 |

Die tatsächliche Streuung hängt zusätzlich von Maskenart, Distanz und Kalibrierung ab. Die Spannweite allein sagt daher keine Abdeckung auf den unbekannten Zielpixeln voraus. Bei KPFM sind die neun lokalen Kennzahlen aller 300 Fälle je Kandidat identisch mit `constant`. In der gemeinsamen strongweight-Vorschau sind alle 121.937 fehlenden KPFM-Pixel einer gestützten Distanzklasse zugeordnet.

## Kalibrierung

Der Mittelwert eines Falls bleibt bei allen drei Kalibrierungen bitgleich. Der Kalibrierfehler mittelt die absoluten Abweichungen für 50 %, 80 %, 90 % und 95 % Abdeckung. Die Fehlerkorrelation misst, ob die Vorhersage bei größeren Fehlern auch größere Streuungen angibt.

| Verfahren | Streuung | NRMSE | CRPS | Abdeckung 90 % | Kalibrierfehler | σ-Fehler-Korr. | SSIM |
|---|---|---:|---:|---:|---:|---:|---:|
| axes | constant | 0,066813 | 0,043166 | 91,18 % | 0,163801 | 0,0000 | 0,6552 |
| patch_smooth | constant | 0,062635 | 0,040655 | 91,38 % | 0,162975 | 0,0000 | 0,6705 |
| harmonic | constant | 0,060021 | 0,037980 | 91,54 % | 0,157032 | 0,0000 | 0,6756 |
| harmonic | mask | 0,060021 | 0,036117 | 88,77 % | 0,151907 | 0,0000 | 0,6756 |
| harmonic | distance | 0,060021 | 0,035791 | 88,41 % | 0,153212 | 0,1331 | 0,6756 |
| wavelet | constant | 0,059252 | 0,037683 | 91,55 % | 0,158267 | 0,0000 | 0,6795 |
| wavelet | mask | 0,059252 | 0,035719 | 88,82 % | 0,153710 | 0,0000 | 0,6795 |
| wavelet | distance | 0,059252 | 0,035382 | 88,47 % | 0,155110 | 0,1317 | 0,6795 |
| fixedweight | constant | 0,057541 | 0,037128 | 91,71 % | 0,161755 | 0,0000 | 0,6922 |
| fixedweight | mask | 0,057541 | 0,034834 | 88,92 % | 0,155248 | 0,0000 | 0,6922 |
| fixedweight | distance | 0,057541 | 0,034431 | 88,55 % | 0,157023 | 0,1412 | 0,6922 |
| strongweight | constant | 0,056302 | 0,036240 | 91,77 % | 0,161521 | 0,0000 | 0,6961 |
| strongweight | mask | 0,056302 | 0,033999 | 88,96 % | 0,155502 | 0,0000 | 0,6961 |
| strongweight | distance | 0,056302 | 0,033620 | 88,53 % | 0,157287 | 0,1388 | 0,6961 |

### CRPS / Abdeckung / Kalibrierfehler je Fold

| Verfahren | Fold | constant | mask | distance |
|---|---:|---:|---:|---:|
| harmonic | 0 | 0,038448 / 90,81 % / 0,165809 | 0,035946 / 87,57 % / 0,160957 | 0,035713 / 86,37 % / 0,165414 |
| harmonic | 1 | 0,038191 / 89,42 % / 0,155297 | 0,035682 / 89,19 % / 0,138758 | 0,035336 / 89,15 % / 0,140050 |
| harmonic | 2 | 0,036916 / 94,06 % / 0,149676 | 0,034983 / 93,20 % / 0,139950 | 0,034576 / 93,25 % / 0,137289 |
| harmonic | 3 | 0,040435 / 88,23 % / 0,163848 | 0,038762 / 87,21 % / 0,151633 | 0,038564 / 86,93 % / 0,154659 |
| harmonic | 4 | 0,036640 / 94,73 % / 0,149596 | 0,035842 / 86,29 % / 0,168089 | 0,035375 / 85,87 % / 0,168560 |
| wavelet | 0 | 0,038163 / 90,82 % / 0,167454 | 0,035499 / 87,97 % / 0,162023 | 0,035245 / 86,85 % / 0,166839 |
| wavelet | 1 | 0,037885 / 89,45 % / 0,156246 | 0,035295 / 89,23 % / 0,139763 | 0,034943 / 89,19 % / 0,141049 |
| wavelet | 2 | 0,036618 / 94,08 % / 0,150820 | 0,034606 / 93,27 % / 0,142277 | 0,034194 / 93,32 % / 0,139800 |
| wavelet | 3 | 0,040076 / 88,28 % / 0,165236 | 0,038331 / 87,29 % / 0,154709 | 0,038123 / 87,05 % / 0,157781 |
| wavelet | 4 | 0,036392 / 94,71 % / 0,150710 | 0,035479 / 86,02 % / 0,169639 | 0,035001 / 85,56 % / 0,170051 |
| fixedweight | 0 | 0,038949 / 90,54 % / 0,171597 | 0,036001 / 87,32 % / 0,168261 | 0,035641 / 86,05 % / 0,172840 |
| fixedweight | 1 | 0,036654 / 89,52 % / 0,157770 | 0,033889 / 89,23 % / 0,138447 | 0,033469 / 89,23 % / 0,139272 |
| fixedweight | 2 | 0,035295 / 94,35 % / 0,153965 | 0,033138 / 93,52 % / 0,144883 | 0,032718 / 93,60 % / 0,142918 |
| fixedweight | 3 | 0,039142 / 88,77 % / 0,163822 | 0,037209 / 87,56 % / 0,156114 | 0,036971 / 87,33 % / 0,159447 |
| fixedweight | 4 | 0,036146 / 95,01 % / 0,160447 | 0,034412 / 86,63 % / 0,168406 | 0,033827 / 86,14 % / 0,170622 |
| strongweight | 0 | 0,037009 / 91,03 % / 0,169057 | 0,034092 / 87,88 % / 0,164740 | 0,033770 / 86,53 % / 0,170283 |
| strongweight | 1 | 0,036305 / 89,74 % / 0,157267 | 0,033377 / 89,42 % / 0,139774 | 0,032967 / 89,39 % / 0,140734 |
| strongweight | 2 | 0,035272 / 94,24 % / 0,156489 | 0,033004 / 93,33 % / 0,144530 | 0,032639 / 93,38 % / 0,142784 |
| strongweight | 3 | 0,038317 / 88,64 % / 0,167254 | 0,036441 / 87,61 % / 0,158564 | 0,036200 / 87,29 % / 0,162089 |
| strongweight | 4 | 0,035007 / 94,84 % / 0,156973 | 0,033674 / 86,27 % / 0,169667 | 0,033111 / 85,72 % / 0,170616 |

### Scanabbrüche nach Tiefe

Die 90-%-Abdeckung bezieht sich in jeder Spalte auf die gleichen 484 von 610 Cutoffs, davon 410 ohne STEM. Zeile 1 ist die erste Zeile mit Zielwerten H. Übersprungene Zeilen zählen zur Tiefe. Die euklidische Distanz zur nächsten Messung kann davon abweichen. Vor dem Abgleich sind je Band 610, 606, 609, 610 und 488 Fälle verfügbar.

| Verfahren | Streuung | 1–4 | 5–8 | 9–16 | 17–32 | ab 33 | CRPS ab 33 | Kalibrierfehler ab 33 | Abdeckung ab 33 ohne STEM |
|---|---|---:|---:|---:|---:|---:|---:|---:|---:|
| axes | constant | 71,12 % | 71,14 % | 71,61 % | 71,11 % | 70,35 % | 0,087206 | 0,200141 | 70,42 % |
| harmonic | constant | 91,29 % | 81,35 % | 75,75 % | 71,44 % | 68,25 % | 0,079504 | 0,216812 | 66,89 % |
| harmonic | mask | 96,01 % | 91,47 % | 88,25 % | 85,23 % | 82,87 % | 0,078674 | 0,137830 | 83,22 % |
| harmonic | distance | 89,33 % | 86,27 % | 85,64 % | 85,02 % | 84,57 % | 0,079978 | 0,139110 | 85,08 % |
| wavelet | constant | 91,49 % | 81,18 % | 75,54 % | 71,24 % | 68,04 % | 0,079556 | 0,218545 | 66,68 % |
| wavelet | mask | 96,06 % | 91,41 % | 88,19 % | 85,18 % | 82,81 % | 0,078684 | 0,138337 | 83,15 % |
| wavelet | distance | 89,39 % | 86,18 % | 85,60 % | 84,97 % | 84,52 % | 0,079989 | 0,139604 | 85,01 % |
| fixedweight | constant | 91,43 % | 80,70 % | 74,78 % | 70,67 % | 67,73 % | 0,082100 | 0,220868 | 67,19 % |
| fixedweight | mask | 95,83 % | 90,53 % | 87,81 % | 84,93 % | 82,33 % | 0,081640 | 0,139882 | 83,44 % |
| fixedweight | distance | 89,42 % | 86,04 % | 85,80 % | 84,97 % | 84,08 % | 0,083033 | 0,140308 | 85,20 % |
| strongweight | constant | 91,55 % | 81,33 % | 74,75 % | 70,75 % | 67,45 % | 0,079504 | 0,222778 | 66,43 % |
| strongweight | mask | 96,07 % | 91,25 % | 88,20 % | 85,31 % | 82,62 % | 0,078643 | 0,139640 | 83,13 % |
| strongweight | distance | 89,42 % | 86,30 % | 86,10 % | 85,17 % | 84,35 % | 0,079999 | 0,140252 | 84,98 % |

## Rückfälle und Sonderpfade

Verglichen werden die vollständige Methode mit `distance` und `axes` mit `constant` auf denselben Fällen bzw. genau den vom Rückfall betroffenen H-Pixeln. Ein Fall kann mehrere Pfade enthalten. Bei strongweight zerlegen die Kombinationen unter `active` die Fälle nach aktiven Mitgliedern. Die übrigen Zeilen sind bedingte Vergleiche, auch wenn ein einzelnes Mitglied den Rückfall auslöst.

### Bisherige Kandidaten

| Methode | Pfad | Fälle | H-Pixel | NRMSE / CRPS | axes |
|---|---|---:|---:|---:|---:|
| harmonic | `solved` | 3.660 | 39.833.987 | 0,060021 / 0,035791 | 0,066813 / 0,043166 |
| harmonic | `σ/channel` | 300 | 3.371.011 | 0,065727 / 0,038459 | 0,068470 / 0,039870 |
| harmonic | `σ/distance` | 3.360 | 36.437.209 | 0,058569 / 0,035115 | 0,066371 / 0,043982 |
| harmonic | `σ/mask` | 79 | 25.767 | 0,051453 / 0,035832 | 0,059345 / 0,041635 |
| wavelet | `limit` | 3.654 | 39.733.650 | 0,059281 / 0,035427 | 0,066807 / 0,043158 |
| wavelet | `tolerance` | 6 | 100.337 | 0,111696 / 0,060295 | 0,160861 / 0,102367 |
| wavelet | `σ/channel` | 300 | 3.371.011 | 0,065008 / 0,038123 | 0,068470 / 0,039870 |
| wavelet | `σ/distance` | 3.360 | 36.437.209 | 0,057786 / 0,034688 | 0,066371 / 0,043982 |
| wavelet | `σ/mask` | 79 | 25.767 | 0,052090 / 0,036248 | 0,059345 / 0,041635 |
| fixedweight | `biharmonic/depth` | 1.681 | 17.665.249 | 0,049341 / 0,028373 | 0,056113 / 0,035513 |
| fixedweight | `biharmonic/excursion` | 37 | 528.608 | 0,071855 / 0,041346 | 0,074956 / 0,045717 |
| fixedweight | `biharmonic/excursion+depth` | 5 | 17.621 | 0,079699 / 0,046628 | 0,084746 / 0,048071 |
| fixedweight | `biharmonic/solved` | 1.322 | 14.838.849 | 0,032398 / 0,020043 | 0,038868 / 0,026805 |
| fixedweight | `cell` | 2.790 | 30.373.039 | 0,045330 / 0,026484 | 0,052998 / 0,034948 |
| fixedweight | `fallback_channel` | 870 | 9.460.948 | 0,075857 / 0,046351 | 0,087536 / 0,055493 |
| fixedweight | `fourier/collinear` | 36 | 364.041 | 0,045199 / 0,030139 | 0,071436 / 0,053698 |
| fixedweight | `fourier/lattice` | 339 | 3.632.847 | 0,110134 / 0,067446 | 0,126242 / 0,077751 |
| fixedweight | `fourier/weak_peaks` | 195 | 2.093.049 | 0,068106 / 0,045912 | 0,096477 / 0,076836 |
| fixedweight | `harmonic/solved` | 2.675 | 30.947.643 | 0,057759 / 0,034615 | 0,067089 / 0,043167 |
| fixedweight | `tv/converged` | 398 | 4.258.285 | 0,070296 / 0,040985 | 0,084251 / 0,051531 |
| fixedweight | `tv/limit` | 132 | 1.964.327 | 0,060370 / 0,035870 | 0,070100 / 0,046480 |
| fixedweight | `σ/channel` | 300 | 3.371.011 | 0,063483 / 0,037159 | 0,068470 / 0,039870 |
| fixedweight | `σ/distance` | 3.360 | 36.437.209 | 0,056031 / 0,033741 | 0,066371 / 0,043982 |
| fixedweight | `σ/mask` | 79 | 25.767 | 0,047694 / 0,032315 | 0,059345 / 0,041635 |

### Strongweight

| Methode | Pfad | Fälle | H-Pixel | NRMSE / CRPS | axes |
|---|---|---:|---:|---:|---:|
| strongweight | `active/biharmonic` | 300 | 1.979.123 | 0,023532 / 0,014355 | 0,031604 / 0,023975 |
| strongweight | `active/biharmonic+fourier` | 2 | 8.038 | 0,097509 / 0,059641 | 0,123832 / 0,080085 |
| strongweight | `active/biharmonic+fourier+harmonic` | 6 | 95.662 | 0,092175 / 0,060619 | 0,111464 / 0,065948 |
| strongweight | `active/biharmonic+fourier+harmonic+nlm` | 149 | 1.705.740 | 0,078312 / 0,048861 | 0,090909 / 0,058846 |
| strongweight | `active/biharmonic+fourier+nlm` | 43 | 204.222 | 0,099551 / 0,059522 | 0,115444 / 0,070235 |
| strongweight | `active/biharmonic+harmonic` | 428 | 4.370.034 | 0,054364 / 0,031398 | 0,067536 / 0,042093 |
| strongweight | `active/biharmonic+harmonic+nlm` | 1.341 | 15.838.364 | 0,051287 / 0,031369 | 0,058706 / 0,038447 |
| strongweight | `active/biharmonic+nlm` | 892 | 9.148.595 | 0,039358 / 0,025027 | 0,046943 / 0,033687 |
| strongweight | `active/fourier` | 2 | 23.499 | 0,261648 / 0,195728 | 0,307933 / 0,241172 |
| strongweight | `active/fourier+harmonic` | 20 | 304.047 | 0,118050 / 0,071014 | 0,157767 / 0,099026 |
| strongweight | `active/fourier+harmonic+nlm` | 218 | 2.692.152 | 0,080774 / 0,050412 | 0,094292 / 0,060552 |
| strongweight | `active/fourier+nlm` | 43 | 199.427 | 0,100408 / 0,059834 | 0,117394 / 0,069722 |
| strongweight | `active/harmonic` | 137 | 2.189.990 | 0,073346 / 0,043491 | 0,096235 / 0,063003 |
| strongweight | `active/harmonic+nlm` | 77 | 1.062.090 | 0,052560 / 0,031449 | 0,056618 / 0,038039 |
| strongweight | `active/nlm` | 2 | 13.004 | 0,034806 / 0,029010 | 0,035976 / 0,027133 |
| strongweight | `biharmonic/depth` | 1.686 | 16.992.324 | 0,050756 / 0,030507 | 0,058920 / 0,038334 |
| strongweight | `biharmonic/excursion` | 40 | 597.891 | 0,087875 / 0,051133 | 0,091849 / 0,055612 |
| strongweight | `biharmonic/excursion+depth` | 5 | 17.621 | 0,081092 / 0,047157 | 0,084746 / 0,048071 |
| strongweight | `biharmonic/pixels/depth` | 966 | 5.688.808 | 0,084515 / 0,051074 | 0,091945 / 0,056953 |
| strongweight | `biharmonic/pixels/excursion` | 39 | 483.548 | 0,085081 / 0,050994 | 0,088718 / 0,054468 |
| strongweight | `biharmonic/pixels/solved` | 3.133 | 27.177.422 | 0,047184 / 0,028287 | 0,061712 / 0,040014 |
| strongweight | `biharmonic/solved` | 1.430 | 15.741.942 | 0,039535 / 0,024288 | 0,047731 / 0,032216 |
| strongweight | `checks/2` | 3.660 | 39.833.987 | 0,056302 / 0,033620 | 0,066813 / 0,043166 |
| strongweight | `fourier/collinear` | 20 | 254.085 | 0,058547 / 0,037032 | 0,071087 / 0,055799 |
| strongweight | `fourier/lattice` | 332 | 3.522.971 | 0,100415 / 0,059673 | 0,117795 / 0,070278 |
| strongweight | `fourier/weak_peaks` | 131 | 1.455.731 | 0,066994 / 0,045925 | 0,086645 / 0,067235 |
| strongweight | `harmonic/solved` | 2.376 | 28.258.079 | 0,057176 / 0,034043 | 0,067345 / 0,043331 |
| strongweight | `inner_fourier/0_fits` | 223 | 2.350.726 | 0,060312 / 0,041538 | 0,090672 / 0,071315 |
| strongweight | `inner_fourier/1_fits` | 5 | 75.674 | 0,067634 / 0,039609 | 0,209237 / 0,175806 |
| strongweight | `inner_fourier/2_fits` | 342 | 3.663.537 | 0,102860 / 0,061615 | 0,126609 / 0,078086 |
| strongweight | `nlm/fallback/both_axes` | 499 | 262.753 | 0,066240 / 0,046334 | 0,082154 / 0,057156 |
| strongweight | `nlm/fallback/cutoff_median` | 402 | 5.736.874 | 0,116367 / 0,068280 | 0,121680 / 0,071100 |
| strongweight | `nlm/fallback/no_axis_median` | 25 | 210 | 0,066510 / 0,043856 | 0,138197 / 0,100894 |
| strongweight | `nlm/fallback/one_axis` | 514 | 603.188 | 0,050653 / 0,031672 | 0,056435 / 0,038748 |
| strongweight | `nlm/supported` | 2.757 | 24.260.569 | 0,046001 / 0,027726 | 0,061164 / 0,039635 |
| strongweight | `σ/channel` | 300 | 3.371.011 | 0,062492 / 0,036761 | 0,068470 / 0,039870 |
| strongweight | `σ/distance` | 3.360 | 36.437.209 | 0,054732 / 0,032827 | 0,066371 / 0,043982 |
| strongweight | `σ/mask` | 79 | 25.767 | 0,046496 / 0,032018 | 0,059345 / 0,041635 |

Bei fixedweight betreffen die 870 Kanalrückfälle das Gewichtsschema für STEM und KPFM. Für die Streuung aller vier Methoden greifen 300 KPFM-Fälle auf den Kanal zurück. Weitere 25.767 Pixel in 79 Fällen nutzen die Streuung ihrer Maskenart. Die getrennten Einzelkontrollen mit konstanter Streuung stehen in [#39](fixedweight_paths.md) und [#61](strongweight_tables.md).

## Nachweis

Der Hash der Fallmenge verwendet die lexikographisch sortierten UTF-8-IDs mit jeweils einem Zeilenumbruch LF, auch nach der letzten ID.

| Gegenstand | SHA-256 |
|---|---|
| Manifest | `a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615` |
| Ranking, kanonisches JSON | `56fde15c66391453e99a9ba8da0ba481fc4385d41d31956d2fd1c4dc03c515dd` |
| Quick, 30 IDs | `0ca354ffdd83ba5145fc040dfb8d48bdf216834ea19b6cb6ded49cf6ec602261` |
| Standard, 720 IDs | `dc6e5098b5c0c4c7c49ae03f8f6a31af147a282cbaf52049b0a4679fa46808bf` |
| Full, 3.660 IDs | `2cfd5b3a51930dcbab93ed0fc7c5111ddf8386996f7f9aa517d486805471dc9f` |
| Erste Kalibrierwahl inkl. Zeitstempel | `39cc4c5323887a5b59436e7c368908b6de3dbc557dacdc48498f4c00d94baefd` |
| Kalibrierwahl strongweight inkl. Zeitstempel | `60c4f4577fd2c0d5d048c1f191827fabf757670fe92854be8eb0717c86f47c5f` |

Der gemeinsame Seed ist 152026. Die Full-Zeiten summieren die gespeicherten Inferenzzeiten für 3.660 Fälle. Die Spitzen-RSS gelten je Quelllauf, der auch andere Methoden enthalten kann. Die Quellläufe entstanden bei paralleler Rechnernutzung. Zeitunterschiede sollten daher nur als Größenordnung gelten.

| Methode | Fester Commit | Full-Quelllauf | Inferenz (s) | ms/Bild | RSS (MiB) |
|---|---|---|---:|---:|---:|
| axes in #39 | `7873e16` | `3774ee1` | 14,05 | 3,84 | 566,1 |
| axes in #61 | `7873e16` | `9d70708` | 13,30 | 3,63 | 652,3 |
| patch_smooth | `a744b2b` | `3e68612` | 132,77 | 36,28 | 493,3 |
| harmonic | `f0fd88e` | `f0fd88e` | 102,79 | 28,09 | 454,3 |
| wavelet | `eb2c6f7` | `f3a9ec4` | 621,69 | 169,86 | 454,1 |
| fixedweight | `38a387d` | `3774ee1` | 1.414,85 | 386,57 | 566,1 |
| strongweight | `d1302d3` | `9d70708` | 3.439,68 | 939,80 | 652,3 |

- **Grundvergleich.** Quick und Standard bei `908dbe5` mit 330 bzw. 7.920 Ergebnissen ohne Fehler. Full-Abgleich bei `5891ef6` mit 40.260 Ergebnissen. Alle 7.920 Standard-Mittelwerte, Streuungen und neun Kennzahlen entsprechen Full-Fold 0. Die Zeit für die innere Wahl betrug 433,41 s, für Quick 51,03 s, Standard 756,29 s und den Full-Abgleich 407,19 s. Höchste RSS 888,7 MiB.
- **Ergänzung.** Die ursprünglichen Läufe von #61 wurden ausschließlich gelesen. `constant` ergibt auf Quick 0,046549 / 0,032162 und auf Standard 0,056679 / 0,037009. Die 1.440 Standard-Vorhersagen von strongweight und axes stimmen mit Full-Fold 0 überein. Die innere Wahl brauchte 142,14 s bei 887,0 MiB und der zusätzliche Vergleich 293,78 s bei 567,3 MiB. Eine getrennte Rechnung aus den gespeicherten Einzelwerten bestätigte alle 44 geprüften Differenzen und Extremwerte. Beide Vorschauen für strongweight und die 720 gespeicherten Standard-Vorhersagen mit `distance` wurden erneut eingelesen und gegen die Quellmittel und Kalibrierungen geprüft.
- **Umgebung.** Ein CPU-Worker ohne GPU. Die PyWavelets-Distribution meldet 1.10.0, das Modul selbst 1.8.0. Das entspricht dem ursprünglichen Wavelet-Lauf. Der Abgleich auf Fold 0 ergab bitgleiche Mittelwerte.

[Zurück zur Entscheidungsvorlage](finalists.md)
