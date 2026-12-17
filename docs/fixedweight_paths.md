# Welche Pfade nimmt die feste Mischung? · #39

[Ergebnisse und Reproduktion](fixedweight.md) · [Berechnung der Pfade](../research/fixedweight_metrics.py) · [Abgleich mit der Ablage](../research/fixedweight_report.py)

Die Spalten **Mischung** und **axes** enthalten jeweils **NRMSE / CRPS** auf denselben Fällen oder denselben Pixeln von H. In jeder Zeile wird die gesamte Mischung bewertet, auch wenn der Pfad nur ein Mitglied betrifft. Ein Mitglied ist aktiv, sobald sein Gewicht positiv ist. Die getrennt auf Calibration ermittelten Streuungen bleiben innerhalb jeder Teilmenge unverändert.

Wir mitteln über vorhandene Wiederholungen, dann Bilder und dann die vertretenen Kanal-Masken-Zellen. Fall- und Pixelzahlen beschreiben die Größe der Teilmenge. Verschiedene Pfade können dasselbe Bild und dieselben Pixel enthalten. Angegeben sind alle beobachteten Pfade. Standard entspricht Fold 0 und geht auch in Full ein. Die lokalen Daten unter `comparison.json` enthalten die einzelnen Folds.

## Gewichtsschätzung und Kandidaten

Unter vier Herkunftsgruppen verwendet die Mischung den gemeinsamen Gewichtsvektor des Kanals. Das betrifft in jedem Fold KPFM und STEM. Für alle anderen Kanäle stehen je Maskenart genügend Gruppen zur Verfügung. Der einzige Fall mit genau einem aktiven Verfahren ist AFM-Höhe bei Cutoff in Quick. Dort bleibt nur harmonic.

| Pfad | Lauf | Fälle | Zellen | Mischung | axes |
| --- | --- | ---: | ---: | ---: | ---: |
| Kanal und Maske | Quick | 18 | 18 | 0,035317 / 0,027315 | 0,040699 / 0,030087 |
| Kanal und Maske | Standard | 540 | 18 | 0,051550 / 0,033800 | 0,058999 / 0,037918 |
| Kanal und Maske | Full | 2.790 | 18 | 0,045330 / 0,030669 | 0,052998 / 0,034948 |
| Rückfall auf Kanal | Quick | 12 | 12 | 0,068487 / 0,042923 | 0,073842 / 0,044617 |
| Rückfall auf Kanal | Standard | 180 | 12 | 0,071245 / 0,046673 | 0,090349 / 0,062026 |
| Rückfall auf Kanal | Full | 870 | 12 | 0,075857 / 0,046816 | 0,087536 / 0,055493 |
| ↳ KPFM | Quick | 6 | 6 | 0,067761 / 0,039670 | 0,071490 / 0,041990 |
| ↳ KPFM | Standard | 60 | 6 | 0,069886 / 0,041063 | 0,076274 / 0,044773 |
| ↳ KPFM | Full | 300 | 6 | 0,063483 / 0,037159 | 0,068470 / 0,039870 |
| ↳ STEM | Quick | 6 | 6 | 0,069213 / 0,046176 | 0,076194 / 0,047244 |
| ↳ STEM | Standard | 120 | 6 | 0,072604 / 0,052284 | 0,104425 / 0,079280 |
| ↳ STEM | Full | 570 | 6 | 0,088232 / 0,056473 | 0,106601 / 0,071116 |
| 1 aktiv | Quick | 1 | 1 | 0,091712 / 0,052541 | 0,097993 / 0,056199 |
| 2 aktiv | Quick | 3 | 3 | 0,007542 / 0,017680 | 0,013715 / 0,020383 |
| 2 aktiv | Standard | 310 | 11 | 0,052369 / 0,039395 | 0,073652 / 0,055904 |
| 2 aktiv | Full | 995 | 12 | 0,058514 / 0,039555 | 0,073080 / 0,049575 |
| 3 aktiv | Quick | 13 | 13 | 0,045097 / 0,032957 | 0,050366 / 0,034802 |
| 3 aktiv | Standard | 100 | 5 | 0,034409 / 0,024581 | 0,039517 / 0,027986 |
| 3 aktiv | Full | 680 | 15 | 0,064132 / 0,043685 | 0,075328 / 0,052339 |
| 4 aktiv | Quick | 9 | 9 | 0,055112 / 0,033989 | 0,060548 / 0,036676 |
| 4 aktiv | Standard | 230 | 7 | 0,077798 / 0,046281 | 0,086305 / 0,051164 |
| 4 aktiv | Full | 890 | 20 | 0,058345 / 0,037983 | 0,068451 / 0,044595 |
| 5 aktiv | Quick | 3 | 3 | 0,055386 / 0,037858 | 0,059206 / 0,039801 |
| 5 aktiv | Standard | 80 | 7 | 0,070020 / 0,041180 | 0,076325 / 0,044831 |
| 5 aktiv | Full | 705 | 18 | 0,055765 / 0,034361 | 0,063010 / 0,038536 |
| 6 aktiv | Quick | 1 | 1 | 0,094787 / 0,053251 | 0,102255 / 0,057715 |
| 6 aktiv | Full | 110 | 3 | 0,077510 / 0,046034 | 0,086628 / 0,051312 |
| 7 aktiv | Full | 280 | 14 | 0,070823 / 0,042571 | 0,077899 / 0,046095 |

