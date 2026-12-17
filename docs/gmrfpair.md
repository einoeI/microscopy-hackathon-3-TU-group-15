# GMRF als fester Zusatz zu strongweight · #87

**Der auf Train angepasste GMRF-Anteil schlägt strongweight (SW) und die einfache 1∶1-Mischung.** Auf 3.660 lokalen Fällen fällt die NRMSE von 0,056302 für SW über 0,056193 für 1∶1 auf **0,056017** für `gmrfpair`. Von der Verbesserung um 0,000285 liefert die Halbierung 0,000109. **0,000175 oder 61,6 % des Gesamtgewinns bleiben für den Fit.** Die Differenzen sind vor Rundung berechnet. Weder in Full noch ohne STEM kehrt eine einzelne Gruppenauslassung den Vorteil um. Alle vier Abstände übersteigen die zugehörigen Spannweiten.

**Unter den hier geprüften Verfahren bleibt [#76](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/blob/bcdf7e2/docs/regionweight.md) vorn.** Schon die Bildgewichtung L1 erreicht 0,055868, die regionale Hauptvariante L3 erreicht 0,055662. Ohne STEM liegen L1 und L3 bei 0,048805 und 0,048568 gegenüber 0,048975 für `gmrfpair`. #76 verwendet andere Mitglieder. Der direkte Abstand zum Paar lässt sich daher nicht allein der räumlichen Gewichtung zuschreiben. Beide festen Mischungen aus [#69](finalmix.md) liegen bei der NRMSE hinter dem Paar.

## Woher kommt der Gewinn?

Für jede Kombination aus Kanal und Maske bekommt der fertige SW-Mittelwert einen festen Anteil des anisotropen GMRF-Mittelwerts (G). Bei STEM und bei Scanabbruch (Cutoff) ist dieser Anteil immer null.

Auf den **20 erlaubten Zellen** mit 2.575 Fällen erreicht der Fit 0,036532 gegenüber 0,036959 für SW und 0,036795 für 1∶1. Derselbe Fit mit harmonic oder wavelet bleibt knapp hinter SW, der historische Zusatz biharmonic spart in Full nur 0,000007 ein. G allein kommt in den 20 Zellen auf 0,037980. Die einfache Glättung `patch_smooth` und die harmonische Rekonstruktion erklären den Gewinn ebenfalls nicht.

- In 17 von 20 Zellen schlägt der Fit SW, in 13 von 20 die Halbierung. **74,8 % des Nettoabstands zu 1∶1** stammen aus PFM-Amplitude mit `lakes` sowie KPFM mit `scan_lines` und `random_lines`. In genau diesen drei Zellen ist SW allein geringfügig besser als der Fit. Der Fit begrenzt hier den Schaden, den ein zu hoher GMRF-Anteil anrichtet. Die drei Zellen bleiben wie vorab festgelegt im Vergleich.
- Die zehn ausgeschlossenen Zellen tragen keinen NRMSE-Unterschied bei. Deshalb entspricht der Vorteil ohne STEM rechnerisch dem 1,25-Fachen des Full-Vorteils. Dieser Schnitt ist keine unabhängige Bestätigung. Durch die neue Kalibrierung steigt der CRPS bei `constant` für die 515 Cutoff-Fälle außerhalb von STEM trotz identischer Mittelwerte leicht von 0,064202 auf 0,064219.
- In Full senkt `distance` den CRPS des Fits von 0,036154 auf 0,033475. Die 90-%-Abdeckung geht dabei von 91,78 % auf 88,55 % zurück. Auf STEM-Cutoff steigt der CRPS von 0,088277 auf 0,094409. Keine der Beobachtungen ändert die Mischung oder die vorab festgelegte Auswertung.

<details><summary>Die 20 erlaubten Zellen mit NRMSE / CRPS bei constant und gepaarten NRMSE-Differenzen</summary>

| Kanal | Maske | Fälle | Fit | SW | 1∶1 | axes | Δ Fit − SW | Δ Fit − 1∶1 |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| afm_height | scan_lines | 105 | 0,010827/0,013704 | 0,011063/0,013558 | 0,010704/0,013583 | 0,011936/0,016027 | −0,0002359 | +0,0001234 |
| afm_height | random_lines | 105 | 0,009094/0,013351 | 0,009419/0,013354 | 0,009043/0,013300 | 0,021779/0,017049 | −0,0003252 | +0,0000509 |
| afm_height | lakes | 105 | 0,030281/0,020057 | 0,030427/0,020075 | 0,030248/0,020047 | 0,036301/0,024212 | −0,0001460 | +0,0000333 |
| afm_height | blobs | 105 | 0,011876/0,013894 | 0,012692/0,013976 | 0,011948/0,013864 | 0,017651/0,017149 | −0,0008152 | −0,0000713 |
| afm_height | dropped_pixels | 105 | 0,005190/0,012714 | 0,006048/0,012779 | 0,005491/0,012722 | 0,008814/0,015425 | −0,0008580 | −0,0003012 |
| pfm_amplitude | scan_lines | 105 | 0,047597/0,031309 | 0,047708/0,031319 | 0,047603/0,031434 | 0,051570/0,033597 | −0,0001111 | −0,0000057 |
| pfm_amplitude | random_lines | 105 | 0,043238/0,029346 | 0,043327/0,029389 | 0,043448/0,029548 | 0,049343/0,032184 | −0,0000890 | −0,0002100 |
| pfm_amplitude | lakes | 105 | 0,077675/0,046505 | 0,077635/0,046485 | 0,080046/0,047686 | 0,086523/0,051629 | +0,0000399 | −0,0023710 |
| pfm_amplitude | blobs | 105 | 0,054356/0,034542 | 0,054440/0,034541 | 0,054643/0,034837 | 0,061523/0,038381 | −0,0000835 | −0,0002861 |
| pfm_amplitude | dropped_pixels | 105 | 0,033475/0,025710 | 0,033986/0,025861 | 0,033466/0,025844 | 0,038501/0,028364 | −0,0005113 | +0,0000086 |
| topography | scan_lines | 255 | 0,028322/0,021469 | 0,028521/0,021630 | 0,028311/0,021466 | 0,033215/0,024185 | −0,0001988 | +0,0000105 |
| topography | random_lines | 255 | 0,018324/0,018757 | 0,018482/0,018837 | 0,018315/0,018761 | 0,030307/0,022503 | −0,0001588 | +0,0000088 |
| topography | lakes | 255 | 0,071123/0,039727 | 0,071709/0,040149 | 0,071152/0,039730 | 0,085218/0,048272 | −0,0005867 | −0,0000296 |
| topography | blobs | 255 | 0,027335/0,021409 | 0,028416/0,021770 | 0,027521/0,021465 | 0,040505/0,027066 | −0,0010814 | −0,0001855 |
| topography | dropped_pixels | 255 | 0,009577/0,016739 | 0,010423/0,016904 | 0,009914/0,016793 | 0,017390/0,019962 | −0,0008457 | −0,0003366 |
| kpfm | scan_lines | 50 | 0,052875/0,030419 | 0,052868/0,030442 | 0,054034/0,031005 | 0,055922/0,032271 | +0,0000071 | −0,0011590 |
| kpfm | random_lines | 50 | 0,040614/0,025406 | 0,040609/0,025448 | 0,041020/0,025606 | 0,045310/0,027564 | +0,0000049 | −0,0004059 |
| kpfm | lakes | 50 | 0,086957/0,047688 | 0,087658/0,048087 | 0,087088/0,047779 | 0,098708/0,054594 | −0,0007007 | −0,0001307 |
| kpfm | blobs | 50 | 0,045027/0,027167 | 0,046476/0,027796 | 0,045063/0,027220 | 0,053761/0,031479 | −0,0014494 | −0,0000362 |
| kpfm | dropped_pixels | 50 | 0,026880/0,020825 | 0,027278/0,020986 | 0,026850/0,020871 | 0,032988/0,023615 | −0,0003986 | +0,0000293 |

</details>

## Lokaler Vergleich

Bei NRMSE und CRPS sind kleinere Werte besser. **N** steht für NRMSE, **C** für `constant` und **D** für `distance`. Die Abdeckung des 90-%-Intervalls ist jeweils in Prozent angegeben. Die NRMSE ist für beide Kalibrierungen identisch.

### Quick, Standard und alle Rotationen

Quick verwendet die Tabelle von Fold 0 und eine eigene kleine Kalibrierung auf 60 Fällen. Die 30 Eingaben dienen dem technischen Abgleich. Standard ist Full-Fold 0 mit 720 Fällen. Die Folds verwenden jeweils alle 30 Zellen. Die ersten vier Folds umfassen je 24 Bilder, der letzte 26. Die ersten fünf Kennzahlen und die letzte Spalte gelten für den Fit, die drei N-Spalten für die genannten Vergleiche.

| Schnitt | Fälle | NRMSE | CRPS C | 90 % C | CRPS D | 90 % D | N SW | N 1∶1 | N axes | s¹ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Quick | 30 | 0,046149 | 0,032063 | 94,39 | 0,027881 | 90,09 | 0,046549 | 0,046325 | 0,053956 | 21,7 |
| Fold 0 (Standard) | 720 | 0,056416 | 0,036920 | 91,03 | 0,033602 | 86,76 | 0,056679 | 0,056768 | 0,071539 | 682,2 |
| Fold 1 | 720 | 0,056952 | 0,036209 | 89,77 | 0,032801 | 89,28 | 0,057136 | 0,056996 | 0,066604 | 677,8 |
| Fold 2 | 720 | 0,053732 | 0,035158 | 94,26 | 0,032472 | 93,43 | 0,054160 | 0,053842 | 0,062139 | 607,4 |
| Fold 3 | 720 | 0,060466 | 0,038255 | 88,64 | 0,036097 | 87,32 | 0,060712 | 0,060581 | 0,072279 | 567,9 |
| Fold 4 | 780 | 0,053780 | 0,034937 | 94,83 | 0,032989 | 85,65 | 0,054072 | 0,054038 | 0,062456 | 694,4 |
| Folds 0–1 | 1.440 | 0,056684 | 0,036565 | 90,40 | 0,033202 | 88,02 | 0,056908 | 0,056882 | 0,069071 | 1359,9 |
| Folds 2–4 | 2.220 | 0,055736 | 0,035966 | 92,67 | 0,033736 | 88,72 | 0,056059 | 0,055898 | 0,065381 | 1869,7 |
| Full | 3.660 | 0,056017 | 0,036154 | 91,78 | 0,033475 | 88,55 | 0,056302 | 0,056193 | 0,066813 | 3229,6 |

### Full auf 3.660 identischen Fällen

| Methode | NRMSE | CRPS C | 90 % C | CRPS D | 90 % D | s¹ |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **SW + G (Fit)** | 0,056017 | 0,036154 | 91,78 | 0,033475 | 88,55 | 3229,6 |
| SW | 0,056302 | 0,036240 | 91,77 | 0,033620 | 88,53 | 3439,7 |
| 1∶1 | 0,056193 | 0,036247 | 91,79 | 0,033562 | 88,55 | 3641,8 |
| t = 1 | 0,056983 | 0,036780 | 91,74 | 0,034064 | 88,52 | 1463,9 |
| SW + harmonic | 0,056310 | 0,036244 | 91,76 | 0,033626 | 88,53 | 3447,4 |
| SW + wavelet | 0,056305 | 0,036241 | 91,76 | 0,033624 | 88,53 | 3574,2 |
| SW + biharmonic | 0,056295 | 0,036234 | 91,77 | 0,033604 | 88,54 | 3618,8 |
| G allein | 0,063281 | 0,041407 | 91,56 | 0,038482 | 88,23 | 330,4 |
| harmonic | 0,060021 | 0,037980 | 91,54 | 0,035791 | 88,41 | 102,8 |
| wavelet | 0,059252 | 0,037683 | 91,55 | 0,035382 | 88,47 | 621,7 |
| biharmonic | 0,064528 | 0,042003 | 91,56 | 0,039144 | 88,24 | 424,6 |
| patch_smooth | 0,062635 | 0,040655 | 91,38 | 0,037918 | 88,20 | 132,8 |
| axes | 0,066813 | 0,043166 | 91,18 | 0,040400 | 88,59 | 13,3 |
| B (#69) | 0,057076 | 0,036947 | 91,70 | 0,034197 | 88,51 | 1795,7 |
| B4 (#69) | 0,057128 | 0,036987 | 91,69 | 0,034227 | 88,51 | 1331,6 |
| L1 (#76) | 0,055868 | 0,036074 | 91,79 | 0,033409 | 88,55 | 2306,8 |
| Haupt (#76) | 0,055662 | 0,035939 | 91,79 | 0,033260 | 88,54 | 2309,9 |

¹ Sekunden über die jeweiligen Validation-Fälle, ohne Training und Calibration. Für Quick sind die Fit-Zeiten direkt gemessen. Bei den sechs Zusatzvarianten auf Standard und Full sind es **Schätzungen** aus der Summe der archivierten Inferenzzeiten aktiver Mitglieder je Fall, ohne Mischung und Dateioperationen. Einzelverfahren, SW, B, B4 und #76 verwenden Zeiten aus ihren Läufen. Andere parallele Aufgaben auf dem Rechner können diese Werte verzerren.

### Teilmengen, Masken und Kanäle

Die fünf Kennzahlen des Fits stehen neben NRMSE / CRPS C auf denselben Fällen. Bei den Teilmengen erhalten nur die vertretenen Zellen Gewicht.

| Schnitt | Zellen | Fälle | NRMSE | CRPS C | 90 % C | CRPS D | 90 % D | SW N/C | 1∶1 N/C | axes N/C |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Alle | 30 | 3.660 | 0,056017 | 0,036154 | 91,78 | 0,033475 | 88,55 | 0,056302/0,036240 | 0,056193/0,036247 | 0,066813/0,043166 |
| Erlaubte Zellen | 20 | 2.575 | 0,036532 | 0,025537 | 95,60 | 0,021956 | 90,41 | 0,036959/0,025669 | 0,036795/0,025678 | 0,043863/0,029276 |
| Ohne STEM | 24 | 3.090 | 0,048975 | 0,031984 | 91,47 | 0,028713 | 89,56 | 0,049331/0,032091 | 0,049195/0,032100 | 0,056866/0,036178 |
| Ohne Cutoff | 25 | 3.050 | 0,043608 | 0,029578 | 95,63 | 0,026394 | 89,17 | 0,043950/0,029684 | 0,043819/0,029691 | 0,052334/0,034753 |
| STEM | 6 | 570 | 0,084185 | 0,052834 | 93,00 | 0,052522 | 84,54 | 0,084185/0,052834 | 0,084185/0,052834 | 0,106601/0,071116 |
| Cutoff ohne STEM | 4 | 515 | 0,111191 | 0,064219 | 70,80 | 0,062497 | 85,30 | 0,111191/0,064202 | 0,111191/0,064210 | 0,121878/0,070687 |
| STEM-Cutoff | 1 | 95 | 0,145554 | 0,088277 | 79,25 | 0,094409 | 86,29 | 0,145554/0,088277 | 0,145554/0,088277 | 0,208532/0,143403 |
| scan_lines | 5 | 610 | 0,042382 | 0,028491 | 96,20 | 0,025661 | 88,97 | 0,042490/0,028501 | 0,042588/0,028609 | 0,048283/0,032744 |
| random_lines | 5 | 610 | 0,036538 | 0,026489 | 97,46 | 0,022583 | 90,01 | 0,036652/0,026523 | 0,036650/0,026560 | 0,047315/0,031350 |
| lakes | 5 | 610 | 0,068422 | 0,040253 | 89,63 | 0,039109 | 86,96 | 0,068701/0,040417 | 0,068922/0,040506 | 0,080029/0,047709 |
| blobs | 5 | 610 | 0,041856 | 0,028496 | 96,51 | 0,025504 | 89,75 | 0,042542/0,028710 | 0,041972/0,028571 | 0,051249/0,033930 |
| dropped_pixels | 5 | 610 | 0,028841 | 0,024163 | 98,37 | 0,019112 | 90,15 | 0,029364/0,024271 | 0,028961/0,024211 | 0,034793/0,028032 |
| cutoff | 5 | 610 | 0,118064 | 0,069031 | 72,49 | 0,068880 | 85,50 | 0,118064/0,069017 | 0,118064/0,069023 | 0,139209/0,085230 |
| afm_height | 6 | 630 | 0,027186 | 0,021589 | 93,69 | 0,015645 | 88,92 | 0,027583/0,021593 | 0,027214/0,021555 | 0,035923/0,026857 |
| pfm_amplitude | 6 | 630 | 0,060925 | 0,038455 | 88,96 | 0,037106 | 86,36 | 0,061051/0,038483 | 0,061403/0,038777 | 0,067236/0,041817 |
| topography | 6 | 1.530 | 0,045720 | 0,031335 | 91,72 | 0,025544 | 91,44 | 0,046199/0,031529 | 0,045809/0,031353 | 0,055834/0,036168 |
| kpfm | 6 | 300 | 0,062069 | 0,036557 | 91,52 | 0,036557 | 91,52 | 0,062492/0,036761 | 0,062353/0,036714 | 0,068470/0,039870 |

Die Zellen der folgenden Tabellen geben NRMSE / CRPS C / CRPS D an. Die Zahl im Spaltenkopf zählt Fälle. Beide Abdeckungen, Laufzeiten und Fallmengen sind für jeden Schnitt im lokalen Bericht enthalten.

<details><summary>Alle Varianten in den vier entscheidenden Teilmengen</summary>

| Methode | Erlaubte Zellen · 2.575 | Ohne STEM · 3.090 | Ohne Cutoff · 3.050 | STEM-Cutoff · 95 |
| --- | ---: | ---: | ---: | ---: |
| **SW + G (Fit)** | 0,036532/0,025537/0,021956 | 0,048975/0,031984/0,028713 | 0,043608/0,029578/0,026394 | 0,145554/0,088277/0,094409 |
| SW | 0,036959/0,025669/0,022175 | 0,049331/0,032091/0,028894 | 0,043950/0,029684/0,026569 | 0,145554/0,088277/0,094409 |
| 1∶1 | 0,036795/0,025678/0,022088 | 0,049195/0,032100/0,028821 | 0,043819/0,029691/0,026499 | 0,145554/0,088277/0,094409 |
| t = 1 | 0,037980/0,026491/0,022848 | 0,050182/0,032767/0,029449 | 0,044767/0,030342/0,027107 | 0,145554/0,088277/0,094409 |
| SW + harmonic | 0,036971/0,025675/0,022185 | 0,049341/0,032096/0,028902 | 0,043959/0,029689/0,026577 | 0,145554/0,088277/0,094409 |
| SW + wavelet | 0,036963/0,025670/0,022182 | 0,049334/0,032093/0,028900 | 0,043953/0,029685/0,026574 | 0,145554/0,088277/0,094409 |
| SW + biharmonic | 0,036949/0,025660/0,022151 | 0,049323/0,032084/0,028874 | 0,043942/0,029677/0,026550 | 0,145554/0,088277/0,094409 |
| G allein | 0,037980/0,026836/0,022879 | 0,051294/0,033636/0,030033 | 0,048883/0,033470/0,029752 | 0,204906/0,134893/0,147445 |
| harmonic | 0,040859/0,027302/0,024284 | 0,052715/0,033574/0,030785 | 0,048329/0,031696/0,029091 | 0,144423/0,087244/0,093308 |
| wavelet | 0,039955/0,026980/0,023824 | 0,051956/0,033306/0,030395 | 0,047413/0,031339/0,028607 | 0,144393/0,087260/0,093284 |
| biharmonic | 0,039319/0,027441/0,023574 | 0,052714/0,034301/0,030785 | 0,050016/0,033995/0,030341 | 0,206700/0,135815/0,148428 |
| patch_smooth | 0,041035/0,027682/0,024361 | 0,053626/0,034253/0,031204 | 0,048473/0,032605/0,029149 | 0,200867/0,136083/0,147115 |
| axes | 0,043863/0,029276/0,025757 | 0,056866/0,036178/0,032968 | 0,052334/0,034753/0,031193 | 0,208532/0,143403/0,156080 |
| B (#69) | 0,036916/0,025685/0,022166 | 0,049310/0,032086/0,028874 | 0,044382/0,030150/0,026831 | 0,157603/0,098295/0,105468 |
| B4 (#69) | 0,036911/0,025692/0,022164 | 0,049362/0,032127/0,028903 | 0,044389/0,030162/0,026835 | 0,157639/0,098357/0,105547 |
| L1 (#76) | 0,036382/0,025459/0,021897 | 0,048805/0,031889/0,028636 | 0,043475/0,029511/0,026344 | 0,145503/0,088255/0,094337 |
| Haupt (#76) | 0,036123/0,025287/0,021711 | 0,048568/0,031734/0,028466 | 0,043253/0,029368/0,026187 | 0,145382/0,088104/0,094170 |

</details>

<details><summary>Alle Varianten je Fold</summary>

| Methode | Fold 0 · 720 | Fold 1 · 720 | Fold 2 · 720 | Fold 3 · 720 | Fold 4 · 780 |
| --- | ---: | ---: | ---: | ---: | ---: |
| **SW + G (Fit)** | 0,056416/0,036920/0,033602 | 0,056952/0,036209/0,032801 | 0,053732/0,035158/0,032472 | 0,060466/0,038255/0,036097 | 0,053780/0,034937/0,032989 |
| SW | 0,056679/0,037009/0,033770 | 0,057136/0,036305/0,032967 | 0,054160/0,035272/0,032639 | 0,060712/0,038317/0,036200 | 0,054072/0,035007/0,033111 |
| 1∶1 | 0,056768/0,037086/0,033770 | 0,056996/0,036214/0,032800 | 0,053842/0,035245/0,032557 | 0,060581/0,038304/0,036133 | 0,054038/0,035090/0,033130 |
| t = 1 | 0,057876/0,037725/0,034366 | 0,057394/0,036442/0,032984 | 0,054259/0,035668/0,032965 | 0,061459/0,038944/0,036756 | 0,055181/0,035816/0,033820 |
| SW + harmonic | 0,056674/0,037007/0,033770 | 0,057125/0,036303/0,032968 | 0,054167/0,035274/0,032645 | 0,060777/0,038346/0,036232 | 0,054058/0,035002/0,033108 |
| SW + wavelet | 0,056660/0,036999/0,033763 | 0,057116/0,036300/0,032965 | 0,054151/0,035269/0,032641 | 0,060801/0,038352/0,036238 | 0,054048/0,034997/0,033105 |
| SW + biharmonic | 0,056669/0,037003/0,033752 | 0,057135/0,036295/0,032943 | 0,054124/0,035259/0,032617 | 0,060753/0,038327/0,036202 | 0,054050/0,034997/0,033095 |
| G allein | 0,066566/0,044817/0,041112 | 0,063465/0,040088/0,036536 | 0,058776/0,038729/0,035922 | 0,067640/0,043208/0,040700 | 0,060838/0,040535/0,038392 |
| harmonic | 0,059568/0,038448/0,035713 | 0,060851/0,038191/0,035336 | 0,057926/0,036916/0,034576 | 0,065361/0,040435/0,038564 | 0,057751/0,036640/0,035375 |
| wavelet | 0,058764/0,038163/0,035245 | 0,060136/0,037885/0,034943 | 0,057135/0,036618/0,034194 | 0,064425/0,040076/0,038123 | 0,057113/0,036392/0,035001 |
| biharmonic | 0,067815/0,045437/0,041790 | 0,064276/0,040559/0,037082 | 0,060325/0,039371/0,036636 | 0,068850/0,043840/0,041388 | 0,062239/0,041150/0,039074 |
| patch_smooth | 0,066786/0,044577/0,041188 | 0,062341/0,039236/0,036158 | 0,058252/0,037716/0,035100 | 0,067707/0,042462/0,040249 | 0,058911/0,039587/0,037135 |
| axes | 0,071539/0,047561/0,044106 | 0,066604/0,041742/0,038503 | 0,062139/0,040065/0,037408 | 0,072279/0,045182/0,042913 | 0,062456/0,041630/0,039344 |
| B (#69) | 0,058740/0,038660/0,035236 | 0,057905/0,036609/0,033389 | 0,053961/0,035187/0,032552 | 0,061839/0,038884/0,036680 | 0,054071/0,035952/0,033602 |
| B4 (#69) | 0,058745/0,038661/0,035238 | 0,058030/0,036678/0,033450 | 0,053974/0,035206/0,032563 | 0,061958/0,038999/0,036759 | 0,054077/0,035954/0,033604 |
| L1 (#76) | 0,056111/0,036771/0,033487 | 0,056864/0,036168/0,032792 | 0,053631/0,035128/0,032437 | 0,060357/0,038175/0,036020 | 0,053643/0,034845/0,032905 |
| Haupt (#76) | 0,055906/0,036656/0,033352 | 0,056728/0,036055/0,032663 | 0,053353/0,034937/0,032241 | 0,060079/0,038008/0,035840 | 0,053484/0,034736/0,032782 |

</details>

<details><summary>Alle Varianten je Maske</summary>

| Methode | scan_lines · 610 | random_lines · 610 | lakes · 610 | blobs · 610 | dropped_pixels · 610 | cutoff · 610 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **SW + G (Fit)** | 0,042382/0,028491/0,025661 | 0,036538/0,026489/0,022583 | 0,068422/0,040253/0,039109 | 0,041856/0,028496/0,025504 | 0,028841/0,024163/0,019112 | 0,118064/0,069031/0,068880 |
| SW | 0,042490/0,028501/0,025672 | 0,036652/0,026523/0,022655 | 0,068701/0,040417/0,039349 | 0,042542/0,028710/0,025816 | 0,029364/0,024271/0,019353 | 0,118064/0,069017/0,068873 |
| 1∶1 | 0,042588/0,028609/0,025743 | 0,036650/0,026560/0,022633 | 0,068922/0,040506/0,039359 | 0,041972/0,028571/0,025588 | 0,028961/0,024211/0,019174 | 0,118064/0,069023/0,068873 |
| t = 1 | 0,043498/0,029213/0,026318 | 0,037304/0,027016/0,023027 | 0,071500/0,041976/0,040894 | 0,042560/0,029049/0,026036 | 0,028970/0,024456/0,019261 | 0,118064/0,068972/0,068845 |
| SW + harmonic | 0,042506/0,028507/0,025678 | 0,036653/0,026523/0,022656 | 0,068717/0,040430/0,039375 | 0,042556/0,028716/0,025822 | 0,029364/0,024271/0,019354 | 0,118064/0,069018/0,068873 |
| SW + wavelet | 0,042497/0,028496/0,025668 | 0,036632/0,026515/0,022649 | 0,068708/0,040427/0,039376 | 0,042561/0,028717/0,025824 | 0,029366/0,024270/0,019354 | 0,118064/0,069019/0,068874 |
| SW + biharmonic | 0,042467/0,028485/0,025633 | 0,036666/0,026529/0,022662 | 0,068679/0,040390/0,039289 | 0,042531/0,028710/0,025814 | 0,029364/0,024272/0,019353 | 0,118064/0,069017/0,068873 |
| G allein | 0,046090/0,031613/0,028012 | 0,040188/0,029622/0,024910 | 0,078965/0,046566/0,045618 | 0,047145/0,032387/0,028966 | 0,032028/0,027165/0,021256 | 0,135273/0,081089/0,082130 |
| harmonic | 0,045859/0,029904/0,027354 | 0,040160/0,028069/0,024647 | 0,073741/0,043374/0,043002 | 0,048563/0,031252/0,029051 | 0,033323/0,025882/0,021400 | 0,118481/0,069399/0,069290 |
| wavelet | 0,045027/0,029600/0,026947 | 0,039102/0,027724/0,024137 | 0,073282/0,043075/0,042642 | 0,047351/0,030762/0,028399 | 0,032304/0,025535/0,020911 | 0,118448/0,069402/0,069258 |
| biharmonic | 0,046724/0,031954/0,028342 | 0,040801/0,029976/0,025265 | 0,080135/0,047238/0,046343 | 0,048792/0,033068/0,029772 | 0,033628/0,027738/0,021984 | 0,137090/0,082044/0,083158 |
| patch_smooth | 0,045817/0,030734/0,027342 | 0,040158/0,028970/0,024642 | 0,074492/0,044417/0,043316 | 0,048577/0,032113/0,029053 | 0,033323/0,026791/0,021395 | 0,133441/0,080903/0,081758 |
| axes | 0,048283/0,032744/0,029148 | 0,047315/0,031350/0,027109 | 0,080029/0,047709/0,046636 | 0,051249/0,033930/0,030775 | 0,034793/0,028032/0,022297 | 0,139209/0,085230/0,086433 |
| B (#69) | 0,043044/0,028997/0,025977 | 0,037030/0,026947/0,022870 | 0,069622/0,041078/0,039932 | 0,042807/0,029105/0,025973 | 0,029409/0,024623/0,019402 | 0,120546/0,070933/0,071027 |
| B4 (#69) | 0,043075/0,029011/0,025991 | 0,037014/0,026952/0,022866 | 0,069689/0,041113/0,039960 | 0,042796/0,029109/0,025968 | 0,029373/0,024624/0,019392 | 0,120822/0,071114/0,071186 |
| L1 (#76) | 0,042291/0,028426/0,025605 | 0,036313/0,026388/0,022475 | 0,068453/0,040263/0,039194 | 0,041693/0,028409/0,025420 | 0,028625/0,024071/0,019025 | 0,117835/0,068885/0,068735 |
| Haupt (#76) | 0,042022/0,028286/0,025435 | 0,036290/0,026344/0,022453 | 0,067721/0,039839/0,038675 | 0,041623/0,028347/0,025364 | 0,028609/0,024024/0,019006 | 0,117710/0,068795/0,068628 |

</details>

## Wie stabil ist der Unterschied?

Nach der [vorab festgelegten Regel](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/87#issuecomment-7793739957) zählt der Fit nur, wenn er gegen **beide** einfacheren Varianten in Full und ohne STEM gewinnt. Der Vorteil muss jeweils größer sein als die Spannweite aller Gruppenauslassungen. Auch die ungünstigste Auslassung muss ein negatives Δ ergeben. Sonst gilt derselbe Test für 1∶1 gegen SW und im Zweifel bleibt SW. Die Kontrollen B und B4 aus #69 sowie L1 und L3 aus #76 ordnen den Betrag ein. Sie ändern diese Entscheidung nicht.

Δ ist der Wert der ersten Methode abzüglich des Werts der zweiten. Für jede Auslassung entfällt eine ganze Herkunftsgruppe gemeinsam in allen zugehörigen Kanälen. Bild- und Zellgewichte werden neu normiert. Tabellen, interne SW-Regel und Kalibrierung bleiben fest. Min. und Max. betreffen die Auslassungen, Δ N, Δ C und Δ D die vollständige jeweilige Fallmenge. N steht für NRMSE, C und D für den CRPS bei `constant` und `distance`.

| Paar | Schnitt | Gruppen | Δ N | Min. Δ N | Max. Δ N | Spannweite | Δ C | Δ D |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Fit − SW | Alle | 94 | −0,0002848 | −0,0003120 | −0,0002674 | 0,0000446 | −0,0000859 | −0,0001449 |
| Fit − SW | Ohne STEM | 75 | −0,0003560 | −0,0003900 | −0,0003342 | 0,0000558 | −0,0001074 | −0,0001812 |
| Fit − SW | Erlaubte Zellen | 75 | −0,0004272 | −0,0004680 | −0,0004011 | 0,0000669 | −0,0001324 | −0,0002189 |
| Fit − SW | Ohne Cutoff | 94 | −0,0003417 | −0,0003744 | −0,0003209 | 0,0000535 | −0,0001060 | −0,0001751 |
| Fit − 1∶1 | Alle | 94 | −0,0001755 | −0,0001998 | −0,0001549 | 0,0000449 | −0,0000928 | −0,0000868 |
| Fit − 1∶1 | Ohne STEM | 75 | −0,0002193 | −0,0002497 | −0,0001936 | 0,0000561 | −0,0001160 | −0,0001085 |
| Fit − 1∶1 | Erlaubte Zellen | 75 | −0,0002632 | −0,0002997 | −0,0002323 | 0,0000674 | −0,0001412 | −0,0001318 |
| Fit − 1∶1 | Ohne Cutoff | 94 | −0,0002106 | −0,0002398 | −0,0001858 | 0,0000539 | −0,0001129 | −0,0001054 |
| 1∶1 − SW | Alle | 94 | −0,0001093 | −0,0001428 | −0,0000788 | 0,0000640 | +0,0000069 | −0,0000581 |
| 1∶1 − SW | Ohne STEM | 75 | −0,0001366 | −0,0001786 | −0,0000985 | 0,0000800 | +0,0000086 | −0,0000727 |
| 1∶1 − SW | Erlaubte Zellen | 75 | −0,0001640 | −0,0002143 | −0,0001182 | 0,0000960 | +0,0000087 | −0,0000871 |
| 1∶1 − SW | Ohne Cutoff | 94 | −0,0001312 | −0,0001714 | −0,0000946 | 0,0000768 | +0,0000070 | −0,0000697 |
| Fit − B (#69) | Alle | 94 | −0,0010588 | −0,0011583 | −0,0009332 | 0,0002251 | −0,0007933 | −0,0007220 |
| Fit − B (#69) | Ohne STEM | 75 | −0,0003350 | −0,0004178 | −0,0002757 | 0,0001421 | −0,0001022 | −0,0001615 |
| Fit − B4 (#69) | Alle | 94 | −0,0011108 | −0,0012108 | −0,0009857 | 0,0002251 | −0,0008333 | −0,0007523 |
| Fit − B4 (#69) | Ohne STEM | 75 | −0,0003871 | −0,0004735 | −0,0003363 | 0,0001372 | −0,0001432 | −0,0001898 |
| Fit − L1 (#76) | Alle | 94 | +0,0001489 | +0,0001254 | +0,0001767 | 0,0000513 | +0,0000802 | +0,0000659 |
| Fit − L1 (#76) | Ohne STEM | 75 | +0,0001706 | +0,0001412 | +0,0002053 | 0,0000641 | +0,0000944 | +0,0000766 |
| Fit − Haupt (#76) | Alle | 94 | +0,0003548 | +0,0003320 | +0,0003811 | 0,0000491 | +0,0002149 | +0,0002147 |
| Fit − Haupt (#76) | Ohne STEM | 75 | +0,0004076 | +0,0003791 | +0,0004405 | 0,0000614 | +0,0002498 | +0,0002471 |

## Wie der Anteil entsteht

Die Frage kommt aus der [inneren Dreiteilung von Train 0 in #81](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/blob/4a7cec3/docs/audit.md#ein-zusätzlicher-anteil).
Dort lagen die NRMSE der 20 Zellen bei 0,035841 für SW, 0,035600 für 1∶1 und 0,035385 für den Fit.
Die Beschränkung auf diese Zellen war deshalb schon vor dem äußeren Vergleich bekannt.
Die [Vorabfestlegung](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/87#issuecomment-7793739957)
steht seit dem 17.12.2026 um 04:14 Uhr Wien im Issue. Die [fünf Tabellenprüfsummen](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/87#issuecomment-7793944768)
folgten um 04:25 Uhr, vor Quick und Validation. Die Gewichte blieben danach unverändert.

- [SW aus #61](strongweight.md) mischt je Bild mit Satz 3, zwei Prüfmasken und λ = 0,02.
  [Der Adapter](../research/gmrfpair.py) ergänzt dessen fertigen Mittelwert um G, den [anisotropen GMRF-Mittelwert aus #59 im Adapter von #69](../examples/finalmix_gmrf.py).
  Pro Kanal und Maskenart gilt für alle Pixel dasselbe **(1 − t) SW + t G**. Im Inneren werden Float32-Mittel in Float64 gemischt und einmal auf Float32 gerundet. Bei t = 0 läuft nur SW, bei t = 1 nur G. Zur Anwendung genügen die gespeicherte Tabelle und die sichtbare Eingabe.
- Die sechs STEM-Zellen einschließlich STEM-Cutoff und die übrigen vier Cutoff-Zellen übernehmen bei sämtlichen Zusatzvarianten das SW-Mittel bitgleich. `t = 1` gilt deshalb nur in den 20 erlaubten Zellen. Die uneingeschränkten Einzelverfahren stehen separat. Die drei weiteren Fits tauschen nur G gegen harmonic, wavelet oder die historische Kontrolle biharmonic aus. `patch_smooth` ist die Glättungskontrolle für #18. Weder räumliche Gewichte noch weitere Prüfmasken oder Daten aus #36 gehen ein.
- Für Validation k dient (k + 1) mod 5 ausschließlich als Calibration. Die übrigen drei Folds liefern den [Fit](../research/gmrfpair_fit.py). Für jeden Fall sind auf der künstlichen Testlücke H mit der Spannweite R vor H (ersatzweise 1) nur die drei Mittel von e², eu und u² nötig, wobei e = (SW − y) / R und u = (G − SW) / R gelten. Mit diesen Mitteln a, b und d ist die Fall-NRMSE $\sqrt{a+2tb+t^2d}$. Die Wurzel kommt **vor** der Mittelung über Fälle.
- Das bestehende [SciPy-Verfahren `minimize_scalar` mit `bounded`](https://docs.scipy.org/doc/scipy/reference/optimize.minimize_scalar-bounded.html) reicht für die konvexe Suche auf [0, 1] mit `xatol=1e-10`. Beide Endpunkte werden zusätzlich geprüft. Bei exaktem Gleichstand gewinnt der kleinere Anteil. Bei weniger als zwei Herkunftsgruppen, identischen Vorhersagen auf H oder konstantem Verlust gilt t = 0. Kein solcher Rückfall trat in den 100 zugelassenen G-Fits auf. Fehlende Fälle, nicht endliche Werte und abweichende Prüfsummen brechen den Lauf ab.
- Die [Gewichtung aus #39](../research/fixedweight_fit.py) mittelt zuerst die Wiederholungen eines Bildes je Zelle, dann die Bilder und zuletzt die vertretenen Zellen gleich. Full fasst die Bilder aller fünf Folds zusammen. Jede der fünf KPFM-Trainmengen stützt sich je erlaubter Maske auf **drei echte Paare**, sechs Bilder und 30 Fälle. Calibration und Validation haben jeweils nur ein Paar. Die 30 Wiederholungsfälle sind keine 30 unabhängigen Beobachtungen.
- [Kalibrierung](../research/gmrfpair_replay.py) für jeden fertigen Mittelwert und jede Rotation separat. `constant` schätzt die relative Streuung je Kanal. `distance` nach [#32](finalists.md) berücksichtigt die Maskenart und die Entfernung zu Beobachtungen, soweit die Gruppen reichen. B, B4 sowie L1 und die Hauptvariante aus #76 verwenden für Calibration und Validation die Mittelwerte desselben äußeren Modells. Alle vorhandenen `constant`-Zustände und nativen Validation-Metriken stimmen exakt überein.

### Grenzen

Die Basisresultate auf Fold 0 und 1 waren bekannt. Folds 2–4 enthalten Bilder der Parameterwahl auf Train 0 und sind rein beschreibend. Fold 0 ist für STEM untypisch. Die 19 Kacheln stammen aus nur zwei Frames ohne Einzelzuordnung. [Die Herkunftsprüfung in #28](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/blob/5637b5f/docs/provenance.md) lässt die 94 Gruppen unverändert. Weitere Abhängigkeiten bei AFM und PFM über Foldgrenzen hinweg sind möglich. Die Auslassungen prüfen die Empfindlichkeit gegenüber den bekannten Gruppen. Sie liefern kein Konfidenzintervall. Die lokale Normierung benutzt die vor H bekannte Spannweite. Der vollständige Wertebereich in den echten Lücken M ist unbekannt. Alle Ergebnisse sind explorativ.

## Verteilung und Pfade

Jeder zugelassene Anteil erhält in den Quartilen das gleiche Gewicht. Die zehn ausgeschlossenen Zellen pro Fold gehen hier nicht ein. Innen bedeutet 0 < t < 1. Die Kontrollen stehen jeweils über alle fünf Folds.

| Partner | Fits | t = 0 | Innen | t = 1 | Q1 | Median | Q3 | Mittel |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| G · Fold 0 | 20 | 1 | 17 | 2 | 0,254 | 0,492 | 0,700 | 0,493 |
| G · Fold 1 | 20 | 1 | 17 | 2 | 0,184 | 0,482 | 0,652 | 0,464 |
| G · Fold 2 | 20 | 1 | 17 | 2 | 0,266 | 0,447 | 0,637 | 0,462 |
| G · Fold 3 | 20 | 2 | 15 | 3 | 0,271 | 0,516 | 0,803 | 0,525 |
| G · Fold 4 | 20 | 0 | 18 | 2 | 0,328 | 0,487 | 0,748 | 0,520 |
| **SW + G (Fit)** | 100 | 5 | 84 | 11 | 0,254 | 0,480 | 0,695 | 0,493 |
| SW + harmonic | 100 | 76 | 24 | 0 | 0,000 | 0,000 | 0,000 | 0,027 |
| SW + wavelet | 100 | 55 | 45 | 0 | 0,000 | 0,000 | 0,068 | 0,060 |
| SW + biharmonic | 100 | 33 | 67 | 0 | 0,000 | 0,037 | 0,183 | 0,105 |

Die ersten fünf Zeilen der nächsten Tabelle zerlegen die 3.660 Fälle. Die weiteren Zeilen zeigen überlappende Diagnosen. Bei jeder Teilmaske werden Fit und `axes` auf **denselben H-Pixeln** verglichen, mit den unveränderten Streuungen des jeweiligen Falls. Die Pixelzahl dient als Größenangabe. Für die Metriken bleiben Wiederholungen, Bilder und vertretene Zellen maßgeblich. `axes N/C/D` nennt NRMSE und beide CRPS.

Bei 2.515 Fällen trägt G zum Fit bei. Der [GMRF-Solver](../examples/gmrf.py) übernimmt bei einer Tiefe über acht Pixeln die Achseninterpolation. Für 1.216 dieser Fälle meldet er mindestens einen Tiefenrückfall in der vereinigten Lücke M ∪ H. Nur 524 Fälle haben betroffene Pixel in H. Das sind 279.944 von 24.472.546 ausgewerteten H-Pixeln mit aktivem G (1,14 %). Auf diesen Pixeln beträgt die NRMSE der fertigen Mischung 0,070862 gegenüber 0,076243 für `axes`. Hier kann allein der SW-Anteil den Mittelwert gegenüber `axes` verändern. Es gab keinen verworfenen GMRF-Bereich.

`D` verwendet bei zu wenigen Herkunftsgruppen zuerst die Masken- und dann die Kanalstreuung. Die Zeilen für Cutoff zählen ab der ersten künstlich zurückgehaltenen Zeile. Die Pfade unter `sw/` betreffen Fälle mit positivem SW-Anteil. Dort sind auch die bereits in SW enthaltenen Verfahren ausgewiesen. Bei `pair_h`, `pair_w` und `pair_b` ist der Zusatzpartner harmonic, wavelet bzw. biharmonic. `only_g` steht für den eingeschränkten Endpunkt t = 1.

| Pfad | Fälle | H-Pixel | NRMSE | CRPS C | 90 % C | CRPS D | 90 % D | axes N/C/D |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| t = 0 im Fit | 60 | 1.138.277 | 0,072275 | 0,043110 | 84,21 | 0,043016 | 83,46 | 0,080654/0,047740/0,047770 |
| 0 < t < 1 | 2.135 | 18.353.923 | 0,040393 | 0,027049 | 95,13 | 0,024145 | 90,35 | 0,047853/0,030848/0,028021 |
| t = 1 im Fit | 380 | 6.118.623 | 0,009658 | 0,014434 | 99,36 | 0,006669 | 91,33 | 0,013670/0,017264/0,008628 |
| STEM inkl. Cutoff | 570 | 6.089.937 | 0,084185 | 0,052834 | 93,00 | 0,052522 | 84,54 | 0,106601/0,071116/0,070128 |
| Übriger Cutoff | 515 | 8.133.227 | 0,111191 | 0,064219 | 70,80 | 0,062497 | 85,30 | 0,121878/0,070687/0,069022 |
| G ohne Tiefenrückfall (Fall) | 1.299 | 14.212.887 | 0,031879 | 0,023565 | 96,80 | 0,019817 | 91,88 | 0,039579/0,027145/0,023494 |
| G mit Tiefenrückfall (Fall) | 1.216 | 10.259.659 | 0,036635 | 0,025053 | 95,92 | 0,021346 | 89,15 | 0,043592/0,028587/0,024936 |
| G gelöst auf H | 2.515 | 24.192.602 | 0,034857 | 0,024732 | 96,26 | 0,021122 | 90,68 | 0,042761/0,028642/0,025107 |
| G Tiefe auf H | 524 | 279.944 | 0,070862 | 0,044662 | 85,79 | 0,043132 | 87,97 | 0,076243/0,048347/0,046552 |
| D nach Abstand | 3.360 | 36.437.209 | 0,054480 | 0,036047 | 91,84 | 0,032697 | 87,82 | 0,066371/0,043982/0,040523 |
| D nach Maske | 79 | 25.767 | 0,046868 | 0,034502 | 92,64 | 0,032389 | 81,02 | 0,059345/0,041635/0,039789 |
| D nach Kanal | 300 | 3.371.011 | 0,062069 | 0,036557 | 91,52 | 0,036557 | 91,52 | 0,068470/0,039870/0,039870 |
| Cutoff Zeile 1–4 | 610 | 531.932 | 0,060984 | 0,035928 | 91,49 | 0,035249 | 89,44 | 0,131886/0,080340/0,079646 |
| Cutoff Zeile 5–8 | 606 | 528.397 | 0,088369 | 0,051274 | 81,52 | 0,051382 | 86,41 | 0,131939/0,080466/0,079981 |
| Cutoff Zeile 9–16 | 609 | 1.057.115 | 0,105519 | 0,061932 | 75,11 | 0,061171 | 86,23 | 0,133272/0,081353/0,081087 |
| Cutoff Zeile 17–32 | 610 | 1.904.288 | 0,115140 | 0,068209 | 71,59 | 0,067263 | 85,73 | 0,134352/0,082431/0,082989 |
| Cutoff ab Zeile 33 | 488 | 5.584.317 | 0,130179 | 0,079222 | 67,50 | 0,079721 | 84,44 | 0,140942/0,087397/0,089874 |

<details><summary>Alle weiteren Pfade des Fits einschließlich der internen SW-Kontrollen</summary>

| Pfad | Fälle | H-Pixel | NRMSE | CRPS C | 90 % C | CRPS D | 90 % D | axes N/C/D |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `direction/default` | 3 | 49.152 | 0,027295 | 0,018180 | 95,87 | 0,013653 | 90,79 | 0,026897/0,019432/0,014003 |
| `direction/visible` | 2.487 | 24.204.497 | 0,037191 | 0,025838 | 95,59 | 0,022269 | 90,31 | 0,044388/0,029528/0,026034 |
| `direction/visible_clipped` | 25 | 218.897 | 0,008647 | 0,013057 | 99,53 | 0,006384 | 98,92 | 0,021323/0,018681/0,010330 |
| `sw/active/biharmonic` | 237 | 1.044.622 | 0,025900 | 0,020851 | 97,29 | 0,015736 | 93,89 | 0,034554/0,024970/0,020355 |
| `sw/active/biharmonic+fourier` | 2 | 8.038 | 0,097509 | 0,058592 | 98,78 | 0,059641 | 75,62 | 0,123832/0,080085/0,098980 |
| `sw/active/biharmonic+fourier+harmonic` | 6 | 95.662 | 0,092175 | 0,052935 | 92,95 | 0,060619 | 95,69 | 0,111464/0,065948/0,082111 |
| `sw/active/biharmonic+fourier+harmonic+nlm` | 149 | 1.705.740 | 0,078312 | 0,049051 | 93,85 | 0,048861 | 86,75 | 0,090909/0,058846/0,058668 |
| `sw/active/biharmonic+fourier+nlm` | 43 | 204.222 | 0,099551 | 0,059443 | 90,41 | 0,059522 | 79,63 | 0,115444/0,070235/0,071086 |
| `sw/active/biharmonic+harmonic` | 428 | 4.370.034 | 0,053949 | 0,033644 | 91,90 | 0,031123 | 91,20 | 0,067536/0,042093/0,039368 |
| `sw/active/biharmonic+harmonic+nlm` | 1.310 | 15.391.604 | 0,054051 | 0,035184 | 91,53 | 0,033103 | 90,47 | 0,062042/0,040009/0,038656 |
| `sw/active/biharmonic+nlm` | 611 | 4.562.095 | 0,041834 | 0,030717 | 92,35 | 0,026648 | 93,84 | 0,050027/0,035141/0,031204 |
| `sw/active/fourier` | 2 | 23.499 | 0,261648 | 0,199885 | 57,09 | 0,195728 | 56,59 | 0,307933/0,241172/0,238877 |
| `sw/active/fourier+harmonic` | 20 | 304.047 | 0,118050 | 0,070008 | 85,80 | 0,071014 | 86,39 | 0,157767/0,099026/0,103598 |
| `sw/active/fourier+harmonic+nlm` | 218 | 2.692.152 | 0,080774 | 0,049935 | 94,57 | 0,050412 | 84,94 | 0,094292/0,060552/0,061086 |
| `sw/active/fourier+nlm` | 43 | 199.427 | 0,100408 | 0,057888 | 93,25 | 0,059834 | 81,12 | 0,117394/0,069722/0,074147 |
| `sw/active/harmonic` | 137 | 2.189.990 | 0,073382 | 0,044392 | 87,73 | 0,043379 | 93,81 | 0,096235/0,063003/0,061746 |
| `sw/active/harmonic+nlm` | 72 | 911.228 | 0,052399 | 0,034152 | 92,34 | 0,031452 | 90,76 | 0,056428/0,037964/0,036835 |
| `sw/active/nlm` | 2 | 13.004 | 0,034806 | 0,024643 | 98,45 | 0,029010 | 99,68 | 0,035976/0,027133/0,031443 |
| `sw/biharmonic/depth` | 1.555 | 14.796.494 | 0,053552 | 0,034510 | 92,26 | 0,032162 | 88,87 | 0,062269/0,039840/0,037596 |
| `sw/biharmonic/excursion` | 40 | 597.891 | 0,087142 | 0,054375 | 79,88 | 0,050631 | 78,06 | 0,091849/0,055612/0,052624 |
| `sw/biharmonic/excursion+depth` | 5 | 17.621 | 0,080601 | 0,045292 | 90,31 | 0,046934 | 95,04 | 0,084746/0,048071/0,050140 |
| `sw/biharmonic/pixels/depth` | 962 | 5.687.016 | 0,085150 | 0,052492 | 82,11 | 0,051453 | 87,05 | 0,092007/0,056983/0,056762 |
| `sw/biharmonic/pixels/excursion` | 39 | 483.548 | 0,082781 | 0,052401 | 81,24 | 0,049364 | 77,63 | 0,088718/0,054468/0,052404 |
| `sw/biharmonic/pixels/solved` | 2.758 | 21.211.453 | 0,049639 | 0,032124 | 94,32 | 0,029765 | 89,23 | 0,065202/0,041616/0,039141 |
| `sw/biharmonic/solved` | 1.186 | 11.970.011 | 0,042022 | 0,028682 | 96,27 | 0,025910 | 90,45 | 0,051010/0,033594/0,030537 |
| `sw/checks/2` | 3.280 | 33.715.364 | 0,059463 | 0,037683 | 91,20 | 0,035496 | 88,37 | 0,070625/0,044982/0,042707 |
| `sw/fourier/collinear` | 20 | 254.085 | 0,058547 | 0,043824 | 92,08 | 0,037032 | 99,41 | 0,071087/0,055799/0,046547 |
| `sw/fourier/lattice` | 332 | 3.522.971 | 0,100415 | 0,057975 | 91,53 | 0,059673 | 77,64 | 0,117795/0,070278/0,071941 |
| `sw/fourier/weak_peaks` | 131 | 1.455.731 | 0,066994 | 0,049225 | 93,90 | 0,045925 | 92,60 | 0,086645/0,067235/0,063200 |
| `sw/harmonic/solved` | 2.340 | 27.660.457 | 0,060186 | 0,037893 | 91,11 | 0,035871 | 87,77 | 0,071118/0,045171/0,043000 |
| `sw/inner_fourier/0_fits` | 223 | 2.350.726 | 0,060312 | 0,044363 | 95,66 | 0,041538 | 94,58 | 0,090672/0,071315/0,066910 |
| `sw/inner_fourier/1_fits` | 5 | 75.674 | 0,067634 | 0,044950 | 96,44 | 0,039609 | 94,17 | 0,209237/0,175806/0,159605 |
| `sw/inner_fourier/2_fits` | 342 | 3.663.537 | 0,102860 | 0,060238 | 90,77 | 0,061615 | 76,97 | 0,126609/0,078086/0,078935 |
| `sw/nlm/fallback/both_axes` | 480 | 262.231 | 0,067777 | 0,047250 | 84,85 | 0,046603 | 81,40 | 0,084586/0,058585/0,059995 |
| `sw/nlm/fallback/cutoff_median` | 402 | 5.736.874 | 0,116367 | 0,068140 | 71,33 | 0,068287 | 86,21 | 0,121680/0,071100/0,073934 |
| `sw/nlm/fallback/no_axis_median` | 25 | 210 | 0,060599 | 0,041605 | 91,25 | 0,039031 | 89,21 | 0,138197/0,100894/0,103881 |
| `sw/nlm/fallback/one_axis` | 496 | 582.860 | 0,050750 | 0,034291 | 90,84 | 0,031613 | 85,56 | 0,056385/0,038743/0,035990 |
| `sw/nlm/supported` | 2.440 | 19.097.297 | 0,048322 | 0,031470 | 94,79 | 0,029133 | 89,07 | 0,064562/0,041193/0,038714 |

</details>

<details><summary>Pfade der festen Mischungen, Vergleichsfits und Einzelverfahren</summary>

| Pfad | Fälle | H-Pixel | NRMSE | CRPS C | 90 % C | CRPS D | 90 % D | axes N/C/D |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `biharmonic/depth` | 1.233 | 8.459.368 | 0,099347 | 0,061846 | 81,58 | 0,061322 | 85,17 | 0,099347/0,061891/0,061360 |
| `biharmonic/excursion` | 45 | 602.095 | 0,093533 | 0,059190 | 81,82 | 0,058128 | 75,54 | 0,093533/0,059007/0,057534 |
| `biharmonic/solved` | 3.625 | 30.772.524 | 0,057059 | 0,037591 | 93,75 | 0,034505 | 88,54 | 0,064598/0,041851/0,038771 |
| `gmrf_aniso/direction/default` | 3 | 49.152 | 0,026664 | 0,018278 | 96,21 | 0,013251 | 91,13 | 0,026897/0,019432/0,014003 |
| `gmrf_aniso/direction/visible` | 3.627 | 39.497.097 | 0,063257 | 0,041369 | 91,57 | 0,038462 | 88,15 | 0,066718/0,043111/0,040362 |
| `gmrf_aniso/direction/visible_clipped` | 30 | 287.738 | 0,032437 | 0,027713 | 93,20 | 0,019077 | 96,97 | 0,045470/0,032272/0,024081 |
| `gmrf_aniso/gmrf_aniso/depth` | 2.072 | 22.100.244 | 0,058976 | 0,039009 | 92,29 | 0,036037 | 87,95 | 0,062725/0,040808/0,038027 |
| `gmrf_aniso/gmrf_aniso/solved` | 1.588 | 17.733.743 | 0,043734 | 0,031036 | 96,66 | 0,027009 | 90,33 | 0,048801/0,032796/0,029060 |
| `gmrf_aniso/gmrf_pixels/depth` | 1.258 | 8.917.804 | 0,099275 | 0,061857 | 81,13 | 0,061270 | 84,76 | 0,099275/0,061847/0,061332 |
| `gmrf_aniso/gmrf_pixels/solved` | 3.659 | 30.916.183 | 0,054249 | 0,036006 | 94,17 | 0,032851 | 88,70 | 0,064545/0,041784/0,038696 |
| `half/direction/default` | 3 | 49.152 | 0,026416 | 0,017867 | 96,10 | 0,013231 | 91,10 | 0,026897/0,019432/0,014003 |
| `half/direction/visible` | 2.547 | 25.342.774 | 0,036854 | 0,025698 | 95,60 | 0,022108 | 90,27 | 0,043839/0,029267/0,025762 |
| `half/direction/visible_clipped` | 25 | 218.897 | 0,008798 | 0,013060 | 99,55 | 0,006406 | 99,00 | 0,021323/0,018681/0,010330 |
| `half/gmrf_aniso/depth` | 1.253 | 10.771.974 | 0,035935 | 0,024692 | 96,02 | 0,020962 | 89,20 | 0,042588/0,028057/0,024395 |
| `half/gmrf_aniso/solved` | 1.322 | 14.838.849 | 0,031093 | 0,023229 | 97,06 | 0,019463 | 92,09 | 0,038868/0,026805/0,023153 |
| `half/gmrf_pixels/depth` | 545 | 289.968 | 0,073266 | 0,046247 | 84,68 | 0,044672 | 86,70 | 0,076499/0,048571/0,046734 |
| `half/gmrf_pixels/solved` | 2.575 | 25.320.855 | 0,034478 | 0,024565 | 96,30 | 0,020941 | 90,67 | 0,042239/0,028387/0,024845 |
| `half/t/cutoff` | 515 | 8.133.227 | 0,111191 | 0,064210 | 70,90 | 0,062489 | 85,34 | 0,121878/0,070687/0,069022 |
| `half/t/interior` | 2.575 | 25.610.823 | 0,036795 | 0,025678 | 95,61 | 0,022088 | 90,40 | 0,043863/0,029276/0,025757 |
| `half/t/stem` | 570 | 6.089.937 | 0,084185 | 0,052834 | 93,00 | 0,052522 | 84,54 | 0,106601/0,071116/0,070128 |
| `harmonic/solved` | 3.660 | 39.833.987 | 0,060021 | 0,037980 | 91,54 | 0,035791 | 88,41 | 0,066813/0,043166/0,040400 |
| `only_g/direction/default` | 3 | 49.152 | 0,026664 | 0,017942 | 96,11 | 0,013251 | 91,13 | 0,026897/0,019432/0,014003 |
| `only_g/direction/visible` | 2.547 | 25.342.774 | 0,038054 | 0,026514 | 95,42 | 0,022871 | 90,18 | 0,043839/0,029267/0,025762 |
| `only_g/direction/visible_clipped` | 25 | 218.897 | 0,007926 | 0,013060 | 99,59 | 0,006441 | 99,24 | 0,021323/0,018681/0,010330 |
| `only_g/gmrf_aniso/depth` | 1.253 | 10.771.974 | 0,037059 | 0,025427 | 95,85 | 0,021644 | 89,16 | 0,042588/0,028057/0,024395 |
| `only_g/gmrf_aniso/solved` | 1.322 | 14.838.849 | 0,031893 | 0,023896 | 96,83 | 0,020039 | 92,03 | 0,038868/0,026805/0,023153 |
| `only_g/gmrf_pixels/depth` | 545 | 289.968 | 0,076499 | 0,048286 | 84,02 | 0,046660 | 86,12 | 0,076499/0,048571/0,046734 |
| `only_g/gmrf_pixels/solved` | 2.575 | 25.320.855 | 0,035651 | 0,025379 | 96,12 | 0,021711 | 90,57 | 0,042239/0,028387/0,024845 |
| `only_g/t/cutoff` | 515 | 8.133.227 | 0,111191 | 0,064146 | 71,43 | 0,062454 | 85,52 | 0,121878/0,070687/0,069022 |
| `only_g/t/one` | 2.575 | 25.610.823 | 0,037980 | 0,026491 | 95,43 | 0,022848 | 90,31 | 0,043863/0,029276/0,025757 |
| `only_g/t/stem` | 570 | 6.089.937 | 0,084185 | 0,052834 | 93,00 | 0,052522 | 84,54 | 0,106601/0,071116/0,070128 |
| `pair_b/biharmonic/depth` | 489 | 259.623 | 0,070313 | 0,044368 | 85,60 | 0,043007 | 89,20 | 0,076029/0,048422/0,046633 |
| `pair_b/biharmonic/excursion` | 19 | 98.716 | 0,045035 | 0,029351 | 97,32 | 0,028375 | 83,04 | 0,049850/0,032047/0,030186 |
| `pair_b/biharmonic/solved` | 1.921 | 15.701.516 | 0,037817 | 0,026001 | 95,42 | 0,022468 | 90,20 | 0,045649/0,030078/0,026605 |
| `pair_b/t/cutoff` | 515 | 8.133.227 | 0,111191 | 0,064202 | 70,88 | 0,062489 | 85,35 | 0,121878/0,070687/0,069022 |
| `pair_b/t/interior` | 1.930 | 16.059.855 | 0,040284 | 0,027213 | 94,64 | 0,023723 | 89,91 | 0,047377/0,031019/0,027564 |
| `pair_b/t/stem` | 570 | 6.089.937 | 0,084185 | 0,052834 | 93,00 | 0,052522 | 84,54 | 0,106601/0,071116/0,070128 |
| `pair_b/t/zero` | 645 | 9.550.968 | 0,038868 | 0,027025 | 95,58 | 0,023805 | 90,40 | 0,045482/0,030557/0,027200 |
| `pair_h/harmonic/solved` | 480 | 1.639.021 | 0,055238 | 0,032798 | 92,87 | 0,032309 | 91,57 | 0,063094/0,037224/0,036899 |
| `pair_h/t/cutoff` | 515 | 8.133.227 | 0,111191 | 0,064203 | 70,87 | 0,062489 | 85,35 | 0,121878/0,070687/0,069022 |
| `pair_h/t/interior` | 480 | 1.639.021 | 0,055238 | 0,032798 | 92,87 | 0,032309 | 91,57 | 0,063094/0,037224/0,036899 |
| `pair_h/t/stem` | 570 | 6.089.937 | 0,084185 | 0,052834 | 93,00 | 0,052522 | 84,54 | 0,106601/0,071116/0,070128 |
| `pair_h/t/zero` | 2.095 | 23.971.802 | 0,035133 | 0,024867 | 95,98 | 0,021105 | 90,65 | 0,041936/0,028351/0,024537 |
| `pair_w/t/cutoff` | 515 | 8.133.227 | 0,111191 | 0,064204 | 70,87 | 0,062490 | 85,34 | 0,121878/0,070687/0,069022 |
| `pair_w/t/interior` | 850 | 4.556.038 | 0,051677 | 0,031497 | 93,29 | 0,030727 | 89,81 | 0,059059/0,035555/0,034887 |
| `pair_w/t/stem` | 570 | 6.089.937 | 0,084185 | 0,052834 | 93,00 | 0,052522 | 84,54 | 0,106601/0,071116/0,070128 |
| `pair_w/t/zero` | 1.725 | 21.054.785 | 0,031117 | 0,023389 | 96,15 | 0,018868 | 90,12 | 0,037650/0,026834/0,022209 |
| `pair_w/wavelet/limit` | 850 | 4.556.038 | 0,051677 | 0,031497 | 93,29 | 0,030727 | 89,81 | 0,059059/0,035555/0,034887 |
| `wavelet/limit` | 3.654 | 39.733.650 | 0,059281 | 0,037734 | 91,53 | 0,035427 | 88,45 | 0,066807/0,043158/0,040391 |
| `wavelet/tolerance` | 6 | 100.337 | 0,111696 | 0,057879 | 84,79 | 0,060295 | 94,53 | 0,160861/0,102367/0,097835 |

</details>

## Technischer Nachweis

- Die [echte Quick-Ausführung](../research/gmrfpair.py) umfasste 60 Kalibrierfälle und 30 Validation-Fälle je Methode über alle Zellen, ohne Fehler. SW, der G-Mittelwertadapter und die fertige Mischung stimmen für alle 30 sichtbaren Eingaben bitgleich mit der Wiedergabe aus den Archiven überein. Das gilt auch für die einzeln nachgeprüften Mitglieder, die an einem Endpunkt während der Inferenz übersprungen werden.
- Quick dauerte als vollständiger CLI-Lauf mit `axes` 79,43 s. Für die 30 Vorhersagen selbst wurden **21,73 s** für den Fit und **0,10 s** für `axes` gemessen. Der Zeitvergleich der archivierten Mittelwerte in den Tabellen ist davon getrennt.
- [Tests zum Fit](../tests/test_gmrfpair.py) prüfen alle Rollen, Gruppen, Bildgewichtung, beide Endpunkte samt ausgelassenem Partner, die bekannte Innenlösung, konstante Eingaben und die bitweise Identität der zehn ausgeschlossenen Zellen. [Tests der Auswertung](../tests/test_gmrfpair_score.py) und [des Berichts](../tests/test_gmrfpair_report.py) prüfen unter anderem H-Teilmengen, geänderte Streuung bei unverändertem Mittel, Archive, Auslassungen, strikte Schwellen und die Exportsperre.

Auf denselben 30 Quick-Eingaben reproduzierten auch die Originaladapter für `gmrf_aniso`, wavelet, patch_smooth, harmonic und biharmonic ihre archivierten Float32-Mittel bitgenau. Der Originaladapter aus #59 rechnete seine native Varianz mit. Die Gegenprobe verglich ausschließlich die Mittelwerte und berechnete keine neuen Scores. Ein zweiter Rechenweg über Bildmittel je Methode bestätigte 272 Kombinationen aus Methode und Teilmenge und alle 6.069 Kombinationen aus Auslassung und Kontrast für NRMSE, beide CRPS und beide Abdeckungen. Alle **5.040** gespeicherten Standarddateien bestanden die Prüfung auf Fall, Hash, sichtbare Messwerte, Mittelwert, Streuungen und Kennzahlen.

Am Arbeitsstand bestanden 560 Tests. Das optionale Testmodul für #40 wurde wegen fehlendem PyTorch übersprungen. In einer isolierten Kopie mit Stand `9125e78` bestanden zusätzlich alle 43 neu hinzugekommenen Tests für #29 und #76. Ruff und Formatprüfung bestanden für die zehn neuen Python-Dateien. Ruff meldete im gesamten Repository fünf bestehende Befunde in den unveränderten Dateien `examples/biharmonic.py`, `examples/gmrf.py` und `tests/test_harmonic.py`.

Gemessen mit Python 3.14.4, einem CPU-Prozess und einem Rechenthread, ohne GPU. Die Zeit pro Schritt umfasst die Ausführung des jeweiligen Kommandos einschließlich der Prüfungen und Dateioperationen. RSS bezeichnet den Spitzenwert dieses Prozesses.

| Schritt | Sekunden | RSS in MiB |
|---|---:|---:|
| Vorbereitung v3 | 31,22 | 161,3 |
| Eingangskontrolle | 40,82 | 502,3 |
| Alle fünf Tabellen einschließlich Kontrollfits | 25,60 | 408,8 |
| Quick mit echten Adaptern und axes | 79,43 | 550,6 |
| Kalibrierung beider Arten | 247,20 | 503,3 |
| Gepaarte Auswertung einschließlich Speichern von Standard | 983,79 | 548,8 |
| Bericht und Auslassungen | 21,92 | 474,0 |
| Lokaler Originalexport | 75,82 | 577,3 |
| Zusätzlicher Abgleich der fünf Originaladapter | 14,15 | 691,3 |

Alle Schritte zusammen beanspruchen rund **1,4 GiB** lokalen Speicherplatz einschließlich Arbeitskopie, Zusatzumgebung und Vorschau. Die Standardvorhersagen belegen davon rund 1.167 MiB. Der höchste gemessene Prozessverbrauch liegt bei 691,3 MiB. Die Prüfsummen von Kalibrierung, Auswertung und Bericht für diesen Lauf sind im lokalen Nachweis über `calibration.json`, `scores/receipt.json` und `report.json` miteinander verknüpft.

## Lokale Vorschau für die Originale

Weil der Fit die vorab festgelegte Regel gegen beide Kontrollen erfüllt, hat der [lokale Export](../research/gmrfpair_export.py) alle **122 Originale** mit dem arithmetischen Mittel der fünf Tabellen verarbeitet. Für die Streuung wurden die fünf getrennten Calibration-Mengen mit ihren jeweils zugehörigen Fold-Mitteln in einem `distance`-Kalibrator zusammengeführt. Jedes Bild und jeder Kalibrierfall geht einmal ein. Diese Vorschau hat keine unabhängige Wertung. KPFM verfügt dabei über fünf Herkunftsgruppen statt einer wie in der Kalibrierung jeder Rotation.

| Kanal | Originale | Lückenpixel |
|---|---:|---:|
| AFM-Höhe | 21 | 284.497 |
| PFM-Amplitude | 21 | 281.463 |
| Topografie | 51 | 693.587 |
| KPFM | 10 | 121.937 |
| STEM | 19 | 273.925 |
| Gesamt | 122 | 1.655.409 |

Die [Paketprüfung aus #32](../research/finalists_export.py) bestätigt unveränderte Messwerte, korrekte Maskenreihenfolge, endliche Float32-Felder, positive Streuungen an allen fehlenden Pixeln und bitgleiche gepackte Werte. Der lokale Nachweis `previews/gmrfpair/<Paket-ID>/proposal.json` bindet die zehn NPZ-Dateien, `model.pt` und `training.json`. Paket-ID `a8d0a3d9310f787f1bdb5986919c13dff2c08a7310ef6d3edaaeeb95b4f7e61b`. Keine Übertragung an den Challenge-Server.

## Reproduktion

Vorausgesetzt sind die [Offline-Umgebung](OFFLINE.md), die lokalen Challenge-Daten und die unveränderten Originalablagen. Die Eingangsprüfungen binden auch Ressourcenpfade, relative Verweise, Checkpoints, Softwarestände und Falllisten. Die eingefrorenen Ablagen müssen über die gespeicherten Verweise erreichbar sein. Eine neue Laufkennung ist kein Ersatz für die hier geprüfte Quelle.

| Eingabe | Erforderlicher Stand |
|---|---|
| `SOURCE` | Challenge-Daten für v3, Seed 152026, SHA-256 `a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615` |
| `SW` | [#61](strongweight_oof.md), `full-58d8efdf085e8c1f` samt Float32-Mitteln. Sammelhash `9e69f31fba26f602a10d26a11a267d5a7896b5ee469381b756f0ae246e6f469d` |
| `BANK` | [#69](finalmix.md#reproduktion), Wurzel mit Index, Einzelmitteln und `full-a1febea2fe4ce67e` für B und B4. Indexhash `08f96ba32baafbcb75b32af622c7062b7aa3267c74f494a2756858e59cb9e29d` |
| `REGION` | [#76](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/76), `full-2d5380123a07afb4` mit Prüfmaskenindex und Modellen im übergeordneten Laufordner |
| Fall-ID-Hashes | Quick `0ca354ffdd83ba5145fc040dfb8d48bdf216834ea19b6cb6ded49cf6ec602261`, Standard `dc6e5098b5c0c4c7c49ae03f8f6a31af147a282cbaf52049b0a4679fa46808bf`, Full `2cfd5b3a51930dcbab93ed0fc7c5111ddf8386996f7f9aa517d486805471dc9f` |

Bei #69 ist [der ältere CS-Stand erforderlich](finalmix.md#feste-quellstände-und-prüfungen). Der neuere Quellhash auf `main` wurde vom Leser abgewiesen. Deshalb verwendet nur die isolierte Lesekopie den CS-Code der Messung `a322ecc`. CS ist kein neuer Partner. Der [Vorabcheck](../research/gmrfpair_inputs.py) prüft den vollständigen Index, die Rollen, H, Eingabe- und Modellhashes sowie alle benutzten Mittel. Die drei Referenzläufe stimmen bei `axes` auf allen neun Metriken je Fall überein.

Bash am Stand dieser Änderung auf Basis `e4866f6`. `PY` ist der absolute Pfad zum Offline-Python, `OUT` ein neuer privater Laufordner. Die Verzeichnisse in der Tabelle zuvor als absolute Pfade setzen. Die eigene Paketumgebung ergänzt die Referenzumgebung. Bei vorhandenen Wheels sind die Installation mit `PIP_NO_INDEX=1` und einem lokalen `PIP_FIND_LINKS` sowie der gesamte Lauf offline möglich.

```bash
set -euo pipefail
umask 077
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
export NUMEXPR_NUM_THREADS=1 BLIS_NUM_THREADS=1 CUDA_VISIBLE_DEVICES=""
export PYTHONDONTWRITEBYTECODE=1
mkdir -p "$OUT"/{stage69,stage76}
"$PY" -m venv --without-pip "$OUT/venv"
V="$OUT/venv/bin/python"
site=$("$V" -c 'import sysconfig; print(sysconfig.get_path("purelib"))')
"$PY" -c 'import sysconfig; print(sysconfig.get_path("purelib"))' > "$site/base.pth"
"$PY" -m pip --python "$V" install --no-deps -r configs/gmrfpair-requirements.txt
"$PY" -m pip --python "$V" check
"$V" -m pytest -q
local_args=(--root "$OUT" --source "$SOURCE")
inputs=("--sw" "$SW" "--bank" "$BANK" "--region" "$REGION")
"$PY" -m trustfill prepare "${local_args[@]}"

git archive HEAD configs examples research trustfill challenge/scoring_client.py |
    tar -x -C "$OUT/stage69"
git show 412c3546efc100f9c9d282384cbff3adf75b3d38:examples/cs.py > "$OUT/stage69/examples/cs.py"
git archive 10638fefe72b1b86d13ff1261acb55a54de076d0 configs examples research trustfill |
    tar -x -C "$OUT/stage76"
(
    cd "$OUT/stage69"
    "$V" -m research.gmrfpair_inputs "${local_args[@]}" "${inputs[@]}"
    "$V" -m research.gmrfpair_fit "${local_args[@]}" "${inputs[@]}"
)
gmrfpair_sha256() { sha256sum "$1" | cut -d' ' -f1; }
freeze=$(gmrfpair_sha256 "$OUT/gmrfpair/freeze.json")
sha256sum "$OUT"/gmrfpair/{0..4}/model.pt
```

Vor jeder Auswertung die fünf SHA-256 mit der [Festlegung im Issue](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/87#issuecomment-7793944768) abgleichen. Je Tabelle liegt `model.pt` neben `training.json`. Der gemeinsame Nachweis des dokumentierten Laufs ist `9da033d5561d6b2b06429d7943822fa96b7ed5118077cdc433129056025a97cb`. Er enthält Zeit, Laufdauer und Modellpfade und wechselt bei einer Reproduktion.

```bash
"$V" -m trustfill run "${local_args[@]}" --mode quick --config "$OUT/quick.json" \
    --workers 1 --no-plots
quick=("$OUT"/quick-*)
test "${#quick[@]}" -eq 1
replay=("${local_args[@]}" "${inputs[@]}" --quick "${quick[0]}" --freeze "$freeze")
cd "$OUT/stage69"
"$V" -m research.gmrfpair_replay "${replay[@]}"
"$V" -m research.gmrfpair_score "${replay[@]}" --calibration "$(gmrfpair_sha256 "$OUT/calibration.json")"
"$V" -m research.gmrfpair_report "${local_args[@]}" --freeze "$freeze"
if "$V" -c 'import json,sys; sys.exit(json.load(open(sys.argv[1]))["winner"] != "gmrfpair")' "$OUT/report.json"
then
    "$V" -m research.gmrfpair_export "${local_args[@]}" --freeze "$freeze" \
        --report "$(gmrfpair_sha256 "$OUT/report.json")"
fi
```

[Der Auswertungsdurchgang](../research/gmrfpair_score.py) sichert jeden abgeschlossenen Fold mit Prüfsumme und verweigert den erneuten Start nach Abschluss. Standard ist exakt die erste Full-Partition. `standard/<Methode>/0/<Fall-ID>.npz` enthält `mean`, `std` für `constant`, `std_distance`, Kennzahlen und Metadaten für die sechs Zusatzvarianten und `axes`. Die Referenzarchive bleiben an ihren Originalorten. Der [Bericht](../research/gmrfpair_report.py) prüft die gespeicherten Fälle und erzeugt `report.json` mit allen Schnitten und Pfaden sowie `omissions.json` mit den einzelnen Gruppenauslassungen. Sämtliche Modelle, Fallwerte, Streuungen und Vorhersagen bleiben lokal.
