# Kaskaden für Rekonstruktion und Rückfälle · #62

**Bei Cutoff ersetzt die harmonische Fortsetzung auf 76,61 % der Prüfpixel den Median-Rückfall von PatchMatch.** Über alle 3.660 Fälle senkt diese Kaskade (C) die NRMSE gegenüber `axes` um **9,83 %** und den CRPS um **11,77 %**. Gegenüber `harmonic` allein ist C in jedem Fold bei beiden Fehlermaßen schlechter. Ohne STEM beträgt der Nachteil in Full 0,000281 NRMSE und 0,000144 CRPS. Bei den erprobten Stufen lohnt sich die zusätzliche Rechnung gegenüber der einfachen harmonischen Lösung nicht.

Bei STEM verbessert das Fourier-Gitter im Full-Vergleich die Ergebnisse gegenüber einem reinen Gaußtrend mit gleicher Restkorrektur. **Die harmonische Korrektur des Gittertrends selbst bringt in Full keinen Gewinn.** Die vorab festgelegte 50:50-Mischung aus Gittertrend und harmonischer Fortsetzung auf dem Originalbild ist in allen sechs STEM-Zellen bei der NRMSE besser als die serielle Variante A. Wegen der zwei Ursprungsframes bleibt dieser Vergleich explorativ.