### Beteiligung einzelner Verfahren

Die Teilmengen hängen von der gelernten Wahl ab. Ihre Unterschiede messen keinen kausalen Effekt des jeweiligen Mitglieds.

| Pfad | Lauf | Fälle | Zellen | Mischung | axes |
| --- | --- | ---: | ---: | ---: | ---: |
| axes | Quick | 15 | 15 | 0,043521 / 0,030175 | 0,047882 / 0,032630 |
| axes | Standard | 200 | 13 | 0,055845 / 0,034580 | 0,061737 / 0,038108 |
| axes | Full | 1.415 | 18 | 0,053279 / 0,034078 | 0,059202 / 0,037181 |
| biharmonic | Quick | 23 | 23 | 0,041329 / 0,029441 | 0,046241 / 0,032057 |
| biharmonic | Standard | 580 | 23 | 0,054523 / 0,034838 | 0,061588 / 0,038794 |
| biharmonic | Full | 3.045 | 24 | 0,050244 / 0,032584 | 0,057332 / 0,036587 |
| fourier | Quick | 6 | 6 | 0,069213 / 0,046176 | 0,076194 / 0,047244 |
| fourier | Standard | 120 | 6 | 0,072604 / 0,052284 | 0,104425 / 0,079280 |
| fourier | Full | 570 | 6 | 0,088232 / 0,056473 | 0,106601 / 0,071116 |
| harmonic | Quick | 21 | 21 | 0,062300 / 0,039480 | 0,068203 / 0,041810 |
| harmonic | Standard | 450 | 21 | 0,074453 / 0,046639 | 0,088956 / 0,057455 |
| harmonic | Full | 2.675 | 30 | 0,057759 / 0,037077 | 0,067089 / 0,043167 |
| nlm | Quick | 28 | 28 | 0,047242 / 0,033127 | 0,052368 / 0,035315 |
| nlm | Standard | 580 | 23 | 0,054523 / 0,034838 | 0,061588 / 0,038794 |
| nlm | Full | 3.090 | 30 | 0,057728 / 0,037528 | 0,066641 / 0,043467 |
| patch | Quick | 8 | 8 | 0,051591 / 0,033878 | 0,057530 / 0,036880 |
| patch | Standard | 310 | 14 | 0,076006 / 0,044809 | 0,083629 / 0,049229 |
| patch | Full | 1.925 | 20 | 0,057869 / 0,035898 | 0,065364 / 0,040029 |
| patch_smooth | Quick | 2 | 2 | 0,108419 / 0,060206 | 0,114068 / 0,063662 |
| patch_smooth | Full | 485 | 15 | 0,067933 / 0,040394 | 0,075354 / 0,044243 |
| tv | Full | 530 | 25 | 0,070562 / 0,043205 | 0,081007 / 0,049784 |

## Sonderpfade ganzer Fälle

**Fourier** glättet bei schwachen oder kollinearen Peaks. **TV** verwendet nach maximal 2.000 Iterationen das letzte Ergebnis. **Harmonic** löst das Gleichungssystem bei jeder aktiven Beteiligung erfolgreich.

**Biharmonic** übernimmt bei mehr als acht Pixeln Abstand zur nächsten Messung den Wert von `axes`. Bei einem übergroßen Ausschlag, zu großen Regionen oder einem Solverfehler kann eine ganze Region auf `axes` zurückfallen. Die Metadaten von `6ef4aa5` beschreiben die Gesamtmaske M ∪ H ohne Pixelkarte. Die Zeilen beziehen sich deshalb auf ganze Fälle mit dem jeweiligen Ereignis irgendwo in der Maske. Sie belegen keine Betroffenheit jedes H-Pixels. Die bekannten sieben unnötigen Rückfälle der Einzelmethode auf 720 Standardfällen lassen sich daraus nicht separat bestimmen.

