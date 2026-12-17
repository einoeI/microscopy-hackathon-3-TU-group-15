# Vier Prüfmasken verbessern die regionale Mischung leicht · #93

**4×L3 erreicht auf 3.660 Fällen 0,055503 NRMSE und 0,033162 CRPS mit `distance`.** Gegenüber [#76](regionweight.md) sinkt die NRMSE um 0,0001592 (0,29 %), mehr als die Spannweite von 0,0000280. Ohne STEM bleibt der Vorteil (0,0001385) bei allen 75 Auslassungen erhalten. Damit ist die [Einsatzregel](finalists.md#wer-gewinnt-nach-der-vorgeschlagenen-regel) erfüllt. **Das Ergebnis ist explorativ.** Die Hypothese entstand erst aus #76 und #78 auf denselben Fällen, und die Spannweite erfasst diese Mehrfachnutzung nicht.

**Schon ein Bildgewicht erzielt mit zwei zusätzlichen Prüfmasken 95,3 % des Zugewinns der regionalen Variante.** Bei vier Masken senken Regionen die NRMSE gegenüber einem Bildgewicht um weitere 0,0002134.

## Vergleich

[Vorab festgelegt](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/93#issuecomment-7794464144) war 4×L3. Der [Adapter](../examples/regionprobe.py) verdeckt weitere sichtbare Messungen und lernt aus den Fehlern Gewichte je Bild (L1) oder für drei weiche Tiefenbereiche (L3). [Auf Train](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/93#issuecomment-7794825679) gewann 4×L3 gegen 2×L3 in allen Folds. Keine Nachwahl.

| Festlegung | Umsetzung |
| --- | --- |
| #76 | Masken 1–2, Mittelwerte und Gewichte beider Zwei-Masken-Varianten bitgleich auf allen 3.660 Fällen |
| [#78](nearprobe.md) | Zufallsmasken 3–4 ohne Ring oder Tiefenabgleich |
| L3 | Zentren 1/4/12 Pixel bzw. 4/16/48 Zeilen bei Cutoff, λ = 0,02 |
| Fünf Mitglieder | harmonic, nlm, wavelet, gmrf_aniso, patch (STEM stattdessen fourier) |
| Mittelung | Fünf Wiederholungen, dann Bilder (Full über alle Folds), dann Zellen gleich (Full 30) |

### NRMSE

| NRMSE | n | 4×L3 | 2×L3 | 4×L1 | 2×L1 | strongweight | axes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Full | 3.660 | 0,055503 | 0,055662 | 0,055717 | 0,055868 | 0,056302 | 0,066813 |
| Fold 0 | 720 | 0,055828 | 0,055906 | 0,056014 | 0,056111 | 0,056679 | 0,071539 |
| Fold 1 | 720 | 0,056468 | 0,056728 | 0,056635 | 0,056864 | 0,057136 | 0,066604 |
| Fold 2 | 720 | 0,053095 | 0,053353 | 0,053375 | 0,053631 | 0,054160 | 0,062139 |
| Fold 3 | 720 | 0,059993 | 0,060079 | 0,060254 | 0,060357 | 0,060712 | 0,072279 |
| Fold 4 | 780 | 0,053365 | 0,053484 | 0,053549 | 0,053643 | 0,054072 | 0,062456 |
| Einzelpixel | 610 | 0,028608 | 0,028609 | 0,028624 | 0,028625 | 0,029364 | 0,034793 |
| Zufallslinien | 610 | 0,036281 | 0,036290 | 0,036307 | 0,036313 | 0,036652 | 0,047315 |
| Scanlinien | 610 | 0,041995 | 0,042022 | 0,042269 | 0,042291 | 0,042490 | 0,048283 |
| Blobs | 610 | 0,041486 | 0,041623 | 0,041558 | 0,041693 | 0,042542 | 0,051249 |
| Lakes | 610 | 0,067549 | 0,067721 | 0,068217 | 0,068453 | 0,068701 | 0,080029 |
| Cutoff | 610 | 0,117101 | 0,117710 | 0,117324 | 0,117835 | 0,118064 | 0,139209 |
| Ohne STEM | 3.090 | 0,048429 | 0,048568 | 0,048670 | 0,048805 | 0,049331 | 0,056866 |
| Ohne Cutoff | 3.050 | 0,043184 | 0,043253 | 0,043395 | 0,043475 | 0,043950 | 0,052334 |
| STEM-Cutoff | 95 | 0,144023 | 0,145382 | 0,144242 | 0,145503 | 0,145554 | 0,208532 |

**Beide Vier-Masken-Varianten erhielten in jedem Fold `distance`.** Die Mittelwerte blieben gleich. [#32](finalists.md) wählt für Fold k auf Calibration (k+1) mod 5 per Gruppenauslassung. Innerhalb von 0,1 % des besten CRPS gilt die Reihenfolge `constant`, `mask`, `distance`. Für KPFM reicht eine Gruppe je Fold nur zur Kanalstreuung. Bei STEM-Cutoff steigt der CRPS von 0,087265 auf 0,093316, die 90-%-Abdeckung von 79,4 auf 86,3 %.

<details>
<summary>CRPS mit constant / distance</summary>

| Fälle | 4×L3 | 2×L3 | 4×L1 | 2×L1 | strongweight | axes konstant |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Full | 0,035824 / 0,033162 | 0,035939 / 0,033260 | 0,035964 / 0,033316 | 0,036074 / 0,033409 | 0,036240 / 0,033620 | 0,043166 |
| Fold 0 | 0,036569 / 0,033294 | 0,036656 / 0,033352 | 0,036684 / 0,033420 | 0,036771 / 0,033487 | 0,037009 / 0,033770 | 0,047561 |
| Fold 1 | 0,035864 / 0,032515 | 0,036055 / 0,032663 | 0,036008 / 0,032667 | 0,036168 / 0,032792 | 0,036305 / 0,032967 | 0,041742 |
| Fold 2 | 0,034798 / 0,032099 | 0,034937 / 0,032241 | 0,034968 / 0,032291 | 0,035128 / 0,032437 | 0,035272 / 0,032639 | 0,040065 |
| Fold 3 | 0,037935 / 0,035769 | 0,038008 / 0,035840 | 0,038097 / 0,035946 | 0,038175 / 0,036020 | 0,038317 / 0,036200 | 0,045182 |
| Fold 4 | 0,034649 / 0,032707 | 0,034736 / 0,032782 | 0,034766 / 0,032840 | 0,034845 / 0,032905 | 0,035007 / 0,033111 | 0,041630 |
| Einzelpixel | 0,023987 / 0,018998 | 0,024024 / 0,019006 | 0,024039 / 0,019018 | 0,024071 / 0,019025 | 0,024271 / 0,019353 | 0,028032 |
| Zufallslinien | 0,026303 / 0,022437 | 0,026344 / 0,022453 | 0,026354 / 0,022463 | 0,026388 / 0,022475 | 0,026523 / 0,022655 | 0,031350 |
| Scanlinien | 0,028250 / 0,025423 | 0,028286 / 0,025435 | 0,028398 / 0,025597 | 0,028426 / 0,025605 | 0,028501 / 0,025672 | 0,032744 |
| Blobs | 0,028267 / 0,025305 | 0,028347 / 0,025364 | 0,028335 / 0,025362 | 0,028409 / 0,025420 | 0,028710 / 0,025816 | 0,033930 |
| Lakes | 0,039723 / 0,038564 | 0,039839 / 0,038675 | 0,040116 / 0,039042 | 0,040263 / 0,039194 | 0,040417 / 0,039349 | 0,047709 |
| Cutoff | 0,068413 / 0,068247 | 0,068795 / 0,068628 | 0,068546 / 0,068415 | 0,068885 / 0,068735 | 0,069017 / 0,068873 | 0,085230 |
| Ohne STEM | 0,031637 / 0,028382 | 0,031734 / 0,028466 | 0,031792 / 0,028551 | 0,031889 / 0,028636 | 0,032091 / 0,028894 | 0,036178 |
| Ohne Cutoff | 0,029306 / 0,026145 | 0,029368 / 0,026187 | 0,029448 / 0,026296 | 0,029511 / 0,026344 | 0,029684 / 0,026569 | 0,034753 |
| STEM-Cutoff | 0,087265 / 0,093316 | 0,088104 / 0,094170 | 0,087483 / 0,093632 | 0,088255 / 0,094337 | 0,088277 / 0,094409 | 0,143403 |

</details>

<details>
<summary>Kontrollen und Einzelverfahren mit konstanter Streuung</summary>

NRMSE / CRPS. Fourier ist nur für STEM definiert. Bei patch sind die STEM-Werte eine Kontrolle außerhalb des gewählten Panels.

| Verfahren | Full | Ohne STEM | Nur STEM |
| --- | ---: | ---: | ---: |
| harmonic | 0,060021 / 0,037980 | 0,052715 / 0,033574 | 0,089245 / 0,055603 |
| patch_smooth | 0,062635 / 0,040655 | 0,053626 / 0,034253 | 0,098667 / 0,066262 |
| wavelet | 0,059252 / 0,037683 | 0,051956 / 0,033306 | 0,088437 / 0,055192 |
| nlm | 0,064021 / 0,041456 | 0,055810 / 0,035495 | 0,096861 / 0,065300 |
| gmrf_aniso | 0,063281 / 0,041407 | 0,051294 / 0,033636 | 0,111230 / 0,072489 |
| patch | 0,062294 / 0,039975 | 0,053564 / 0,033975 | 0,097214 / 0,063977 |
| fourier | – | – | 0,088119 / 0,056677 |
| biharmonic | 0,064528 / 0,042003 | 0,052714 / 0,034301 | 0,111788 / 0,072809 |
| fixedweight | 0,057541 / 0,037128 | 0,049868 / 0,032291 | 0,088232 / 0,056473 |
| strongweight | 0,056302 / 0,036240 | 0,049331 / 0,032091 | 0,084185 / 0,052834 |
| 2×L3 | 0,055662 / 0,035939 | 0,048568 / 0,031734 | 0,084042 / 0,052758 |
| 4×L3 | 0,055503 / 0,035824 | 0,048429 / 0,031637 | 0,083800 / 0,052572 |
| axes | 0,066813 / 0,043166 | 0,056866 / 0,036178 | 0,106601 / 0,071116 |

</details>

### Δ NRMSE in Millionsteln

**4×L3 minus Kontrolle**, negativ ist besser. Klammern zeigen die Spanne nach Auslassen je einer Herkunftsgruppe bei weiterhin vollständigen Zellen. **≈ bedeutet „kein belastbarer Unterschied“** bei Vorzeichenwechsel oder wenn der Betrag die Spannweite nicht übersteigt. Es zählen ungerundete Werte. Das sind keine Konfidenzintervalle.

| Fälle | Auslassungen | 2×L3 | 4×L1 | strongweight |
| --- | ---: | ---: | ---: | ---: |
| Full | 94/94 | −159 [−168…−140] | −213 [−221…−199] | −799 [−832…−770] |
| Fold 0 | 18/19 | −79 [−97…−33] | −186 [−194…−170] | −852 [−893…−765] |
| Fold 1 | 17/18 | −260 [−292…−170] | −167 [−225…−131] | −669 [−870…−565] |
| Fold 2 | 17/18 | −259 [−303…−145] | −280 [−314…−214] | −1065 [−1132…−935] |
| Fold 3 | 18/19 | −86 [−96…−68] | −261 [−276…−242] | −719 [−755…−681] |
| Fold 4 | 19/20 | −119 [−127…−104] | −183 [−191…−176] | −707 [−744…−640] |
| Einzelpixel | 94/94 | −1 [−1…0] ≈ | −16 [−17…−16] | −755 [−789…−722] |
| Zufallslinien | 94/94 | −10 [−15…−7] | −27 [−29…−24] | −371 [−392…−328] |
| Scanlinien | 94/94 | −26 [−28…−21] | −274 [−281…−253] | −494 [−514…−465] |
| Blobs | 94/94 | −137 [−145…−124] | −72 [−75…−65] | −1056 [−1111…−1019] |
| Lakes | 94/94 | −173 [−212…−124] | −669 [−711…−617] | −1152 [−1236…−1094] |
| Cutoff | 94/94 | −609 [−635…−506] | −223 [−266…−139] | −963 [−988…−787] |
| Ohne STEM | 75/75 | −138 [−150…−115] | −240 [−250…−223] | −902 [−944…−866] |
| Ohne Cutoff | 94/94 | −69 [−75…−62] | −211 [−221…−199] | −766 [−802…−744] |
| STEM-Cutoff | 19/19 | −1359 [−1458…−926] | −219 [−430…−91] ≈ | −1531 [−1621…−874] |

<details>
<summary>Einsatzregel aus #32 für Full in Millionsteln</summary>

| Kontrolle | NRMSE-Vorsprung | Spannweite |
| --- | ---: | ---: |
| harmonic | 4517,9 | 238,1 |
| wavelet | 3749,1 | 181,4 |
| fixedweight | 2038,0 | 204,2 |
| strongweight | 798,8 | 62,0 |
| 2×L1 | 365,1 | 36,3 |
| 2×L3 | 159,2 | 28,0 |
| 4×L1 | 213,4 | 21,6 |

</details>

<details>
<summary>Δ CRPS mit konstanter Streuung</summary>

| Fälle | 2×L3 | 4×L1 | strongweight |
| --- | ---: | ---: | ---: |
| Full | −115 [−121…−104] | −141 [−143…−133] | −416 [−427…−401] |
| Fold 0 | −87 [−98…−61] | −115 [−120…−106] | −440 [−455…−397] |
| Fold 1 | −191 [−214…−131] | −145 [−181…−115] | −441 [−527…−388] |
| Fold 2 | −140 [−164…−70] | −170 [−185…−135] | −474 [−514…−392] |
| Fold 3 | −73 [−81…−65] | −162 [−172…−136] | −382 [−399…−358] |
| Fold 4 | −87 [−93…−80] | −118 [−122…−112] | −358 [−370…−342] |
| Einzelpixel | −37 [−40…−35] | −52 [−53…−49] | −284 [−291…−276] |
| Zufallslinien | −40 [−43…−39] | −51 [−52…−48] | −219 [−227…−210] |
| Scanlinien | −36 [−37…−33] | −148 [−151…−130] | −251 [−258…−236] |
| Blobs | −80 [−83…−69] | −68 [−70…−65] | −444 [−467…−428] |
| Lakes | −116 [−135…−91] | −393 [−414…−369] | −694 [−743…−664] |
| Cutoff | −382 [−407…−316] | −133 [−149…−82] | −604 [−618…−488] |
| Ohne STEM | −97 [−105…−85] | −155 [−157…−145] | −454 [−468…−435] |
| Ohne Cutoff | −62 [−65…−58] | −142 [−146…−135] | −378 [−392…−366] |
| STEM-Cutoff | −839 [−897…−555] | −218 [−295…−48] ≈ | −1013 [−1072…−644] |

</details>

<details>
<summary>Δ CRPS mit distance</summary>

| Fälle | 2×L3 | 4×L1 | strongweight |
| --- | ---: | ---: | ---: |
| Full | −98 [−104…−88] | −154 [−157…−148] | −458 [−468…−444] |
| Fold 0 | −59 [−70…−33] | −126 [−138…−110] | −477 [−507…−417] |
| Fold 1 | −148 [−164…−99] | −152 [−196…−118] | −452 [−539…−399] |
| Fold 2 | −142 [−164…−85] | −192 [−204…−165] | −540 [−584…−455] |
| Fold 3 | −70 [−76…−64] | −176 [−187…−151] | −431 [−457…−407] |
| Fold 4 | −75 [−80…−68] | −134 [−138…−128] | −405 [−426…−383] |
| Einzelpixel | −8 [−11…−6] | −20 [−21…−18] | −356 [−367…−344] |
| Zufallslinien | −16 [−19…−14] | −26 [−27…−24] | −218 [−226…−207] |
| Scanlinien | −12 [−14…−11] | −174 [−183…−153] | −249 [−257…−235] |
| Blobs | −60 [−63…−50] | −57 [−60…−53] | −511 [−535…−496] |
| Lakes | −110 [−130…−86] | −478 [−499…−454] | −785 [−834…−755] |
| Cutoff | −381 [−406…−330] | −168 [−185…−128] | −627 [−640…−532] |
| Ohne STEM | −84 [−91…−72] | −169 [−172…−161] | −512 [−525…−495] |
| Ohne Cutoff | −41 [−44…−37] | −151 [−155…−143] | −424 [−437…−412] |
| STEM-Cutoff | −854 [−911…−613] | −316 [−397…−150] | −1092 [−1161…−684] |

</details>

<details>
<summary>Teilmengen je Fold gegenüber #76</summary>

NRMSE / CRPS constant / CRPS distance. Für axes steht nur die konstante Streuung.

| Teilmenge · Fold | n | 4×L3 | 2×L3 | Δ NRMSE | axes (konstant) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Ohne STEM · 0 | 600 | 0,054624 / 0,034913 / 0,031367 | 0,054648 / 0,034959 / 0,031400 | −24 [−34…−5] ≈ | 0,063318 / 0,039632 |
| Ohne STEM · 1 | 600 | 0,046918 / 0,030982 / 0,026917 | 0,047119 / 0,031140 / 0,027033 | −201 [−241…−173] | 0,055309 / 0,035686 |
| Ohne STEM · 2 | 630 | 0,042628 / 0,029177 / 0,025973 | 0,042853 / 0,029303 / 0,026095 | −225 [−281…−83] | 0,050249 / 0,033260 |
| Ohne STEM · 3 | 600 | 0,052547 / 0,033603 / 0,031003 | 0,052647 / 0,033681 / 0,031077 | −100 [−113…−77] | 0,062611 / 0,038880 |
| Ohne STEM · 4 | 660 | 0,046271 / 0,030084 / 0,027098 | 0,046411 / 0,030165 / 0,027172 | −140 [−151…−122] | 0,053839 / 0,034112 |
| Ohne Cutoff · 0 | 600 | 0,041277 / 0,028666 / 0,025036 | 0,041296 / 0,028732 / 0,025061 | −19 [−31…−8] ≈ | 0,049659 / 0,033431 |
| Ohne Cutoff · 1 | 600 | 0,044271 / 0,029213 / 0,025666 | 0,044368 / 0,029315 / 0,025724 | −96 [−115…−62] | 0,053579 / 0,034095 |
| Ohne Cutoff · 2 | 600 | 0,041345 / 0,028954 / 0,025592 | 0,041373 / 0,028962 / 0,025620 | −28 [−55…−14] ≈ | 0,050687 / 0,034466 |
| Ohne Cutoff · 3 | 600 | 0,046029 / 0,030087 / 0,028033 | 0,046119 / 0,030143 / 0,028079 | −91 [−101…−71] | 0,056562 / 0,035612 |
| Ohne Cutoff · 4 | 650 | 0,044120 / 0,030210 / 0,026885 | 0,044219 / 0,030281 / 0,026933 | −99 [−113…−79] | 0,052596 / 0,036876 |
| STEM-Cutoff · 0 | 20 | 0,179294 / 0,109902 / 0,107920 | 0,180965 / 0,110811 / 0,108809 | −1670 [−2227…−227] ≈ | 0,407477 / 0,301285 |
| STEM-Cutoff · 1 | 20 | 0,131219 / 0,073602 / 0,072852 | 0,133660 / 0,075154 / 0,074241 | −2442 [−3231…−207] ≈ | 0,144370 / 0,086008 |
| STEM-Cutoff · 2 | 15 | 0,141056 / 0,080709 / 0,089140 | 0,144076 / 0,082296 / 0,090740 | −3021 [−4482…−169] ≈ | 0,148754 / 0,084033 |
| STEM-Cutoff · 3 | 20 | 0,170857 / 0,111427 / 0,109575 | 0,170931 / 0,111673 / 0,109813 | −74 [−239…+154] ≈ | 0,219161 / 0,156054 |
| STEM-Cutoff · 4 | 20 | 0,096948 / 0,059045 / 0,086051 | 0,096950 / 0,059134 / 0,086390 | −2 [−63…+43] ≈ | 0,107954 / 0,074791 |

</details>

## Woher kommt der Gewinn?

NRMSE-Gewinne in Millionsteln, positiv ist besser. Cutoff trägt 63,8 % des Full-Gewinns gegenüber #76 bei. Auf STEM-Cutoff ist der Unterschied zu 4×L1 nicht belastbar. Für Folds 0+1 ohne STEM gilt gegenüber #76 Δ = −113 [−149…−76] bei 29 Auslassungen.

| Teilmenge | 2→4 bei L3 | 2→4 bei L1 | L1→L3 bei 2 | L1→L3 bei 4 | strongweight→4×L3 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Full | 159,2 | 151,7 | 205,9 | 213,4 | 798,8 |
| Ohne STEM | 138,5 | 135,1 | 237,0 | 240,4 | 902,1 |
| Ohne Cutoff | 69,2 | 79,9 | 222,1 | 211,4 | 766,0 |
| STEM-Cutoff | 1358,7 | 1260,8 | 121,0 | 219,0 | 1530,8 |

**Rückfall aufs Bildgewicht, zwei → vier Masken.** Alle 3.660 Fälle lieferten vier Prüfmasken und fünf Mitglieder. Jede Region unter 64 wirksamen Prüfpixeln war zugleich zu tief. Die Fläche gewichtet die gesamte Lücke nach Regionsanteil.

In 434 Fällen entfiel je ein Rückfall, weil die Prüfmasken für eine weitere belegte Region tief genug reichten. Diese Fälle tragen bei ursprünglicher Gewichtung 6,2 von 159,2 Millionsteln (3,9 %) zum Gewinn bei, ohne STEM 3,7 %. Das isoliert keinen kausalen Effekt.

| Maske | Belegt | Leer | Unter 64 | Zu tief | Beides | Rückfälle | Anteil % | Fläche % |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Alle | 10.497 | 483 | 1.383 → 1.367 | 3.080 → 2.646 | 1.383 → 1.367 | 3.080 → 2.646 | 29,3 → 25,2 | 16,2 → 9,5 |
| Einzelpixel | 1.601 | 229 | 381 → 381 | 882 → 867 | 381 → 381 | 882 → 867 | 55,1 → 54,2 | 11,9 → 11,5 |
| Zufallslinien | 1.618 | 212 | 390 → 377 | 879 → 808 | 390 → 377 | 879 → 808 | 54,3 → 49,9 | 21,1 → 19,6 |
| Scanlinien | 1.788 | 42 | 2 → 0 | 407 → 325 | 2 → 0 | 407 → 325 | 22,8 → 18,2 | 6,9 → 5,8 |
| Blobs | 1.830 | 0 | 610 → 609 | 610 → 610 | 610 → 609 | 610 → 610 | 33,3 → 33,3 | 18,9 → 18,9 |
| Lakes | 1.830 | 0 | 0 → 0 | 26 → 0 | 0 → 0 | 26 → 0 | 1,4 → 0,0 | 0,8 → 0,0 |
| Cutoff | 1.830 | 0 | 0 → 0 | 276 → 36 | 0 → 0 | 276 → 36 | 15,1 → 2,0 | 36,9 → 6,6 |

<details>
<summary>Pfade und Rückfälle auf gleichen Fällen</summary>

[Zwei Masken](regionweight_tables.md#rückfälle-und-sonderpfade-gegen-axes) · Hier NRMSE / CRPS gegen axes auf denselben Fällen. Ohne Zusatz gilt 4×L3 mit `constant`. σ zeigt die wirksame Stufe bei `distance`. Pfade überlappen. `dominant`, `pixels` und σ zählen nur betroffene Testpixel, 0/1/2 bedeutet nah/mittig/tief. Mitglieder zählen bei positivem Gewicht.

| Rückfälle | n | Zellen | 4×L3 | 2×L3 | axes |
| --- | ---: | ---: | ---: | ---: | ---: |
| Weniger | 434 | 24 | 0,061272 / 0,038776 | 0,061331 / 0,038819 | 0,070982 / 0,044827 |
| Unverändert | 3.226 | 30 | 0,054598 / 0,035164 | 0,054815 / 0,035323 | 0,067020 / 0,043398 |

**Regionen und Streuung**

| Pfad | n | H-Pixel | Zellen | Verfahren | axes |
| --- | ---: | ---: | ---: | ---: | ---: |
| Alle Regionen örtlich geschätzt | 1.554 | 17.537.044 | 24 | 0,059373 / 0,037892 | 0,071503 / 0,045999 |
| Mindestens ein Rückfall | 2.106 | 22.296.943 | 25 | 0,057185 / 0,037762 | 0,068691 / 0,045712 |
| Tiefe und weniger als 64 | 1.367 | 8.415.660 | 15 | 0,035457 / 0,025908 | 0,044345 / 0,030650 |
| Nur Tiefe | 1.279 | 20.121.255 | 21 | 0,058872 / 0,038901 | 0,070134 / 0,047190 |
| Nah · örtlich | 3.660 | 39.833.987 | 30 | 0,055503 / 0,035824 | 0,066813 / 0,043166 |
| Mitte · Rückfall | 896 | 10.182.323 | 10 | 0,032015 / 0,025178 | 0,040451 / 0,029813 |
| Mitte · örtlich | 2.764 | 29.651.664 | 30 | 0,055598 / 0,035673 | 0,067062 / 0,043005 |
| Tief · Rückfall | 1.750 | 18.354.592 | 25 | 0,057234 / 0,037596 | 0,068708 / 0,045439 |
| Tief · örtlich | 1.427 | 15.909.155 | 15 | 0,075714 / 0,045432 | 0,089671 / 0,055453 |
| `dominant/0/fit` | 3.659 | 28.266.865 | 30 | 0,042053 / 0,028887 | 0,058864 / 0,039404 |
| `dominant/1/deep` | 548 | 29.227 | 10 | 0,040627 / 0,030204 | 0,080146 / 0,052028 |
| `dominant/1/fit` | 2.754 | 4.958.751 | 30 | 0,059657 / 0,037486 | 0,081862 / 0,050462 |
| `dominant/2/deep` | 53 | 495.772 | 13 | 0,096347 / 0,060064 | 0,109465 / 0,069979 |
| `dominant/2/fit` | 1.134 | 6.083.372 | 15 | 0,097648 / 0,059803 | 0,110248 / 0,068338 |
| 4×L3 · σ nach Kanal | 300 | 3.371.011 | 6 | 0,061398 / 0,036153 | 0,068470 / 0,039870 |
| 4×L3 · σ nach Distanz | 3.360 | 36.437.209 | 24 | 0,054006 / 0,032408 | 0,066371 / 0,043982 |
| 4×L3 · σ nach Maske | 79 | 25.767 | 14 | 0,046112 / 0,031968 | 0,059345 / 0,041635 |
| 4×L1 · Bildgewicht | 3.660 | 39.833.987 | 30 | 0,055717 / 0,035964 | 0,066813 / 0,043166 |
| 4×L1 · σ nach Kanal | 300 | 3.371.011 | 6 | 0,061615 / 0,036291 | 0,068470 / 0,039870 |
| 4×L1 · σ nach Distanz | 3.360 | 36.437.209 | 24 | 0,054219 / 0,032565 | 0,066371 / 0,043982 |
| 4×L1 · σ nach Maske | 79 | 25.767 | 14 | 0,046490 / 0,032129 | 0,059345 / 0,041635 |

**Mitglieder und Sonderfälle**

| Pfad | n | H-Pixel | Zellen | Verfahren | axes |
| --- | ---: | ---: | ---: | ---: | ---: |
| 1 mit Gewicht > 0 | 442 | 3.906.857 | 17 | 0,031943 / 0,023319 | 0,042508 / 0,028631 |
| 2 mit Gewicht > 0 | 696 | 6.282.507 | 26 | 0,055771 / 0,036476 | 0,071327 / 0,046642 |
| 3 mit Gewicht > 0 | 794 | 8.333.215 | 29 | 0,051656 / 0,034540 | 0,063194 / 0,041915 |
| 4 mit Gewicht > 0 | 819 | 9.633.998 | 29 | 0,057679 / 0,036167 | 0,067180 / 0,041907 |
| 5 mit Gewicht > 0 | 909 | 11.677.410 | 28 | 0,063011 / 0,038552 | 0,072040 / 0,044528 |
| fourier beteiligt | 466 | 5.081.286 | 6 | 0,088330 / 0,055349 | 0,106551 / 0,069600 |
| gmrf_aniso beteiligt | 3.298 | 34.763.099 | 30 | 0,055488 / 0,035722 | 0,064907 / 0,041426 |
| nlm beteiligt | 2.704 | 30.498.915 | 30 | 0,054471 / 0,035097 | 0,063635 / 0,040614 |
| patch beteiligt | 1.540 | 18.387.799 | 24 | 0,051503 / 0,032832 | 0,059828 / 0,037467 |
| wavelet beteiligt | 2.327 | 28.337.644 | 30 | 0,055946 / 0,035891 | 0,067104 / 0,043173 |
| GMRF · Standardrichtung | 3 | 49.152 | 2 | 0,027328 / 0,018102 | 0,026897 / 0,019432 |
| GMRF · aus Messwerten | 3.266 | 34.430.828 | 30 | 0,055472 / 0,035704 | 0,064798 / 0,041365 |
| GMRF · begrenzt | 29 | 283.119 | 6 | 0,028489 / 0,023436 | 0,045588 / 0,032393 |
| `gmrf_aniso/depth` | 1.864 | 19.150.349 | 30 | 0,052075 / 0,033755 | 0,060921 / 0,039183 |
| `gmrf_aniso/solved` | 1.434 | 15.612.750 | 23 | 0,039339 / 0,027613 | 0,049106 / 0,032916 |
| harmonic · gelöst | 1.702 | 21.325.815 | 28 | 0,061974 / 0,038389 | 0,073294 / 0,046030 |
| `wavelet/limit` | 2.321 | 28.237.307 | 30 | 0,055962 / 0,035930 | 0,067098 / 0,043166 |
| `wavelet/tolerance` | 6 | 100.337 | 2 | 0,121454 / 0,061446 | 0,160861 / 0,102367 |
| `cases/nlm/fallback` | 6 | 65.280 | 4 | 0,116577 / 0,065077 | 0,128873 / 0,071153 |
| `cases/nlm/mixed` | 1.529 | 21.431.379 | 30 | 0,055493 / 0,035043 | 0,065013 / 0,040534 |
| `cases/nlm/supported` | 1.169 | 9.002.256 | 19 | 0,039265 / 0,027619 | 0,047838 / 0,032609 |
| `cases/patch/mixed` | 1.164 | 17.420.791 | 24 | 0,050135 / 0,032191 | 0,058393 / 0,036715 |
| `cases/patch/supported` | 376 | 967.008 | 17 | 0,058745 / 0,035096 | 0,066088 / 0,039339 |
| `pixels/fourier/collinear` | 8 | 75.967 | 4 | 0,067889 / 0,046123 | 0,087447 / 0,062664 |
| `pixels/fourier/lattice` | 334 | 3.558.811 | 6 | 0,103602 / 0,060930 | 0,121921 / 0,074000 |
| `pixels/fourier/weak_peaks` | 124 | 1.446.508 | 6 | 0,066787 / 0,049380 | 0,091182 / 0,070362 |
| `pixels/nlm/fallback/both_axes` | 556 | 312.341 | 18 | 0,066075 / 0,045662 | 0,079919 / 0,054292 |
| `pixels/nlm/fallback/cutoff_median` | 414 | 5.947.223 | 5 | 0,114708 / 0,066940 | 0,120787 / 0,070360 |
| `pixels/nlm/fallback/no_axis_median` | 25 | 205 | 5 | 0,057501 / 0,039609 | 0,136540 / 0,100180 |
| `pixels/nlm/fallback/one_axis` | 568 | 732.319 | 10 | 0,049816 / 0,033793 | 0,056587 / 0,038842 |
| `pixels/nlm/supported` | 2.698 | 23.506.827 | 30 | 0,045099 / 0,029967 | 0,060417 / 0,039026 |
| `pixels/patch/fallback/both_axes` | 311 | 19.998 | 16 | 0,039820 / 0,029749 | 0,057928 / 0,041361 |
| `pixels/patch/fallback/cutoff_median` | 453 | 5.543.187 | 4 | 0,115242 / 0,067991 | 0,121811 / 0,071151 |
| `pixels/patch/fallback/no_axis_median` | 30 | 145 | 4 | 0,028152 / 0,028279 | 0,087924 / 0,060021 |
| `pixels/patch/fallback/one_axis` | 417 | 107.613 | 8 | 0,035926 / 0,026853 | 0,039885 / 0,029423 |
| `pixels/patch/supported` | 1.540 | 12.716.856 | 24 | 0,048090 / 0,030713 | 0,059386 / 0,037359 |

</details>

## Grenzen

**Explorativ.** Die Idee entstand aus #76 und #78 auf denselben Fällen. Zehn vollständige Ensemblevergleiche waren vorab dokumentiert (#35, #37, #39, #40, #61, #62, #69, #76, #77, #78), mit #87 und #93 mindestens zwölf. #34 und #38 nutzten Teilmengen. Basisergebnisse der Folds 0/1 waren bekannt. Folds 2–4 enthalten Bilder der Parameterwahl und bleiben beschreibend. Fold 0 (Standard) ist für STEM untypisch. Nur 19 Kacheln aus zwei Frames ohne Einzelzuordnung. Weitere AFM/PFM-Abhängigkeiten sind möglich. Die gemeinsame Streuung hat keine eigene unabhängige Wertung.

## Laufzeit und lokale Prüfung

NRMSE / CRPS mit `constant`. Dauer für alle drei Verfahren, Inferenzzeiten mit Zwischenspeicher. „Inkl.“ addiert die separat gemessenen Zeiten der Mitglieder für innere und äußere Vorhersagen. Parallele Sitzungen können die Zeiten verzerren.

| Schritt | Aufwand |
| --- | --- |
| Pilot auf 30 Train-Fällen | 26,1 s, 0,52 GiB |
| Masken 3–4 | 15.780 Vorhersagen aus #78 nach Prüfsummenabgleich, 20.820 einmal berechnet einschließlich Pilot |
| Höchste beobachtete Summe der Prozess-RSS | 2,60 GiB bei der Fallprüfung, 0,5-s-Abtastung, nur CPU |
| Originale, ohne Zwischenspeicher | 122 × vier Masken, keine Ausfälle. 275,05 s Inferenz, 2,25 s/Bild ([#76](regionweight.md) 1,46 s/Bild) |
| Lokales Paket `c3f2164caf92603b…` | `distance` aus fünf Calibration-Folds, 1.655.409 fehlende Pixel. `research.official check` bestanden. Keine Übermittlung |

| Lauf | n | 4×L3 | axes | Dauer s | 4×L3 s | axes s | 4×L3 inkl. s/Fall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `quick-1c1daa12169d453a` | 30 | 0,046043 / 0,031962 | 0,053956 / 0,035899 | 9,92 | 1,2 | 0,09 | 3,080 |
| `standard-937d308b455fcd1f` | 720 | 0,055828 / 0,036569 | 0,071539 / 0,047561 | 68,31 | 29,6 | 2,64 | 3,375 |
| `full-c73363086071e9a5` | 3.660 | 0,055503 / 0,035824 | 0,066813 / 0,043166 | 341,15 | 150,5 | 12,71 | 3,448 |

<details>
<summary>Reproduktion und Prüfsummen</summary>

[Offline v3](OFFLINE.md) mit `requirements-eval.txt` und [Zusatzpaketen](../configs/regionprobe-requirements.txt). Die gesamte Testsuite benötigt zusätzlich `configs/nearprobe-requirements.txt`.

| Variable | Verzeichnis |
| --- | --- |
| S, R | Challenge-Daten, eigener leerer Laufordner |
| B, A, N | [#69](finalmix.md), [#76](regionweight.md), [#78](nearprobe.md) mit ihren referenzierten Ablagen, nur lesend |
| Q, T, F | Ausgegebene Ordner für Quick, Standard und Full |

```bash
set -eu
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1 NUMEXPR_NUM_THREADS=1 BLIS_NUM_THREADS=1 CUDA_VISIBLE_DEVICES=""
args=(--root "$R" --source "$S")
inputs=("${args[@]}" --region "$A" --near "$N" --bank "$B")
python -m trustfill prepare "${args[@]}"
grep -Fx a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615 "$R/dataset/manifest.sha256"
probes=(python -m research.regionprobe_probes "${inputs[@]}")
"${probes[@]}" pilot
for i in 0 1 2 3; do "${probes[@]}" generate --shard "$i" --shards 4; done
"${probes[@]}" index --shards 4
python -m research.regionprobe_prepare prepare "${inputs[@]}"
train=(python -m research.regionprobe_prepare train "${args[@]}" --shards 5)
for i in 0 1 2 3 4; do "${train[@]}" --shard "$i"; done
"${train[@]}" --merge
for m in quick standard full; do
  workers=3
  if [[ "$m" == quick ]]; then workers=1; fi
  python -m trustfill run "${args[@]}" --config "$R/regionprobe/$m.json" --mode "$m" --workers "$workers" --no-plots
done
```

Standard-Vorhersagen in `$T` aufbewahren. Weitere Streuungen, Fallwerte und Spannweiten liegen in `$F/regionprobe_report`. SHA-256 der #76-Kontrollen beginnt mit `950a0c62`.

```bash
report=(python -m research.regionprobe_report "${args[@]}" --full "$F")
"${report[@]}" calibrate
old=(--region "$A/full-2d5380123a07afb4" --standard "$T")
for i in 0 1 2 3 4; do "${report[@]}" check "${old[@]}" --shard "$i" --shards 5; done
"${report[@]}" combine "${old[@]}" --quick "$Q"
python -m pytest -q
```

Nur bei erfüllter Einsatzregel einmal lokal ausführen.

```bash
python -m research.regionprobe_finalist "${args[@]}" --quick "$Q" --standard "$T" --full "$F"
P=$(python -c 'import json,sys; print(json.load(open(sys.argv[1]))["preview"])' "$R/regionprobe/finalist/receipt.json")
python -m research.official check "$R/regionprobe/finalist/$P" --source "$S"
```

Präfixe des geprüften Laufs mit `438509b`. Ergebnisdateien enthalten auch Laufzeiten.

| Lauf | SHA-256 der Fall-IDs | SHA-256 Ergebnisse |
| --- | --- | --- |
| Quick | `0ca354ffdd83ba51…` | `c8084ec3bea3eacc…` |
| Standard | `dc6e5098b5c0c4c7…` | `5ec6dc4299692ddf…` |
| Full | `2cfd5b3a51930dcb…` | `f3490332f122744e…` |

</details>
