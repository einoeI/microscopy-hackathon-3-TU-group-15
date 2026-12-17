# Pixelweise Gewichtung für Trust the Fill · #40

**Lohnt sich das Netz?** In Fold 1 senkt die räumliche Gewichtung die Fehler gegenüber bildweit gemittelten Gewichten. Auch `harmonic` und der bildweise Selektor liegen bei NRMSE und CRPS hinter `pixel`, mit und ohne STEM. Gegenüber den festen Gewichten aus #39 bleibt ein Vorteil des Netzes offen. `fixedweight` erzielt in Fold 1 mit und ohne STEM sowie in Full ohne STEM die niedrigeren Fehler. In Full mit allen Kanälen hat `fixedweight` die niedrigere NRMSE und `pixel` den knapp niedrigeren CRPS.

**Nachträgliche Referenz aus #39.** Der Vergleich mit [PR #66](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/66) ([Stand `38a387d`](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/blob/38a387d9831edaeb3b6b633c332493e9447a6747/docs/fixedweight.md), Review läuft) war für #40 nicht vorab festgelegt und hatte keinen Einfluss auf die Modellauswahl. Die Tabelle beruht auf den gespeicherten Fallmetriken aus `full-089437ade7a93e20` (#39, `3774ee1`) und `full-173c6df36824a175` (#40, `e760b52`). Manifest, Splits, Fall-IDs und alle neun `axes`-Metriken je Fall stimmen überein.

| Auswahl | Fälle | fixedweight NRMSE / CRPS | pixel NRMSE / CRPS |
|---|---:|---:|---:|
| Fold 1 | 720 | 0,058061 / 0,036654 | 0,059029 / 0,037079 |
| Fold 1 ohne STEM | 600 | 0,047891 / 0,031434 | 0,049471 / 0,032241 |
| Full | 3.660 | 0,057541 / 0,037128 | 0,058245 / 0,037034 |
| Full ohne STEM | 3.090 | 0,049868 / 0,032291 | 0,051534 / 0,032997 |

`fixedweight` lernt räumlich feste Gewichte je Kanal und, bei genügend Gruppen, je Maskenart. Zusätzlich stehen `axes`, `patch_smooth` und `biharmonic` zur Wahl, in Fold 3 auch TV. Der größere Kandidatensatz könnte den Unterschied erklären. In **Full ohne STEM** liegt `pixel` mit 0,051534 NRMSE nahe am eigenen Fallorakel mit 0,051273. Das Orakel wählt mit Kenntnis der Zielwerte pro Fall genau einen der drei verfügbaren Kandidaten. Seine NRMSE begrenzt nur diese harte Wahl. Mischungen und größere Kandidatensätze können darunter liegen.

**Was bringt die räumliche Gewichtung?** Ersetzt man die Gewichte durch ihren Mittelwert über alle Lücken desselben Bildes, bleiben Netz und Kandidaten identisch. Gegenüber dieser Kontrolle sinken NRMSE / CRPS in Fold 1 um 0,000318 / 0,000126, ohne STEM um 0,000483 / 0,000185. Der einfachere 1×1-Mischer kommt dem CNN im Mittel über alle 720 Fälle bis auf 0,000022 NRMSE nahe. Ein allgemeiner Vorteil des größeren Netzes lässt sich daraus nicht ableiten.

**Der Aufwand ist hoch.** In Fold 1 kostet die Inferenz 228,92 s gegenüber 20,92 s für `harmonic` und 47,93 s für den Selektor. Die Mischung muss alle aktiven Vorschläge berechnen. An Lückenrändern sinkt der mittlere Gradientenfehler. An Kanten mit einem Wechsel des stärksten Gewichts steigt er gegenüber der bildweit gemittelten Kontrolle.