**NLM** und **patch** werden nach der Stütze auf H unterteilt. Bei teilweiser Stütze enthalten die folgenden Fallwerte sowohl reguläre als auch zurückgefallene Pixel.

| Pfad | Lauf | Fälle | Zellen | Mischung | axes |
| --- | --- | ---: | ---: | ---: | ---: |
| harmonic · gelöst | Quick | 21 | 21 | 0,062300 / 0,039480 | 0,068203 / 0,041810 |
| harmonic · gelöst | Standard | 450 | 21 | 0,074453 / 0,046639 | 0,088956 / 0,057455 |
| harmonic · gelöst | Full | 2.675 | 30 | 0,057759 / 0,037077 | 0,067089 / 0,043167 |
| biharmonic · Tiefe | Quick | 19 | 19 | 0,047108 / 0,031481 | 0,051281 / 0,033981 |
| biharmonic · Tiefe | Standard | 378 | 23 | 0,052052 / 0,033645 | 0,058512 / 0,037323 |
| biharmonic · Tiefe | Full | 1.681 | 24 | 0,049341 / 0,031692 | 0,056113 / 0,035513 |
| biharmonic · Ausschlag | Standard | 4 | 4 | 0,078173 / 0,046013 | 0,080136 / 0,047266 |
| biharmonic · Ausschlag | Full | 37 | 9 | 0,071855 / 0,043953 | 0,074956 / 0,045717 |
| biharmonic · Ausschlag + Tiefe | Full | 5 | 1 | 0,079699 / 0,044923 | 0,084746 / 0,048071 |
| biharmonic · gelöst | Quick | 4 | 4 | 0,013876 / 0,019752 | 0,022300 / 0,022918 |
| biharmonic · gelöst | Standard | 198 | 17 | 0,042929 / 0,028833 | 0,051448 / 0,033076 |
| biharmonic · gelöst | Full | 1.322 | 19 | 0,032398 / 0,023667 | 0,038868 / 0,026805 |
| TV · konvergiert | Full | 398 | 25 | 0,070296 / 0,041868 | 0,084251 / 0,051531 |
| TV · Iterationsgrenze | Full | 132 | 15 | 0,060370 / 0,040336 | 0,070100 / 0,046480 |
| Fourier · kollineare Peaks | Full | 36 | 6 | 0,045199 / 0,033981 | 0,071436 / 0,053698 |
| Fourier · Gitter | Quick | 1 | 1 | 0,227559 / 0,111497 | 0,238964 / 0,118340 |
| Fourier · Gitter | Standard | 9 | 1 | 0,354733 / 0,260873 | 0,388095 / 0,289256 |
| Fourier · Gitter | Full | 339 | 6 | 0,110134 / 0,066926 | 0,126242 / 0,077751 |
| Fourier · schwache Peaks | Quick | 5 | 5 | 0,037544 / 0,033111 | 0,043640 / 0,033025 |
| Fourier · schwache Peaks | Standard | 111 | 6 | 0,064033 / 0,045537 | 0,115271 / 0,090825 |
| Fourier · schwache Peaks | Full | 195 | 6 | 0,068106 / 0,049853 | 0,096477 / 0,076836 |
| nlm · voller Rückfall | Standard | 1 | 1 | 0,184537 / 0,119477 | 0,175559 / 0,112035 |
| nlm · voller Rückfall | Full | 11 | 3 | 0,120708 / 0,068439 | 0,123801 / 0,069087 |
| nlm · teilweise gestützt | Quick | 13 | 13 | 0,073430 / 0,044643 | 0,078165 / 0,047201 |
| nlm · teilweise gestützt | Standard | 303 | 17 | 0,063356 / 0,038827 | 0,071813 / 0,043557 |
| nlm · teilweise gestützt | Full | 1.616 | 30 | 0,059052 / 0,037314 | 0,068111 / 0,043087 |
| nlm · voll gestützt | Quick | 15 | 15 | 0,024546 / 0,023146 | 0,030010 / 0,025013 |
| nlm · voll gestützt | Standard | 276 | 12 | 0,033318 / 0,024405 | 0,039868 / 0,027661 |
| nlm · voll gestützt | Full | 1.463 | 19 | 0,040988 / 0,029019 | 0,048538 / 0,033577 |
| patch · teilweise gestützt | Quick | 6 | 6 | 0,053822 / 0,035648 | 0,060628 / 0,038927 |
| patch · teilweise gestützt | Standard | 248 | 14 | 0,074683 / 0,044060 | 0,082731 / 0,048716 |
| patch · teilweise gestützt | Full | 1.491 | 20 | 0,056626 / 0,035247 | 0,063981 / 0,039284 |
| patch · voll gestützt | Quick | 2 | 2 | 0,044899 / 0,028570 | 0,048237 / 0,030739 |
| patch · voll gestützt | Standard | 62 | 7 | 0,062377 / 0,036648 | 0,069951 / 0,041429 |
| patch · voll gestützt | Full | 434 | 16 | 0,057879 / 0,035811 | 0,065237 / 0,039946 |

