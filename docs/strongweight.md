# Selbstprüfung mit starken Kandidaten · #61

[Alle Folds und Kontrollen](strongweight_tables.md) · [Rückfälle](strongweight_tables.md#pfade-im-full-lauf) · [Ablage für #39 und #40](strongweight_oof.md) · [Auswahl auf Train](#auswahl-auf-train-0) · [Reproduktion](#reproduktion)

**Die Mischung schlägt harmonische Interpolation in jedem Fold, auch ohne STEM.** Über alle 3.660 Fälle sinkt die NRMSE von 0,060021 auf 0,056302 (−6,20 %) und der normalisierte Gauß-CRPS von 0,037980 auf 0,036240 (−4,58 %). Ohne STEM bleiben 3.090 Fälle und ein Vorteil von **6,42 % bei NRMSE und 4,42 % bei CRPS**. Die Mischung braucht dafür rund 33-mal so viel Inferenzzeit wie harmonische Interpolation.

Die [eingefrorene Mischung](../configs/strongweight.json) verwendet harmonische und biharmonische Interpolation sowie Non-Local Means (NLM), auf STEM zusätzlich Fourier. Sie schätzt die Gewichte je Eingabe aus zwei weiteren Lücken in den sichtbaren Messwerten. **Die harte Wahl nach derselben Selbstprüfung erklärt schon einen Großteil des Vorteils.** Der zusätzliche Gewinn durch Mischen beträgt 0,000791 NRMSE und 0,000478 CRPS. Bei Scanabbrüchen in AFM-Höhe und STEM bleibt harmonische Interpolation allein besser.

Fold 0 ist der Standard-Vergleich. Die Basisresultate der Folds 0 und 1 waren bereits bekannt. Die Folds 2–4 enthalten die Bilder der Parameterwahl. Full beschreibt die lokale Stichprobe. Die STEM-Aussagen sind wegen der 19 Kacheln aus nur zwei Frames explorativ.

## Was leistet die Gewichtung?

Alle Zeilen vergleichen dieselben Fälle mit eigener `constant`-Kalibrierung pro Kanal und Rotation. **Mittel** gewichtet die Mitglieder gleich. **Hart** wählt das Mitglied mit dem kleinsten Fehler auf den inneren Prüfmasken. **Mischung** optimiert die Gewichte auf denselben Masken. Glättung ist `patch_smooth`. Die Inferenzzeit summiert die gespeicherten Einzelzeiten auf den Prüfbeispielen.

| Full | NRMSE | CRPS | SSIM | 90-%-Abdeckung | Inferenz in s |
| --- | ---: | ---: | ---: | ---: | ---: |
| Mischung | 0,056302 | 0,036240 | 0,69612 | 91,77 % | 3439,68 |
| Harmonisch | 0,060021 | 0,037980 | 0,67557 | 91,54 % | 102,79 |
| Mittel | 0,058987 | 0,038145 | 0,68687 | 91,53 % | – |
| Hart | 0,057093 | 0,036718 | 0,69321 | 91,74 % | – |
| Biharmonisch | 0,064528 | 0,042003 | 0,67372 | 91,56 % | 424,57 |
| NLM | 0,064021 | 0,041456 | 0,66773 | 91,35 % | 413,98 |
| TV | 0,066029 | 0,041488 | 0,64456 | 91,41 % | 2050,18 |
| Glättung | 0,062635 | 0,040655 | 0,67050 | 91,38 % | 132,77 |
| PatchMatch | 0,062294 | 0,039975 | 0,67246 | 91,53 % | 453,07 |
| Selektor | 0,060022 | 0,038364 | 0,67977 | 91,64 % | 234,23 |
| Lookup | 0,060350 | 0,038550 | 0,67809 | 91,56 % | 204,05 |
| `axes` | 0,066813 | 0,043166 | 0,65516 | 91,18 % | 13,30 |

- Bei **gleicher Gewichtung** erreicht das Mittel 27,8 % des NRMSE-Vorteils der Mischung gegenüber harmonisch. Sein CRPS ist etwas schlechter als bei harmonischer Interpolation. Ohne STEM erreicht das Mittel 57,6 % des NRMSE-Vorteils. Die Mischung senkt die NRMSE gegenüber dem Mittel in allen 30 Zellen und den CRPS in 29. Nur bei PFM-Amplitude mit Scanabbruch steigt der CRPS um 0,000100.
- Die **harte Wahl** erreicht 78,7 % des NRMSE-Vorteils und 72,5 % des CRPS-Vorteils gegenüber harmonisch. Die Mischung verbessert beide Kennzahlen gegenüber Hart in allen 30 Zellen. Ohne STEM sinken sie noch um 0,000879 und 0,000530. Diese Anteile sind Quotienten der gepaarten Differenzen zum selben Vergleichsverfahren.
- Unter den **Einzelverfahren** mit vollständiger Abdeckung kommt harmonisch der Mischung am nächsten. Im unveränderten [Teamranking](../configs/ranking.json) führt die Mischung unter den zwölf durchgängig verfügbaren Verfahren bei Standard und Full in beiden gewichteten Wertungen. Die Abdeckung des 90-%-Intervalls liegt in Full mit 91,77 % weiter vom Soll entfernt als die von `axes` mit 91,18 %. Der kleinere CRPS bedeutet daher keine Verbesserung jeder Kalibrierkennzahl.

Für Mittel und Hart gibt es keine separat gemessene Full-Inferenzzeit. Beide Kontrollen stammen aus den gespeicherten Kandidatenbildern und Prüfmatrizen. Die direkte Ausführung auf den 30 Quick-Prüffällen dauerte 6,72 s bzw. 20,45 s und ergab bitgleiche Mittelwerte.

## Wie stabil ist der Vergleich?

Wertepaare stehen für **NRMSE / CRPS**, kleiner ist besser. Zuerst werden die fünf Wiederholungen je Bild und Zusatzmaske gemittelt, dann die Bilder je Kanal-Masken-Zelle, zuletzt die Zellen mit gleichem Gewicht. Über mehrere Folds gehen alle Bilder gemeinsam in ihre jeweilige Zelle ein. Die Differenzen verwenden ungerundete Werte.

| Fold | Fälle | Mischung | Harmonisch | Mittel | Hart | `axes` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 720 | 0,056679 / 0,037009 | 0,059568 / 0,038448 | 0,061712 / 0,040722 | 0,057423 / 0,037449 | 0,071539 / 0,047561 |
| 1 | 720 | 0,057136 / 0,036305 | 0,060851 / 0,038191 | 0,059239 / 0,037342 | 0,058030 / 0,036906 | 0,066604 / 0,041742 |
| 2 | 720 | 0,054160 / 0,035272 | 0,057926 / 0,036916 | 0,055248 / 0,035954 | 0,055143 / 0,035851 | 0,062139 / 0,040065 |
| 3 | 720 | 0,060712 / 0,038317 | 0,065361 / 0,040435 | 0,063579 / 0,040020 | 0,061399 / 0,038764 | 0,072279 / 0,045182 |
| 4 | 780 | 0,054072 / 0,035007 | 0,057751 / 0,036640 | 0,056127 / 0,037138 | 0,054750 / 0,035363 | 0,062456 / 0,041630 |
| 0 und 1 | 1.440 | 0,056908 / 0,036657 | 0,060210 / 0,038319 | 0,060475 / 0,039032 | 0,057726 / 0,037177 | 0,069071 / 0,044652 |
| 2 bis 4 | 2.220 | 0,056059 / 0,036048 | 0,060075 / 0,037845 | 0,058105 / 0,037608 | 0,056827 / 0,036498 | 0,065381 / 0,042205 |
| Full | 3.660 | 0,056302 / 0,036240 | 0,060021 / 0,037980 | 0,058987 / 0,038145 | 0,057093 / 0,036718 | 0,066813 / 0,043166 |

Auf den 48 Bildern der Folds 0 und 1 liegt die Mischung um 0,003302 NRMSE und 0,001662 CRPS vor harmonisch. Die [vollständigen Tabellen](strongweight_tables.md) zeigen auch Lookup, Selektor und alle Einzelkontrollen je Fold. In der folgenden Tabelle bedeutet Δ jeweils Mischung minus Kontrolle. Zeilen ohne Fold-Angabe verwenden alle fünf Folds.

| Teilmenge | Fälle | Mischung | Harmonisch | Δ zu harmonisch | Δ zu Mittel |
| --- | ---: | ---: | ---: | ---: | ---: |
| Ohne STEM | 3.090 | 0,049331 / 0,032091 | 0,052715 / 0,033574 | −0,003384 / −0,001483 | −0,001435 / −0,000672 |
| Ohne STEM, Fold 0 | 600 | 0,055537 / 0,035383 | 0,059178 / 0,036950 | −0,003642 / −0,001567 | −0,001446 / −0,000676 |
| Ohne STEM, Fold 1 | 600 | 0,047677 / 0,031487 | 0,050527 / 0,032828 | −0,002849 / −0,001341 | −0,001430 / −0,000560 |
| Ohne STEM, Folds 0 und 1 | 1.200 | 0,051607 / 0,033435 | 0,054853 / 0,034889 | −0,003246 / −0,001454 | −0,001438 / −0,000618 |
| Ohne Scanabbruch | 3.050 | 0,043950 / 0,029684 | 0,048329 / 0,031696 | −0,004379 / −0,002012 | −0,001779 / −0,001192 |
| Ohne STEM und Scanabbruch | 2.575 | 0,036959 / 0,025669 | 0,040859 / 0,027302 | −0,003900 / −0,001632 | −0,001312 / −0,000620 |
| Nur Scanabbruch | 610 | 0,118064 / 0,069017 | 0,118481 / 0,069399 | −0,000417 / −0,000383 | −0,007218 / −0,005473 |
| Nur STEM | 570 | 0,084185 / 0,052834 | 0,089245 / 0,055603 | −0,005059 / −0,002769 | −0,007685 / −0,006841 |
| Nur STEM mit Scanabbruch | 95 | 0,145554 / 0,088277 | 0,144423 / 0,087244 | +0,001131 / +0,001033 | −0,027891 / −0,023634 |

Die **sechs STEM-Zellen** tragen 27,2 % zum NRMSE-Gewinn und 31,8 % zum CRPS-Gewinn gegenüber harmonisch bei. Gegenüber dem Mittel stammen dagegen 57,2 % bzw. 71,8 % des Gewinns aus STEM. Allein STEM mit Scanabbruch erklärt 34,6 % bzw. 41,3 % des Abstands zum Mittel. Auf dieser Zelle ist die Mischung in vier von fünf Folds schlechter als harmonisch. Die Anteile gewichten den Fehlerunterschied jeder Zelle mit 1/30.

Lassen wir jeweils **eine der 94 bekannten Herkunftsgruppen** aus dem Vergleich weg, liegt Δ NRMSE zu harmonisch zwischen −0,003816 und −0,003580, Δ CRPS zwischen −0,001790 und −0,001679. Ohne STEM ergeben die 75 Auslassungen −0,003482 bis −0,003210 und −0,001524 bis −0,001406. In den Folds 0 und 1 ohne STEM bleiben die beiden Differenzen bei allen 29 Auslassungen ebenfalls negativ. Regel und Kalibrierung bleiben dabei fest. Diese Spannweiten messen den Einfluss einzelner bekannter Gruppen. Die Abhängigkeiten innerhalb der beiden STEM-Frames erfassen sie nicht.

## Wo entsteht der Vorteil?

Gegenüber harmonisch sinken beide Fehler in 28 von 30 Zellen. Auf die zehn Zellen mit Blobs und Lakes entfallen zusammen 49,6 % des NRMSE-Gewinns. Die fünf Scanabbruch-Zellen tragen nur 1,9 % bei. Neben STEM verliert die Mischung bei Scanabbruch in AFM-Höhe mit +0,000904 NRMSE und +0,000543 CRPS. Der Vergleich mit `axes` allein würde diese Schwäche verdecken.

| Zusatzmaske | Mischung | Harmonisch | Mittel | Hart | Δ zu harmonisch |
| --- | ---: | ---: | ---: | ---: | ---: |
| Scanlinien | 0,042490 / 0,028501 | 0,045859 / 0,029904 | 0,044191 / 0,029573 | 0,042766 / 0,028698 | −0,003370 / −0,001403 |
| Zufallslinien | 0,036652 / 0,026523 | 0,040160 / 0,028069 | 0,037964 / 0,027505 | 0,037130 / 0,026816 | −0,003508 / −0,001546 |
| Lakes | 0,068701 / 0,040417 | 0,073741 / 0,043374 | 0,071259 / 0,042122 | 0,069939 / 0,041103 | −0,005040 / −0,002957 |
| Blobs | 0,042542 / 0,028710 | 0,048563 / 0,031252 | 0,044484 / 0,029922 | 0,043479 / 0,029187 | −0,006020 / −0,002542 |
| Fehlende Einzelpixel | 0,029364 / 0,024271 | 0,033323 / 0,025882 | 0,030745 / 0,025262 | 0,029817 / 0,024534 | −0,003960 / −0,001611 |
| Scanabbruch | 0,118064 / 0,069017 | 0,118481 / 0,069399 | 0,125282 / 0,074490 | 0,119427 / 0,069971 | −0,000417 / −0,000383 |

Beide Prüfmasken waren in allen 3.660 Fällen nutzbar. Es gab keinen Rückfall der Mischung auf gleiche Gewichte wegen fehlender Masken oder einer Nullmatrix. 441 Fälle erhielten genau ein positives Gewicht, 3.219 mehrere. Die harte Wahl nahm in 1.959 Fällen das biharmonische Verfahren. Für dieses Einzelverfahren liegen 8.459.368 Zielpixel jenseits der Tiefengrenze und weitere 602.095 in verworfenen Gebieten. Auf beiden Teilmengen verwendet es `axes`. Falls es in der Mischung Gewicht hat, können die anderen Mitglieder dort weiter beitragen.

Im [Pfadbericht](strongweight_tables.md#pfade-im-full-lauf) stehen Häufigkeiten und Fehler gegen `axes` auf denselben Fällen und gegebenenfalls denselben Teilmasken. Er trennt unter anderem NLM mit und ohne Stütze, Fourier mit und ohne Gitterfit und die beiden Arten des biharmonischen Rückfalls. Die TV-Kontrolle erreichte in 876 von 3.660 Fällen das Iterationslimit. Diese Fälle gingen mit dem letzten Iterat ein.

## Auswahl auf Train 0

[Vorab festgelegter Suchraum](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/61#issuecomment-7785928635) · [Eingefrorene Entscheidung](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/61#issuecomment-7787258260) · [Auswahlcode](../research/strongweight_train.py) · [Konfiguration](../configs/strongweight.json)

Der Suchraum umfasst vier Kandidatensätze, jeweils die ersten ein, zwei oder drei Prüfmasken aus #34 und λ aus {0,005, 0,02, 0,1, 0,5}. Fourier kommt in jedem Satz ausschließlich auf STEM hinzu. Die 48 Kombinationen teilen sich je Fall dieselben inneren Masken und Kandidatenvorhersagen. Der Auswerter misst ihre NRMSE auf H der 2.220 Train-Fälle, nachdem die Gewichte ohne H bestimmt wurden. Alle 74 Bilder der Folds 2–4 und alle 30 Zellen sind vertreten. Für jeden Fall waren drei gültige Masken verfügbar. Die sortierten Train-IDs haben SHA-256 `0c36ac15990e4445bb78b5805ce2dec2037e8ed12f3c4be2a8ea67a5282930a2`.

| Satz | Kandidaten ohne den STEM-Zusatz | Niedrigste Train-NRMSE | Prüfmasken dafür | λ |
|---|---|---:|---:|---:|
| 1 | Harmonisch, NLM | 0,05775992 | 3 | 0,02 |
| 2 | Harmonisch, NLM, PatchMatch | 0,05773054 | 2 | 0,02 |
| 3 | Harmonisch, NLM, biharmonisch | 0,05605014 | 3 | 0,02 |
| 4 | Harmonisch, NLM, PatchMatch, biharmonisch | 0,05603479 | 3 | 0,02 |

Acht Varianten liegen höchstens 0,1 % relativ über dem globalen Minimum. Die vorab festgelegte Regel bevorzugt unter ihnen zuerst den kleineren Satz, dann weniger Prüfmasken, anschließend niedrigere NRMSE, Satznummer und λ. Sie wählt **Satz 3 mit zwei Prüfmasken und λ = 0,02**. Die Train-NRMSE von 0,05605885 liegt 0,043 % über dem Minimum. Gegenüber Satz 4 entfällt PatchMatch, gegenüber der günstigsten Einstellung von Satz 3 eine innere Prüfung. Der Lauf dauerte 34 min 47 s. Die Entscheidung blieb für Quick, Standard und alle fünf Full-Rotationen gleich.

## Wie gut überträgt sich die innere Rangfolge?

Auf Train 0 vergleichen wir die Rangfolgen für den fest gewählten Satz. [Kendalls τ-b](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.kendalltau.html) misst pro Fall die Übereinstimmung der Rangfolgen nach innerem Fehler und nach äußerer NRMSE auf H. Eins steht für gleiche Reihenfolge, minus eins für die umgekehrte Reihenfolge. Als Treffer zählt, wenn der Kandidat mit dem kleinsten inneren Fehler auch auf H das Minimum erreicht. Bei Gleichstand auf H zählen alle Minimierer. Der Vergleich mit harmonisch allein zeigt, wie viel sich durch die harte Wahl gewinnen oder verlieren lässt. Alle Kennzahlen sind über Wiederholungen, Bilder und Kanal-Masken-Zellen gemittelt.

| Zusatzmaske | Fälle | τ-b | Innere Wahl trifft | Harmonisch trifft | Δ NRMSE hart − harmonisch |
|---|---:|---:|---:|---:|---:|
| Scanlinien | 370 | 0,699 | 84,72 % | 27,22 % | −0,003325 |
| Zufallslinien | 370 | 0,740 | 85,65 % | 13,77 % | −0,003247 |
| Lakes | 370 | 0,544 | 71,61 % | 40,89 % | −0,004233 |
| Blobs | 370 | 0,537 | 72,96 % | 10,09 % | −0,005491 |
| Fehlende Einzelpixel | 370 | 0,755 | 91,69 % | 1,54 % | −0,003722 |
| Scanabbruch | 370 | 0,458 | 59,25 % | 51,49 % | +0,000532 |

**Beim Scanabbruch ist die Reihenfolge am wenigsten verlässlich.** Die innere Wahl trifft häufiger als harmonisch allein, ihre Fehler sind im Mittel jedoch größer. Ein Treffer zählt unabhängig davon, wie weit die Kandidaten auseinanderliegen. Der mittlere Abstand der harten Wahl zum jeweils besten Kandidaten beträgt auf H bei Scanabbruch 0,004510 NRMSE, bei fehlenden Einzelpixeln 0,000096.

Die beiden inneren Prüfstreifen liegen im Mittel **22,56 Pixel** von der nächsten verbleibenden Messung entfernt. Für H sind es **38,02 Pixel**. Bei einem gewichteten Fallanteil von 70,25 % ist der innere Abstand kürzer. Gemessen wird der euklidische Abstand nach der jeweiligen Maskierung, einschließlich der vorhandenen Lücken. Die inneren Fehler bleiben für die folgende Zerlegung unverändert. Nur der äußere Vergleich wird auf die jeweilige Tiefe eingeschränkt. Nicht jeder Scanabbruch enthält Zielpixel in jedem Bereich.

| Abstand auf H | Fälle | τ-b | Innere Wahl trifft | Δ NRMSE hart − harmonisch |
|---|---:|---:|---:|---:|
| Bis 8 Pixel | 369 | 0,450 | 51,36 % | +0,000072 |
| Über 8 bis 32 Pixel | 370 | 0,258 | 68,31 % | +0,000538 |
| Über 32 Pixel | 296 | 0,149 | 59,25 % | +0,000141 |

Die Übereinstimmung der gesamten Rangfolge fällt mit der Tiefe. Die Trefferquote für Platz eins verläuft anders. Die unterschiedlichen Fallmengen und die festen Rückfälle der Kandidaten erlauben keine kausale Zuordnung zum Abstand allein. Die Diagnose änderte weder Kandidaten noch Parameter.

## Was wird im einzelnen Bild geprüft?

Die Gewichte gelten für ein ganzes Bild mit einer Zusatzmaske. Alle Kandidaten sehen denselben sichtbaren Rest. Die ursprüngliche Lücke M und die Zusatzmaske H bleiben auch bei der Selbstprüfung verborgen. Der [Adapter](../examples/strongweight.py) wählt lediglich den Kandidatensatz für den Kanal. Auf STEM kommt Fourier hinzu. Der Adapter ruft direkt die [Selbstprüfung aus #34](../examples/selfweight.py) auf. Zur Inferenz braucht er weder den Vorhersageindex noch einen Checkpoint.

Für jede innere Maske I entfernt das Verfahren weitere sichtbare Messungen, passend zur aktuellen Maskenart. Es rekonstruiert alle Kandidaten auf dieser neuen Eingabe und vergleicht sie nur auf I. Der Fehler wird durch die nach dem Entfernen von I sichtbare Spannweite geteilt. Bei konstanter Eingabe ist der Teiler eins. Die Matrix G mittelt die paarweisen Fehlerprodukte zuerst über die Pixel in I und dann gleich über die inneren Masken. Damit geht auch ein, ob zwei Kandidaten an denselben Stellen in dieselbe Richtung irren.

Für K Mitglieder und s als Mittelwert der Diagonale von G minimiert [SciPy SLSQP](https://docs.scipy.org/doc/scipy/reference/optimize.minimize-slsqp.html) den Ausdruck

$$
\frac{w^\top G w}{s}+\lambda\,\left\|w-\frac{\mathbf 1}{K}\right\|_2^2
\quad\text{mit}\quad w_i\ge0,\ \sum_i w_i=1.
$$

Fehlen gültige Prüfmasken oder ist s null, liefert die Mischung gleiche Gewichte. Sind nur einzelne Masken brauchbar, zählen die vorhandenen. Die harte Wahl verwendet das kleinste Diagonalelement und entscheidet bei Gleichstand alphabetisch. Nach der Prüfung kommen die Messwerte auf I zurück. Erst dann berechnen die Kandidaten mit positivem Gewicht die endgültige Schätzung. Die gemessenen Pixel bleiben unverändert.

Das Zurückhalten sichtbarer Messungen hat einen Vorläufer in [Noise2Self von Batson und Royer](https://proceedings.mlr.press/v97/batson19a.html). Dort geht es um Entrauschung unter Annahmen zur Unabhängigkeit des Rauschens. Hier können sich Geometrie und Entfernung zur nächsten Messung zwischen I und H ändern. Deshalb prüfen wir die Übertragbarkeit der Reihenfolge empirisch auf Train.

## Wie entstehen die Kontrollen?

- **Mittel und Hart** verwenden dieselben Mitglieder wie die Mischung. Mittel bildet den arithmetischen Mittelwert der gespeicherten Float32-Bilder. Hart nimmt das Mitglied mit dem kleinsten inneren Fehler. Der [Auswerter](../research/strongweight_report.py) leitet beide Varianten aus den Rohvorhersagen ab. Er prüft für jeden Fall, ob sich die tatsächlich ausgeführte Mischung aus den Mitgliedern und der inneren Matrix bitgleich rekonstruieren lässt.
- **Harmonisch, biharmonisch und TV** stammen aus [#58](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/58) (`f0fd88e`), [#54](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/54) (`6ef4aa5`) und [#57](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/57) (`e88ffee`). Die [gemeinsame Ablage](strongweight_oof.md) enthält außerdem `axes`, [NLM](nlm.md), [PatchMatch und dessen Glättung](patch.md) sowie auf STEM [Fourier](fourier.md). TV und `patch_smooth` sind eigenständige Kontrollen außerhalb der vier Kandidatensätze.
- **[Lookup](lookup.md) und [Selektor](selector.md)** verwenden ihre ursprünglichen, je äußerem Fold auf Train bestimmten Regeln. Ihr damaliges Kandidatenfeld enthielt die drei numerischen Verfahren aus #54, #57 und #58 noch nicht. Der Vergleich zeigt daher den Unterschied zwischen den fertigen Verfahren. Die isolierte Wirkung der Gewichtung lässt sich am gleichen Satz mit Mittel und Hart ablesen.
- Die **Streuung** kalibrieren wir für jede Methode separat mit `constant` pro Kanal und Rotation auf Fold (k + 1) mod 5. Die Mittelwerte der trainingsfreien Kandidaten dürfen bei identischem Fall wiederverwendet werden. Es fließt keine Streuung eines anderen Kandidaten oder einer anderen Rotation ein.

## Grenzen

Fold 0 entspricht Standard. Fold 1 diente in Rotation 1 der Kalibrierung. Die Basisresultate beider Folds waren vor der Festlegung für #61 bereits bekannt. Die weiteren 74 Bilder in Folds 2–4 waren Teil der Parameterwahl. Auch Full ist deshalb beschreibend. Die 19 STEM-Kacheln stammen aus nur zwei Frames, deren Zuordnung fehlt. Fold 0 ist mit nur neun Gitterfits in 120 STEM-Fällen [untypisch](fourier.md). Bei AFM und PFM sind weitere Abhängigkeiten möglich. Pro Rotation enthält die KPFM-Kalibrierung nur eine bekannte Gruppe.

Die lokalen Zielpixel H liegen in ursprünglich gemessenen Bereichen. Aussagen über die unbekannten ursprünglichen Lücken bleiben eingeschränkt. Es gab keinen Kontakt zum offiziellen Auswertungsserver. Die lokale PSNR-Obergrenze beträgt 100 dB. Laufzeiten können durch parallele Arbeiten verzerrt sein.

## Messungen und Prüfungen

Gemessen mit [`9d70708`](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/commit/9d7070843407daf39335adab960be06fed1c5d39), ausgewertet mit [`b467bae`](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/commit/b467baea7aa21315f5f442e0fe3ec5cdb4a5a97f). Seed 152026, Manifest v3 `a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615`. Linux, Ryzen 7 5800X, Python 3.14.4, NumPy 2.5.5, SciPy 1.18.1. Die drei Runner-Läufe nutzten einen Worker mit einem CPU-Thread, keine GPU. Quick prüft die Ausführung mit einer Wiederholung pro Zelle.

| Modus | Fälle | Mischung | `axes` | Inferenz Mischung in s | Inferenz `axes` in s | Lauf in s |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Quick | 30 | 0,046549 / 0,032162 | 0,053956 / 0,035899 | 23,82 | 0,10 | 85,15 |
| Standard | 720 | 0,056679 / 0,037009 | 0,071539 / 0,047561 | 719,66 | 2,76 | 1376,04 |
| Full | 3.660 | 0,056302 / 0,036240 | 0,066813 / 0,043166 | 3439,68 | 13,30 | 2075,32 |

Die Laufzeit in der letzten Spalte umfasst beide Methoden, Kalibrierung, Auswertung und Bericht. Bei identischer Eingabe übernimmt der Runner die früher berechnete Rohvorhersage mit der ursprünglichen Inferenzzeit. So enthält die Full-Summe auch die bereits für Quick und Standard geleistete Arbeit. Genau 2.220 Rohvorhersagen je Methode kamen in Full neu dazu. Die Mischung benötigt im Mittel 940 ms pro Fall, harmonisch 28 ms und `axes` 3,6 ms. Gleichzeitige Läufe können die Zeiten beeinflussen. Bei TV und biharmonisch überlappen sich die Einzelzeiten durch die drei Threads des Ablageaufbaus.

Für die Ablage dauerten die 7.320 neuen Vorhersagen zusammen 831 s. Von den 26.190 Einträgen verweisen 18.870 auf bereits vorhandene Mittelwerte. Für die Train-Auswahl liefen zwei Rechenthreads. Die höchste gemessene Prozess-RSS betrug dabei 884,4 MiB, im Full-Lauf 652,3 MiB. Der gesamte lokale Ordner belegt rund 8,9 GiB einschließlich Tests, Rohcache und erhaltener Standard- und Full-Vorhersagen.

### Neun Projektmetriken gegen die Referenz

Die Abdeckung des 90-%-Intervalls ist hier als Anteil angegeben. Die geschätzte Streuung ist innerhalb einer Eingabe konstant. Die ausgegebene Null für die Korrelation von Streuung und Fehler kann deshalb keine räumliche Trennschärfe belegen.

| Metrik | Standard Mischung | Standard `axes` | Δ Standard | Full Mischung | Full `axes` | Δ Full |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| NRMSE | 0,056679 | 0,071539 | −0,014860 | 0,056302 | 0,066813 | −0,010511 |
| NMAE | 0,042662 | 0,054814 | −0,012152 | 0,041888 | 0,049828 | −0,007939 |
| PSNR in dB | 28,857126 | 26,529848 | +2,327278 | 28,892716 | 26,784042 | +2,108674 |
| SSIM | 0,692002 | 0,651888 | +0,040114 | 0,696119 | 0,655158 | +0,040960 |
| Pearson | 0,827497 | 0,737291 | +0,090206 | 0,779987 | 0,684418 | +0,095569 |
| CRPS | 0,037009 | 0,047561 | −0,010552 | 0,036240 | 0,043166 | −0,006926 |
| Kalibrierfehler | 0,169057 | 0,174502 | −0,005445 | 0,161521 | 0,163801 | −0,002280 |
| 90-%-Abdeckung | 0,910327 | 0,896207 | +0,014120 | 0,917693 | 0,911833 | +0,005859 |
| Korrelation von Streuung und Fehler | 0,000000 | 0,000000 | +0,000000 | 0,000000 | 0,000000 | +0,000000 |

### Prüfnachweis

- 290 Tests bestanden. Bei beiden unveränderten Verfahren aus [#34](selfweight.md) stimmen die Float32-Mittelwerte und Metadaten auf 36 gespeicherten Standard-Beispielen überein, je eines pro abgedeckter Zelle und Verfahren.
- Alle 26.190 Mittelwerte der Ablage wurden per Prüfsumme geprüft. 216 direkte Neuberechnungen auf Train 0 waren bitgleich. Für alle fünf äußeren Folds sind Train, Calibration und Validation nach den bekannten Gruppen disjunkt.
- In Standard und Full Fold 0 stimmen für beide Methoden alle 720 Fälle mit Mittelwerten, Streuungen, Metadaten, Kalibrierungs-IDs und neun Metriken überein. Alle Full-Mischungen und Streuungen ließen sich aus den Einzelvorhersagen, Prüfmatrizen und jeweiligen Kalibrierfällen bitgleich rekonstruieren. Keine fehlenden oder fehlerhaften Paare.
- Die getrennte Aggregation der gespeicherten Fallwerte bestätigt alle 352 Teilvergleiche einschließlich der Zellen. Die Full-NRMSE der Folds 2–4 reproduziert die gewählte Train-NRMSE exakt. Die gemeinsamen Berichtstabellen stimmen in allen neun Metriken und Differenzen der beiden Runner-Verfahren mit dem zentralen Bericht überein.

| Modus | Lauf | SHA-256 der sortierten Fall-IDs |
| --- | ---: | ---: |
| Quick | `quick-1a75c1ff27a5e49d` | `0ca354ffdd83ba5145fc040dfb8d48bdf216834ea19b6cb6ded49cf6ec602261` |
| Standard | `standard-b17925b40fdc9bf7` | `dc6e5098b5c0c4c7c49ae03f8f6a31af147a282cbaf52049b0a4679fa46808bf` |
| Full | `full-58d8efdf085e8c1f` | `2cfd5b3a51930dcbab93ed0fc7c5111ddf8386996f7f9aa517d486805471dc9f` |

## Reproduktion

Vom Repository-Stamm mit Python 3.12 oder neuer. Für den Lauf gelten die [Offline-Anleitung](OFFLINE.md) und `requirements-eval.txt`. Für die vollständige Testsuite die [zusätzlichen Anforderungen für die Selektortests](../configs/strongweight-requirements.txt) in einer eigenen Umgebung mit `python -m pip install -r configs/strongweight-requirements.txt` installieren und dort `python -m pytest -q` ausführen. Die Referenzläufe, die neue Ablage und der Vergleich brauchen denselben Softwarestand.

1. `SOURCE` auf die lokalen Eingabedaten und `BANK` auf einen eigenen Laufordner setzen. Für die festen Kandidaten den [Index aufbauen](strongweight_oof.md#aufbau-auf-dem-branch-von-61) oder die unveränderte Ablage verwenden. Das [Lesebeispiel](strongweight_oof.md#lesen) genügt für #39 und #40.
2. `LOOKUP_RUN` und `SELECTOR_RUN` auf die Full-Verzeichnisse mit `run.json` aus [#37](lookup.md#reproduktion) und [#35](selector.md#reproduktion) setzen. Die je Fold geprüften Modelle dieser beiden Kontrollen heißen `model.pt` neben `training.json`. Die Mischung selbst hat keine gelernten Checkpoints.
3. In der Umgebung der Referenzläufe ausführen. Die Konfiguration in Git enthält bereits die auf Train 0 gewählte Regel. Die erneute Berechnung der Auswahl muss dieselbe Entscheidung liefern.

```bash
set -eo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 CUDA_VISIBLE_DEVICES=""
manifest=a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615
test "$(cat "$BANK/dataset/manifest.sha256")" = "$manifest"
python -m research.strongweight_train --source "$SOURCE" --root "$BANK" --threads 2

strongweight_run() {
  local mode="$1" log="$BANK/strongweight/$1.log"
  python -m trustfill run --source "$SOURCE" --root "$BANK" --workers 1 --no-plots \
    --mode "$mode" --config configs/strongweight.json | tee "$log"
  strongweight_dir=$(sed -n "s/ $manifest\$//p" "$log")
  test -f "$strongweight_dir/run.json"
}

strongweight_run quick
quick="$strongweight_dir"
strongweight_run standard
standard="$strongweight_dir"
strongweight_run full
python -m research.strongweight_report --source "$SOURCE" --root "$BANK" \
  --quick "$quick" --standard "$standard" --full "$strongweight_dir" \
  --lookup "$LOOKUP_RUN" --selector "$SELECTOR_RUN"
```

Der [Auswahlbericht](../research/strongweight_train.py) schreibt das Raster, den Gewinner und die Rangdiagnose nach `$BANK/strongweight/selection.json`. Im Unterordner `results/` stehen die neun Einzelmetriken je Fall in `metrics-<Fold>.json`, die nachgerechnete Kalibrierung in `calibration-<Fold>.json` und die paarweisen Ergebnisse, Laufzeiten, Pfade und Fallprüfsummen in `summary.json`. Die Verzeichnisse `results/standard/` und `results/full/` enthalten die gepaarten Tabellen und die unveränderte Rangkonfiguration für die zwölf Methoden mit vollständiger Abdeckung. Die Fallprüfsumme ist SHA-256 über die sortierten IDs mit LF nach jeder ID. Vorhersagen, Streuungen, Prüfmatrizen und Auswahlberichte bleiben lokal.
