# Feste Ensemblegewichte auf Train lernen · #39

[Vergleich](#vergleich-auf-denselben-fällen) · [Gewichtsschätzung](#was-das-modell-lernt) · [Stabilität](#wie-stabil-sind-die-gewichte) · [Rückfälle und Sonderpfade](fixedweight_paths.md) · [Reproduktion](#reproduktion)

**Auf Fold 1 und ohne STEM schlägt die feste Mischung harmonic bei beiden Fehlermaßen.** Auf den 720 Fällen von Fold 1 sinkt die NRMSE von 0,060851 auf 0,058061 und der CRPS von 0,038191 auf 0,036654. Ohne STEM bleibt der Vorteil in allen fünf Folds erhalten. Über diese 3.090 Fälle sind es 5,40 % weniger NRMSE und 3,82 % weniger CRPS.

**Über alle 3.660 Fälle** erreicht die Mischung 0,057541 NRMSE und 0,037128 CRPS. Gegenüber harmonic sinken die Fehler um 4,13 % und 2,24 %, gegenüber `axes` um 13,88 % und 13,99 %. Die Mischung liegt bei beiden Kennzahlen vor `axes` in allen 30 Zellen. Gegenüber harmonic verbessert sie die NRMSE in 27 und den CRPS in 28 Zellen. Die gemessene Inferenzzeit ist rund 13,8-mal so lang wie bei harmonic.

**Die Auswahl der aktiven Mitglieder erklärt den größten Teil des Vorsprungs gegenüber der Gleichgewichtung.** Auf STEM allein erzielt das einfache Halbmittel aus harmonic und Fourier geringere Fehler als die gelernte Mischung. Auf Fold 0 steigt der CRPS gegenüber harmonic. Alle Modelle blieben nach der [vorab festgelegten Auswahl](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/39#issuecomment-7786464675) unverändert.

## Vergleich auf denselben Fällen

Ein Fehlerpaar steht immer für **NRMSE / normierten Gauß-CRPS**, kleiner ist besser. Für jeden Fall zählen nur die zusätzlich verdeckten, vorher bekannten Pixel H. Wir mitteln die Wiederholungen je Bild und Maskenart, die Bilder je Zelle und zuletzt die vertretenen Kanal-Masken-Zellen gleich. Full führt alle Bilder vor dem Zellmittel zusammen. Abweichungen sind vor dem Runden berechnet.

Alle Verfahren verwenden [`constant`](../trustfill/calibration.py). Jedes erhält für jede Rotation und jeden Kanal eine eigene relative Streuung aus den Fehlern der fertigen Vorhersage auf Calibration. Das gilt auch für die Kontrollmischungen. Die sichtbare Spannweite skaliert die Streuung im Zielbild. Für die Normierung der Fehler verwendet der [zentrale Auswerter](EVALUATION.md) die bekannte Spannweite vor der Zusatzmaske. Die PSNR-Obergrenze beträgt unverändert 100 dB.

- **Mittel aller** gibt jedem zugelassenen Kandidaten denselben Anteil, auch wenn der Fit sein Gewicht auf null setzt. Der Satz umfasst harmonic, nlm, patch, patch_smooth, biharmonic und axes, auf STEM außerdem fourier. Nur Fold 3 nimmt auch TV auf. Diese Kontrolle teilt die innere TV-Entscheidung mit der Mischung.
- **Mittel der aktiven Mitglieder** verteilt die Anteile gleich auf alle Kandidaten mit positivem Gewicht. Damit lässt sich prüfen, was die Gewichtshöhe nach der Auswahl der aktiven Mitglieder noch bringt. Die aktive Menge stammt selbst aus dem Fit.
- **Halbmittel auf STEM** verwendet dort je zur Hälfte harmonic und fourier, überall sonst harmonic. **patch_smooth** glättet ohne Patchsuche. [Lookup](lookup.md) und [Selektor](selector.md) verwenden ihre eigenen eingefrorenen, kleineren Kandidatensätze. Beide sind Vergleiche fertiger Verfahren.

### Fünf äußere Folds

| Fold | Fälle | **fixedweight** | harmonic | Mittel aller | Selektor | Lookup | axes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 720 | 0,059428 / 0,038949 | 0,059568 / 0,038448 | 0,063292 / 0,041945 | 0,062540 / 0,040602 | 0,062790 / 0,040766 | 0,071539 / 0,047561 |
| 1 | 720 | 0,058061 / 0,036654 | 0,060851 / 0,038191 | 0,060169 / 0,037879 | 0,060351 / 0,037810 | 0,061002 / 0,038100 | 0,066604 / 0,041742 |
| 2 | 720 | 0,054335 / 0,035295 | 0,057926 / 0,036916 | 0,056142 / 0,036446 | 0,056405 / 0,036148 | 0,056428 / 0,036289 | 0,062139 / 0,040065 |
| 3 | 720 | 0,062479 / 0,039142 | 0,065361 / 0,040435 | 0,065247 / 0,040894 | 0,064729 / 0,040191 | 0,065178 / 0,040447 | 0,072279 / 0,045182 |
| 4 | 780 | 0,054524 / 0,036146 | 0,057751 / 0,036640 | 0,056896 / 0,037833 | 0,057075 / 0,037532 | 0,057333 / 0,037614 | 0,062456 / 0,041630 |
| 0 + 1 | 1.440 | 0,058744 / 0,037801 | 0,060210 / 0,038319 | 0,061731 / 0,039912 | 0,061445 / 0,039206 | 0,061896 / 0,039433 | 0,069071 / 0,044652 |
| 2–4 | 2.220 | 0,056856 / 0,036741 | 0,060075 / 0,037845 | 0,059209 / 0,038299 | 0,059186 / 0,037865 | 0,059436 / 0,038025 | 0,065381 / 0,042205 |
| Full | 3.660 | 0,057541 / 0,037128 | 0,060021 / 0,037980 | 0,060163 / 0,038918 | 0,060022 / 0,038364 | 0,060350 / 0,038550 | 0,066813 / 0,043166 |

**Fold 0** ist Standard (Rotation 1). Die Ergebnisse der Basismethoden für Fold 0 und 1 waren bei Festlegung der Regeln bereits bekannt. Fold 1 diente in Rotation 1 zur Kalibrierung. Folds 2–4 enthalten die 74 Bilder, die bei der früheren Parameterwahl der Basismethoden zum Train von Fold 0 gehörten. Full ist daher ein beschreibender Entwicklungsvergleich. Kein Fold liefert einen unabhängigen Test der Verfahrenswahl.

### Ohne STEM

| Fold | Fälle | Mischung | harmonic | Mittel aller | Mittel der aktiven | Selektor | Lookup | axes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 600 | 0,056134 / 0,035615 | 0,059178 / 0,036950 | 0,057571 / 0,036337 | 0,056908 / 0,035909 | 0,059378 / 0,037213 | 0,059729 / 0,037428 | 0,063318 / 0,039632 |
| 1 | 600 | 0,047891 / 0,031434 | 0,050527 / 0,032828 | 0,049882 / 0,032465 | 0,049036 / 0,031878 | 0,051351 / 0,033100 | 0,051538 / 0,033221 | 0,055309 / 0,035686 |
| 2 | 630 | 0,043809 / 0,029620 | 0,047239 / 0,031018 | 0,045414 / 0,030426 | 0,044547 / 0,029916 | 0,047123 / 0,031074 | 0,046843 / 0,031116 | 0,050249 / 0,033260 |
| 3 | 600 | 0,054880 / 0,034674 | 0,057707 / 0,035881 | 0,056930 / 0,035707 | 0,056435 / 0,035427 | 0,057883 / 0,036076 | 0,058117 / 0,036193 | 0,062611 / 0,038880 |
| 4 | 660 | 0,047516 / 0,030703 | 0,049900 / 0,031799 | 0,049239 / 0,031460 | 0,048200 / 0,030892 | 0,050637 / 0,032154 | 0,050836 / 0,032220 | 0,053839 / 0,034112 |
| 0 + 1 | 1.200 | 0,052012 / 0,033524 | 0,054853 / 0,034889 | 0,053726 / 0,034401 | 0,052972 / 0,033893 | 0,055364 / 0,035157 | 0,055633 / 0,035325 | 0,059313 / 0,037659 |
| 2–4 | 1.890 | 0,048547 / 0,031524 | 0,051400 / 0,032758 | 0,050345 / 0,032386 | 0,049528 / 0,031926 | 0,051701 / 0,032965 | 0,051766 / 0,033041 | 0,055349 / 0,035251 |
| Full | 3.090 | 0,049868 / 0,032291 | 0,052715 / 0,033574 | 0,051634 / 0,033159 | 0,050840 / 0,032680 | 0,053099 / 0,033806 | 0,053241 / 0,033917 | 0,056866 / 0,036178 |

### Einzelverfahren und Kontrollen in Full

| Verfahren | NRMSE ↓ | CRPS ↓ | SSIM ↑ | Kantenfehler ↓ | Kontrastfehler | 90-%-Abdeckung | Zeit (s) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| **fixedweight** | 0,057541 | 0,037128 | 0,69224 | 0,040129 | −0,020814 | 91,71 % | 1.414,85 |
| harmonic | 0,060021 | 0,037980 | 0,67557 | 0,041436 | −0,021842 | 91,54 % | 102,79 |
| Mittel aller | 0,060163 | 0,038918 | 0,68203 | 0,040815 | −0,021105 | 91,46 % | – |
| Mittel der aktiven | 0,058180 | 0,037340 | 0,68798 | 0,040495 | −0,021000 | 91,65 % | – |
| Halbmittel auf STEM | 0,059561 | 0,037859 | 0,67942 | 0,041108 | −0,021710 | 91,51 % | – |
| Selektor | 0,060022 | 0,038364 | 0,67977 | 0,041443 | −0,020913 | 91,64 % | 234,23 |
| Lookup | 0,060350 | 0,038550 | 0,67809 | 0,041485 | −0,020908 | 91,56 % | 204,05 |
| axes | 0,066813 | 0,043166 | 0,65516 | 0,044873 | −0,017323 | 91,18 % | 14,05 |
| patch_smooth | 0,062635 | 0,040655 | 0,67050 | 0,041476 | −0,021869 | 91,38 % | – |
| patch | 0,062294 | 0,039975 | 0,67246 | 0,042291 | −0,021537 | 91,53 % | – |
| nlm | 0,064021 | 0,041456 | 0,66773 | 0,044002 | −0,018027 | 91,35 % | – |
| biharmonic | 0,064528 | 0,042003 | 0,67372 | 0,042868 | −0,018622 | 91,56 % | – |
| TV | 0,066029 | 0,041488 | 0,64456 | 0,044049 | −0,023127 | 91,41 % | – |

Die Sekunden beziehen sich auf die gespeicherten Inferenzzeiten, wenn eine eigene Messung vorliegt. Für die neu aus der Ablage gebildeten Kontrollen gibt es keine eigene Messung der gesamten Inferenzzeit. Fourier hat nur auf STEM Vorhersagen und erscheint deshalb im Vergleich dieses Kanals.

<details>
<summary>Weitere Kontrollen je Fold</summary>

| Fold | Mittel der aktiven | Halbmittel auf STEM | patch_smooth | patch | nlm | biharmonic | TV |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 0,058974 / 0,038406 | 0,060791 / 0,039239 | 0,066786 / 0,044577 | 0,065732 / 0,043145 | 0,069539 / 0,045852 | 0,067815 / 0,045437 | 0,067391 / 0,043166 |
| 1 | 0,058941 / 0,036987 | 0,060133 / 0,037748 | 0,062341 / 0,039236 | 0,062215 / 0,038848 | 0,063460 / 0,039803 | 0,064276 / 0,040559 | 0,066142 / 0,041043 |
| 2 | 0,054808 / 0,035461 | 0,056962 / 0,036343 | 0,058252 / 0,037716 | 0,058115 / 0,037338 | 0,058753 / 0,038182 | 0,060325 / 0,039371 | 0,061674 / 0,039339 |
| 3 | 0,063991 / 0,040006 | 0,064475 / 0,039923 | 0,067707 / 0,042462 | 0,067385 / 0,041834 | 0,069178 / 0,043277 | 0,068850 / 0,043840 | 0,072915 / 0,044358 |
| 4 | 0,055341 / 0,036418 | 0,056672 / 0,036658 | 0,058911 / 0,039587 | 0,058875 / 0,039066 | 0,060026 / 0,040474 | 0,062239 / 0,041150 | 0,063206 / 0,040139 |
| 0 + 1 | 0,058958 / 0,037697 | 0,060462 / 0,038493 | 0,064564 / 0,041907 | 0,063973 / 0,040996 | 0,066500 / 0,042828 | 0,066045 / 0,042998 | 0,066766 / 0,042104 |
| 2–4 | 0,057805 / 0,037183 | 0,059097 / 0,037509 | 0,061416 / 0,039854 | 0,061259 / 0,039342 | 0,062463 / 0,040589 | 0,063601 / 0,041367 | 0,065709 / 0,041160 |
| Full | 0,058180 / 0,037340 | 0,059561 / 0,037859 | 0,062635 / 0,040655 | 0,062294 / 0,039975 | 0,064021 / 0,041456 | 0,064528 / 0,042003 | 0,066029 / 0,041488 |

</details>

## Woher kommt der Gewinn?

**Auswahl und Höhe der Gewichte.** In Full erreicht das Mittel der aktiven Mitglieder 75,6 % des NRMSE-Gewinns und 88,1 % des CRPS-Gewinns der gelernten Mischung gegenüber dem Mittel aller Kandidaten. Gegenüber dem Mittel der aktiven Mitglieder hat die gelernte Mischung noch einen Vorteil von 0,000639 / 0,000213. Ohne STEM ist dieser Vorteil mit 0,000972 / 0,000389 größer und in jedem Fold vorhanden. Auf Fold 0 einschließlich STEM ist das Mittel der aktiven Mitglieder bei beiden Kennzahlen besser.

**Kanäle.** Von der Full-Differenz der NRMSE gegenüber harmonic kommen 91,8 % aus den vier Kanälen außerhalb von STEM. Allein Topografie liefert 40,3 %. Für diese Anteile wird die jeweilige Differenz über die zugehörigen Zellen summiert und durch die Summe über alle 30 Zellen geteilt. Auf STEM verschlechtert sich der CRPS. Die Strukturspalten zeigen Mischung minus harmonic.

| Kanal | Fälle | Mischung | harmonic | Mittel aller | axes | SSIM (Δ) | Kantenfehler (Δ) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| AFM-Höhe | 630 | 0,028075 / 0,021790 | 0,030155 / 0,022338 | 0,030703 / 0,023469 | 0,035923 / 0,026857 | +0,007274 | −0,000974 |
| PFM-Amplitude | 630 | 0,061576 / 0,038677 | 0,063639 / 0,039717 | 0,062350 / 0,038974 | 0,067236 / 0,041817 | +0,013615 | −0,001237 |
| Topografie | 1.530 | 0,046340 / 0,031539 | 0,051341 / 0,033783 | 0,049581 / 0,032881 | 0,055834 / 0,036168 | +0,029499 | −0,001776 |
| KPFM | 300 | 0,063483 / 0,037159 | 0,065727 / 0,038459 | 0,063901 / 0,037313 | 0,068470 / 0,039870 | +0,014650 | −0,000913 |
| STEM | 570 | 0,088232 / 0,056473 | 0,089245 / 0,055603 | 0,094278 / 0,061954 | 0,106601 / 0,071116 | +0,018318 | −0,001635 |

**Glättung und einfache Kombinationen.** Ohne Cutoff liegen harmonic und patch_smooth bei 0,048329 und 0,048473 NRMSE, die Mischung bei 0,044923. Außerhalb von STEM kommt auch biharmonic allein mit 0,052714 / 0,034301 nicht an die Mischung heran. Auf den 570 STEM-Fällen ist das Halbmittel mit 0,086945 / 0,054996 dagegen besser als die Mischung mit 0,088232 / 0,056473. Auf diesen Fällen gewinnt auch das Mittel der aktiven Mitglieder gegen die gelernten Anteile.

| Auswahl | Fälle | Mischung | harmonic | Mittel aller | Mittel der aktiven | axes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Ohne STEM | 3.090 | 0,049868 / 0,032291 | 0,052715 / 0,033574 | 0,051634 / 0,033159 | 0,050840 / 0,032680 | 0,056866 / 0,036178 |
| Ohne Cutoff | 3.050 | 0,044923 / 0,030361 | 0,048329 / 0,031696 | 0,046665 / 0,031413 | 0,045711 / 0,030658 | 0,052334 / 0,034753 |
| Ohne beides | 2.575 | 0,037568 / 0,025933 | 0,040859 / 0,027302 | 0,039174 / 0,026674 | 0,038545 / 0,026311 | 0,043863 / 0,029276 |
| Nur STEM | 570 | 0,088232 / 0,056473 | 0,089245 / 0,055603 | 0,094278 / 0,061954 | 0,087539 / 0,055979 | 0,106601 / 0,071116 |
| Nur Cutoff | 610 | 0,120633 / 0,070963 | 0,118481 / 0,069399 | 0,127652 / 0,076443 | 0,120525 / 0,070751 | 0,139209 / 0,085230 |
| Nur STEM-Cutoff | 95 | 0,157678 / 0,098488 | 0,144423 / 0,087244 | 0,182521 / 0,119878 | 0,153352 / 0,095635 | 0,208532 / 0,143403 |
| Ohne STEM-Cutoff | 3.565 | 0,054088 / 0,035012 | 0,057111 / 0,036281 | 0,055943 / 0,036126 | 0,054898 / 0,035330 | 0,061926 / 0,039709 |

### Was passiert bei Cutoff?

Die Mischung hat gegenüber harmonic bei fünf Maskenarten geringere Fehler. Bei Cutoff kippt der Vergleich durch die eine STEM-Zelle. Auf den 515 Cutoff-Fällen der übrigen Kanäle liegt die Mischung mit 0,111372 / 0,064082 knapp vor harmonic mit 0,111996 / 0,064938. Auf STEM-Cutoff allein steigt der Fehler um 0,013256 / 0,011243.

Fold 0 ist besonders empfindlich. Fourier erkennt dort in 9 von 120 STEM-Fällen ein Gitter, in Fold 1 in 90 von 120. Das Modell von Fold 0 gibt dem Fourier-Adapter im gesamten Kanal 85,2 % Gewicht. Ohne die 20 STEM-Cutoff-Fälle verbessert sich die Mischung in Fold 0 gegenüber harmonic um 0,002498 / 0,001213. Mit dieser Zelle sinkt die NRMSE nur um 0,000140 und der CRPS steigt um 0,000501.

Einzelne Verschlechterungen bleiben auch gegenüber `axes`. In 200 der 3.660 Fälle ist die NRMSE höher. Den größten Rückstand gegenüber `axes` zeigt `stem/stem_0011/cutoff/0` in Fold 1 mit 0,299386 gegenüber 0,193028. Gegenüber harmonic ist der größte Rückstand bei `stem/stem_0004/cutoff/2` in Fold 0 mit 0,410730 gegenüber 0,232668. Die Fallbeispiele wurden nachträglich zur Fehlerbeschreibung ausgewählt.

<details>
<summary>Maskenarten und Strukturunterschiede in Full</summary>

Δ bezeichnet die Mischung abzüglich der jeweiligen Kontrolle.

| Maske | Fälle | Mischung | Δ zu harmonic | Δ zu Mittel aller | Δ zu axes | Δ SSIM zu harmonic | Δ Kantenfehler zu harmonic |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Scanlinien | 610 | 0,043211 / 0,029076 | −0,002648 / −0,000828 | −0,001288 / −0,000789 | −0,005072 / −0,003668 | +0,011702 | −0,001385 |
| Zufallslinien | 610 | 0,037337 / 0,027078 | −0,002823 / −0,000991 | −0,001640 / −0,000923 | −0,009979 / −0,004272 | +0,009061 | −0,001957 |
| Lakes | 610 | 0,070104 / 0,041350 | −0,003637 / −0,002023 | −0,001856 / −0,001362 | −0,009924 / −0,006359 | +0,036274 | −0,000079 |
| Blobs | 610 | 0,043689 / 0,029418 | −0,004873 / −0,001834 | −0,002366 / −0,001279 | −0,007560 / −0,004512 | +0,028660 | −0,001999 |
| Einzelpixel | 610 | 0,030273 / 0,024880 | −0,003050 / −0,001002 | −0,001559 / −0,000911 | −0,004520 / −0,003151 | +0,006619 | −0,002758 |
| Cutoff | 610 | 0,120633 / 0,070963 | +0,002152 / +0,001563 | −0,007019 / −0,005480 | −0,018576 / −0,014268 | +0,007711 | +0,000335 |

</details>

<details>
<summary>Vergleich pro Fold ohne Cutoff, auf STEM-Cutoff und auf STEM</summary>

**Ohne Cutoff**

| Fold | Fälle | **fixedweight** | harmonic | Mittel aller | axes |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0 | 600 | 0,042819 / 0,029483 | 0,045535 / 0,030742 | 0,044193 / 0,030312 | 0,049659 / 0,033431 |
| 1 | 600 | 0,046195 / 0,030086 | 0,049375 / 0,031844 | 0,047670 / 0,030780 | 0,053579 / 0,034095 |
| 2 | 600 | 0,043047 / 0,029689 | 0,046892 / 0,031310 | 0,044981 / 0,031045 | 0,050687 / 0,034466 |
| 3 | 600 | 0,048475 / 0,031309 | 0,052141 / 0,032842 | 0,050392 / 0,032249 | 0,056562 / 0,035612 |
| 4 | 650 | 0,045248 / 0,031781 | 0,048956 / 0,032363 | 0,047314 / 0,033300 | 0,052596 / 0,036876 |
| 0 + 1 | 1.200 | 0,044507 / 0,029785 | 0,047455 / 0,031293 | 0,045932 / 0,030546 | 0,051619 / 0,033763 |
| 2–4 | 1.850 | 0,045389 / 0,030843 | 0,049119 / 0,032062 | 0,047358 / 0,032108 | 0,053040 / 0,035549 |
| Full | 3.050 | 0,044923 / 0,030361 | 0,048329 / 0,031696 | 0,046665 / 0,031413 | 0,052334 / 0,034753 |

**Nur STEM-Cutoff**

| Fold | Fälle | **fixedweight** | harmonic | Mittel aller | axes | fourier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 20 | 0,245426 / 0,158368 | 0,177198 / 0,108159 | 0,326542 / 0,228989 | 0,407477 / 0,301285 | 0,258746 / 0,168228 |
| 1 | 20 | 0,129371 / 0,074779 | 0,128846 / 0,073817 | 0,136420 / 0,080038 | 0,144370 / 0,086008 | 0,135520 / 0,080079 |
| 2 | 15 | 0,136407 / 0,078580 | 0,140832 / 0,081411 | 0,139562 / 0,078417 | 0,148754 / 0,084033 | 0,133925 / 0,076557 |
| 3 | 20 | 0,171995 / 0,111861 | 0,170926 / 0,109340 | 0,195968 / 0,133116 | 0,219161 / 0,156054 | 0,173577 / 0,113479 |
| 4 | 20 | 0,099875 / 0,063874 | 0,103414 / 0,062038 | 0,103374 / 0,068463 | 0,107954 / 0,074791 | 0,101421 / 0,065289 |
| 0 + 1 | 40 | 0,187399 / 0,116573 | 0,153022 / 0,090988 | 0,231481 / 0,154513 | 0,275923 / 0,193647 | 0,197133 / 0,124153 |
| 2–4 | 55 | 0,136064 / 0,085334 | 0,138169 / 0,084522 | 0,146914 / 0,094688 | 0,159520 / 0,106862 | 0,136524 / 0,085886 |
| Full | 95 | 0,157678 / 0,098488 | 0,144423 / 0,087244 | 0,182521 / 0,119878 | 0,208532 / 0,143403 | 0,162044 / 0,101999 |

**Nur STEM**

| Fold | Fälle | **fixedweight** | harmonic | Mittel aller | axes | fourier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 120 | 0,072604 / 0,052284 | 0,061127 / 0,044440 | 0,086176 / 0,064379 | 0,104425 / 0,079280 | 0,075035 / 0,054120 |
| 1 | 120 | 0,098740 / 0,057535 | 0,102151 / 0,059640 | 0,101320 / 0,059533 | 0,111783 / 0,065968 | 0,098860 / 0,057615 |
| 2 | 90 | 0,096438 / 0,057993 | 0,100673 / 0,060508 | 0,099051 / 0,060528 | 0,109702 / 0,067284 | 0,094658 / 0,056873 |
| 3 | 120 | 0,092875 / 0,057015 | 0,095975 / 0,058649 | 0,098514 / 0,061642 | 0,110948 / 0,070390 | 0,090972 / 0,055828 |
| 4 | 120 | 0,082555 / 0,057917 | 0,089155 / 0,056002 | 0,087523 / 0,063329 | 0,096924 / 0,071700 | 0,082707 / 0,059000 |
| 0 + 1 | 240 | 0,085672 / 0,054909 | 0,081639 / 0,052040 | 0,093748 / 0,061956 | 0,108104 / 0,072624 | 0,086948 / 0,055868 |
| 2–4 | 330 | 0,090094 / 0,057610 | 0,094776 / 0,058194 | 0,094664 / 0,061952 | 0,105509 / 0,070019 | 0,088972 / 0,057266 |
| Full | 570 | 0,088232 / 0,056473 | 0,089245 / 0,055603 | 0,094278 / 0,061954 | 0,106601 / 0,071116 | 0,088119 / 0,056677 |

</details>

### Empfindlichkeit gegenüber einzelnen Herkunftsgruppen

Als nachträgliche Diagnose entfällt jeweils eine bekannte Gruppe aus dem Vergleich. Gewichte und Kalibrierung bleiben fest. Die Tabelle zeigt die kleinsten und größten Differenzen der Mischung zu harmonic über diese Auslassungen. In Fold 1 würde das Entfernen des einzigen KPFM-Paars sechs Zellen streichen. Diese Auslassung entfällt. Alle übrigen Auslassungen erhalten den Vorteil bei beiden Maßen. Die Spannweiten zeigen die Empfindlichkeit des Ergebnisses und sind keine Konfidenzintervalle.

| Auswahl | Auslassungen | Δ NRMSE | Δ CRPS |
| --- | ---: | ---: | ---: |
| Full | 94 | −0,002663 bis −0,002385 | −0,000985 bis −0,000797 |
| Full ohne STEM | 75 | −0,002921 bis −0,002744 | −0,001322 bis −0,001214 |
| Fold 1 | 17 | −0,003164 bis −0,002579 | −0,001723 bis −0,001427 |
| Fold 1 ohne STEM | 13 | −0,002796 bis −0,002468 | −0,001466 bis −0,001282 |

**STEM bleibt explorativ.** Die 19 Kacheln stammen aus nur zwei Frames mit fehlender Einzelzuordnung. Derselbe Frame kann in mehreren Rollen vorkommen. Das Weglassen einzelner Kacheln kann diese Abhängigkeit nicht auflösen. Auch bei AFM/PFM sind weitere Abhängigkeiten möglich. Pro Rotation enthält die KPFM-Kalibrierung nur ein Paar. Die geringe Gruppenanzahl begrenzt besonders die Aussage zum CRPS.

## Struktur und Unsicherheit

SSIM nutzt nur Zentren auf H mit vollständigem 7×7-Referenzfenster. In Full gibt es 25.890.530 gültige Fenster auf 2.803 von 3.660 Fällen. Die übrigen 857 Fälle bleiben für SSIM ohne Wert. Alle 30 Zellen sind in Full vertreten.

Der **Kantenfehler** ist der RMSE der vorzeichenbehafteten horizontalen und vertikalen ersten Differenzen, geteilt durch die bekannte Spannweite. Pro Fall zählen alle benachbarten Paare mit zwei bekannten Referenzwerten und mindestens einem Pixel in H. Ursprüngliche Lücken bleiben ausgeschlossen. Der **Kontrastfehler** ist der mittlere Betrag der rekonstruierten Differenzen abzüglich des mittleren Betrags der Referenzdifferenzen, ebenfalls normiert. Negative Werte bedeuten geringeren lokalen Kontrast.

| Fold | SSIM Mischung | SSIM harmonic | SSIM axes | Kantenfehler Mischung | harmonic | axes | Inferenz Mischung (s) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 0,68753 | 0,67121 | 0,65189 | 0,036194 | 0,037183 | 0,040638 | 230,57 |
| 1 | 0,71187 | 0,69705 | 0,66907 | 0,040759 | 0,041951 | 0,045597 | 226,95 |
| 2 | 0,69275 | 0,67424 | 0,65856 | 0,040202 | 0,041887 | 0,045118 | 212,29 |
| 3 | 0,68254 | 0,66704 | 0,64656 | 0,042413 | 0,043586 | 0,047598 | 519,42 |
| 4 | 0,69133 | 0,67157 | 0,65277 | 0,042284 | 0,043791 | 0,046772 | 225,62 |
| Full | 0,69224 | 0,67557 | 0,65516 | 0,040129 | 0,041436 | 0,044873 | 1.414,85 |

Gegenüber harmonic steigt SSIM in 28 von 30 Zellen. Der Kantenfehler sinkt in 24, darunter alle sechs STEM-Zellen. Bei AFM-Höhe mit Cutoff fallen SSIM und Kantenfehler ungünstiger aus. Trotz niedrigerem Kantenfehler bleibt der durchschnittliche lokale Kontrast in der Mischung unter der Referenz. Ohne STEM steigt SSIM von 0,68852 auf 0,70478 und der Kantenfehler sinkt von 0,029363 auf 0,028138. In allen 3.660 Fällen stehen auswertbare Nachbarpaare zur Verfügung.

Die 90-%-Intervalle erreichen im Gesamtmittel 91,71 % Abdeckung, bei `axes` 91,18 %. Im [Cutoff-Profil](fixedweight_paths.md#cutoff-tiefe-und-abdeckung) fällt die Abdeckung der Mischung von 91,35 % in den ersten vier Zeilen auf 67,73 % ab Zeile 33. Eine konstante Streuung erlaubt innerhalb eines Falls keine räumliche Fehlerlokalisierung.

## Was das Modell lernt

[Vorabfestlegung](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/39#issuecomment-7786464675) am 16.12.2026 um 22:32 Uhr · [Eingefrorene Modelle](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/39#issuecomment-7786643251) um 22:39 Uhr, jeweils Wien und vor Quick. [Konfiguration](../configs/fixedweight.json) · [Fit](../research/fixedweight_fit.py) · [Adapter](../examples/fixedweight.py)

Die [Ablage aus #61](strongweight_oof.md) enthält Vorhersagen eingefrorener, trainingsfreier Einzelverfahren. Der Trainingsleser öffnet für den äußeren Fold k nur dessen drei Train-Partitionen. Fold (k+1) mod 5 ist für die Streuung reserviert, k für den Vergleich. In jedem inneren Split bleiben jeweils zwei ganze Train-Folds zum Fit, der dritte liefert Vorhersagen auf zurückgehaltenen Gruppen. [Die Split-Prüfung aus #35](../research/selector_fit.py) verwendet [PredefinedSplit](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.PredefinedSplit.html) und prüft die Trennung der Herkunftsgruppen einschließlich gemeinsamer AFM/PFM-Gruppen. Die Verschachtelung begrenzt [Verzerrungen durch die Auswahl](https://jmlr.org/papers/v11/cawley10a.html).

**Ziel.** Pro Fall i stehen die vorzeichenbehafteten Fehler aller Kandidaten auf den Zusatzlücken H als Zeilen in Eᵢ. Die bekannte Spannweite vor der Zusatzmaske normiert die Fehler, ersatzweise 1. Mit Gᵢ = Eᵢ Eᵢᵀ / |Hᵢ| ist die NRMSE der Mischung √(wᵀGᵢw). Für L(w) werden zuerst die Fallwerte je Bild und Maske gemittelt, dann die Bilder je Zelle und zuletzt alle betroffenen Zellen gleich. So erhält eine große Lücke dasselbe Fallgewicht wie eine kleine. Die Wurzel vor der Mittelung ist entscheidend. Im Test wählen mittlere NRMSE und gepoolter quadratischer Fehler bei denselben Eingaben unterschiedliche Gewichte.

**Drei Varianten.** (a) teilt einen Gewichtsvektor unter allen Kanälen mit derselben Kandidatenliste. STEM hat wegen Fourier einen eigenen Vektor. (b) lernt je Kanal über sechs Masken. (c) lernt je Kanal und Maskenart, sofern mindestens vier Herkunftsgruppen vorliegen. Sonst übernimmt die Zelle (b). Die Schwelle gilt bereits in jedem inneren Split. Die sechs KPFM-Train-Bilder bilden drei Paare. Für STEM sind höchstens zwei Frames belegbar. Beide Kanäle bleiben deshalb auf Stufe (b).

**Optimierung.** Für u als Gleichgewichtung minimiert [SciPy SLSQP](https://docs.scipy.org/doc/scipy/reference/optimize.minimize-slsqp.html) L(w)/L(u) + λ‖w−u‖² unter w ≥ 0 und Σw = 1. Stufe (c) ergänzt 4λ‖w−wᵦ‖² mit dem Kanalfit bei gleichem λ. Wie bei [#34](selfweight.md) unterstützt der vorhandene [BSD-lizenzierte Solver](https://github.com/scipy/scipy/blob/main/LICENSE.txt) Schranken und Summengleichung. Die Zielfunktion liefert den analytischen Gradienten direkt. Start bei u, bei L(u) = 0 bleibt u erhalten. Unter 10⁻¹² werden Gewichte auf null gesetzt, anschließend wird einmal normiert. Ungültige Paare oder fehlgeschlagene Fits brechen ab.

**Innere Auswahl.** Alle drei Stufen kreuzen λ ∈ {0,001, 0,01, 0,05, 0,2} mit und ohne TV. Die 24 Kombinationen werden pro äußerem Fold anhand der unbestraften NRMSE über sämtliche inneren Prüfbilder verglichen. Innerhalb von 0,1 % relativ zum besten Wert gewinnt zuerst die Lösung ohne TV, dann die gröbere Stufe, dann das größere λ. Die Wahl gilt für alle 30 Zellen. Danach wird genau diese Kombination auf allen drei Train-Folds neu angepasst. Das lokale Modell enthält nur die Gewichtsvektoren, Routen und die TV-Entscheidung.

| Modell | Train-Fälle | Gruppen | λ | TV | Innere NRMSE der Wahl | Bestes Ergebnis ohne / mit TV |
|---|---:|---:|---:|---|---:|---:|
| Quick | 444 | 57 | 0,001 | nein | 0,057235 | 0,057235 / 0,057252 |
| 0 | 2.220 | 57 | 0,001 | nein | 0,056662 | 0,056662 / 0,056645 |
| 1 | 2.220 | 58 | 0,01 | nein | 0,058668 | 0,058668 / 0,058679 |
| 2 | 2.220 | 57 | 0,01 | nein | 0,057897 | 0,057897 / 0,057842 |
| 3 | 2.160 | 55 | 0,05 | ja | 0,057807 | 0,058018 / 0,057807 |
| 4 | 2.160 | 55 | 0,001 | nein | 0,058232 | 0,058232 / 0,058176 |

In allen sechs Fits gewinnt (c). Nur Fold 3 rechtfertigt den zusätzlichen TV-Aufwand nach der festgelegten Toleranz. Quick verwendet ausschließlich Replikat 0. Standard und Full-Fold 0 lesen denselben Checkpoint.

**Inferenz.** Der Adapter erhält das maskierte Einzelbild, Kanal und Maskenart. [`run_candidates`](../examples/equal.py) berechnet die Mitglieder mit positivem Gewicht auf dieser Eingabe mit dem unveränderten Fall-Seed. Jedes geprüfte Float32-Mittel geht mit seinem Gewicht in eine Float64-Summe ein. Der Runner stellt sichtbare Messungen wieder her und speichert in Float32. Im Adapter gibt es keinen Zugriff auf die Ablage, Zielwerte, Bild-IDs oder die Rollen des Splits.

## Wie stabil sind die Gewichte?

Mittlere Anteile je Kanal über die sechs Masken und fünf äußeren Fits in Prozent, gerundet. Die Tabelle fasst die Gewichte zusammen. Die vollständigen Modelle bleiben lokal. Bei ausgeschlossener TV zählt deren Beitrag als null.

| Kanal | harmonic | patch_smooth | nlm | patch | biharmonic | axes | fourier | tv |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| AFM-Höhe | 17,73 | 0,00 | 21,74 | 5,36 | 46,93 | 7,71 | – | 0,53 |
| PFM-Amplitude | 17,94 | 1,46 | 23,88 | 12,73 | 37,17 | 5,88 | – | 0,95 |
| Topografie | 11,25 | 0,16 | 6,39 | 8,04 | 73,88 | 0,20 | – | 0,08 |
| KPFM | 22,56 | 1,52 | 24,99 | 9,66 | 33,19 | 7,16 | – | 0,91 |
| STEM | 37,22 | 0,00 | 1,59 | 0,00 | 0,00 | 0,00 | 55,90 | 5,29 |

Streuung in Prozentpunkten. Innen wird für die gewählte Kombination die Standardabweichung über die drei inneren Fits je äußerem Fold und Zelle berechnet. Außen wird für dieselbe Zelle die Standardabweichung über die fünf neu angepassten Modelle einschließlich der Variantenwahl berechnet. Die Tabelle mittelt diese Standardabweichungen über alle anwendbaren Zellen und innen auch über die äußeren Folds. Der Divisor ist jeweils die Anzahl der Fits. Die Trainingsmengen überlappen.

| Gewicht | Mittel innen | Maximum innen | Mittel außen | Maximum außen |
|---|---:|---:|---:|---:|
| harmonic | 6,34 | 30,78 | 7,81 | 18,22 |
| patch_smooth | 0,39 | 3,25 | 1,06 | 3,19 |
| Summe beider | 6,26 | 30,78 | 7,41 | 18,22 |
| nlm | 4,85 | 14,93 | 3,91 | 9,09 |
| patch | 2,10 | 15,61 | 2,68 | 6,77 |
| biharmonic | 5,31 | 22,95 | 6,16 | 11,48 |
| axes | 1,43 | 9,51 | 1,35 | 9,84 |
| fourier auf STEM | 12,99 | 26,34 | 20,18 | 20,18 |
| tv | 0,28 | 6,01 | 3,10 | 10,58 |

Die Fourier-Anteile der fünf STEM-Modelle betragen 85,2, 45,1, 41,3, 33,5 und 74,4 %. Selbst nach Rückfall auf die Kanalstufe reagiert STEM empfindlich auf die Trainingsauswahl. Bei KPFM variiert die Summe aus harmonic und patch_smooth nur zwischen 22,2 und 26,7 %.

Außerhalb von Cutoff beträgt der mittlere absolute Abstand der Zell-NRMSE zwischen harmonic und patch_smooth nur 0,000166. Über diese 25 Zellen streut der gemeinsame Anteil innen im Mittel um 5,95 und außen um 6,77 Prozentpunkte. Für harmonic allein sind es 6,00 und 7,04. Die Summe ist somit nur wenig stabiler. Aus den Anteilen allein lässt sich kein eigenständiger Nutzen der beiden ähnlichen Verfahren ableiten.

## Rückfälle und aktive Verfahren

In Full erhalten 870 der 3.660 Fälle die gemeinsamen Gewichte ihres Kanals. Alle übrigen verwenden die zellspezifischen Gewichte. Insgesamt löste die Mischung für 3.660 Validierungen 13.735 Einzelvorhersagen aus, im Mittel 3,75 je Fall.

| Gewichte für | Lauf | Fälle | Mischung | axes |
| --- | ---: | ---: | ---: | ---: |
| Kanal und Maske | Standard | 540 | 0,051550 / 0,033800 | 0,058999 / 0,037918 |
| Kanal und Maske | Full | 2.790 | 0,045330 / 0,030669 | 0,052998 / 0,034948 |
| KPFM, nur Kanal | Standard | 60 | 0,069886 / 0,041063 | 0,076274 / 0,044773 |
| KPFM, nur Kanal | Full | 300 | 0,063483 / 0,037159 | 0,068470 / 0,039870 |
| STEM, nur Kanal | Standard | 120 | 0,072604 / 0,052284 | 0,104425 / 0,079280 |
| STEM, nur Kanal | Full | 570 | 0,088232 / 0,056473 | 0,106601 / 0,071116 |

- TV ist nur in Fold 3 aktiv. In 132 von 530 Einsätzen endet die Rechnung am Iterationslimit mit dem letzten Stand. Die Inferenz dieses Folds dauert 519,42 s gegenüber 212–231 s in den anderen Folds. Die Folds unterscheiden sich auch bei Fällen und übrigen Mitgliedern.
- Bei `biharmonic` (`6ef4aa5`) sind sieben unnötige Rückfälle auf `axes` in 720 Standardfällen der Einzelmethode bekannt. Dieser Stand bleibt unverändert. Die Mischung verwendet das Mitglied in 580 Standardfällen. Wie viele der sieben Rückfälle darin wirksam sind, ist aus der protokollierten Gesamtmaske nicht eindeutig ableitbar.
- Der [Pfadbericht](fixedweight_paths.md) enthält alle beobachteten Entscheidungen und Rückfälle auf denselben Fällen bzw. Zielpixeln gegen `axes`. Dazu gehören die Gittererkennung, TV-Konvergenz, die Solverpfade und die pixelweisen Ausweichregeln von NLM und patch.

## Läufe und Nachweis

Alle Läufe verwenden Seed 152026 und Manifest v3 `a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615`. Quick, Standard und Full liefen mit `3774ee1`, einem Worker und einem CPU-Thread ohne GPU. Alle Fälle liefen offline und fehlerfrei. Quick ist ein Funktionstest mit fünf Bildern. Standard umfasst 24 Bilder in 19 Herkunftsgruppen. Full umfasst 122 Bilder in 94 operativen Gruppen mit sechs Masken und je fünf Wiederholungen.

| Lauf | Fälle | fixedweight | axes | Inferenz Mischung / axes (s) | Gesamtlauf (s) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Quick | 30 | 0,048585 / 0,033558 | 0,053956 / 0,035899 | 7,84 / 0,10 | 28,79 |
| Standard | 720 | 0,059428 / 0,038949 | 0,071539 / 0,047561 | 229,57 / 2,82 | 488,25 |
| Full | 3.660 | 0,057541 / 0,037128 | 0,066813 / 0,043166 | 1.414,85 / 14,05 | 3.027,91 |

Die Inferenzzeit ist die Summe der gespeicherten `inference_s` auf Validation. Für `axes` stammen die Zeiten teilweise aus dem Cache. Die Gesamtzeit stammt aus der CLI-Ausgabe für beide Methoden einschließlich Kalibrierung, Auswertung und zentralem Bericht. Der Fit aller sechs Modelle dauerte zusammen 84,72 s bei vorhandener Ablage. Das Erzeugen der Ablage und die nachträgliche Vergleichsanalyse sind separat. Zeitvergleiche sind durch parallele Sitzungen und ältere Messungen für die Kontrollen eingeschränkt.

Linux, AMD Ryzen 7 5800X, Python 3.14.4, NumPy 2.5.5, SciPy 1.18.1, scikit-image 0.26.0. Der Fit nutzt zusätzlich scikit-learn 1.10.0. Die gemessene Spitze des Full-Laufs lag bei 566,1 MiB RSS.

| Laufkennung | SHA-256 der sortierten Fall-IDs mit je einem abschließenden LF |
| --- | --- |
| `quick-f5053b65372dce1e` | `0ca354ffdd83ba5145fc040dfb8d48bdf216834ea19b6cb6ded49cf6ec602261` |
| `standard-895688f36215992e` | `dc6e5098b5c0c4c7c49ae03f8f6a31af147a282cbaf52049b0a4679fa46808bf` |
| `full-089437ade7a93e20` | `2cfd5b3a51930dcbab93ed0fc7c5111ddf8386996f7f9aa517d486805471dc9f` |

Der Issue-Branch basiert auf `main` bei `fd62401` und dem festen Stand von [#61](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/61) (`36c84318`). Letzterer enthält [harmonic #58](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/58) bei `f0fd88e`, [biharmonic #54](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/54) bei `6ef4aa5` und [TV #57](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/57) bei `e88ffee`. Weitere Stände aus dem Katalog sind `axes` bei `7873e16`, [NLM](nlm.md) bei `4628cd3`, [patch und patch_smooth](patch.md) bei `a744b2b` und [Fourier](fourier.md) bei `df84877`. Die geprüften Vergleichsläufe stammen von [Lookup](lookup.md) bei `d1f23d4b` und [Selektor](selector.md) bei `4e1a451f`.

**Kontrollrechnung.** Vor Quick stimmten 30 Live-Vorhersagen auf Train (eine je Zelle) mit der Ablagemischung überein. Für Quick und Full bestätigte der Vergleich danach bitgenau alle 30 bzw. 3.660 Float32-Mittel gegenüber der Mischung aus der Ablage. Die neu berechneten Kalibrierungen, Mittel und Streuungen stimmten für fixedweight, axes, Lookup und Selektor mit den gespeicherten Läufen überein. Für die 720 Standardfälle beider Methoden waren Mittel, Streuungen, Metadaten, Kalibrierungs-ID und alle neun Kennzahlen identisch zu Full-Fold 0.

Für alle 13 kanalübergreifenden Verfahren reproduziert der gemeinsame Reporter die Gesamtwerte für NRMSE, CRPS, SSIM und 90-%-Abdeckung ohne fehlende Paare. Eine zusätzliche Berechnung aus den Fallwerten bestätigte die Mittelung für neun Verfahren, sechs Kennzahlen und fünf Teilmengen je Fold und in Full. Die Vergleichsrechnung benötigte 442,58 s und maximal 577,7 MiB RSS. Der gesamte lokale Arbeitsstand einschließlich Vorhersagen belegt rund 7,7 GiB.

## Reproduktion

Bash im Repository-Stamm. `PY` ist der Interpreter der [Offline-Umgebung](OFFLINE.md) mit denselben Paketen wie die Eingabeläufe. `SOURCE` enthält die lokalen Challenge-Dateien. `BANK` zeigt auf den Ordner oberhalb von `strongweight/` aus [#61](strongweight_oof.md). `LOOKUP` und `SELECTOR` sind die Wurzelverzeichnisse der abgeschlossenen Läufe aus [#37](lookup.md#reproduktion) und [#35](selector.md#reproduktion). Alle drei Eingabeordner bleiben unverändert. `OUT` ist ein eigener, anfangs leerer Ausgabeordner. Die angegebenen Vergleichsnamen gelten für den gemessenen Stand. Bei einer Neuauflage die Namen aus den entsprechenden Läufen übernehmen.

Beim gemessenen Stand bestanden alle 300 Tests einschließlich der [Fit- und Adaptertests](../tests/test_fixedweight.py) und der [Vergleichstests](../tests/test_fixedweight_report.py). Die [Trainingspakete](../configs/fixedweight-requirements.txt) von #35 stehen nur beim Fit und in Tests auf dem Importpfad. Die gemeinsame Umgebung bleibt unverändert. Für eine Installation ohne Netz können die gepinnten Wheels über `PIP_NO_INDEX=1` und `PIP_FIND_LINKS` bereitgestellt werden.

```bash
set -eo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 CUDA_VISIBLE_DEVICES=""
PY="${PY:-python}"
SOURCE="${SOURCE:-challenge/data}"
OUT="${OUT:-runs/issue-39}"
: "${BANK:?}" "${LOOKUP:?}" "${SELECTOR:?}"
"$PY" -m venv "$OUT/fit-env"
FITPY="$OUT/fit-env/bin/python"
"$FITPY" -m pip install --only-binary=:all: --no-deps -r configs/fixedweight-requirements.txt
FITLIB=$("$FITPY" -c 'import sysconfig; print(sysconfig.get_path("purelib"))')
PYTHONPATH="$FITLIB" "$PY" -m pip check
PYTHONPATH="$FITLIB" "$PY" -m pytest -q

"$PY" -m trustfill prepare --source "$SOURCE" --root "$OUT"
manifest=a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615
test "$(cat "$OUT/dataset/manifest.sha256")" = "$manifest"
PYTHONPATH="$FITLIB" "$PY" -m research.fixedweight_fit --source "$SOURCE" --root "$OUT" --bank "$BANK"
"$PY" -m research.fixedweight_check --source "$SOURCE" --root "$OUT" --bank "$BANK"

for mode in quick standard full; do
  "$PY" -m trustfill run --source "$SOURCE" --root "$OUT" --workers 1 --no-plots \
    --mode "$mode" --config "$OUT/fixedweight/$mode.json" | tee "$OUT/$mode.log"
done

fixedweight_run_path() {
  sed -n "s/ $manifest\$//p" "$OUT/$1.log"
}
"$PY" -m research.fixedweight_report "$(fixedweight_run_path quick)" \
  --source "$SOURCE" --bank "$BANK" --lookup "$LOOKUP/quick-d38d2aa8ab295831" \
  --selector "$SELECTOR/quick-739643508591035b"
"$PY" -m research.fixedweight_report "$(fixedweight_run_path full)" \
  --source "$SOURCE" --bank "$BANK" --lookup "$LOOKUP/full-e644e48c5b747453" \
  --selector "$SELECTOR/full-f3478d0a729b7c4e" --standard "$(fixedweight_run_path standard)"
```

Der [Train-Abgleich](../research/fixedweight_check.py) prüft den Live-Adapter für je einen Fall der 30 Zellen auf Train von Fold 0. Die JSON-Checkpoints liegen als `model.pt` neben `training.json` und `inner.json` unter `$OUT/fixedweight/{quick,full}/<Fold>/`. Die Trainingsdateien belegen Gruppen, Bilder, Fall-Hashes, innere Splits, getestete Kombinationen, die drei inneren Gewichtsmodelle der Wahl und den Checkpointhash. Die generierten Laufkonfigurationen enthalten die lokalen Checkpointpfade.

Der [Vergleich](../research/fixedweight_report.py) prüft die gespeicherten Läufe einschließlich der Kalibrierung. Die [Diagnosen](../research/fixedweight_metrics.py) schreiben je Lauf unter `fixedweight_report/` die Teilmengen und Pfade in `comparison.json`, Einzelergebnisse in `case_scores.json` und die getrennten Streuungen in `calibration.json`. Unter `paired/` stehen die gemeinsamen Tabellen des zentralen Reporters. Fourier als Einzelkandidat ist separat nur für STEM ausgewiesen. Standard ist im Full-Bericht als `fold/0` enthalten. Messdaten, Modelle, vollständige Falltabellen und Vorhersagen einschließlich Standard bleiben lokal.