## Pixelpfade auf H

Die Pixelkarten von NLM und patch trennen gestützte Pixel von Rückfällen auf `axes` (Pfeil). Bei Cutoff setzt die Achsenreferenz den sichtbaren Median ein. Sonst verwendet sie je nach sichtbarer Stütze beide Achsen, eine Achse oder den Median. Die direkten `axes`-Zeilen gelten nur für Fälle mit aktivem `axes`-Gewicht. Mehrere Pixelpfade eines Mitglieds können im selben Fall vorkommen. Für patch_smooth gilt der Pfad auf ganz H.

| Pfad | Lauf | Fälle | Zellen | Pixel auf H | Mischung | axes |
| --- | --- | ---: | ---: | ---: | ---: | ---: |
| nlm → beide Achsen | Quick | 4 | 4 | 2.990 | 0,072271 / 0,045747 | 0,075960 / 0,047293 |
| nlm → beide Achsen | Standard | 121 | 9 | 85.314 | 0,092226 / 0,066056 | 0,110687 / 0,078460 |
| nlm → beide Achsen | Full | 615 | 18 | 369.276 | 0,069497 / 0,048451 | 0,083189 / 0,056470 |
| nlm → Cutoff-Median | Quick | 4 | 4 | 71.392 | 0,147942 / 0,080819 | 0,152633 / 0,083189 |
| nlm → Cutoff-Median | Standard | 80 | 3 | 1.182.533 | 0,128123 / 0,076067 | 0,130960 / 0,076643 |
| nlm → Cutoff-Median | Full | 420 | 5 | 6.132.836 | 0,121797 / 0,073251 | 0,132720 / 0,081881 |
| nlm → Median ohne Achse | Standard | 1 | 1 | 3 | 0,150210 / 0,104906 | 0,124847 / 0,082271 |
| nlm → Median ohne Achse | Full | 26 | 5 | 184 | 0,069203 / 0,045986 | 0,117008 / 0,080999 |
| nlm → eine Achse | Quick | 5 | 5 | 4.486 | 0,033371 / 0,025629 | 0,036042 / 0,027219 |
| nlm → eine Achse | Standard | 103 | 5 | 86.550 | 0,056115 / 0,034727 | 0,057633 / 0,036229 |
| nlm → eine Achse | Full | 600 | 10 | 754.229 | 0,057946 / 0,038611 | 0,061665 / 0,042129 |
| nlm · gestützt | Quick | 28 | 28 | 288.337 | 0,033858 / 0,026376 | 0,044227 / 0,030974 |
| nlm · gestützt | Standard | 579 | 23 | 5.047.680 | 0,045992 / 0,029876 | 0,059148 / 0,037650 |
| nlm · gestützt | Full | 3.079 | 30 | 26.838.224 | 0,047250 / 0,031506 | 0,063242 / 0,041466 |
| patch → beide Achsen | Quick | 2 | 2 | 18 | 0,024141 / 0,021894 | 0,037850 / 0,027629 |
| patch → beide Achsen | Standard | 65 | 7 | 4.446 | 0,066891 / 0,043174 | 0,075031 / 0,048853 |
| patch → beide Achsen | Full | 473 | 13 | 23.811 | 0,044748 / 0,033421 | 0,054993 / 0,038889 |
| patch → Cutoff-Median | Quick | 2 | 2 | 28.571 | 0,108266 / 0,060826 | 0,109844 / 0,061383 |
| patch → Cutoff-Median | Standard | 100 | 4 | 1.225.144 | 0,121417 / 0,072724 | 0,123432 / 0,072532 |
| patch → Cutoff-Median | Full | 511 | 4 | 6.232.667 | 0,116908 / 0,068792 | 0,121479 / 0,070883 |
| patch → Median ohne Achse | Standard | 2 | 1 | 4 | 0,074622 / 0,044813 | 0,129590 / 0,088496 |
| patch → Median ohne Achse | Full | 49 | 3 | 167 | 0,038714 / 0,030971 | 0,096431 / 0,067338 |
| patch → eine Achse | Quick | 2 | 2 | 63 | 0,015351 / 0,022483 | 0,021031 / 0,024242 |
| patch → eine Achse | Standard | 85 | 4 | 20.892 | 0,055796 / 0,033990 | 0,066060 / 0,039662 |
| patch → eine Achse | Full | 524 | 6 | 118.428 | 0,040363 / 0,028818 | 0,043793 / 0,030719 |
| patch · gestützt | Quick | 8 | 8 | 54.392 | 0,051022 / 0,033412 | 0,060064 / 0,038520 |
| patch · gestützt | Standard | 310 | 14 | 2.979.479 | 0,071770 / 0,042075 | 0,083654 / 0,049435 |
| patch · gestützt | Full | 1.925 | 20 | 16.932.981 | 0,053813 / 0,033405 | 0,065007 / 0,040002 |
| axes · beide Achsen | Quick | 10 | 10 | 47.462 | 0,031874 / 0,024621 | 0,036080 / 0,027265 |
| axes · beide Achsen | Standard | 139 | 9 | 601.466 | 0,047617 / 0,030194 | 0,054816 / 0,034301 |
| axes · beide Achsen | Full | 892 | 11 | 2.796.795 | 0,039237 / 0,027262 | 0,046432 / 0,030947 |
| axes · Cutoff-Median | Quick | 2 | 2 | 39.029 | 0,112084 / 0,065669 | 0,117272 / 0,068502 |
| axes · Cutoff-Median | Standard | 10 | 1 | 165.518 | 0,135462 / 0,081425 | 0,141314 / 0,085087 |
| axes · Cutoff-Median | Full | 160 | 3 | 2.568.001 | 0,118517 / 0,068689 | 0,124776 / 0,072354 |
| axes · Median ohne Achse | Quick | 3 | 3 | 204 | 0,030369 / 0,022732 | 0,133869 / 0,078228 |
| axes · Median ohne Achse | Standard | 50 | 3 | 3.611 | 0,046288 / 0,030018 | 0,120469 / 0,071988 |
| axes · Median ohne Achse | Full | 415 | 4 | 30.946 | 0,036269 / 0,025467 | 0,122068 / 0,073399 |
| axes · eine Achse | Quick | 6 | 6 | 107.825 | 0,028812 / 0,022599 | 0,029739 / 0,024088 |
| axes · eine Achse | Standard | 100 | 6 | 1.564.689 | 0,043428 / 0,027943 | 0,046489 / 0,030594 |
| axes · eine Achse | Full | 775 | 8 | 11.025.921 | 0,032473 / 0,023462 | 0,034653 / 0,025419 |
| patch_smooth | Quick | 2 | 2 | 38.397 | 0,108419 / 0,060206 | 0,114068 / 0,063662 |
| patch_smooth | Full | 485 | 15 | 5.971.835 | 0,067933 / 0,040394 | 0,075354 / 0,044243 |

