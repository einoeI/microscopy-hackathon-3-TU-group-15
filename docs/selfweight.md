# Gewichte pro Bild durch Selbstprüfung · #34

**STEM · Full (570 Fälle).** In der rein beschreibenden Auswertung über alle fünf Folds erzielt die Mischung aus Fourier und NLM die niedrigste NRMSE und den niedrigsten normierten Gauß-CRPS. In Fold 0 liegt bei der NRMSE die reine Glättung vor der Mischung (0,071675 gegenüber 0,074601), in Fold 2 Fourier (0,094658 gegenüber 0,095738). In Fold 1 ist die NRMSE der Mischung nur **0,112 %** niedriger als bei der harten Wahl. Für diesen Unterschied liegt keine Streuungsschätzung vor. Die 19 Kacheln stammen aus nur zwei Ursprungsframes. Die Kacheln der Folds 2–4 gingen bereits in die Parameterwahl ein.

In Full sinken NRMSE und CRPS gegenüber `axes` um **17,89 % und 20,51 %**. Gegenüber Fourier allein beträgt der Vorteil nur **0,66 % und 0,25 %** bei rund 10,6-facher Inferenzzeit.

**Alle Kanäle · Fold 0 (720 Fälle).** Im Mittel schlägt die Mischung aus `axes` und NLM die Gleichgewichtung um **0,93 % bei der NRMSE und 1,18 % beim CRPS**. Gegenüber `axes` verbessert sie die NRMSE in **30 von 30 Gruppen** und den CRPS in **30 von 30 Gruppen**. Die reine Glättung ist insgesamt genauer und schneller. Ihr Vorsprung hängt an einer einzigen Gruppe, den STEM-Scanabbrüchen. Beim SSIM liegt die Mischung mit 0,6712 vor der Glättung mit 0,6544.