[Versuchsplan und Leckageprüfungen](learned_ensemble.md) · [Vergleich](#vergleich-je-fold) · [Übergänge](#nähte-und-gewichtskarten) · [Rückfälle](#rückfälle-und-sonderpfade) · [Reproduktion](#reproduktion)

## Vergleich je Fold

Fehlerpaare stehen für **NRMSE / normierten Gauß-CRPS**, kleiner ist besser. Alle Verfahren werden auf denselben zusätzlich verdeckten Pixeln H verglichen. Jedes Verfahren und jeder Seed hat seine eigene `constant`-Kalibrierung pro Kanal aus der nächsten Partition. Gemittelt werden zuerst die Wiederholungen eines Bildes je Maskenart, dann die Bilder je Kanal-Masken-Zelle, zuletzt die Zellen mit gleichem Gewicht. Für Full werden alle Bilder innerhalb jeder der 30 Zellen zusammengeführt. Differenzen basieren auf ungerundeten Werten.

- `pixel` ist die vorab festgelegte **Auswahlregel** zwischen `point` und `cnn`. In Fold 0 wählte die innere Prüfung `point`, in den übrigen Folds `cnn`. Alle Hauptwerte verwenden Seed 152026.
- `image` mischt mit dem räumlichen Mittel der gewählten Gewichte über die gesamte fehlende Fläche B einschließlich ursprünglicher Lücken. `equal` gewichtet genau dieselben verfügbaren Kandidaten gleich. Beide werden separat kalibriert.
- [Selektor #35](selector.md) und [Lookup #37](lookup.md) wählen aus ihrem bestehenden Kandidatensatz ohne `harmonic`. Ihr Abstand zu `pixel` umfasst deshalb auch den Unterschied im Angebot an Verfahren.

### Mit allen Kanälen

Über alle 3.660 Fälle sinken NRMSE / CRPS gegenüber `axes` um 12,82 % / 14,20 %, gegenüber `harmonic` um 2,96 % / 2,49 %. In allen fünf Folds hat die vorab festgelegte Auswahlregel kleinere Fehler als `harmonic` und der Selektor. Wegen der früheren Basisparameterwahl ist Full ein beschreibender Vergleich.

| Fold | Fälle | pixel | harmonic | selector | lookup | image | equal | axes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 720 | 0,058900 / 0,038066 | 0,059568 / 0,038448 | 0,062540 / 0,040602 | 0,062790 / 0,040766 | 0,060573 / 0,039290 | 0,062200 / 0,040696 | 0,071539 / 0,047561 |
| 1 | 720 | 0,059029 / 0,037079 | 0,060851 / 0,038191 | 0,060351 / 0,037810 | 0,061002 / 0,038100 | 0,059347 / 0,037205 | 0,059826 / 0,037534 | 0,066604 / 0,041742 |
| 2 | 720 | 0,055857 / 0,035814 | 0,057926 / 0,036916 | 0,056405 / 0,036148 | 0,056428 / 0,036289 | 0,055657 / 0,035780 | 0,055853 / 0,036034 | 0,062139 / 0,040065 |
| 3 | 720 | 0,063134 / 0,039206 | 0,065361 / 0,040435 | 0,064729 / 0,040191 | 0,065178 / 0,040447 | 0,063316 / 0,039338 | 0,064455 / 0,040219 | 0,072279 / 0,045182 |
| 4 | 780 | 0,055568 / 0,035682 | 0,057751 / 0,036640 | 0,057075 / 0,037532 | 0,057333 / 0,037614 | 0,055916 / 0,036259 | 0,056466 / 0,037160 | 0,062456 / 0,041630 |
| Full | 3.660 | 0,058245 / 0,037034 | 0,060021 / 0,037980 | 0,060022 / 0,038364 | 0,060350 / 0,038550 | 0,058734 / 0,037459 | 0,059559 / 0,038235 | 0,066813 / 0,043166 |

### Ohne STEM

Für die übrigen 3.090 Fälle sinken NRMSE / CRPS gegenüber `harmonic` um 2,24 % / 1,72 % und gegenüber dem Selektor um 2,95 % / 2,39 %. Gegenüber `image` beträgt der Unterschied 0,44 % / 0,36 %.

| Fold | Fälle | pixel | harmonic | selector | image | equal | axes |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0 | 600 | 0,058006 / 0,036406 | 0,059178 / 0,036950 | 0,059378 / 0,037213 | 0,058254 / 0,036559 | 0,058153 / 0,036504 | 0,063318 / 0,039632 |
| 1 | 600 | 0,049471 / 0,032241 | 0,050527 / 0,032828 | 0,051351 / 0,033100 | 0,049953 / 0,032426 | 0,050236 / 0,032518 | 0,055309 / 0,035686 |
| 2 | 630 | 0,046060 / 0,030508 | 0,047239 / 0,031018 | 0,047123 / 0,031074 | 0,045870 / 0,030495 | 0,045821 / 0,030442 | 0,050249 / 0,033260 |
| 3 | 600 | 0,056267 / 0,035142 | 0,057707 / 0,035881 | 0,057883 / 0,036076 | 0,056467 / 0,035267 | 0,056754 / 0,035476 | 0,062611 / 0,038880 |
| 4 | 660 | 0,048825 / 0,031288 | 0,049900 / 0,031799 | 0,050637 / 0,032154 | 0,049180 / 0,031426 | 0,049365 / 0,031460 | 0,053839 / 0,034112 |
| Full | 3.090 | 0,051534 / 0,032997 | 0,052715 / 0,033574 | 0,053099 / 0,033806 | 0,051763 / 0,033117 | 0,051886 / 0,033162 | 0,056866 / 0,036178 |

## Woher kommt der Gewinn?

Ein einfaches Mittel hilft bereits. Ohne STEM erreicht `equal` in Fold 1 eine NRMSE von 0,050236 gegenüber 0,050527 für `harmonic`. Die gelernte Mischung senkt den Fehler noch einmal um 0,000765. Über alle Folds ohne STEM sind es 0,000352 gegenüber `equal` und 0,000229 gegenüber `image`.

**Fold 2** zeigt die Grenze dieses Vorteils. Über alle Kanäle liegt `image` bei der NRMSE mit 0,055657 vor `pixel` mit 0,055857. `equal` ist mit 0,055853 knapp besser und praktisch gleichauf. Beim CRPS liegt `image` vor `pixel`, `equal` dahinter. Ohne STEM schneiden beide einfachen Kontrollen in beiden Metriken besser ab.

**STEM-Cutoff verändert den Eindruck stark.** Diese eine Zelle erklärt in Standard 88,7 % des NRMSE-Gewinns gegenüber `image`, in Full 61,2 %. In Fold 1 ist es umgekehrt. Dort vergrößern die sechs STEM-Zellen zusammen die NRMSE gegenüber `image`. Der Vorteil entsteht in den übrigen 24 Zellen. Gegenüber `harmonic` bleibt STEM-Cutoff in Fold 0, Fold 1 und Full eine Schwäche.

Die Tabelle zerlegt die Differenz **pixel minus Vergleich**. Die drei rechten Spalten sind bereits mit dem Anteil der Zellen multipliziert. Ihre Summe ergibt bis auf Rundung die Gesamtdifferenz. Negative Werte begünstigen `pixel`.

| Fold | Vergleich | Gesamt | ohne STEM × 24/30 | übrige STEM × 5/30 | STEM-Cutoff × 1/30 |
|---|---:|---:|---:|---:|---:|
| 1 | harmonic | −0,001822 / −0,001112 | −0,000845 / −0,000470 | −0,001001 / −0,000667 | +0,000023 / +0,000024 |
| 1 | Selektor | −0,001322 / −0,000731 | −0,001504 / −0,000687 | +0,000381 / +0,000141 | −0,000199 / −0,000184 |
| 1 | Bildmittel | −0,000318 / −0,000126 | −0,000386 / −0,000148 | +0,000035 / +0,000005 | +0,000033 / +0,000017 |
| 1 | gleiche Gewichte | −0,000797 / −0,000455 | −0,000612 / −0,000221 | −0,000048 / −0,000114 | −0,000137 / −0,000119 |
| 1 | axes | −0,007575 / −0,004664 | −0,004671 / −0,002756 | −0,002410 / −0,001526 | −0,000494 / −0,000382 |
| Full | harmonic | −0,001776 / −0,000946 | −0,000945 / −0,000462 | −0,000844 / −0,000506 | +0,000013 / +0,000022 |
| Full | Selektor | −0,001777 / −0,001330 | −0,001252 / −0,000647 | +0,000049 / −0,000214 | −0,000574 / −0,000468 |
| Full | Bildmittel | −0,000490 / −0,000425 | −0,000183 / −0,000096 | −0,000007 / −0,000084 | −0,000300 / −0,000245 |
| Full | gleiche Gewichte | −0,001314 / −0,001201 | −0,000282 / −0,000132 | −0,000176 / −0,000356 | −0,000857 / −0,000713 |
| Full | axes | −0,008568 / −0,006131 | −0,004265 / −0,002545 | −0,002179 / −0,001737 | −0,002124 / −0,001850 |

<details>
<summary>Ohne Cutoff, nur STEM-Cutoff, ohne beide und alle STEM-Fälle je Fold</summary>

**Ohne Cutoff** · 25 Zellen

| Fold | Fälle | pixel | harmonic | selector | image | equal | axes |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0 | 600 | 0,044575 / 0,030217 | 0,045535 / 0,030742 | 0,045743 / 0,030992 | 0,044846 / 0,030391 | 0,044727 / 0,030371 | 0,049659 / 0,033431 |
| 1 | 600 | 0,047369 / 0,030650 | 0,049375 / 0,031844 | 0,047843 / 0,030763 | 0,047605 / 0,030674 | 0,047715 / 0,030711 | 0,053579 / 0,034095 |
| 2 | 600 | 0,044669 / 0,030161 | 0,046892 / 0,031310 | 0,045440 / 0,030788 | 0,044574 / 0,030243 | 0,044939 / 0,030716 | 0,050687 / 0,034466 |
| 3 | 600 | 0,049772 / 0,031646 | 0,052141 / 0,032842 | 0,050748 / 0,032438 | 0,049792 / 0,031694 | 0,050169 / 0,031987 | 0,056562 / 0,035612 |
| 4 | 650 | 0,046600 / 0,031392 | 0,048956 / 0,032363 | 0,047524 / 0,033081 | 0,046880 / 0,031960 | 0,047211 / 0,032798 | 0,052596 / 0,036876 |
| Full | 3.050 | 0,046357 / 0,030696 | 0,048329 / 0,031696 | 0,047229 / 0,031506 | 0,046502 / 0,030879 | 0,046710 / 0,031197 | 0,052334 / 0,034753 |

**Nur STEM-Cutoff** · eine Zelle

| Fold | Fälle | pixel | harmonic | selector | image | equal | axes |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0 | 20 | 0,187005 / 0,114409 | 0,177198 / 0,108159 | 0,258746 / 0,168228 | 0,231521 / 0,148159 | 0,283612 / 0,191472 | 0,407477 / 0,301285 |
| 1 | 20 | 0,129549 / 0,074544 | 0,128846 / 0,073817 | 0,135520 / 0,080079 | 0,128565 / 0,074048 | 0,133648 / 0,078120 | 0,144370 / 0,086008 |
| 2 | 15 | 0,137510 / 0,079765 | 0,140832 / 0,081411 | 0,133925 / 0,076557 | 0,136631 / 0,078442 | 0,136557 / 0,077092 | 0,148754 / 0,084033 |
| 3 | 20 | 0,168907 / 0,108923 | 0,170926 / 0,109340 | 0,173577 / 0,113260 | 0,170596 / 0,110395 | 0,188796 / 0,126158 | 0,219161 / 0,156054 |
| 4 | 20 | 0,099267 / 0,059873 | 0,103414 / 0,062038 | 0,101421 / 0,065304 | 0,097433 / 0,061023 | 0,101476 / 0,065664 | 0,107954 / 0,074791 |
| Full | 95 | 0,144813 / 0,087910 | 0,144423 / 0,087244 | 0,162044 / 0,101955 | 0,153808 / 0,095254 | 0,170516 / 0,109312 | 0,208532 / 0,143403 |

**Ohne STEM und ohne Cutoff** · 20 Zellen

| Fold | Fälle | pixel | harmonic | selector | image | equal | axes |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0 | 500 | 0,046326 / 0,030081 | 0,047441 / 0,030503 | 0,047561 / 0,030905 | 0,046678 / 0,030332 | 0,046573 / 0,030297 | 0,051120 / 0,033069 |
| 1 | 500 | 0,036510 / 0,025111 | 0,037516 / 0,025604 | 0,037674 / 0,025464 | 0,036857 / 0,025149 | 0,036870 / 0,025016 | 0,040657 / 0,027129 |
| 2 | 525 | 0,034199 / 0,024579 | 0,035455 / 0,025056 | 0,035436 / 0,025380 | 0,034108 / 0,024651 | 0,034207 / 0,024729 | 0,037886 / 0,027099 |
| 3 | 500 | 0,043479 / 0,028366 | 0,044930 / 0,028925 | 0,044480 / 0,029216 | 0,043555 / 0,028451 | 0,043573 / 0,028534 | 0,048376 / 0,031201 |
| 4 | 550 | 0,038451 / 0,026257 | 0,039619 / 0,026755 | 0,039628 / 0,026903 | 0,038613 / 0,026323 | 0,038627 / 0,026292 | 0,042065 / 0,028325 |
| Full | 2.575 | 0,039661 / 0,026811 | 0,040859 / 0,027302 | 0,040825 / 0,027502 | 0,039832 / 0,026913 | 0,039839 / 0,026903 | 0,043863 / 0,029276 |

**Nur STEM** · sechs Zellen, einschließlich Fourier

| Fold | Fälle | pixel | harmonic | selector | fourier | equal | axes |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0 | 120 | 0,062476 / 0,044704 | 0,061127 / 0,044440 | 0,075186 / 0,054156 | 0,075035 / 0,054120 | 0,078387 / 0,057465 | 0,104425 / 0,079280 |
| 1 | 120 | 0,097263 / 0,056428 | 0,102151 / 0,059640 | 0,096352 / 0,056647 | 0,098860 / 0,057615 | 0,098186 / 0,057595 | 0,111783 / 0,065968 |
| 2 | 90 | 0,095043 / 0,057035 | 0,100673 / 0,060508 | 0,093535 / 0,056443 | 0,094658 / 0,056873 | 0,095982 / 0,058400 | 0,109702 / 0,067284 |
| 3 | 120 | 0,090604 / 0,055460 | 0,095975 / 0,058649 | 0,092114 / 0,056651 | 0,090972 / 0,055828 | 0,095261 / 0,059191 | 0,110948 / 0,070390 |
| 4 | 120 | 0,082541 / 0,053256 | 0,089155 / 0,056002 | 0,082828 / 0,059044 | 0,082707 / 0,059000 | 0,084866 / 0,059961 | 0,096924 / 0,071700 |
| Full | 570 | 0,085088 / 0,053184 | 0,089245 / 0,055603 | 0,087712 / 0,056596 | 0,088119 / 0,056677 | 0,090250 / 0,058529 | 0,106601 / 0,071116 |

</details>

### Einzelverfahren und Fallorakel

`patch_smooth` ist die Glättung allein. `patch` und `nlm` sind die festen Einzelverfahren. Fourier ist nur für STEM verfügbar und steht in der separaten STEM-Tabelle. Das Orakel wählt nach Kenntnis der tatsächlichen H-Werte den einzelnen Kandidaten mit der niedrigsten Fall-NRMSE. Auf Calibration gilt dieselbe Regel für seine eigene Streuung. Dieser Vergleich ist nur eine Diagnose für harte Auswahl. Er setzt weder Mischungen noch CRPS eine Grenze. Das Orakel ist von Training und Rangliste ausgeschlossen.

| Fold | Fälle | point | cnn | patch_smooth | patch | nlm | oracle |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0 | 720 | 0,058900 / 0,038066 | 0,058720 / 0,037913 | 0,066786 / 0,044577 | 0,065732 / 0,043145 | 0,069539 / 0,045852 | 0,058342 / 0,037470 |
| 1 | 720 | 0,059052 / 0,037091 | 0,059029 / 0,037079 | 0,062341 / 0,039236 | 0,062215 / 0,038848 | 0,063460 / 0,039803 | 0,058126 / 0,036420 |
| 2 | 720 | 0,055731 / 0,035761 | 0,055857 / 0,035814 | 0,058252 / 0,037716 | 0,058115 / 0,037338 | 0,058753 / 0,038182 | 0,054531 / 0,034917 |
| 3 | 720 | 0,063312 / 0,039398 | 0,063134 / 0,039206 | 0,067707 / 0,042462 | 0,067385 / 0,041834 | 0,069178 / 0,043277 | 0,062547 / 0,038791 |
| 4 | 780 | 0,055683 / 0,036714 | 0,055568 / 0,035682 | 0,058911 / 0,039587 | 0,058875 / 0,039066 | 0,060026 / 0,040474 | 0,055293 / 0,035385 |
| Full | 3.660 | 0,058286 / 0,037281 | 0,058206 / 0,037001 | 0,062635 / 0,040655 | 0,062294 / 0,039975 | 0,064021 / 0,041456 | 0,057529 / 0,036473 |

## Was wurde vor dem Vergleich festgelegt?

Der [ursprüngliche Versuchsplan](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/blob/dad330e126df74de89b5ab3f706878256dba5b35/docs/learned_ensemble.md) und die [Vorabfestlegung im Issue](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/40#issuecomment-7786027379) legen beide Architekturen, Suchraum, Kontrollen und Rückfall fest. Alle [Auswahlentscheidungen und Checkpoints](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/40#issuecomment-7786894633) standen vor der ersten Quick-Vorhersage fest. Der Vergleich mit #39 kam erst im Review hinzu.

- **Kandidaten.** Drei eingefrorene Verfahren liefern jeweils einen Vorschlag für jede Lücke. Zu [harmonic aus #58](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/58) bei `f0fd88e` kommen [NLM](nlm.md) und [PatchMatch](patch.md). Bei STEM kommt [Fourier](fourier.md) hinzu. Außerhalb von STEM ist dessen Gewicht exakt null. Es gibt keinen freien Ausgabewert. Jede Vorhersage liegt zwischen dem kleinsten und dem größten aktiven Vorschlag.
- **Gruppen.** Die Basisadapter haben keinen bildübergreifenden Fit. Aus #61 kommen ausschließlich ihre geprüften, unkalibrierten Mittel als Kandidaten. Das Netz sieht außerdem die gemeinsame Maske, messbare Geometrie, standardisierte Abweichungen und den Kanal. Im äußeren Fold k liegen die Vergleichsbilder in k, die Kalibrierbilder in (k+1) mod 5. Nur die drei übrigen Partitionen liefern Lernziele, jeweils auf den zusätzlich verdeckten Pixeln H. Innerhalb von Train dient jede Partition einmal als vollständige Prüfgruppe für die beiden anderen. Gruppen bleiben bei jedem Schritt zusammen.
- **Auswahl.** Das 1×1-Netz `point` (P, 556 Parameter) entscheidet mit Merkmalen am einzelnen Pixel. Das CNN (C, 33.092 Parameter) sieht zusätzlich die Umgebung von 17×17 Pixeln. Die Zahlen hinter P und C geben die Epochenzahl an. Fett ist das Minimum der über alle inneren Prüfgruppen zusammengeführten NRMSE. Die Entscheidung für `pixel` folgt nur diesem Minimum bei Seed 152026. Danach werden beide Modelle neu auf ganz Train angepasst. Quick nutzt ein eigenes Training mit Replikat 0. Standard und Full-Fold 0 laden denselben Stand.

| Fold | Fälle | Gruppen | P2 | P4 | P8 | C2 | C4 | C8 | Epochen P / C | Wahl |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Quick | 444 | 57 | 0,059317 | 0,058915 | 0,058572 | 0,058632 | **0,058496** | 0,058568 | 8 / 4 | cnn |
| 0 | 2.220 | 57 | 0,058040 | 0,057948 | **0,057926** | 0,058173 | 0,058003 | 0,057976 | 8 / 8 | point |
| 1 | 2.220 | 58 | 0,059978 | 0,059018 | 0,058744 | 0,059709 | 0,059451 | **0,058663** | 8 / 8 | cnn |
| 2 | 2.220 | 57 | 0,058931 | 0,058463 | 0,058715 | 0,058215 | **0,058080** | 0,058176 | 4 / 4 | cnn |
| 3 | 2.160 | 55 | 0,059423 | 0,059712 | 0,059790 | **0,058487** | 0,058943 | 0,059406 | 2 / 2 | cnn |
| 4 | 2.160 | 55 | 0,059813 | 0,059885 | 0,059846 | 0,059874 | **0,059538** | 0,060019 | 2 / 4 | cnn |

### Nachträgliche Klarstellungen zum Versuchsplan

Zwei Formulierungen im [Versuchsplan](learned_ensemble.md) wurden nach der Validierung an den bereits beim Training verwendeten [Fit aus `83bea9f`](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/blob/83bea9f2bfed4326cc359519bc400f7dac170640/research/pixel_fit.py) angeglichen. Code, Checkpoints und Ergebnisse blieben unverändert.

- **Trainingsverlust.** Die ursprüngliche Fassung erwähnte 10⁻¹² nur für den Rückwärtslauf. [`308bfca`](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/commit/308bfca229673a904283a7b87381bca6d5b6a8d4) korrigierte die Beschreibung. Schon im Vorwärtslauf des Fits steht für die Fall-NRMSE x der Term √(x² + 10⁻¹²). Er glättet den Gradienten nahe null und erhöht diesen Verlustanteil rechnerisch um höchstens 10⁻⁶, erreicht bei x = 0. Die innere Modellauswahl und die berichteten Fehler verwenden die NRMSE ohne diesen Zusatz.
- **Zellzahl.** Die ursprüngliche Formel nannte pauschal 30. Tatsächlich zählt die Gewichtung die in der jeweiligen Teilmenge vertretenen Kanal-Masken-Zellen. Alle 18 inneren Splits einschließlich Quick hatten auf beiden Seiten 30 Zellen, ebenso alle sechs Train-Mengen für die Refits. Für diese Fits sind beide Formeln identisch. Bei Auswertungen ohne STEM zählen 24 Zellen.

## Streuung und Einfluss einzelner Gruppen

Beide Architekturen erhielten in Fold 0 und 1 je drei unabhängige Initialisierungen bei fest gewählter Epochenzahl. Die letzte Spalte ist die Stichprobenstandardabweichung über die drei Ergebnisse. Es gab keine nachträgliche Seedwahl. Die Vorhersagen der Seeds wurden einzeln ausgewertet. In Fold 1 bleibt jeder CNN-Seed in beiden Metriken vor `harmonic` und dem Selektor, auch ohne STEM. Der Abstand zum punktweisen Modell ist bei Seed 152026 über alle Kanäle kleiner als die beobachtete CNN-Streuung. In Fold 0 wäre das CNN über alle Kanäle besser gewesen. Die vorab gewählte Zuordnung bleibt unverändert.

| Fold und Fälle | Modell | 152026 | 152027 | 152028 | Mittel | s |
|---|---:|---:|---:|---:|---:|---:|
| 0 · Alle | point | 0,058900 / 0,038066 | 0,058953 / 0,038070 | 0,059102 / 0,038175 | 0,058985 / 0,038103 | 0,000105 / 0,000062 |
| 0 · Alle | cnn | 0,058720 / 0,037913 | 0,058765 / 0,037934 | 0,058724 / 0,037950 | 0,058736 / 0,037932 | 0,000025 / 0,000018 |
| 0 · Ohne STEM | point | 0,058006 / 0,036406 | 0,057999 / 0,036399 | 0,058066 / 0,036438 | 0,058023 / 0,036414 | 0,000037 / 0,000021 |
| 0 · Ohne STEM | cnn | 0,058058 / 0,036452 | 0,057940 / 0,036370 | 0,058032 / 0,036455 | 0,058010 / 0,036426 | 0,000062 / 0,000048 |
| 1 · Alle | point | 0,059052 / 0,037091 | 0,059090 / 0,037086 | 0,059035 / 0,037097 | 0,059059 / 0,037091 | 0,000028 / 0,000005 |
| 1 · Alle | cnn | 0,059029 / 0,037079 | 0,058863 / 0,037022 | 0,058944 / 0,037058 | 0,058946 / 0,037053 | 0,000083 / 0,000028 |
| 1 · Ohne STEM | point | 0,049631 / 0,032308 | 0,049664 / 0,032295 | 0,049627 / 0,032312 | 0,049640 / 0,032305 | 0,000021 / 0,000009 |
| 1 · Ohne STEM | cnn | 0,049471 / 0,032241 | 0,049498 / 0,032230 | 0,049470 / 0,032227 | 0,049479 / 0,032233 | 0,000016 / 0,000007 |

Für die [vor der Auswertung festgelegte Gegenprobe](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/40#issuecomment-7786894633) wurde jeweils eine vollständige Herkunftsgruppe aus den gespeicherten Ergebnispaaren entfernt. Der Fit und die Streuung blieben unverändert. Die Tabelle zeigt Minimum und Maximum der Differenz **pixel minus Vergleich** über alle Auslassungen mit unveränderter Zellabdeckung. Die einzige KPFM-Gruppe in Fold 1 kann nicht entfernt werden, weil dann sechs Zellen fehlen. Alle vergleichbaren Differenzen bleiben negativ. Die Spannen beschreiben die Empfindlichkeit gegenüber einzelnen Gruppen, keine Konfidenzintervalle.

| Fälle | Auslassungen | Harmonic Δ NRMSE | Δ CRPS | Selektor Δ NRMSE | Δ CRPS | Bildmittel Δ NRMSE | Δ CRPS |
|---|---:|---:|---:|---:|---:|---:|---:|
| 1 | 17 / 18 | −0,002394 bis −0,001489 | −0,001365 bis −0,000945 | −0,001559 bis −0,001216 | −0,000840 bis −0,000624 | −0,000482 bis −0,000223 | −0,000203 bis −0,000085 |
| 1 ohne STEM | 13 / 14 | −0,001096 bis −0,001028 | −0,000623 bis −0,000544 | −0,002066 bis −0,001753 | −0,000995 bis −0,000725 | −0,000687 bis −0,000363 | −0,000281 bis −0,000133 |
| Full | 94 / 94 | −0,001864 bis −0,001708 | −0,000979 bis −0,000909 | −0,001856 bis −0,001609 | −0,001387 bis −0,001202 | −0,000532 bis −0,000375 | −0,000452 bis −0,000323 |
| Full ohne STEM | 75 / 75 | −0,001212 bis −0,001153 | −0,000597 bis −0,000550 | −0,001619 bis −0,001483 | −0,000850 bis −0,000774 | −0,000281 bis −0,000181 | −0,000148 bis −0,000102 |

### Streuung der Vorhersagen

Das relative `constant`-Modell wird für jedes fertige Verfahren auf den zugehörigen Kalibrierfällen geschätzt. Der kleinere CRPS bedeutet hier keine durchgehend bessere Kalibrierung. In Full hat `harmonic` den niedrigeren Kalibrierfehler. Für KPFM steht in jeder Rotation nur eine Kalibriergruppe zur Verfügung. Die neun Metriken des Offline-Vertrags einschließlich PSNR mit höchstens 100 dB stehen im lokalen Vergleich.

| Methode | SSIM | 90-%-Abdeckung | Kalibrierfehler |
|---|---:|---:|---:|
| pixel | 0,68573 | 91,62 % | 0,158437 |
| harmonic | 0,67557 | 91,54 % | 0,157032 |
| Selektor | 0,67977 | 91,64 % | 0,159084 |
| Bildmittel | 0,68450 | 91,54 % | 0,159614 |
| gleiche Gewichte | 0,68143 | 91,46 % | 0,161613 |
| axes | 0,65516 | 91,18 % | 0,163801 |

## Nähte und Gewichtskarten

Für jedes horizontal oder vertikal benachbarte Pixelpaar wird die Differenz der Vorhersagen mit der vorzeichenbehafteten Differenz der Messwerte verglichen. Berichtet wird der mittlere absolute Fehler, geteilt durch die Bildspannweite. Wir mitteln zuerst die Kanten eines Falls, danach wie bei den Fallwerten. Es gehen nur Fälle mit passenden Kanten ein.

- **V–H** verbindet einen sichtbaren Messpunkt mit einem zusätzlich verdeckten Punkt. Im Full-Lauf sinkt der Fehler gegenüber `image` von 0,027541 auf 0,027383.
- **H–H** liegt innerhalb der Zusatzmaske. Bei **Wechsel** werden nur die H–H-Nachbarn betrachtet, bei denen der Kandidat mit dem größten Gewicht wechselt. Alle Verfahren werden auf denselben Kanten verglichen. Diese Auswahl hängt vom Hauptmodell ab.
- Die mittlere halbe L1-Distanz benachbarter Gewichte auf H–H beträgt 0,01777 in Full und 0,02940 in Fold 1. Der stärkste Kandidat wechselt dort im Zellmittel bei 3,95 % bzw. 5,92 % der H–H-Kanten. In Fold 1 ist der Fehler an Wechseln mit 0,031788 höher als bei `image` (0,031239) und `harmonic` (0,030791). Eine gleichmäßige Verbesserung an jeder Art von Übergang ist damit nicht belegt.

| Auswahl | Kanten | Fälle | Anzahl | pixel | image | harmonic | selector | equal | axes |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Full | V–H | 3.581 | 42.529.853 | 0,027383 | 0,027541 | 0,029152 | 0,028255 | 0,027684 | 0,041513 |
| Full | H–H | 3.660 | 51.786.924 | 0,032279 | 0,032350 | 0,032541 | 0,032587 | 0,032401 | 0,034930 |
| Full | Wechsel | 3.335 | 1.818.903 | 0,032904 | 0,032753 | 0,032956 | 0,033401 | 0,033095 | 0,035214 |
| Full ohne STEM | V–H | 3.025 | 36.043.969 | 0,020203 | 0,020368 | 0,021401 | 0,021256 | 0,020312 | 0,032480 |
| Full ohne STEM | H–H | 3.090 | 43.921.357 | 0,021363 | 0,021451 | 0,021431 | 0,021742 | 0,021436 | 0,022809 |
| Full ohne STEM | Wechsel | 2.896 | 1.728.863 | 0,022982 | 0,022884 | 0,023236 | 0,023735 | 0,023128 | 0,024277 |
| Fold 1 | V–H | 702 | 8.348.279 | 0,027219 | 0,027534 | 0,029375 | 0,028133 | 0,027741 | 0,042107 |
| Fold 1 | H–H | 720 | 10.214.513 | 0,033154 | 0,033171 | 0,033314 | 0,033359 | 0,033191 | 0,035779 |
| Fold 1 | Wechsel | 688 | 612.024 | 0,031788 | 0,031239 | 0,030791 | 0,031287 | 0,031100 | 0,032243 |
| Fold 1 ohne STEM | V–H | 587 | 7.132.111 | 0,017133 | 0,017481 | 0,018396 | 0,018304 | 0,017428 | 0,030900 |
| Fold 1 ohne STEM | H–H | 600 | 8.729.168 | 0,018279 | 0,018324 | 0,018170 | 0,018589 | 0,018262 | 0,019329 |
| Fold 1 ohne STEM | Wechsel | 599 | 584.950 | 0,019887 | 0,019857 | 0,019351 | 0,019892 | 0,019830 | 0,020958 |

Die nächste Tabelle mittelt die Gewichte erst über B je Fall, dann über Wiederholungen, Bilder und Zellen. In Fold 1 entfallen bei STEM im Mittel 85,23 % auf Fourier. Dazu zählen auch Fälle, in denen der Fourier-Adapter selbst auf seine Glättung zurückfällt. Anteile sind keine Belege für die Qualität eines einzelnen Kandidaten.

Für alle 122 Bilder und sechs Maskenarten liegen lokal 732 Gewichtskarten des ersten Replikats und zehn Ansichten von Lakes und Cutoff in Fold 1 vor. Geprüft wurden Form, Wertebereich, Reihenfolge, die Nullgewichte für inaktives Fourier und die Summen. Nach dem Speichern der reinen Ansichtskopien in Float16 wich die Summe höchstens um 0,000428 von eins ab. Für Rekonstruktion und Kennzahlen wurden die ungerundeten Modellgewichte verwendet.

| Fold | Bereich | harmonic | nlm | patch | fourier |
|---|---:|---:|---:|---:|---:|
| 0 | ohne STEM | 41,03 % | 38,09 % | 20,88 % | – |
| 0 | STEM | 22,40 % | 16,99 % | 8,38 % | 52,23 % |
| 1 | ohne STEM | 40,44 % | 37,26 % | 22,30 % | – |
| 1 | STEM | 9,65 % | 3,08 % | 2,03 % | 85,23 % |
| 2 | ohne STEM | 44,05 % | 42,47 % | 13,48 % | – |
| 2 | STEM | 6,48 % | 20,23 % | 2,28 % | 71,01 % |
| 3 | ohne STEM | 45,85 % | 32,36 % | 21,80 % | – |
| 3 | STEM | 14,89 % | 24,37 % | 10,14 % | 50,60 % |
| 4 | ohne STEM | 50,27 % | 31,35 % | 18,38 % | – |
| 4 | STEM | 15,54 % | 7,75 % | 3,22 % | 73,49 % |
| Full | ohne STEM | 44,45 % | 36,26 % | 19,29 % | – |
| Full | STEM | 14,18 % | 14,18 % | 5,37 % | 66,27 % |

## Rückfälle und Sonderpfade

**Kein Ausfall und kein Rückfall des Mischers auf `harmonic`** in 3.660 Hauptfällen. Auch bei den Kontrollmodellen und zusätzlichen Seeds gab es keinen solchen Rückfall. Der harmonische Löser war immer erfolgreich. Unter den 570 STEM-Fällen fand Fourier 339 verwertbare Gitter. In 195 Fällen waren die Spitzen zu schwach, in 36 Fällen kollinear. Die Ersatzvorhersage blieb dann als regulärer Kandidat in der Mischung.

Die Tabelle vergleicht die **fertige Mischung** mit `axes` auf genau derselben Teilmenge. `architecture`, `gate`, `harmonic` und `fourier` beziehen sich auf ganze Fälle. `cases` trennt vollständige Stütze, teilweise Stütze (`mixed`) und vollständigen Rückfall eines Kandidaten auf H. Bei PatchMatch gab es keinen vollständigen Rückfall. `pixels` grenzt für NLM und PatchMatch die jeweils betroffenen H-Pixel ein. Ein Fall kann mehrere dieser Pixelpfade enthalten. Innerhalb jedes Kandidaten summieren sich die Pixelzahlen auf alle 39.833.987 H-Pixel. Die Kalibrierung pro Kanal bleibt unverändert. Pfadwerte pro Fold stehen ebenfalls im lokalen Bericht.

| Pfad | Fälle | H-Pixel | pixel | axes |
|---|---:|---:|---:|---:|
| `architecture/cnn` | 2.940 | 31.922.744 | 0,058218 / 0,036834 | 0,065694 / 0,042066 |
| `architecture/point` | 720 | 7.911.243 | 0,058900 / 0,038066 | 0,071539 / 0,047561 |
| `cases/nlm/fallback` | 14 | 142.336 | 0,121486 / 0,067477 | 0,164712 / 0,107408 |
| `cases/nlm/mixed` | 2.048 | 27.215.925 | 0,059436 / 0,037157 | 0,068273 / 0,043177 |
| `cases/nlm/supported` | 1.598 | 12.475.726 | 0,041994 / 0,028737 | 0,047692 / 0,032535 |
| `cases/patch/mixed` | 2.754 | 36.779.288 | 0,056275 / 0,036183 | 0,064490 / 0,042061 |
| `cases/patch/supported` | 906 | 3.054.699 | 0,056355 / 0,035245 | 0,061584 / 0,038964 |
| `fourier/collinear` | 36 | 364.041 | 0,049672 / 0,035609 | 0,071436 / 0,053698 |
| `fourier/lattice` | 339 | 3.632.847 | 0,105365 / 0,062234 | 0,126242 / 0,077751 |
| `fourier/weak_peaks` | 195 | 2.093.049 | 0,063628 / 0,045624 | 0,096477 / 0,076836 |
| `gate/common` | 3.090 | 33.744.050 | 0,051534 / 0,032997 | 0,056866 / 0,036178 |
| `gate/stem` | 570 | 6.089.937 | 0,085088 / 0,053184 | 0,106601 / 0,071116 |
| `harmonic/solver_ok` | 3.660 | 39.833.987 | 0,058245 / 0,037034 | 0,066813 / 0,043166 |
| `pixels/nlm/fallback/both_axes` | 802 | 488.220 | 0,070851 / 0,049754 | 0,079374 / 0,054462 |
| `pixels/nlm/fallback/cutoff_median` | 610 | 8.868.980 | 0,121231 / 0,071597 | 0,139501 / 0,085586 |
| `pixels/nlm/fallback/no_axis_median` | 30 | 241 | 0,069704 / 0,047213 | 0,138391 / 0,100538 |
| `pixels/nlm/fallback/one_axis` | 658 | 833.556 | 0,054703 / 0,035823 | 0,057594 / 0,039266 |
| `pixels/nlm/supported` | 3.646 | 29.642.990 | 0,047835 / 0,031100 | 0,063457 / 0,041248 |
| `pixels/patch/fallback/both_axes` | 1.220 | 36.125 | 0,045323 / 0,033674 | 0,051730 / 0,038491 |
| `pixels/patch/fallback/cutoff_median` | 606 | 7.359.521 | 0,123561 / 0,073832 | 0,140316 / 0,087134 |
| `pixels/patch/fallback/no_axis_median` | 199 | 930 | 0,042523 / 0,032352 | 0,154028 / 0,116060 |
| `pixels/patch/fallback/one_axis` | 1.004 | 225.237 | 0,040558 / 0,029113 | 0,045351 / 0,033040 |
| `pixels/patch/supported` | 3.660 | 32.212.174 | 0,054075 / 0,034409 | 0,065386 / 0,042179 |

## Laufzeit und Speicher

| Lauf | Fälle | pixel | axes | pixel in s | axes in s | Runner in s | Diagnostik in s |
|---|---:|---:|---:|---:|---:|---:|---:|
| Quick | 30 | 0,049913 / 0,033873 | 0,053956 / 0,035899 | 12,27 | 0,13 | 51,69 | 17,80 |
| Standard | 720 | 0,058900 / 0,038066 | 0,071539 / 0,047561 | 274,58 | 2,85 | 591,31 | 151,62 |
| Full | 3.660 | 0,058245 / 0,037034 | 0,066813 / 0,043166 | 1.127,79 | 13,61 | 2.334,96 | 499,31 |

Die Zeitspalten für `pixel` und `axes` summieren die gespeicherten Inferenzzeiten der Validierungsfälle. Die Laufzeit des Runner-Prozesses umfasst auch Datenprüfung, Modellaufbau, Kalibrierung, beide Methoden, Dateien und Bericht. Die getrennte Diagnostik liest die gespeicherten Kandidaten, kalibriert die Kontrollen und prüft das Live-Ergebnis. Wiederverwendete Rohvorhersagen behalten ihre ursprüngliche Inferenzzeit. Parallel laufende Sitzungen und verschiedene Messzeitpunkte können die Zeiten verzerren.

Pilot auf einer RTX 3090 mit Batch 16, Fit auf den Partitionen 3 und 4 (1.500 Fälle), Prüfung auf 2 (720 Fälle). Für je zwei Epochen benötigte `point` 2,55 s und das CNN 6,20 s. Mit Laden und Prüfen dauerte der Pilot 24,10 s bei höchstens 6,49 GiB reserviertem VRAM. Die Hochrechnung mit 25 % Reserve erlaubte alle acht Epochen. **Pilot, innere Wahl und alle 20 Refits zusammen dauerten 967,33 s** bei einem Limit von 7.200 s. PyTorch reservierte höchstens 7,47 GiB und belegte davon maximal 6,09 GiB mit Tensoren. Die Pilotergebnisse flossen nur in die Budgetprüfung ein.

Die Full-Inferenz dauert rund 11,0-mal so lange wie bei `harmonic` und 4,8-mal so lange wie beim Selektor. Allein die archivierten Inferenzzeiten von `harmonic`, NLM, PatchMatch und Fourier (23,68 s auf 570 Fällen) summieren sich auf 993,52 s. Die Spalten mit Pluszeichen messen nur den Zusatzaufwand aus bereits berechneten Mitteln, bei den Netzen einschließlich Merkmalsbildung und Mischen. Dieser Teil kostet in Full etwa 20 s. Es sind getrennte Messungen. Die Summen sind daher keine exakte Zerlegung der Laufzeit.

Die Inferenz bei Fold 0 in der nächsten Tabelle stammt aus dem Full-Prozess. Im separaten Standard-Prozess dauerte dieselbe `pixel`-Rekonstruktion 274,58 s. Alle 720 Mittelwerte, Streuungsfelder, Fallmetriken und Kalibrierungskennungen stimmen exakt überein.

| Fold | pixel | harmonic | axes | selector | lookup | nlm | patch | patch_smooth | + point | + cnn | + equal |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 218,82 | 21,07 | 2,85 | 45,54 | 39,61 | 80,92 | 85,22 | 26,11 | 4,54 | 4,34 | 0,16 |
| 1 | 228,92 | 20,92 | 2,72 | 47,93 | 35,20 | 81,60 | 87,25 | 26,14 | 4,20 | 4,01 | 0,15 |
| 2 | 231,38 | 17,93 | 2,83 | 42,53 | 41,23 | 82,02 | 95,01 | 26,27 | 3,80 | 3,73 | 0,11 |
| 3 | 222,05 | 19,52 | 2,41 | 50,36 | 45,52 | 80,99 | 89,90 | 25,88 | 3,63 | 3,56 | 0,11 |
| 4 | 226,62 | 23,34 | 2,80 | 47,87 | 42,50 | 88,44 | 95,69 | 28,37 | 3,94 | 3,88 | 0,12 |
| Full | 1.127,79 | 102,79 | 13,61 | 234,23 | 204,05 | 413,98 | 453,07 | 132,77 | 20,12 | 19,52 | 0,65 |

## Geltungsbereich und Prüfnachweis

- Fold 0 ist die Standardrotation und für STEM untypisch. Die Resultate der Basismethoden für Fold 0 und 1 waren schon vor dem Versuch bekannt. Folds 2–4 enthalten Bilder der früheren Basisparameterwahl. Full ist daher beschreibend. Auch Fold 1 ist kein unberührter externer Test.
- Die 19 STEM-Kacheln stammen aus nur zwei Frames. Die Einzelzuordnung fehlt. Kacheln desselben Frames können in verschiedenen Rollen liegen. Die STEM-Aussagen sind explorativ. Auch zwischen AFM und PFM sind weitere Abhängigkeiten möglich. Es gibt 122 Bilder in 94 operativen Gruppen. Die 3.660 Fälle sind keine unabhängigen Stichproben.
- Bewertet wird ausschließlich auf lokal erzeugten Zusatzlücken. Die ursprünglichen Lücken haben keine bekannte Wahrheit. Es gab keinen offiziellen Serverlauf und keine Anpassung anhand der Vergleichswerte.
- Die gespeicherten Basismittel reproduzieren die direkt erzeugten Vorhersagen und Streuungen des Hauptmodells sowie von `axes` bitgenau. Die Fallmengen von Lookup und Selektor und ihre `axes`-Werte wurden ebenfalls geprüft. Eine getrennte Rechnung aus den gespeicherten Einzelwerten bestätigt die Mittelungen aller 42 Full-Teilmengen, die Pfadabdeckung, Kantenwerte und Gruppenspannen.
- In der eigenen Umgebung bestanden 281 Tests. Ruff meldet für die sechs Python-Dateien von #40 keine Fehler oder Formatabweichungen. Der projektweite Lauf meldet im unverändert übernommenen Test von #58 ein ungenutztes `xx` (`tests/test_harmonic.py:66`, RUF059).
- Messspitzen für den Prozessbaum 2,77 GiB RAM und für die GPU insgesamt 8,00 GiB VRAM. Lokaler Platzbedarf einschließlich Umgebung und Vorhersagen 13,33 GiB. Ein Rechenthread und ein Worker. Zeitweise stieg die systemweite Swap-Belegung bei über 20 GiB verfügbarem RAM. In den Prozessmessungen von Training und Full lag der eigene ausgelagerte Speicher bei null.

### Verwendete Stände

Implementierung und Training `83bea9f`, Diagnose und Läufe `e760b52`. Python 3.14.4, PyTorch 2.14.1+cu130, RTX 3090. Fallseed 152026 und Manifest v3 `a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615`. Der Index von #61 hat SHA-256 `b15a36548b865fd3bc551fe95d789c25e79e7d9275dccd7726147fd744e09ca6`. Die Laufnamen hängen auch von der lokalen Software und den Ressourcenpfaden ab.

| Lauf | Fälle | H-Pixel | SHA-256 der Fall-ID-Liste |
|---|---:|---:|---|
| `quick-ba694972e4a404c8` | 30 | 389.784 | `0ca354ffdd83ba5145fc040dfb8d48bdf216834ea19b6cb6ded49cf6ec602261` |
| `standard-6329ec415f613c60` | 720 | 7.911.243 | `dc6e5098b5c0c4c7c49ae03f8f6a31af147a282cbaf52049b0a4679fa46808bf` |
| `full-173c6df36824a175` | 3.660 | 39.833.987 | `2cfd5b3a51930dcbab93ed0fc7c5111ddf8386996f7f9aa517d486805471dc9f` |

## Reproduktion

Der [Versuchsplan](learned_ensemble.md) beschreibt Merkmale, Netze, Fallgewichte,
Regularisierung und Negativtests. Die [Vorabfestlegung](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/40#issuecomment-7786027379)
erfolgte am 16.12.2026 um 21:15 UTC. [Adapter](../examples/pixel.py) ·
[Konfiguration](../configs/pixel.json) · [Datenzugriff](../research/pixel_bank.py) ·
[Fit](../research/pixel_fit.py) · [Vergleich](../research/pixel_report.py) ·
[Übergänge](../research/pixel_diagnostics.py) · [Tests](../tests/test_pixel.py).

Aus dem Repository-Stamm mit einer eigenen, leeren Ausgabeablage starten.
Vorausgesetzt sind die [fünf lokalen Archive](OFFLINE.md), die
[OOF-Ablage aus #61](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/blob/36c84318a9452b6c163f64069ed3563b22042493/docs/strongweight_oof.md)
samt erreichbaren Quelldateien und die fertigen Laufordner für
[Lookup #37](lookup.md) und [Selektor #35](selector.md). Die Quellverzeichnisse
bleiben unverändert. Der folgende Aufruf verwendet
die drei Laufnamen je Kontrolle vom geprüften Stand. Bei einer eigenständigen
Erzeugung die Laufnamen aus dem jeweiligen CLI-Aufruf einsetzen.
Für den Leser aus #61 muss der angegebene Commit lokal verfügbar sein. Auf dem
Auswertungsrechner sind nach dem Einrichten der Umgebung keine Netzaufrufe nötig.

```bash
set -euo pipefail
export SOURCE="${SOURCE:-challenge/data}" OUT="${OUT:-runs/issue-40}"
export LOOKUP="${LOOKUP:-runs/issue-37}" SELECTOR="${SELECTOR:-runs/issue-35}"
export BANK="${BANK:-runs/issue-61}"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export CUBLAS_WORKSPACE_CONFIG=:4096:8 CUDA_VISIBLE_DEVICES=0
export PYTHONDONTWRITEBYTECODE=1
mkdir -p "$OUT/pixel" "$OUT/tmp"
export TMPDIR="$OUT/tmp" TORCH_HOME="$OUT/torch-cache"
export MPLCONFIGDIR="$OUT/mpl" CUDA_CACHE_PATH="$OUT/cuda-cache"

python -m venv "$OUT/.venv"
P="$OUT/.venv/bin/python"
"$P" -m pip install --no-cache-dir --no-compile --only-binary=:all: \
  --index-url https://download.pytorch.org/whl/cu130 'torch==2.14.1+cu130'
"$P" -m pip install --no-cache-dir --no-compile --only-binary=:all: \
  -r requirements-eval.txt -r configs/pixel-requirements.txt
"$P" -m pip check
"$P" -m pytest -q

reader=36c84318a9452b6c163f64069ed3563b22042493
git show "$reader:research/strongweight_oof.py" > "$OUT/pixel/strongweight_oof.py"
index="$BANK/strongweight/oof/index.json"
manifest=a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615
"$P" -m trustfill prepare --source "$SOURCE" --root "$OUT"
test "$(cat "$OUT/dataset/manifest.sha256")" = "$manifest"
"$P" -m research.pixel_fit pilot --root "$OUT" --source "$SOURCE" --bank "$index"
# Vor dem Gesamttraining Laufzeit, Speicher und Epochenlimit in "$OUT/pixel/pilot.json" prüfen.
"$P" -m research.pixel_fit train --root "$OUT" --source "$SOURCE" --bank "$index"

pixel_run() {
  local mode="$1" lookup="$2" selector="$3" run
  shift 3
  "$P" -m trustfill run --source "$SOURCE" --root "$OUT" --workers 1 --no-plots \
    --mode "$mode" --config "$OUT/pixel/$mode.json" | tee "$OUT/$mode.log"
  run=$(sed -n "s/ $manifest\$//p" "$OUT/$mode.log")
  test -s "$run/results.json"
  "$P" -m research.pixel_report "$run" --source "$SOURCE" --bank "$index" \
    --lookup "$LOOKUP/$lookup" --selector "$SELECTOR/$selector" "$@"
  if [[ "$mode" == standard ]]; then standard_run="$run"; fi
}

pixel_run quick quick-d38d2aa8ab295831 quick-739643508591035b
pixel_run standard standard-8333199a02bf359f standard-10a0d533cd513bdd
pixel_run full full-e644e48c5b747453 full-f3478d0a729b7c4e --standard "$standard_run"
```

Der ausgewählte Stand liegt als `model.pt` neben `training.json` in
`$OUT/pixel/{quick,full}/<Fold>/`. Daneben liegen die getrennten Refits
in `<Architektur>-<Seed>/` und die inneren Fallfehler in `inner.json`.
Für Standard und Full-Fold 0 zählt derselbe Checkpoint. Der Adapter berechnet die Basismittel
bei der Inferenz direkt aus dem neuen Bild. Die Angaben unter
`sources` binden die dynamischen Dateien und die Herkunft an den Cache.
Der Runner benötigt deshalb auch die lokale Indexkopie und den geprüften Leser.

Unter `<Lauf>/pixel_report/` liegen die gepaarten Tabellen in `paired/`,
die Zusammenfassungen in `comparison.json`, Einzelfälle in `cases.json` und
die nachgerechneten Streuungen in `calibration.json`. Full schreibt unter
`weights/` lokale Float16-Kopien der Gewichte zur Ansicht und unter
`figures/` Beispiele aus Fold 1. Für alle Berechnungen dienen die
unverkleinerten Gewichte. Vorhersagen, Gewichte und Karten bleiben lokal.