## Cutoff-Tiefe und Abdeckung

Die Tabelle zeigt für Full die NRMSE und die Abdeckung der 90-%-Intervalle. Die erste zurückgehaltene Messzeile hat Tiefe 1. Übersprungene Zeilen zählen zur Tiefe. Leere Intervalle gehen nicht in die jeweilige Zeile ein. Die Fallzusammensetzung kann daher wechseln. Je Intervall aus `reports/*/cutoff_depth.csv` zuerst Wiederholungen je Bild, dann Bilder je Kanal und zuletzt die fünf Kanäle gleich mitteln.

| Tiefe in Zeilen | Fälle | NRMSE Mischung | NRMSE axes | Abdeckung Mischung | Abdeckung axes |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1–4 | 610 | 0,062229 | 0,131886 | 91,35 % | 71,19 % |
| 5–8 | 606 | 0,090919 | 0,131939 | 81,02 % | 71,43 % |
| 9–16 | 609 | 0,107142 | 0,133272 | 75,35 % | 71,61 % |
| 17–32 | 610 | 0,117865 | 0,134352 | 71,52 % | 71,36 % |
| ab 33 | 488 | 0,133532 | 0,140942 | 67,73 % | 70,35 % |

Mit wachsender Tiefe nimmt der NRMSE-Vorsprung ab. Ab Zeile 33 ist die Abdeckung der Mischung sogar geringer als bei `axes`. Die kanalweise konstante relative Streuung bildet diesen Tiefeneffekt nicht ab.