[Pfadtabellen](selfweight_paths.md) · [Verfahren und Parameterwahl](#verfahren) · [Reproduktion](#reproduktion)

## Vergleich mit gleicher Kalibrierung

Die beiden Paare sind getrennte Versuche. „Mittel“ ist jeweils die Gleichgewichtung aus [#38](equal.md), „Harte Wahl“ wählt einen der beiden Kandidaten und „Mischung“ bestimmt beide Gewichte aus dem aktuellen Bild. NLM steht für `nlm_constant`, Glättung für die separat kalibrierte Mehrskalen-Kontrolle. Alle Zeilen verwenden dasselbe Kalibrierverfahren. Die Zeit summiert die gespeicherten Inferenzzeiten auf Validation einschließlich der bei Cache-Treffern hinterlegten Zeiten.

| Vergleich | Methode | NRMSE ↓ | CRPS ↓ | SSIM ↑ | Abdeckung 90 % | Inferenz (s) |
|---|---|---:|---:|---:|---:|---:|
| STEM · Fold 0 | axes | 0,104425 | 0,079280 | 0,6523 | 88,78 % | 0,406 |
| STEM · Fold 0 | Fourier | 0,075035 | 0,054120 | 0,6899 | 92,81 % | 5,313 |
| STEM · Fold 0 | NLM | 0,097656 | 0,073267 | 0,6802 | 89,55 % | 13,597 |
| STEM · Fold 0 | Glättung | 0,071675 | 0,052315 | 0,6909 | 93,34 % | 2,565 |
| STEM · Fold 0 | Mittel | 0,084420 | 0,062347 | 0,6896 | 89,99 % | 19,123 |
| STEM · Fold 0 | Harte Wahl | 0,074944 | 0,053755 | 0,6881 | 92,75 % | 47,990 |
| STEM · Fold 0 | Mischung | 0,074601 | 0,053692 | 0,6911 | 92,77 % | 58,167 |
| STEM · Full | axes | 0,106601 | 0,071116 | 0,5916 | 91,60 % | 1,939 |
| STEM · Full | Fourier | 0,088119 | 0,056677 | 0,6529 | 92,50 % | 24,591 |
| STEM · Full | NLM | 0,096861 | 0,065300 | 0,6297 | 92,05 % | 60,256 |
| STEM · Full | Glättung | 0,091740 | 0,058307 | 0,6250 | 92,52 % | 12,226 |
| STEM · Full | Mittel | 0,090744 | 0,059817 | 0,6456 | 91,98 % | 86,727 |
| STEM · Full | Harte Wahl | 0,087813 | 0,056637 | 0,6528 | 92,57 % | 213,369 |
| STEM · Full | Mischung | 0,087536 | 0,056534 | 0,6532 | 92,54 % | 259,958 |
| Alle · Fold 0 | axes | 0,071539 | 0,047561 | 0,6519 | 89,62 % | 2,502 |
| Alle · Fold 0 | NLM | 0,069539 | 0,045852 | 0,6613 | 89,96 % | 83,641 |
| Alle · Fold 0 | Glättung | 0,065146 | 0,041547 | 0,6544 | 90,42 % | 15,535 |
| Alle · Fold 0 | Mittel | 0,067928 | 0,045408 | 0,6682 | 89,86 % | 87,797 |
| Alle · Fold 0 | Harte Wahl | 0,068615 | 0,045507 | 0,6648 | 89,93 % | 243,414 |
| Alle · Fold 0 | Mischung | 0,067294 | 0,044870 | 0,6712 | 90,02 % | 259,047 |

STEM in Fold 0 umfasst 120 Fälle. Diese sind sowohl in den 570 STEM-Fällen als auch in den 720 Fällen aller Kanäle enthalten. Die Fallzahlen dürfen daher nicht addiert werden. Die Metriken mitteln Wiederholungen je Bild, dann Bilder je Kanal und Maskenart, dann die sechs bzw. 30 Gruppen. Full gewichtet jede Kachel gleich und berücksichtigt die kleinere Zahl in Fold 2. SSIM verwendet nur gültige Referenzfenster.

### Zusatzaufwand pro Bild

Millisekunden pro maskierter Eingabe. Die letzten beiden Spalten sind Differenzen zum einfachen Mittel desselben Paares. Für jede der zwei inneren Masken werden beide Kandidaten berechnet, anschließend nur noch die Kandidaten mit positivem Gewicht. Die Zeiten umfassen damit vier zusätzliche Kandidatenaufrufe und je nach Entscheidung einen oder zwei abschließende Aufrufe.

| Vergleich | Fälle | Mittel | Harte Wahl | Mischung | Mehrzeit hart | Mehrzeit Mischung |
|---|---:|---:|---:|---:|---:|---:|
| STEM · Fold 0 | 120 | 159,4 | 399,9 | 484,7 | +240,6 | +325,4 |
| STEM · Fold 1 | 120 | 148,9 | 362,5 | 452,6 | +213,5 | +303,7 |
| STEM · Full | 570 | 152,2 | 374,3 | 456,1 | +222,2 | +303,9 |
| Alle · Fold 0 | 720 | 121,9 | 338,1 | 359,8 | +216,1 | +237,8 |

## Was ändert sich auf STEM?

**Fold 1 ist die wichtigste Kontrolle.** Keine der vier Kacheln ging in die Parameterwahl ein. In 90 der 120 Fälle erkennt Fourier ein Gitter. Für alle 120 Fälle benötigt die Mischung 54,31 s, das einfache Mittel 17,87 s und `axes` 0,41 s. Gegenüber dem einfachen Mittel ist die Mischung in 92 Fällen bei der NRMSE und in 82 beim CRPS besser. Die mittlere NRMSE sinkt auf allen vier Kacheln. Der CRPS steigt auf `stem_0011` von 0,046812 auf 0,047262. Gegenüber der harten Wahl beträgt der Vorteil im ganzen Fold nur 0,112 % bei der NRMSE und 0,055 % beim CRPS. Von den vier Kacheln verbessert die Mischung gegenüber der harten Wahl nur `stem_0000` bei beiden Kennzahlen. Sie trägt den kleinen Vorsprung im Fold.

| Fold 1 · NRMSE / CRPS | Fälle | axes | Glättung | Fourier | NLM | Mittel | Harte Wahl | Mischung |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Gitter auf 0000, 0003, 0010 | 90 | 0,123458 / 0,070190 | 0,112000 / 0,063716 | 0,106249 / 0,060354 | 0,109255 / 0,062083 | 0,106671 / 0,060649 | 0,106273 / 0,060341 | 0,106011 / 0,060245 |
| Rückfall auf 0011 | 30 | 0,076758 / 0,053303 | 0,076694 / 0,050086 | 0,076694 / 0,049398 | 0,066196 / 0,047693 | 0,068425 / 0,046812 | 0,067083 / 0,047100 | 0,067435 / 0,047262 |

In den 90 Gitterfällen liegt die Mischung auch ohne die Rückfallkachel knapp vor Fourier und Mittel. Die reine Glättung schneidet deutlich schlechter ab. Auf der Rückfallkachel liefern Glättung und Fourier exakt dasselbe Bild. Ihr CRPS unterscheidet sich durch die getrennt geschätzte Streuung. NLM hat dort die niedrigste NRMSE, das einfache Mittel den niedrigsten CRPS.

### Fünf Rotationen

Die Gitterzahl bezieht sich auf den separat ausgeführten Fourier-Adapter. Die Spalte zur Auswahl zählt die Validation-Kacheln, deren äußere Train-Fehler in die Wahl von Prüfzahl und λ eingingen.

| Fold | Fälle | Kacheln aus Wahl | Gitter | NRMSE axes | NRMSE Fourier | NRMSE NLM | NRMSE Glättung | NRMSE Mittel | NRMSE Harte Wahl | NRMSE Mischung |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 120 | 0 | 9 | 0,104425 | 0,075035 | 0,097656 | 0,071675 | 0,084420 | 0,074944 | 0,074601 |
| 1 | 120 | 0 | 90 | 0,111783 | 0,098860 | 0,098490 | 0,103174 | 0,097109 | 0,096475 | 0,096367 |
| 2 | 90 | 3 | 60 | 0,109702 | 0,094658 | 0,098855 | 0,099689 | 0,095146 | 0,096486 | 0,095738 |
| 3 | 120 | 4 | 90 | 0,110948 | 0,090972 | 0,102103 | 0,096852 | 0,094680 | 0,090479 | 0,090366 |
| 4 | 120 | 4 | 90 | 0,096924 | 0,082707 | 0,087699 | 0,089299 | 0,083465 | 0,082846 | 0,082657 |

| Fold | CRPS axes | CRPS Fourier | CRPS NLM | CRPS Glättung | CRPS Mittel | CRPS Harte Wahl | CRPS Mischung |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0 | 0,079280 | 0,054120 | 0,073267 | 0,052315 | 0,062347 | 0,053755 | 0,053692 |
| 1 | 0,065968 | 0,057615 | 0,058486 | 0,060308 | 0,057190 | 0,057030 | 0,056999 |
| 2 | 0,067284 | 0,056873 | 0,061439 | 0,059834 | 0,058073 | 0,057903 | 0,057524 |
| 3 | 0,070390 | 0,055828 | 0,064721 | 0,059305 | 0,059210 | 0,055761 | 0,055686 |
| 4 | 0,071700 | 0,059000 | 0,067620 | 0,060155 | 0,061828 | 0,059054 | 0,059014 |

In Fold 0 stammen alle neun Gitterfits aus Scanabbrüchen. Die reine Glättung übertrifft hier die Mischung im Mittel, obwohl diese in 90 von 120 Paaren die kleinere NRMSE hat. In den Folds 1–4 erkennt Fourier auf 330 von 450 Fällen ein Gitter. Die Mischung schlägt die Glättung in jedem dieser vier Folds bei beiden Kennzahlen. In Fold 2 liegt Fourier bei beiden Kennzahlen vor der Mischung, in Fold 4 nur beim CRPS. Über alle 570 Fälle trifft die harte Wahl in 478 Fällen den Kandidaten mit der niedrigeren NRMSE auf H. Diese Trefferquote wurde erst nach der Vorhersage bestimmt.

**Abhängigkeiten.** Fold 0 umfasst `0004, 0008, 0012, 0017`. Fold 1 diente in Fold 0 der Kalibrierung, seine Rohvorhersagen stammen daher bereits aus dem Standard-Lauf. Die Streuung für Fold 1 wird auf Fold 2 neu geschätzt. Jede weitere Rotation kalibriert ebenfalls auf dem nächsten Fold, Fold 4 auf Fold 0. Die Kacheln aus Fold 2 (`0001, 0015, 0018`), Fold 3 (`0006, 0009, 0013, 0014`) und Fold 4 (`0002, 0005, 0007, 0016`) gehören vollständig zum ursprünglichen Train. Ihre Ergebnisse und damit auch Full sind beschreibend. Die 19 Kacheln stammen aus nur zwei Frames mit unbekannter Zuordnung. Selbst Fold 1 erlaubt keine unabhängige Aussage über neue Frames.

## Alle fünf Kanäle in Fold 0

Hier werden `axes` und NLM gemischt. **NRMSE / CRPS** sind für alle Methoden auf denselben Fällen angegeben. Die Selbstprüfung senkt gegenüber `axes` die mittleren Fehler um **5,93 % und 5,66 %**. Auf den 720 Fallpaaren fällt die NRMSE der Mischung gegenüber `axes` in 682 Fällen niedriger aus, der CRPS in 699. Nach Mittelung der Wiederholungen je Bild und der Bilder je Kanal und Maskenart liegt die Mischung bei beiden Kennzahlen in allen 30 Gruppen vor `axes`. Gegenüber dem einfachen Mittel verbessert sie die NRMSE in 23 und den CRPS in 27 der 30 Gruppen. Die harte Wahl trifft in 589 Fällen den auf H besseren Kandidaten, in zwei weiteren Fällen sind die NRMSE-Werte beider Kandidaten identisch.

| Datensatz | Fälle | axes | NLM | Glättung | Mittel | Harte Wahl | Mischung |
|---|---:|---:|---:|---:|---:|---:|---:|
| afm_height | 120 | 0,035399 / 0,026395 | 0,034269 / 0,025412 | 0,036847 / 0,025082 | 0,032895 / 0,025072 | 0,032945 / 0,025055 | 0,032068 / 0,024713 |
| pfm_amplitude | 120 | 0,087428 / 0,051067 | 0,087666 / 0,051377 | 0,086140 / 0,050301 | 0,084499 / 0,049567 | 0,086333 / 0,050611 | 0,084292 / 0,049478 |
| topography | 300 | 0,054170 / 0,036291 | 0,053223 / 0,035331 | 0,055921 / 0,036346 | 0,050894 / 0,034587 | 0,051634 / 0,034759 | 0,050342 / 0,034254 |
| kpfm | 60 | 0,076274 / 0,044773 | 0,074883 / 0,043873 | 0,075146 / 0,043692 | 0,072577 / 0,042680 | 0,074314 / 0,043729 | 0,072388 / 0,042588 |
| stem | 120 | 0,104425 / 0,079280 | 0,097656 / 0,073267 | 0,071675 / 0,052315 | 0,098777 / 0,075134 | 0,097850 / 0,073382 | 0,097380 / 0,073318 |

**Warum gewinnt Glättung im Gesamtmittel?** Die Mischung schlägt die Glättung in jeweils 22 der 30 Gruppen bei NRMSE bzw. CRPS. Bei den 20 STEM-Scanabbrüchen liegt sie jedoch bei 0,391433 / 0,283258 gegenüber 0,238584 / 0,153191. Auf 263.580 von 285.288 Prüfpixeln (92,39 %) fällt NLM dort auf denselben Median zurück, den auch `axes` einsetzt. Durch Umgewichten lässt sich der Mittelwert an diesen Stellen nicht verändern. Über die übrigen 29 Gruppen beträgt das Paar 0,056117 / 0,036650 für die Mischung und 0,059165 / 0,037697 für die Glättung. Diese Aufteilung erklärt das Ergebnis im Nachhinein. Die Hauptwertung umfasst alle 30 Gruppen.

Ein Beispiel für einen Rückschritt gegenüber `axes` ist `topography/topography_0012/scan_lines/2` mit einer NRMSE von 0,057337 statt 0,053562. Bei KPFM stammen beide Kalibrierbilder aus nur einer Gruppe. Auch bei AFM und PFM sind weitere Abhängigkeiten möglich.

## Scanabbrüche und andere Masken

**NRMSE / CRPS** je Teilmenge. In den STEM-Zeilen sind die Kandidaten Fourier und NLM, in den letzten beiden Zeilen `axes` und NLM.

| Vergleich | Maske | Fälle | axes | Glättung | Mittel | Hart | Mischung |
|---|---|---:|---:|---:|---:|---:|---:|
| STEM · Fold 0 | Scanabbruch | 20 | 0,407477 / 0,301285 | 0,238584 / 0,153191 | 0,317598 / 0,220556 | 0,258757 / 0,168579 | 0,259132 / 0,168726 |
| STEM · Fold 0 | Übrige | 100 | 0,043814 / 0,034879 | 0,038293 / 0,032139 | 0,037784 / 0,030705 | 0,038182 / 0,030791 | 0,037695 / 0,030685 |
| STEM · Fold 1 | Scanabbruch | 20 | 0,144370 / 0,086008 | 0,137116 / 0,080822 | 0,136674 / 0,080808 | 0,140927 / 0,082575 | 0,141735 / 0,083213 |
| STEM · Fold 1 | Übrige | 100 | 0,105266 / 0,061961 | 0,096385 / 0,056205 | 0,089196 / 0,052466 | 0,087585 / 0,051922 | 0,087294 / 0,051756 |
| STEM · Full | Scanabbruch | 95 | 0,208532 / 0,143403 | 0,160955 / 0,099957 | 0,179128 / 0,117430 | 0,165322 / 0,103778 | 0,165072 / 0,103619 |
| STEM · Full | Übrige | 475 | 0,086215 / 0,056659 | 0,077897 / 0,049977 | 0,073067 / 0,048294 | 0,072311 / 0,047209 | 0,072028 / 0,047116 |
| Alle · Fold 0 | Scanabbruch | 120 | 0,180939 / 0,118212 | 0,142553 / 0,086031 | 0,175342 / 0,113973 | 0,174579 / 0,112228 | 0,174056 / 0,112023 |
| Alle · Fold 0 | Übrige | 600 | 0,049659 / 0,033431 | 0,049664 / 0,032650 | 0,046446 / 0,031695 | 0,047422 / 0,032163 | 0,045941 / 0,031440 |

Der Gewinn gegenüber dem Mittel wechselt mit der Lückenart. In Fold 0 sinkt die NRMSE beim Scanabbruch von 0,317598 auf 0,259132. Ohne Scanabbruch sinkt sie nur von 0,037784 auf 0,037695. In Fold 1 ist es umgekehrt. Bei Scanabbrüchen liegt die Mischung hinter dem Mittel, im Mittel der anderen fünf Masken davor. Über die 95 Scanabbrüche in Full liegt die reine Glättung bei beiden Kennzahlen vor der Mischung.

**Zwei Fehlerfälle.** Auf `stem/stem_0008/cutoff/3` (Fold 0) haben beide Kandidaten ab der fünften Zeile deutlich höhere Fehler als die Glättung. Die NRMSE der Mischung steigt von 0,0509 in Zeile 1–4 auf 0,2927 in Zeile 17–26, die 90-%-Abdeckung sinkt von 99,4 % auf 65,0 %. Über das ganze Prüfgebiet liegt die Mischung bei 0,257896, die Glättung bei 0,090983.

Auf `stem/stem_0011/cutoff/3` (Fold 1) wählen beide adaptiven Regeln ausschließlich NLM. Die NRMSE beträgt 0,163111. Das Mittel erreicht 0,086852, Fourier mit Glättungsrückfall 0,025971. Anders fällt der längere Abbruch auf derselben Kachel bei `cutoff/0` aus. Dort erreicht NLM 0,191318 und Fourier 0,286825. Zwei frühere Scanstopps genügen also nicht, um die Reihenfolge der Kandidaten am tatsächlichen Stopp zuverlässig vorherzusagen.

## Entscheidungen und Rückfälle

In allen Validation-Fällen gab es genau zwei gültige Prüfmasken und keinen Gleichstand der inneren Fehler. In Full gingen in 489 STEM-Fällen beide Kandidaten ein, in 51 nur Fourier und in 30 nur NLM. Von 339 Gitterfits blieben alle in der Mischung aktiv. Auf den übrigen 231 Fällen glättete der Fourier-Adapter, davon erhielt er in 201 Fällen positives Gewicht. In acht Fällen mit Glättung außen ergab mindestens eine innere Prüfung einen Gitterfit. Auf allen 339 Gitterfällen außen fanden beide inneren Prüfungen ebenfalls ein Gitter.

Im Vergleich über alle Kanäle erhielten in 710 Fällen beide Kandidaten positives Gewicht. In acht Fällen blieb nur `axes`, in zwei nur NLM. Die [aufgeschlüsselten Ergebnisse gegen axes](selfweight_paths.md) trennen Entscheidungen pro Bild, Gittererkennung, Glättungsgründe, Patch- und Rückfallpixel sowie die Achsen- und Medianpfade.

## Verfahren

[Adapter](../examples/selfweight.py) · [STEM](../configs/selfweight.json) · [Alle Kanäle](../configs/selfweight_all.json) · [Gleichgewichtung](equal.md) · [Auswertungsvertrag](EVALUATION.md)

Jeder Eingabefall erhält genau einen Gewichtsvektor für das ganze Bild. Auf STEM treten Fourier und NLM an, auf allen fünf Kanälen `axes` und NLM. Pro Paar verwenden Gleichgewichtung, harte Wahl und Mischung dieselben Kandidaten. `smooth` ist eine separate Kontrolle. Sie verwendet die sichtbare Normierung, die vier Stufen von [`_smooth`](../examples/fourier.py) und die Begrenzung auf den sichtbaren Wertebereich des Fourier-Adapters. Sie sucht keine Peaks.

1. **Innere Prüfung.** Der Adapter sieht die Gesamtmaske M ∪ H und die übrigen Messungen. Aus diesen Messungen verdeckt er probeweise eine weitere Teilmenge I. Jede Prüfung beginnt wieder mit der ursprünglichen Eingabe. [Die v3-Geometrien](../trustfill/masks.py) erzeugen zufällige Pixel, gemessene Zeilen, Linien, kleine Kreise oder größere unregelmäßige Flächen. Bei Linien, Kreisen und Flächen zählt unter bis zu vier Vorschlägen der größte Anteil noch sichtbarer Pixel an der vorgeschlagenen Fläche. Beim Scanabbruch bleibt ab einer früheren Zeile alles verborgen. Die beiden früheren Stopps verdecken rund 30 % bzw. 20 % des verbliebenen Scanpräfixes. Im Train-Vergleich kam als dritte Option ein Stopp mit rund 40 % hinzu. Leere und doppelte Prüfmasken sowie Masken ohne Restmessung scheiden aus. Der Zufallsstrom startet mit `[34, x.seed]`.
2. **Fehler auf I.** [`run_candidates`](../examples/equal.py) übergibt jedem Kandidaten dieselbe neue Maske und setzt alle verdeckten Werte auf NaN. NLM und Fourier schätzen ihre Normierung neu. Pro Prüfung werden die Fehler auf I durch die Spannweite der noch sichtbaren Werte geteilt (Ersatzwert eins). Mit einer Zeile je Kandidat und einer Spalte je Prüfwert ergibt die Fehlermatrix E den Beitrag `E Eᵀ / |I|`. G ist das Mittel über die Prüfungen. Die Nebendiagonale berücksichtigt, ob Fehler sich verstärken oder ausgleichen.
3. **Gewichte.** Die harte Wahl nimmt die kleinste Diagonale von G, bei Gleichstand den alphabetisch ersten Namen. Die Mischung minimiert `wᵀ G w / d + λ ‖w − u‖²` unter `w ≥ 0` und `Σ w = 1`. Dabei ist d der Mittelwert der Diagonale und u die Gleichgewichtung. Der Strafterm zieht die Lösung zum einfachen Mittel. [SciPy SLSQP](https://docs.scipy.org/doc/scipy/reference/optimize.minimize-slsqp.html) unterstützt die Nebenbedingungen auch für mehr als zwei Kandidaten und ist bereits im Offline-Umfeld installiert. Werte unter 10⁻¹² werden vor der abschließenden Normierung auf null gesetzt. Ohne verwendbare Prüfung gilt G = 0. Bei d = 0 mittelt die Mischung gleich, die harte Wahl folgt ihrer Gleichstandsregel. Fehler von Kandidaten oder Optimierer führen zum Fallfehler.
4. **Endgültige Vorhersage.** Alle Messungen in I stehen wieder zur Verfügung. Jedes Verfahren mit positivem Gewicht rechnet neu, während M ∪ H verborgen bleibt. Die geprüften Float32-Mittel werden in Float64 gewichtet und im Runner als Float32 gespeichert. Pro Regel, Kanal und Rotation schätzt der Runner auf Calibration den relativen RMSE der gesamten Vorhersage (`constant`). Die Streuung skaliert auf dem Zielbild mit der sichtbaren Spannweite. Auch `nlm_constant` und `smooth` haben eine eigene Kalibrierung.

Die innere Maskierung ist von der Selbstprüfung in [Noise2Self](https://proceedings.mlr.press/v97/batson19a.html) inspiriert, die Anpassung an zurückgehaltene Vorhersagen von [Breimans Stacked Regressions](https://doi.org/10.1023/A:1018046112532). Hier können benachbarte Messfehler abhängig sein. Zusätzlich kann eine weitere Lücke die Gittererkennung oder die Zahl brauchbarer Patches ändern. Gerade bei einem Scanabbruch kann der frühere Bildteil wenig über den späteren Verlauf aussagen.

### Auswahl und Geltungsbereich

Der [vorab festgelegte Suchraum](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/34#issuecomment-7780515961) umfasst die ersten ein bis drei Prüfmasken und λ aus 0,005, 0,02, 0,1 und 0,5. Der [Train-Vergleich](../research/selfweight_train.py) bildet die NRMSE der Mischung auf den äußeren Prüfwerten **ausschließlich auf Train von Fold 0**. Die beiden Paare teilen sich auf STEM dieselben NLM-Aufrufe. Die Reihenfolge der Mittelung ist Wiederholungen, Bilder und schließlich gleich gewichtete Kanal-Masken-Gruppen. Innerhalb von 0,1 % relativ zum besten Wert gewinnt die geringste Zahl der Prüfmasken, danach der kleinere Fehler. Die harte Wahl übernimmt die Zahl und Lage der Prüfmasken.

[Vor Quick und Validation festgelegt](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/34#issuecomment-7781080994) wurden **zwei innere Prüfungen und λ = 0,005** für beide Paare. Die Tabelle zeigt das jeweilige Minimum der Train-NRMSE je Prüfzahl. Die 330 STEM-Fälle sind in den 2.220 Fällen enthalten.

| Train von Fold 0 | 1 Prüfung | 2 Prüfungen | 3 Prüfungen | Abstand von 2 zum Minimum |
|---|---:|---:|---:|---:|
| Fourier + NLM · 330 Fälle | 0,089086 | **0,089028** | 0,088951 | 0,0865 % |
| axes + NLM · 2.220 Fälle | 0,060694 | **0,060618** | 0,060581 | 0,0605 % |

Die beiden Kandidatenlisten stammen aus [#38](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/53) auf `2703e02` mit [#50](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/50) auf `22051c4` und [#51](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/51) auf `eff598f`. Die gemeinsame Basis war `7873e16`. Die früheren Einzel- und Gleichgewichtungsergebnisse waren bekannt. Für eine spätere Erweiterung einen trainingsfreien `predict`-Adapter in allen drei Kandidatenlisten und als Einzelvergleich eintragen. Dazu die dynamisch geladenen Dateien und Ressourcen unter `sources` ergänzen. Der Prüfbericht und die Train-Auswahl sind auf die beiden hier untersuchten Paare zugeschnitten. Weder PatchMatch noch externe Daten gingen ein.

## Reproduktion

V3-Manifest-SHA-256 `a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615`, Seed 152026. Mit dem [Offline-Umfeld](OFFLINE.md) vom Repository-Stamm in einem eigenen Laufordner ausführen.

```bash
set -e
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export CUDA_VISIBLE_DEVICES=""
source_dir=challenge/data
root=runs/issue-34
python -m pytest -q
python -m trustfill prepare --source "$source_dir" --root "$root"
python -m research.selfweight_train --source "$source_dir" --root "$root"
for experiment in quick/selfweight quick/selfweight_all standard/selfweight \
                  full/selfweight standard/selfweight_all
do
  python -m trustfill run --source "$source_dir" --root "$root" \
    --mode "${experiment%/*}" --config "configs/${experiment#*/}.json" --workers 1 --no-plots
done
for run in "$root"/quick-* "$root"/standard-* "$root"/full-*
do
  [ -f "$run/run.json" ] || continue
  python -m research.selfweight_report "$run" > "$run/selfweight.json"
done
```

Der [Prüfbericht](../research/selfweight_report.py) gleicht Manifest, Quellprüfsummen, Rollen, Fälle, Seeds und Kalibrierungs-IDs ab. Er prüft das gespeicherte σ gegen die jeweilige Kanalstreuung und die Mischgewichte unabhängig über die geschlossene Lösung für zwei Kandidaten. Aus den gespeicherten Einzelvorhersagen baut er die drei Mittelwerte erneut auf. Die Pfade ergeben sich aus den Metadaten und den NLM-Rückfallmasken geschnitten mit H. Der Bericht enthält je Pfad die Zahl der Gruppen, Fälle und Prüfwerte, das Paar NRMSE/CRPS je Methode sowie die SHA-256 der sortierten Fall-IDs mit LF nach jeder ID. `mix/` und `hard/` zählen einen Kandidatenpfad nur bei positivem Gewicht. Ohne dieses Präfix beschreibt der Pfad die Einzelmethode, auch wenn sie in der Mischung kein Gewicht hatte.

## Prüfnachweis

Gemessener Stand [`fa66355`](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/commit/fa66355adc3cdd05fe502b9281417012faa0fbaa). Python 3.14.4, ein CPU-Worker, keine GPU. 177 Tests und Ruff bestanden. Beide Quick- und Standard-Läufe sowie Full waren vollständig. Die folgenden Quick-Werte dienen nur der Funktionsprüfung.

| Quick | Methode | Fälle | NRMSE | CRPS | Inferenz (s) |
|---|---|---:|---:|---:|---:|
| STEM | axes | 6 | 0,076194 | 0,047244 | 0,019 |
| STEM | Fourier | 6 | 0,070674 | 0,046883 | 0,273 |
| STEM | NLM | 6 | 0,071217 | 0,044379 | 0,628 |
| STEM | Glättung | 6 | 0,066813 | 0,045218 | 0,128 |
| STEM | Mittel | 6 | 0,070500 | 0,045178 | 0,956 |
| STEM | Harte Wahl | 6 | 0,070674 | 0,043958 | 2,220 |
| STEM | Mischung | 6 | 0,070462 | 0,044885 | 2,820 |
| Alle | axes | 30 | 0,053956 | 0,035899 | 0,095 |
| Alle | NLM | 30 | 0,052644 | 0,035118 | 3,342 |
| Alle | Glättung | 30 | 0,053191 | 0,035278 | 0,642 |
| Alle | Mittel | 30 | 0,051514 | 0,034687 | 3,579 |
| Alle | Harte Wahl | 30 | 0,051664 | 0,034772 | 10,038 |
| Alle | Mischung | 30 | 0,050977 | 0,034430 | 10,935 |

**Rollen und Identität.** Standard auf STEM umfasst 330 Train-, 120 Calibration- und 120 Validation-Fälle, auf allen Kanälen 2.220 / 720 / 720. Die SHA-256 der sortierten Train-IDs aus der Auswahl stimmt jeweils mit Standard überein. Jede Zeile der Tabelle enthält die gemeinsamen Validation-IDs aller Kandidaten des Laufs als SHA-256. Fold 0 in Full entspricht dem STEM-Standard-Lauf.

| Lauf | Fälle | SHA-256 der Validation-IDs |
|---|---:|---:|
| STEM · Quick | 6 | `c3e6b44c88fa5eb417c06374a7f5426986f24d4b15e138b6530a4f52cb9046ff` |
| Alle · Quick | 30 | `0ca354ffdd83ba5145fc040dfb8d48bdf216834ea19b6cb6ded49cf6ec602261` |
| STEM · Fold 0 | 120 | `575930a9eaf1a40081ad9b00d4408dd088f3732703d6b0c0d10a48d1c2e1dea3` |
| Alle · Fold 0 | 720 | `dc6e5098b5c0c4c7c49ae03f8f6a31af147a282cbaf52049b0a4679fa46808bf` |
| STEM · Full | 570 | `1fa7ba73dc816439a502e5e5ed4c39c03ac96bf0256ffce551e8d2d465240216` |
| ↳ Fold 1 | 120 | `4f338eec8d78a294186d0c1cb404c161caf786672050080e82a0fbc1b388e962` |
| ↳ Fold 2 | 90 | `7f59438e7fa6de1ef24bf027b83aa09dbf1fa055be844fd2255f3a3d92e3e7c3` |
| ↳ Fold 3 | 120 | `c7f40984f38c37f89593739e0e9e5d27bceabc5761e051b93570d47687480188` |
| ↳ Fold 4 | 120 | `ba088e8d5de97384c07deade5d7e056140e3cce8f92ac44e8423a436ec7788fc` |

**Abgleich nach der Übernahme von `d8ee1d1` aus [PR #53](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/53).** Adapter, Konfigurationen und Framework blieben gegenüber dem Messstand unverändert. Die erneute Auswertung der gespeicherten Vorhersagen ergab für alle fünf Läufe identische Berichte einschließlich der Pfadvergleiche. 179 Tests und Ruff bestanden.

**Prüfung der Messwerte.** In den fünf Läufen wurden 9.372 Validierungsvorhersagen geprüft. Auf 1.422 überlappenden Methoden-Fall-Paaren stimmten Mittelwerte und Metadaten exakt überein, bei gleicher Kalibriergrundlage auch alle 1.218 σ-Karten. Aus 9.594 Rohvorhersagen auf Calibration wurden zusätzlich alle 61 Kalibrierstände über die relativen quadratischen Fehler nachgerechnet. Die Pfadauswertung reproduzierte die Gesamtwerte der Runner-Berichte. Die Vergleichswerte für die Referenzen stimmen mit den veröffentlichten [Tabellen aus #38](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/blob/d8ee1d16f227b48b6c00da7c6f67ab819a5de9b7/docs/equal.md) auf sechs Nachkommastellen überein.

**Ressourcen.** Die Parametersuche dauerte 1.146,66 s. Die CLI-Zeiten einschließlich Kalibrierung, aller Kontrollen und Bericht betrugen in Ausführungsreihenfolge 22,72 s und 85,92 s für Quick, 271,73 s für Standard auf STEM, 405,57 s für Full und 1.295,29 s für Standard auf allen Kanälen. Standard verwendete für die Mischungen 18 bzw. 90 Rohvorhersagen aus Quick. Full benötigte je Methode noch 330 neue Rohvorhersagen. Cache-Treffer und gleichzeitige Arbeit an anderen Methoden beeinflussen die Zeiten. Höchste gemessene Prozess-RSS 451,7 MiB bei der Auswahl, 450,7 MiB in Full. Der eigene Laufordner belegt rund 8,4 GiB. Die Vorhersagen bleiben lokal. Bewertet wurde ausschließlich H auf zuvor sichtbaren Messungen. Es gab keinen offiziellen Serveraufruf.