[Adapter](../examples/cascade.py) · [Übergabe zwischen den Stufen](#übergabe-zwischen-den-stufen) · [Vertrag für später trainierte Stufen](#vertrag-für-später-trainierte-stufen) · [Reproduktion](#reproduktion)

## Auswahl und Vergleich

[Festlegung am 16.12.2026 um 22:13 Uhr in Wien](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/62#issuecomment-7785990666) · [Auswahl vor Quick um 22:31 Uhr](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/62#issuecomment-7786446815) · [Train-Skript](../research/cascade_train.py) · [Pfadprüfung](../research/cascade_report.py)

Die vier festen Paare kombinieren jeweils eine erste Stufe mit `harmonic`. B startet mit NLM, C mit PatchMatch. A verwendet einen Gittertrend, D einen Gaußtrend. Es gab keine Suche über Schwellen, Gewichte oder Masken. Gewählt wurde die kleinere ungerundete NRMSE auf Train von Fold 0, bei exaktem Gleichstand das zuerst genannte Paar. **C und A blieben für alle Vergleiche gesetzt.** Die 330 STEM-Fälle sind eine Teilmenge der 2.220 Fälle.

| Train 0 | Zellen | Fälle | NRMSE je Paar | Auswahl |
|---|---:|---:|---|---|
| Alle Kanäle | 30 | 2.220 | B 0,060570 · C 0,060296 | C · PatchMatch → harmonic |
| STEM | 6 | 330 | A 0,091698 · D 0,097508 | A · Gittertrend + harmonisches Residuum |

Zahlenpaare stehen für **NRMSE / normierten Gauß-CRPS**. Bei beiden Fehlermaßen sind kleinere Werte besser. Pro Fall zählen nur die zusätzlich verdeckten bekannten Werte H. Gemittelt wird zuerst über Wiederholungen eines Bildes je Maskenart, dann über Bilder derselben Kanal-Masken-Zelle, zuletzt gleich über die belegten Zellen. Full führt alle Bilder vor dem Mitteln zusammen. Die Zahl der Pixel ist eine Häufigkeit und kein Gewicht. Jeder Vergleich nutzt dieselben Fall-IDs und Seeds.

Die parallele Kontrolle mittelt die beiden [Einzelvorhersagen](equal.md) auf dem Originaleingang zu gleichen Teilen. Bei A und D ist die erste Einzelvorhersage der jeweilige Rohtrend in den Lücken. Das vollständige Fourier-Verfahren aus #9 ist eine zusätzliche Kontrolle. Jede Einzelmethode, Mischung und Kaskade erhält für die **fertige** Vorhersage eine eigene konstante relative Streuung je Kanal (`constant`). Für Validation auf Fold k stammt sie aus Calibration auf Fold (k+1) mod 5. Identische Teilflächen können dadurch verschiedene CRPS-Werte haben. Alle Solver, Masken, Splits und Metriken einschließlich der PSNR-Obergrenze von 100 dB bleiben unverändert.

### Aussagegrenzen

Quick ist ein Funktionstest. Standard ist Fold 0 (Rotation 1) und in Full enthalten. Die Basisergebnisse für Fold 0 und 1 sowie zusammengefasste Full-Ergebnisse waren bereits bekannt. Fold 1 liefert eine zusätzliche Kontrolle außerhalb von Train 0. Die Folds 2–4 enthalten Bilder der Parameter- und Paarwahl und sind nur beschreibend. Damit ist auch Full kein unabhängiger Test der Auswahlregel. Fold 0 ist bei STEM untypisch. Die 19 Kacheln stammen aus nur zwei Frames (15 + 4), die Einzelzuordnung fehlt. Aussagen über STEM bleiben explorativ. Weitere Abhängigkeiten zwischen AFM- und PFM-Aufnahmen sind möglich. Die ursprünglichen Lücken haben keine Referenzwerte.

## NLM und PatchMatch mit harmonischer Fortsetzung

B übernimmt nur Schätzungen mit positivem NLM-Gewicht, C nur solche mit mindestens einer gültigen PatchMatch-Stimme. Die zweite Stufe übernimmt den Rest. Der Vergleich umfasst alle fünf Kanäle. Q, S und F stehen für Quick, Standard und Full. Alle Zeiten sind Inferenzzeiten in Sekunden.

| Verfahren | Quick · 30 | Standard · 720 | Full · 3.660 | Inferenz Q / S / F (s) |
|---|---:|---:|---:|---:|
| B | 0,049772 / 0,033809 | 0,061468 / 0,039256 | 0,060779 / 0,038355 | 4,82 / 126,30 / 598,05 |
| C | 0,048820 / 0,033388 | 0,059667 / 0,038492 | 0,060246 / 0,038084 | 4,70 / 156,04 / 712,20 |
| NLM | 0,052644 / 0,035118 | 0,069539 / 0,045852 | 0,064021 / 0,041456 | 4,21 / 100,55 / 413,98 |
| PatchMatch | 0,050987 / 0,034108 | 0,065732 / 0,043145 | 0,062294 / 0,039975 | 4,01 / 115,78 / 453,07 |
| ½ NLM + ½ harmonic | 0,049244 / 0,033483 | 0,062234 / 0,040708 | 0,059842 / 0,038406 | 4,83 / 137,53 / 623,09 |
| ½ Patch + ½ harmonic | 0,049586 / 0,033554 | 0,061989 / 0,040241 | 0,060626 / 0,038514 | 5,27 / 151,89 / 711,82 |
| harmonic | 0,048625 / 0,033409 | 0,059568 / 0,038448 | 0,060021 / 0,037980 | 0,62 / 24,20 / 102,79 |
| patch_smooth | 0,050900 / 0,034354 | 0,066786 / 0,044577 | 0,062635 / 0,040655 | 1,13 / 28,46 / 132,77 |
| axes | 0,053956 / 0,035899 | 0,071539 / 0,047561 | 0,066813 / 0,043166 | 0,11 / 2,81 / 13,23 |

In **Full** liegt C in allen fünf Folds bei beiden Fehlermaßen hinter `harmonic`. Auf den 610 Cutoff-Fällen erreicht C 0,119279 / 0,069800, B 0,118766 / 0,069466 und `harmonic` 0,118481 / 0,069399. Die zweite Stufe hilft beiden Verfahren gegenüber ihrem bisherigen Rückfall. Sie bringt keinen Gesamtvorteil gegenüber der durchgängigen harmonischen Fortsetzung. Auch auf den 32.212.174 durch PatchMatch gestützten Prüfpixeln ist der Fehler von C etwas höher als der von `harmonic` auf denselben Stellen.

Gegenüber PatchMatch sinkt die NRMSE von C um 0,002048. **93,66 %** dieser Differenz entfallen auf die fünf Cutoff-Zellen. Gegenüber der 50:50-Mischung derselben Stufen beträgt der Vorsprung 0,000380 NRMSE und 0,000431 CRPS. Ohne Cutoff dreht sich der Vergleich der NRMSE um (C 0,048439, Mischung 0,048304). Die einfache Glättung `patch_smooth` liegt dort mit 0,048473 ebenfalls nahe an C.

Die **50:50-Mischung aus NLM und `harmonic`** erreicht die niedrigste Full-NRMSE der neun Verfahren. Gegenüber `harmonic` beträgt die Differenz −0,000179 NRMSE und +0,000426 CRPS. Ohne STEM ergibt die Mischung 0,052106 / 0,033358 gegenüber 0,052715 / 0,033574 für `harmonic`. Auf STEM-Cutoff ist sie deutlich schwächer (0,169318 / 0,108451 gegenüber 0,144423 / 0,087244). Das ist ein Befund zur vorab festgelegten Kontrolle. Die Auswahl wurde danach nicht geändert.

| Fold | Fälle | B | C | harmonic | patch_smooth | axes |
|---|---:|---:|---:|---:|---:|---:|
| 0 | 720 | 0,061468 / 0,039256 | 0,059667 / 0,038492 | 0,059568 / 0,038448 | 0,066786 / 0,044577 | 0,071539 / 0,047561 |
| 1 | 720 | 0,061346 / 0,038357 | 0,061216 / 0,038325 | 0,060851 / 0,038191 | 0,062341 / 0,039236 | 0,066604 / 0,041742 |
| 2 | 720 | 0,057844 / 0,036937 | 0,058075 / 0,037006 | 0,057926 / 0,036916 | 0,058252 / 0,037716 | 0,062139 / 0,040065 |
| 3 | 720 | 0,066237 / 0,040866 | 0,065541 / 0,040550 | 0,065361 / 0,040435 | 0,067707 / 0,042462 | 0,072279 / 0,045182 |
| 4 | 780 | 0,058374 / 0,037082 | 0,058042 / 0,036761 | 0,057751 / 0,036640 | 0,058911 / 0,039587 | 0,062456 / 0,041630 |

In **Standard** verbessert C die NRMSE gegenüber `axes` in 26 von 30 Zellen, gegenüber `harmonic` in zehn. Auf den 120 Cutoff-Fällen übernimmt die zweite Stufe 75,95 % der Prüfpixel. Ohne Cutoff übernimmt sie nur 0,88 %. Die fünf Cutoff-Zellen erklären 71,71 % des mittleren NRMSE-Gewinns gegenüber `axes`, STEM-Cutoff allein 65,21 %. Gegenüber PatchMatch allein entfallen 97,43 % des Gewinns auf diese eine Zelle. Der Anteil ist die Summe der Differenzen in den betreffenden Zellen, geteilt durch die Summe der Differenzen über alle 30 Zellen.

Auf STEM-Cutoff gewinnt C gegenüber `harmonic` um 0,001992 NRMSE und 0,001489 CRPS. Ohne STEM ist C um 0,000233 und 0,000112 schlechter. Ein Beispiel für eine Verschlechterung gegenüber `harmonic` ist `topography_0005` mit Lakes, Replikat `4`. Dort hat C eine NRMSE von 0,160873, `harmonic` 0,139152 und `axes` 0,172964.

In Full gewinnt C gegenüber `axes` in 28 von 30 Zellen bei der NRMSE, gegenüber `harmonic` in neun. Werden die 94 Herkunftsgruppen nacheinander einzeln aus den gespeicherten Resultaten entfernt und die 30 Zellen jeweils neu gemittelt, bleibt die Differenz C minus `harmonic` positiv. Sie reicht von +0,000191 bis +0,000250 NRMSE und +0,000086 bis +0,000121 CRPS. Das ist eine Sensitivitätsprüfung bei festgehaltenen Modellen und Kalibrierungen.

### Cutoff und STEM

Die Prozentwerte geben an, welcher Anteil aller Prüfpixel der jeweiligen Teilmenge von `harmonic` übernommen wurde, zuerst für B, dann für C.

| Lauf · Bereich | Fälle | Anteil von harmonic in B / C | B | C | harmonic | axes |
|---|---:|---:|---:|---:|---:|---:|
| Standard · Alle | 720 | 25,09 % / 18,94 % | 0,061468 / 0,039256 | 0,059667 / 0,038492 | 0,059568 / 0,038448 | 0,071539 / 0,047561 |
| Standard · Ohne STEM | 600 | 24,62 % / 18,73 % | 0,061565 / 0,038171 | 0,059411 / 0,037062 | 0,059178 / 0,036950 | 0,063318 / 0,039632 |
| Standard · Ohne Cutoff | 600 | 3,92 % / 0,88 % | 0,047740 / 0,031703 | 0,045629 / 0,030790 | 0,045535 / 0,030742 | 0,049659 / 0,033431 |
| Standard · Cutoff | 120 | 91,95 % / 75,95 % | 0,130107 / 0,077017 | 0,129856 / 0,076998 | 0,129732 / 0,076978 | 0,180939 / 0,118212 |
| Standard · STEM-Cutoff | 20 | 92,39 % / 77,02 % | 0,177096 / 0,108363 | 0,175206 / 0,106670 | 0,177198 / 0,108159 | 0,407477 / 0,301285 |
| Full · Alle | 3.660 | 25,58 % / 19,13 % | 0,060779 / 0,038355 | 0,060246 / 0,038084 | 0,060021 / 0,037980 | 0,066813 / 0,043166 |
| Full · Ohne STEM | 3.090 | 25,64 % / 19,10 % | 0,054363 / 0,034461 | 0,052996 / 0,033718 | 0,052715 / 0,033574 | 0,056866 / 0,036178 |
| Full · Ohne Cutoff | 3.050 | 4,37 % / 0,87 % | 0,049182 / 0,032133 | 0,048439 / 0,031740 | 0,048329 / 0,031696 | 0,052334 / 0,034753 |
| Full · Cutoff | 610 | 92,33 % / 76,61 % | 0,118766 / 0,069466 | 0,119279 / 0,069800 | 0,118481 / 0,069399 | 0,139209 / 0,085230 |
| Full · STEM-Cutoff | 95 | 92,67 % / 76,51 % | 0,144113 / 0,087202 | 0,146052 / 0,087733 | 0,144423 / 0,087244 | 0,208532 / 0,143403 |

Bei C kehrt sich der Vorteil gegenüber `harmonic` auf STEM-Cutoff in Fold 1 um (+0,007605 NRMSE). In Full beträgt die Differenz dort +0,001629. B hat auf dieser Zelle in allen fünf Folds eine leicht niedrigere NRMSE als `harmonic`. Über alle Cutoff-Zellen liegt B in jedem Fold höher.

<details>
<summary>Einzelstufen, Mischungen und Teilmengen je Fold</summary>

| Fold | NLM | PatchMatch | ½ NLM + ½ harmonic | ½ Patch + ½ harmonic |
|---|---:|---:|---:|---:|
| 0 | 0,069539 / 0,045852 | 0,065732 / 0,043145 | 0,062234 / 0,040708 | 0,061989 / 0,040241 |
| 1 | 0,063460 / 0,039803 | 0,062215 / 0,038848 | 0,059990 / 0,037695 | 0,060940 / 0,038057 |
| 2 | 0,058753 / 0,038182 | 0,058115 / 0,037338 | 0,056195 / 0,036334 | 0,057519 / 0,036716 |
| 3 | 0,069178 / 0,043277 | 0,067385 / 0,041834 | 0,064998 / 0,040624 | 0,065905 / 0,040790 |
| 4 | 0,060026 / 0,040474 | 0,058875 / 0,039066 | 0,056866 / 0,037183 | 0,057883 / 0,037318 |

| Cutoff · Fold | Fälle | B | NLM | ½ NLM + ½ harmonic | C | PatchMatch | ½ Patch + ½ harmonic | harmonic |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 120 | 0,130107 / 0,077017 | 0,174419 / 0,112016 | 0,148143 / 0,091501 | 0,129856 / 0,076998 | 0,165430 / 0,103292 | 0,144318 / 0,087881 | 0,129732 / 0,076978 |
| 1 | 120 | 0,118635 / 0,070094 | 0,127854 / 0,076682 | 0,119873 / 0,071231 | 0,120329 / 0,070821 | 0,125426 / 0,074681 | 0,119300 / 0,070623 | 0,118233 / 0,069922 |
| 2 | 120 | 0,113199 / 0,064934 | 0,116027 / 0,065512 | 0,111549 / 0,063409 | 0,113652 / 0,065249 | 0,113308 / 0,063779 | 0,110828 / 0,062927 | 0,113096 / 0,064946 |
| 3 | 120 | 0,131588 / 0,078326 | 0,146430 / 0,088883 | 0,136620 / 0,082129 | 0,131875 / 0,078807 | 0,142303 / 0,085056 | 0,134929 / 0,080502 | 0,131463 / 0,078396 |
| 4 | 130 | 0,102123 / 0,058195 | 0,109123 / 0,063394 | 0,102920 / 0,059016 | 0,102408 / 0,058346 | 0,106523 / 0,061440 | 0,102277 / 0,058466 | 0,101725 / 0,058024 |
| Full | 610 | 0,118766 / 0,069466 | 0,135033 / 0,081580 | 0,123764 / 0,073456 | 0,119279 / 0,069800 | 0,130789 / 0,077834 | 0,122236 / 0,072035 | 0,118481 / 0,069399 |

Je Teilmenge sind Fallzahl und Differenz zur harmonischen Fortsetzung angegeben. Negative Differenzen bedeuten niedrigere Fehler der Kaskade. Die Differenzen beruhen auf ungerundeten Werten.

| Fold · B − harmonic | Ohne STEM | Ohne Cutoff | Cutoff | STEM-Cutoff |
|---|---:|---:|---:|---:|
| 0 | 600 · +0,002386 / +0,001221 | 600 · +0,002205 / +0,000962 | 120 · +0,000375 / +0,000039 | 20 · −0,000102 / +0,000204 |
| 1 | 600 · +0,002158 / +0,001003 | 600 · +0,000512 / +0,000165 | 120 · +0,000403 / +0,000172 | 20 · −0,000400 / −0,000132 |
| 2 | 630 · +0,000798 / +0,000539 | 600 · −0,000119 / +0,000026 | 120 · +0,000103 / −0,000011 | 15 · −0,000305 / −0,000171 |
| 3 | 600 · +0,001581 / +0,000837 | 600 · +0,001026 / +0,000531 | 120 · +0,000125 / −0,000071 | 20 · −0,000365 / +0,000081 |
| 4 | 660 · +0,001392 / +0,000846 | 650 · +0,000668 / +0,000497 | 130 · +0,000398 / +0,000171 | 20 · −0,000379 / −0,000226 |

| Fold · C − harmonic | Ohne STEM | Ohne Cutoff | Cutoff | STEM-Cutoff |
|---|---:|---:|---:|---:|
| 0 | 600 · +0,000233 / +0,000112 | 600 · +0,000094 / +0,000049 | 120 · +0,000124 / +0,000019 | 20 · −0,001992 / −0,001489 |
| 1 | 600 · +0,000295 / +0,000148 | 600 · +0,000018 / −0,000019 | 120 · +0,002097 / +0,000899 | 20 · +0,007605 / +0,002806 |
| 2 | 630 · +0,000325 / +0,000169 | 600 · +0,000067 / +0,000047 | 120 · +0,000556 / +0,000304 | 15 · −0,000250 / −0,000147 |
| 3 | 600 · +0,000198 / +0,000128 | 600 · +0,000134 / +0,000057 | 120 · +0,000412 / +0,000411 | 20 · +0,001191 / +0,000629 |
| 4 | 660 · +0,000341 / +0,000155 | 650 · +0,000213 / +0,000081 | 130 · +0,000683 / +0,000322 | 20 · +0,001119 / +0,000486 |

</details>

### Wo ersetzt die zweite Stufe einen Rückfall?

Die Fallgruppen „nur erste Stufe“, „beide Stufen“ und „nur harmonic“ teilen die Fälle nach der Zuständigkeit auf H. Ob der zweite Aufruf überhaupt nötig war, entscheidet dagegen die vollständige Eingabemaske einschließlich der ursprünglichen Lücken. Ein Aufruf kann ausschließlich diese Lücken füllen. Die Pixelzeilen teilen H in gestützte und ersetzte Pixel. Die letzten vier Zeilen pro Kaskade zerlegen die ersetzten Pixel nach dem bisherigen Rückfall der ersten Stufe. Die Fallzahlen verschiedener Pixelpfade können sich überschneiden. Jede Zahl bezieht sich auf dieselben H-Pixel wie ihre Vergleichswerte in der Zeile. S steht für Standard und F für Full.

In Full ersetzt B bei allen 610 Cutoff-Fällen mindestens einen Medianwert auf H. Bei C sind es 606 von 610. Auf diesen **ersetzten** Pixeln stimmt die NRMSE zwangsläufig mit `harmonic` überein. Bei B mit nur einer verfügbaren Achse war der vorherige Rückfall bei der NRMSE besser (0,057594 statt 0,058736). C hat auf H keinen Fall ganz ohne PatchMatch-Stützung. Der Test für diesen Sonderfall verwendet deshalb eine künstliche Maske. Beide Kaskaden kamen bei allen Aufrufen der zweiten Stufe ohne Solver-Rückfall aus.

<details>
<summary>Alle Support-Pfade mit Fallzahlen, Pixelzahlen und gepaarten Fehlern</summary>

| Pfad | Fälle S / F | Standard Kaskade | Standard axes | Full Pixel | Full Kaskade | Full axes | Full harmonic |
|---|---:|---:|---:|---:|---:|---:|---:|
| B · nur erste Stufe | 322 / 1.598 | 0,037292 / 0,027125 | 0,040346 / 0,029011 | 12.475.726 | 0,043959 / 0,029865 | 0,047692 / 0,032535 | 0,044205 / 0,029775 |
| B · beide Stufen | 396 / 2.048 | 0,069301 / 0,043169 | 0,081736 / 0,053164 | 27.215.925 | 0,062320 / 0,038619 | 0,068273 / 0,043177 | 0,061354 / 0,038158 |
| B · nur harmonic | 2 / 14 | 0,180547 / 0,107233 | 0,343660 / 0,271712 | 142.336 | 0,120329 / 0,067041 | 0,164712 / 0,107408 | 0,120329 / 0,067121 |
| B · kein zweiter Aufruf | 141 / 832 | 0,042443 / 0,029981 | 0,047192 / 0,032429 | 6.682.516 | 0,046533 / 0,031632 | 0,051910 / 0,035204 | 0,047617 / 0,031912 |
| B · zweiter Aufruf | 579 / 2.828 | 0,060960 / 0,038953 | 0,070867 / 0,047186 | 33.151.471 | 0,060156 / 0,037857 | 0,066086 / 0,042499 | 0,059221 / 0,037413 |
| B · gestützte Pixel | 718 / 3.646 | 0,050372 / 0,032571 | 0,066266 / 0,043892 | 29.642.990 | 0,051208 / 0,032868 | 0,063457 / 0,041248 | 0,050047 / 0,032207 |
| B · ersetzte Rückfälle | 398 / 2.062 | 0,080014 / 0,052216 | 0,102625 / 0,069736 | 10.190.997 | 0,078422 / 0,051742 | 0,086981 / 0,057154 | 0,078422 / 0,051786 |
| B · beide Achsen | 151 / 802 | 0,074018 / 0,051354 | 0,094180 / 0,067939 | 488.220 | 0,072291 / 0,051485 | 0,079374 / 0,054462 | 0,072291 / 0,051585 |
| B · eine Achse | 127 / 658 | 0,051231 / 0,033501 | 0,053961 / 0,035967 | 833.556 | 0,058736 / 0,037887 | 0,057594 / 0,039266 | 0,058736 / 0,037843 |
| B · Median ohne Achse | 5 / 30 | 0,087093 / 0,062372 | 0,253260 / 0,196072 | 241 | 0,058868 / 0,041553 | 0,138391 / 0,100538 | 0,058868 / 0,041434 |
| B · Median bei Cutoff | 120 / 610 | 0,134014 / 0,080313 | 0,181587 / 0,119012 | 8.868.980 | 0,121953 / 0,072133 | 0,139501 / 0,085586 | 0,121953 / 0,072212 |
| C · nur erste Stufe | 166 / 906 | 0,050222 / 0,033068 | 0,054121 / 0,035560 | 3.054.699 | 0,059209 / 0,036924 | 0,061584 / 0,038964 | 0,058171 / 0,036226 |
| C · beide Stufen | 554 / 2.754 | 0,057693 / 0,037484 | 0,069517 / 0,046500 | 36.779.288 | 0,058088 / 0,037119 | 0,064490 / 0,042061 | 0,057787 / 0,036994 |
| C · kein zweiter Aufruf | 65 / 449 | 0,060998 / 0,038188 | 0,065297 / 0,040978 | 1.531.810 | 0,059151 / 0,036171 | 0,062812 / 0,039177 | 0,059117 / 0,036129 |
| C · zweiter Aufruf | 655 / 3.211 | 0,058339 / 0,037748 | 0,070401 / 0,046896 | 38.302.177 | 0,058561 / 0,037278 | 0,065060 / 0,042312 | 0,058292 / 0,037154 |
| C · gestützte Pixel | 720 / 3.660 | 0,054402 / 0,035180 | 0,068242 / 0,044832 | 32.212.174 | 0,056233 / 0,035601 | 0,065386 / 0,042179 | 0,055883 / 0,035357 |
| C · ersetzte Rückfälle | 554 / 2.754 | 0,062198 / 0,041826 | 0,078934 / 0,053499 | 7.621.813 | 0,059931 / 0,040498 | 0,069155 / 0,046681 | 0,059931 / 0,040492 |
| C · beide Achsen | 250 / 1.220 | 0,046409 / 0,033921 | 0,048164 / 0,035670 | 36.125 | 0,047004 / 0,035051 | 0,051730 / 0,038491 | 0,047004 / 0,035046 |
| C · eine Achse | 195 / 1.004 | 0,042468 / 0,030184 | 0,047453 / 0,033474 | 225.237 | 0,042347 / 0,030102 | 0,045351 / 0,033040 | 0,042347 / 0,030077 |
| C · Median ohne Achse | 30 / 199 | 0,031929 / 0,028122 | 0,200124 / 0,160160 | 930 | 0,034367 / 0,030072 | 0,154028 / 0,116060 | 0,034367 / 0,030058 |
| C · Median bei Cutoff | 120 / 606 | 0,137094 / 0,083704 | 0,184165 / 0,122891 | 7.359.521 | 0,124352 / 0,074495 | 0,140316 / 0,087134 | 0,124352 / 0,074527 |

</details>

### Wie groß ist der Fehler an den Übergängen?

Für jedes horizontale oder vertikale Nachbarpaar auf H, bei dem die Zuständigkeit wechselt, vergleicht der Bericht die gerichtete Differenz der Vorhersagen mit der gerichteten Differenz der Messungen. Er mittelt den Betrag des Fehlers pro Fall und teilt durch die Prüfspannweite. Anschließend gilt die gleiche Bild- und Zellmittelung wie oben. Die Tabelle zeigt diesen **normierten Sprungfehler** auf exakt denselben Kanten pro Zeile. B und C erzeugen verschiedene Kantenmengen. Direkte Vergleiche zwischen ihren Zeilen würden unterschiedliche Stellen bewerten.

Auf den 440.390 Wechselkanten von C sinkt der Fehler gegenüber PatchMatch von 0,051558 auf 0,038828. `harmonic` liegt auf denselben Kanten bei 0,031585. B und C reduzieren die Sprungfehler ihrer ersten Stufe. Die durchgängige harmonische Fortsetzung hat auf beiden Kantenmengen den kleineren Fehler.

| Übergang in Full | Fälle | Kanten | Kaskade | Erste Stufe | 50:50 | harmonic | axes |
|---|---:|---:|---:|---:|---:|---:|---:|
| B · alle | 1.999 | 597.525 | 0,068907 | 0,077973 | 0,052335 | 0,037772 | 0,043204 |
| B · ohne STEM | 1.686 | 518.563 | 0,064646 | 0,071814 | 0,043652 | 0,026956 | 0,032327 |
| B · Cutoff | 570 | 123.598 | 0,066515 | 0,118465 | 0,070755 | 0,037496 | 0,037892 |
| B · ohne Cutoff | 1.429 | 473.927 | 0,069386 | 0,069874 | 0,048651 | 0,037827 | 0,044266 |
| B · STEM-Cutoff | 86 | 18.285 | 0,089325 | 0,157435 | 0,108048 | 0,074936 | 0,075087 |
| C · alle | 2.730 | 440.390 | 0,038828 | 0,051558 | 0,039186 | 0,031585 | 0,035774 |
| C · ohne STEM | 2.398 | 371.856 | 0,029009 | 0,039394 | 0,027920 | 0,021079 | 0,024227 |
| C · Cutoff | 606 | 164.523 | 0,058707 | 0,093831 | 0,060789 | 0,036938 | 0,037036 |
| C · ohne Cutoff | 2.124 | 275.867 | 0,034853 | 0,043104 | 0,034866 | 0,030515 | 0,035521 |
| C · STEM-Cutoff | 95 | 22.638 | 0,089238 | 0,160807 | 0,114113 | 0,077808 | 0,077817 |

## Gittertrend und Gaußtrend mit harmonischer Restkorrektur

A probiert das Gitter, D verwendet stets den Gaußtrend. Beide ergänzen den Trend durch eine harmonische Fortsetzung der **Messresiduen**. Der Vergleich umfasst nur die sechs STEM-Zellen. Der Gittertrend als Einzelstufe und in der 50:50-Mischung nutzt dieselbe Regel zur Ablehnung des Gitters wie A.

| Verfahren | Quick · 6 | Standard · 120 | Full · 570 | Inferenz Q / S / F (s) |
|---|---:|---:|---:|---:|
| A | 0,065932 / 0,044007 | 0,073262 / 0,052975 | 0,089914 / 0,057279 | 0,42 / 10,13 / 44,08 |
| D | 0,068209 / 0,045253 | 0,072861 / 0,053000 | 0,094208 / 0,059604 | 0,26 / 7,26 / 31,63 |
| Gittertrend | 0,070843 / 0,047021 | 0,075255 / 0,054452 | 0,089135 / 0,057182 | 0,32 / 5,73 / 24,85 |
| Gaußtrend | 0,066813 / 0,045218 | 0,071675 / 0,052315 | 0,091740 / 0,058307 | 0,14 / 2,68 / 12,89 |
| ½ Gitter + ½ harmonic | 0,066058 / 0,044885 | 0,067334 / 0,048465 | 0,086978 / 0,055004 | 0,41 / 10,06 / 43,80 |
| ½ Gauß + ½ harmonic | 0,064168 / 0,044224 | 0,065648 / 0,047754 | 0,089718 / 0,056441 | 0,26 / 7,28 / 32,06 |
| Fourier (#9) | 0,070674 / 0,046883 | 0,075035 / 0,054120 | 0,088119 / 0,056677 | 0,32 / 5,66 / 25,76 |
| harmonic | 0,062163 / 0,043664 | 0,061127 / 0,044440 | 0,089245 / 0,055603 | 0,12 / 4,77 / 19,09 |
| patch_smooth | 0,071203 / 0,044973 | 0,095961 / 0,073351 | 0,098667 / 0,066262 | 0,22 / 4,69 / 22,18 |
| axes | 0,076194 / 0,047244 | 0,104425 / 0,079280 | 0,106601 / 0,071116 | 0,02 / 0,46 / 2,11 |

Gegenüber dem Gaußtrend mit derselben Korrektur (D) verbessert A in **Full** die NRMSE um 0,004294 und den CRPS um 0,002325. Gegenüber dem Gittertrend **ohne** zweite Stufe steigen die Fehler um 0,000779 und 0,000097. Nur bei Cutoff sinkt die NRMSE gegenüber dem Rohtrend. In den übrigen fünf Zellen erreicht A zusammen 0,076358 / 0,048962, der Trend 0,074484 / 0,048158 und das vollständige Fourier-Verfahren 0,073335 / 0,047613.

Die Gegenprobe in Fold 1 zeigt den Einfluss der Bildauswahl. A schlägt `harmonic` dort knapp, bleibt jedoch hinter dem vollständigen Fourier-Verfahren und der 50:50-Kontrolle. Auf allen 570 Fällen beträgt der Abstand A minus `harmonic` +0,000669 NRMSE und +0,001677 CRPS. Beim Weglassen je einer Kachel wechselt die NRMSE-Differenz das Vorzeichen (−0,000293 bis +0,001171). Die Kacheln sind keine unabhängigen Herkunftsgruppen.

| Fold | Fälle | A | D | Fourier (#9) | harmonic | axes |
|---|---:|---:|---:|---:|---:|---:|
| 0 | 120 | 0,073262 / 0,052975 | 0,072861 / 0,053000 | 0,075035 / 0,054120 | 0,061127 / 0,044440 | 0,104425 / 0,079280 |
| 1 | 120 | 0,101660 / 0,059413 | 0,106480 / 0,062325 | 0,098860 / 0,057615 | 0,102151 / 0,059640 | 0,111783 / 0,065968 |
| 2 | 90 | 0,098400 / 0,058814 | 0,103094 / 0,061615 | 0,094658 / 0,056873 | 0,100673 / 0,060508 | 0,109702 / 0,067284 |
| 3 | 120 | 0,092907 / 0,056999 | 0,098781 / 0,060456 | 0,090972 / 0,055828 | 0,095975 / 0,058649 | 0,110948 / 0,070390 |
| 4 | 120 | 0,085462 / 0,058580 | 0,092046 / 0,061126 | 0,082707 / 0,059000 | 0,089155 / 0,056002 | 0,096924 / 0,071700 |

In **Standard** verwendet A das Gitter in nur 9 von 120 Fällen, alle mit Cutoff. In den restlichen 111 Fällen lehnt die Peaksuche das Gitter wegen schwacher Peaks ab. Die rekonstruierten Mittelwerte stimmen dann pixelgenau mit D überein. A senkt in Standard zwar den mittleren Fehler gegenüber dem Rohtrend und dem vollständigen Fourier-Adapter, verliert aber in allen sechs Zellen gegen `harmonic` und die 50:50-Mischung des eigenen Trends mit `harmonic`.

<details>
<summary>STEM-Einzelstufen, Mischungen und Cutoff je Fold</summary>

| Fold | Gittertrend | Gaußtrend | ½ Gitter + ½ harmonic | ½ Gauß + ½ harmonic | patch_smooth |
|---|---:|---:|---:|---:|---:|
| 0 | 0,075255 / 0,054452 | 0,071675 / 0,052315 | 0,067334 / 0,048465 | 0,065648 / 0,047754 | 0,095961 / 0,073351 |
| 1 | 0,099591 / 0,057910 | 0,103174 / 0,060308 | 0,098417 / 0,057323 | 0,101779 / 0,059425 | 0,103909 / 0,061119 |
| 2 | 0,094665 / 0,056974 | 0,099689 / 0,059834 | 0,095689 / 0,057562 | 0,099467 / 0,059785 | 0,101328 / 0,062608 |
| 3 | 0,092908 / 0,056861 | 0,096852 / 0,059305 | 0,091685 / 0,056144 | 0,095735 / 0,058594 | 0,103102 / 0,065381 |
| 4 | 0,084637 / 0,059662 | 0,089299 / 0,060155 | 0,083941 / 0,056164 | 0,088401 / 0,057482 | 0,089701 / 0,067939 |

| STEM | Fälle | A | D | Gittertrend | Fourier (#9) | harmonic | axes |
|---|---:|---:|---:|---:|---:|---:|---:|
| Ohne Cutoff · Fold 0 | 100 | 0,039837 / 0,032156 | 0,039837 / 0,033127 | 0,038293 / 0,031406 | 0,038293 / 0,031299 | 0,037912 / 0,031696 | 0,043814 / 0,034879 |
| Ohne Cutoff · Fold 1 | 100 | 0,095254 / 0,055586 | 0,100504 / 0,058803 | 0,092406 / 0,053476 | 0,091528 / 0,053122 | 0,096812 / 0,056804 | 0,105266 / 0,061961 |
| Ohne Cutoff · Fold 2 | 75 | 0,091287 / 0,055268 | 0,096183 / 0,058234 | 0,086813 / 0,053056 | 0,086805 / 0,052936 | 0,092641 / 0,056327 | 0,101891 / 0,063934 |
| Ohne Cutoff · Fold 3 | 100 | 0,076869 / 0,045900 | 0,083278 / 0,049828 | 0,076747 / 0,045566 | 0,074451 / 0,044298 | 0,080985 / 0,048511 | 0,089306 / 0,053257 |
| Ohne Cutoff · Fold 4 | 100 | 0,082274 / 0,057475 | 0,088741 / 0,059920 | 0,081242 / 0,058510 | 0,078964 / 0,057742 | 0,086303 / 0,054795 | 0,094718 / 0,071082 |
| Ohne Cutoff · Full | 475 | 0,076358 / 0,048962 | 0,080947 / 0,051653 | 0,074484 / 0,048158 | 0,073335 / 0,047613 | 0,078209 / 0,049274 | 0,086215 / 0,056659 |
| Cutoff · Fold 0 | 20 | 0,240387 / 0,157066 | 0,237980 / 0,152366 | 0,260068 / 0,169679 | 0,258746 / 0,168228 | 0,177198 / 0,108159 | 0,407477 / 0,301285 |
| Cutoff · Fold 1 | 20 | 0,133691 / 0,078548 | 0,136357 / 0,079937 | 0,135519 / 0,080078 | 0,135520 / 0,080079 | 0,128846 / 0,073817 | 0,144370 / 0,086008 |
| Cutoff · Fold 2 | 15 | 0,133962 / 0,076543 | 0,137650 / 0,078516 | 0,133923 / 0,076562 | 0,133925 / 0,076557 | 0,140832 / 0,081411 | 0,148754 / 0,084033 |
| Cutoff · Fold 3 | 20 | 0,173094 / 0,112494 | 0,176293 / 0,113599 | 0,173711 / 0,113335 | 0,173577 / 0,113479 | 0,170926 / 0,109340 | 0,219161 / 0,156054 |
| Cutoff · Fold 4 | 20 | 0,101405 / 0,064105 | 0,108571 / 0,067154 | 0,101615 / 0,065424 | 0,101421 / 0,065289 | 0,103414 / 0,062038 | 0,107954 / 0,074791 |
| Cutoff · Full | 95 | 0,157695 / 0,098868 | 0,160513 / 0,099356 | 0,162391 / 0,102303 | 0,162044 / 0,101999 | 0,144423 / 0,087244 | 0,208532 / 0,143403 |

</details>

### Wie oft trägt das Gitter?

Auf 339 von 570 Fällen nutzt A das Gitter. Auf genau diesen Fällen sinkt die NRMSE gegenüber D von 0,118223 auf 0,111087. Das vollständige Fourier-Verfahren liegt dort bei 0,108475. Bei 195 Fällen sind die Peaks zu schwach (`weak_peaks`), bei 36 liegen die Richtungen auf einer Geraden (`collinear`). A verwendet in diesen 231 Fällen den Gaußtrend aus D. Für `sparse` und `sampling_alias` gibt es keine Fälle. D folgt immer dem Gaußpfad. Bei A und D konvergiert der Solver der zweiten Stufe in allen Fällen. Die Werte für diese durchgängigen Pfade entsprechen den Gesamtzeilen oben.

| Lauf und Pfad | Fälle | Pixel auf H | A | D | Fourier (#9) | harmonic | axes |
|---|---:|---:|---:|---:|---:|---:|---:|
| Standard · lattice | 9 | 168.653 | 0,338199 / 0,252746 | 0,331979 / 0,240271 | 0,372602 / 0,276084 | 0,258259 / 0,178802 | 0,388095 / 0,289256 |
| Standard · weak_peaks | 111 | 1.009.680 | 0,067482 / 0,047775 | 0,067482 / 0,048486 | 0,066296 / 0,047202 | 0,054154 / 0,039100 | 0,115271 / 0,090825 |
| Full · lattice | 339 | 3.632.847 | 0,111087 / 0,067325 | 0,118223 / 0,070579 | 0,108475 / 0,066465 | 0,112927 / 0,066059 | 0,126242 / 0,077751 |
| Full · weak_peaks | 195 | 2.093.049 | 0,071360 / 0,051672 | 0,071360 / 0,052284 | 0,070951 / 0,051848 | 0,063279 / 0,045885 | 0,096477 / 0,076836 |
| Full · collinear | 36 | 364.041 | 0,050516 / 0,036715 | 0,050516 / 0,037546 | 0,051097 / 0,036599 | 0,042335 / 0,033733 | 0,071436 / 0,053698 |

## Übergabe zwischen den Stufen

[`build(config)`](../examples/cascade.py) erzeugt **einen** Rekonstruktor. Die Reihenfolge in `stages` ist verbindlich. Zulässig sind die vier Paare in der Tabelle. Weitere Verschachtelung, trainierte Methoden und freie Importpfade sind ausgeschlossen. Die beiden Konfigurationen [für alle Kanäle](../configs/cascade.json) und [für STEM](../configs/cascade_stem.json) führen daneben die Einzelstufen und die [50:50-Kontrollen](../examples/equal.py) aus.

| Kürzel | `kind` | `stages` | Prüffrage |
|---|---|---|---|
| A | `residual` | `["lattice", "harmonic"]` | Verbessert die harmonische Restkorrektur den Gittertrend auf STEM? |
| B | `support` | `["nlm", "harmonic"]` | Hilft eine harmonische Fortsetzung dort, wo NLM keine Quelle findet? |
| C | `support` | `["patch", "harmonic"]` | Was ändert sich außerhalb der PatchMatch-Stützfläche? |
| D | `residual` | `["gaussian", "harmonic"]` | Was bleibt von A übrig, wenn immer der Gaußtrend verwendet wird? |

Ein Aufruf mit einem vorhandenen `trustfill.api.Input` namens `x` sieht so aus.

```python
from examples.cascade import build

predict = build({"kind": "support", "stages": ["patch", "harmonic"]})
prediction = predict(x)
```

Jede Stufe erhält ein schreibgeschütztes Bild mit NaN auf der unveränderten Gesamtmaske, ihren eigenen Parametersatz, Kanal, Maskenart und denselben Fallseed. Lokal besteht die Gesamtmaske aus ursprünglichen Lücken M und zusätzlich verborgenen Messungen H. Nur die Auswertung kennt H separat. Die Übergabe erfolgt im Speicher. Erst die fertige Kette gibt eine `Prediction` mit exakt eingesetzten Messwerten zurück. Der Runner prüft das Ergebnis in Float32 und kalibriert die gesamte Kette. Die Streuungen der Einzelverfahren gehen dabei nicht in die Kette ein.

### Trend und Residuum

[Fourier](fourier.md) stellt in `predict` die Messwerte wieder her. Auch [`checked_prediction`](../trustfill/adapters.py) ersetzt dort alle Schätzungen und rundet auf Float32. Ein solcher Trend ergäbe künstlich verschwindende Messresiduen. A ruft deshalb direkt die Peaksuche und den Gitterfit von #9 auf (maximal zwölf Peaks, Phasen-σ vier Zeilen). Die zusätzliche Glättung des Gitterresiduums im vollständigen Fourier-Adapter entfällt hier. Bei abgelehnter Peaksuche verwendet A wie D die normierte Mehrskalen-Glättung von #9 mit σ 24, 8, 3 und 1,3 Pixel. D hält die zweite Stufe fest und isoliert damit den Beitrag der Gitterwahl.

Die erste Stufe standardisiert anhand von Mittelwert und Standardabweichung der sichtbaren Messungen. Vor der Subtraktion rechnet sie den Rohtrend T in die ursprünglichen Einheiten zurück. Stufe zwei sieht an Messpunkten den vorzeichenbehafteten Fehler `x − T`, sonst NaN. Die Lösung in den Lücken ist `T + harmonic(x − T)`. Subtraktion und Addition erfolgen in Float64. Der Adapter begrenzt weder den Trend noch die Summe auf die sichtbare Spannweite. Auch eine tatsächliche Überschreitung bleibt damit messbar. Interpolierende Erststufen wie `axes` und `harmonic` scheitern schon beim Bau. Ist das Messresiduum überall exakt null, etwa auf einem konstanten Eingang, bricht der Aufruf mit einer klaren Fehlermeldung ab. Das Prinzip einer getrennten Trend- und Restschätzung ist auch aus der [Regressionskriging-Literatur](https://research.wur.nl/en/publications/about-regression-kriging-from-equations-to-case-studies/) bekannt. Hier löst die zweite Stufe die diskrete Laplace-Gleichung.

### Übernahme gestützter Pixel

B verwendet [NLM](nlm.md) genau dort, wo die Gewichtssumme positiv ist. C verwendet das geglättete [PatchMatch-Ergebnis](patch.md) genau an Lücken mit gültiger Stimme. B nutzt [die NLM-Parameter](../configs/nlm.json) mit 13×13-Patches, mindestens acht gemeinsamen Pixeln, Radien 4 und 48 sowie 36 Zusatzverschiebungen. C nutzt [PatchMatch](../configs/patch.json) mit Radius 10, Schritt 4, drei Iterationen und 96 Glättungsschritten.

NLM kodiert seine Rückfälle auf dem ganzen Bild, PatchMatch nur in der Reihenfolge der maskierten Pixel. Der Adapter nutzt für PatchMatch den [vorhandenen Decoder](../research/patch_report.py). Für NLM braucht der bisherige Bericht die nur zur Auswertung verfügbare Prüfmaske. Der Adapter dekodiert deshalb die NLM-Maske unabhängig davon und prüft bei beiden Verfahren Länge und Zähler der [gepackten Bits](https://numpy.org/doc/stable/reference/generated/numpy.unpackbits.html). Gleiche Zahlen beweisen keinen Rückfall.

Die zweite Stufe erhält das ursprüngliche maskierte Bild. Ihre Randbedingungen bestehen ausschließlich aus Messungen. Sie löst für die vollständige Lücke, aber nur auf der ungestützten Teilfläche wird ihre Lösung eingesetzt. Bei vollständiger Stützung entfällt der Aufruf. Ohne Stützung liefert sie die ganze Lücke. An der Grenze gibt es keine nachträgliche Glättung.

### Metadaten und Solver-Rückfälle

[Harmonic](../examples/harmonic.py) behält die Regel von [PR #58](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/58) bei. Solverfehler, nicht endliche Werte oder ein standardisiertes Residuum über 10⁻⁶ führen zu `axes` auf dem jeweiligen Stufeneingang, bei A und D also auf den Residuen. `metadata.stages` erfasst je Stufe Name, Sekunden, Rückfallgrund, Pixelzahl und Anteil an M ∪ H. Bei B und C addieren sich die beiden Anteile für nicht leere Masken zu eins. Bei A und D tragen beide Stufen zu jedem fehlenden Pixel bei. Die getrennte [Pfadanalyse](../research/cascade_report.py) kontrolliert die tatsächlichen Entscheidungen gegen die Einzelvorhersagen. Sie wertet nur die Schnittmenge mit H aus.

## Vertrag für später trainierte Stufen

Dieser Abschnitt spezifiziert die Übergabe für [weitere Kaskaden](../research/Vault/Pipelines.md). Keine der vier hier gemessenen Varianten trainiert ein Modell.

1. Im äußeren Fold k bleiben die Gruppen der Validation k und der Calibration (k+1) mod 5 von allen Anpassungen ausgeschlossen. Auch Normalisierung über mehrere Bilder, Parameterauswahl und Early Stopping gehören vollständig in das äußere Train.
2. Train nach Herkunftsgruppen intern aufteilen. Für jede Gruppe die Parameter der ersten Stufe ohne diese Gruppe auswählen und anpassen und die Schätzung für jede konkrete maskierte Eingabe dieser Gruppe neu berechnen. Alle Ableitungen und Wiederholungen einer Gruppe bleiben gemeinsam draußen. Nur solche [kreuzvalidierten Vorhersagen](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.StackingRegressor.html) mit [getrennten Gruppen](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.GroupKFold.html) dürfen Stufe zwei trainieren. Eine einmal global erzeugte Vorhersagetabelle kann Informationen aus äußeren Prüfgruppen enthalten. Die innere Aufteilung wird deshalb für jeden äußeren Fold neu erzeugt. Trainingsfreie Stufen dürfen die sichtbaren Messwerte derselben Eingabe für ihre fallweise Rechnung nutzen.
3. Schätzungen gesondert kennzeichnen, die Originalmaske erhalten und Verluste allein auf den zusätzlich verdeckten bekannten Train-Zielen bilden. Bei **#43** dient die Achseninterpolation als eigener Eingangskanal des U-Net. Das Ziel ist der Fehler an den verdeckten Train-Pixeln. Darum kann hier eine interpolierende Vorfüllung sinnvoll sein, obwohl ihr Residuum an sichtbaren Messpunkten null ist. Für **#41** braucht der GP den Rohtrend und die echten Messresiduen wie in A. Bei **#42** ist Fourier ein Startwert oder eine Bedingung für die Diffusion. Beim Sampling bleiben die Messungen maßgeblich. Den Interpolationsstart bei gleichem Samplingbudget vergleichen.
4. Nach Erzeugung der inneren Vorhersagen die erste Stufe auf dem gesamten äußeren Train anpassen. Je äußerem Fold einen eigenen Modellstand der Kette als `model.pt` neben `training.json` halten. Trainingsbilder, Hashes und Herkunft prüfen, zusätzliche Ressourcen in `sources` nennen. Für Calibration und Validation beide Stufen einfrieren. Erst auf Calibration die Fehler der **gesamten** Ausgabe in Streuungen übersetzen. Anschließend auf identischen Validation-Fällen mit beiden Einzelmethoden und ihrem Mittel vergleichen.

## Läufe und Prüfnachweis

- Die [Tests](../tests/test_cascade.py) prüfen unter anderem Originalmaske und Seed, verdeckte Störwerte, konstante Eingaben, beide reinen Support-Pfade, fehlerhafte Bitmasken, einen erzwungenen Solver-Rückfall, affine Änderungen der Einheiten und den Ausschluss interpolierender Trends. 265 Projekttests bestanden. Ohne das optionale scikit-learn übersprang pytest neun Selektor-Tests. Alle Kaskadentests liefen.
- Beide Experimente verwenden v3 mit Seed 152026 und Manifest `a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615`. Der Methodenstand ist [`c6614d0`](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/commit/c6614d0ee474be8f9658f05cd8b54ddd16bfadea). Die [harmonische Stufe](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/58) ist unverändert bei `f0fd88e`.
- Die Integrationsprüfung vergleicht Manifest, Adapter-Fingerabdrücke, Softwarestände, Gruppen, Rollen, Seeds, Kalibrierungs-IDs und gespeicherte Vorhersagen. Sie prüft jedes Pixel der 50:50-Mittel und der Support-Entscheidungen einschließlich der ursprünglichen Lücken. Bei A und D rekonstruiert sie das Korrekturfeld aus der gespeicherten Summe und prüft die diskrete Gleichung bis auf Solver-Toleranz und Float32-Rundung.
- Die Inferenzzeiten summieren die ursprünglichen Adapteraufrufe der Validation, auch bei Wiederverwendung einer Rohvorhersage. Die Klammern zeigen die separat gemessenen Stufenzeiten. Vor- und Nachbereitung erklären die Restzeit. Train-Auswahl, Kalibrierung, Auswertung und Dateizugriffe sind keine zusätzlichen Inferenzzeiten. Die Messungen stammen aus verschiedenen Läufen auf einem zeitweise parallel genutzten Rechner. Sie sind nur grob vergleichbar.

Die beiden Standardläufe enthalten **6.480 + 1.200 Vorhersagen**. Für jede davon stimmen die gespeicherten Arrays von Mittelwert und Streuung bytegenau mit Full, Fold 0 überein. Alle Standardvorhersagen bleiben lokal erhalten. In den sechs Experimenten trat kein Fallfehler auf. Der Abgleich mit den zentralen CSV-Berichten umfasst alle Verfahren, die Fallzahlen und die Mittelwerte der Teilmengen. Der reine STEM-Vergleich belegt absichtlich sechs der 30 Zellen. `incomplete_groups` in der globalen Rangliste ist dort zu erwarten. Alle sechs STEM-Zellen sind vollständig.

| Fallauswahl | Alle Kanäle · Anzahl / SHA-256-Präfix | STEM · Anzahl / SHA-256-Präfix |
|---|---|---|
| Train 0 | 2.220 · `0c36ac15990e4445` | 330 · `1410c6b24bc06bb1` |
| Quick | 30 · `0ca354ffdd83ba51` | 6 · `c3e6b44c88fa5eb4` |
| Standard | 720 · `dc6e5098b5c0c4c7` | 120 · `575930a9eaf1a400` |
| Full | 3.660 · `2cfd5b3a51930dcb` | 570 · `1fa7ba73dc816439` |

Die Fallhashes stammen aus [`case_hash`](../research/equal_train.py). Die folgenden Tabellen zeigen Sekunden für die jeweiligen Validation-Fälle. Für Fold 0 stehen hier die Zeitmessungen aus Full, in den Übersichten für Standard die des separaten Standardlaufs. Erneut aufgerufene oder aus früheren Läufen gelesene Kontrollen können trotz identischer Vorhersagen andere Zeiten haben.

<details>
<summary>Inferenzzeiten nach Fold und Stufe in Sekunden</summary>

| Fold | B (NLM + harmonic) | C (Patch + harmonic) | harmonic | axes | A (Gitter + harmonic) | D (Gauß + harmonic) | harmonic STEM | axes STEM |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| 0 | 126,30 (102,07 + 23,10) | 156,04 (129,19 + 25,72) | 21,07 | 2,74 | 10,13 (5,51 + 4,42) | 7,26 (2,59 + 4,48) | 4,77 | 0,46 |
| 1 | 125,88 (101,14 + 23,70) | 154,17 (127,88 + 25,24) | 20,92 | 2,53 | 8,96 (4,45 + 4,32) | 7,23 (2,59 + 4,45) | 4,63 | 0,46 |
| 2 | 111,05 (93,17 + 16,89) | 136,17 (116,07 + 19,06) | 17,93 | 2,80 | 6,60 (4,07 + 2,40) | 4,56 (1,98 + 2,45) | 2,56 | 0,32 |
| 3 | 111,57 (91,14 + 19,53) | 128,08 (106,61 + 20,54) | 19,52 | 2,45 | 8,87 (5,82 + 2,87) | 5,75 (2,66 + 2,92) | 3,06 | 0,41 |
| 4 | 123,25 (98,63 + 23,62) | 137,75 (112,26 + 24,45) | 23,34 | 2,71 | 9,51 (5,53 + 3,78) | 6,83 (2,67 + 3,95) | 4,06 | 0,47 |
| Full | 598,05 (486,15 + 106,85) | 712,20 (592,01 + 115,00) | 102,79 | 13,23 | 44,08 (25,38 + 17,79) | 31,63 (12,49 + 18,25) | 19,09 | 2,11 |

Weitere Kontrollen über alle Kanäle

| Fold | NLM | PatchMatch | ½ NLM + ½ harmonic | ½ Patch + ½ harmonic | patch_smooth |
|---|---:|---:|---:|---:|---:|
| 0 | 80,92 | 85,22 | 137,53 | 151,89 | 26,11 |
| 1 | 81,60 | 87,25 | 130,26 | 149,04 | 26,14 |
| 2 | 82,02 | 95,01 | 116,02 | 137,56 | 26,27 |
| 3 | 80,99 | 89,90 | 112,59 | 131,80 | 25,88 |
| 4 | 88,44 | 95,69 | 126,68 | 141,53 | 28,37 |

Weitere Kontrollen auf STEM

| Fold | Gittertrend | Gaußtrend | ½ Gitter + ½ harmonic | ½ Gauß + ½ harmonic | patch_smooth | Fourier (#9) |
|---|---:|---:|---:|---:|---:|---:|
| 0 | 5,73 | 2,68 | 10,06 | 7,28 | 4,69 | 5,66 |
| 1 | 4,85 | 2,67 | 9,06 | 7,38 | 4,72 | 5,08 |
| 2 | 4,07 | 2,04 | 6,58 | 4,70 | 3,47 | 3,83 |
| 3 | 5,40 | 2,73 | 8,91 | 5,85 | 4,61 | 5,79 |
| 4 | 4,80 | 2,77 | 9,19 | 6,85 | 4,70 | 5,40 |

</details>

### Speicher und Ausführung

Die Auswahl auf Train 0 dauerte 13 min 19 s. Die beiden direkten Standardläufe mit allen Kontrollen dauerten 27 min 25 s und 1 min 40 s. Die zusätzlichen Full-Läufe benötigten mit dem vorhandenen Rohcache und einschließlich der Kompression 18 min 14 s und 3 min 27 s. Die höchste mit GNU `time -v` gemessene Prozessspitze lag bei 749.472 KiB (732 MiB), ein CPU-Thread, keine GPU. Die Messungen umfassen das Zusammenführen der Full-Berichte. Vorhandene Rohvorhersagen trainingsfreier Verfahren wurden anhand des Runner-Schlüssels wiederverwendet.

Für Full wurden bei begrenztem Platz die unveränderten Funktionen [`run_method`](../trustfill/runner.py) und [`rerank`](../trustfill/outputs.py) verwendet. Methoden und Rotationen liefen nacheinander. Fertige NPZ-Archive wurden verlustfrei komprimiert und die Nutzdaten byteweise geprüft. Eigene Rohkopien konnten nach ihrer letzten Verwendung entfallen. Für den Vergleich über alle Kanäle wurden die passenden Full-Einzelkontrollen aus #37 (`3e68612`, NLM, PatchMatch und Glättung) und #58 (`f0fd88e`, harmonic) nur gelesen. Die überlappende Referenz `axes` musste dieselben Ergebnisse liefern. Der direkte Aufruf unten rechnet alle Kontrollen selbst und benötigt mehr Platz.

## Reproduktion

Vom Repository-Stamm mit der [Offline-Umgebung](OFFLINE.md) ausführen. Die Basismethoden stammen aus `fd62401` und die harmonische Stufe aus `f0fd88e`. Kein Training, keine neuen Abhängigkeiten oder externen Archive. Alle Eingaben und Ausgaben bleiben lokal. Für die direkten CLI-Befehle ausreichend Platz für Rohcache und Vorhersagen vorsehen. Das Auswertungsskript akzeptiert mehrere kompatible Laufordner, wenn die Kontrollen in getrennten Experimenten gerechnet wurden.

```bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
SOURCE=challenge/data
OUT=runs/cascade-v3
python -m pytest -q
python -m trustfill prepare --source "$SOURCE" --root "$OUT"
test "$(cat "$OUT/dataset/manifest.sha256")" = a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615
python -m research.cascade_train --source "$SOURCE" --root "$OUT"
for mode in quick standard full; do
  for exp in cascade cascade_stem; do
    python -m trustfill run --source "$SOURCE" --root "$OUT" --workers 1 \
      --mode "$mode" --config "configs/$exp.json" --no-plots \
      | tee "$OUT/$exp-$mode.log"
    run=$(sed -n 's/^Report //p' "$OUT/$exp-$mode.log")
    python -m research.cascade_report --experiment "$exp" --source "$SOURCE" \
      --root "$OUT" "${run%/reports/*}" > "$OUT/$exp-$mode.json"
  done
done
```
