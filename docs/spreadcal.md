# Wie viel bringt die Uneinigkeit bei unverändertem Bild?

**Vorschlag für strongweight aus [#86](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/86) wäre B, die Streuung der aktiven Mitglieder.** Die Vorabregel ist damit nur knapp erfüllt. In drei von fünf Folds (1, 3, 4) wählt sie b = 0, der ganze Gewinn stammt aus Fold 0 und 2. Für einen Einsatz fehlt eine gemeinsame Wahl der Faktoren. Auf 3.660 Fällen sinkt der CRPS gegenüber der Distanzkalibrierung mit oder ohne freien Faktor von 0,033620 auf **0,033572** (−0,143 %). Ohne STEM bleiben −0,190 % auf 3.090 Fällen. Die Abdeckung des 90-%-Intervalls steigt von 88,53 auf **89,27 %**, bei Scanabbrüchen von 85,53 auf **85,95 %**. Der Mittelwert bleibt bitgleich, die NRMSE bleibt 0,056302.

Der Zusatznutzen ist klein. **98,2 %** der CRPS-Verbesserung von konstanter Streuung bis B erzielt bereits die Distanzkalibrierung. Die rund 2,7 % aus dem Vorversuch auf Train 0 wiederholen sich unter der Abdeckungsregel und äußerer Prüfung nicht. Bei tiefen Abbrüchen bleibt deutliche Unterdeckung. Die lokale Vorschau für die 122 Originale nutzt die Wahl von Fold 0. Das Abgabepaket bleibt unverändert.

## Full und Kontrollen

Alle 122 Bilder mit 39.833.987 Prüfpixeln in 30 gleich gewichteten Zellen. `N` steht im Folgenden für NRMSE. CRPS und NRMSE sind auf die jeweilige Messspanne normiert. Kleinere Werte sind besser. Die Abdeckung bezieht sich auf das nominelle 90-%-Intervall. Der [Kalibrierfehler](../trustfill/metrics.py) mittelt die absoluten Abweichungen für 50, 80, 90 und 95 % pro Fall. `r` ist die mittlere Korrelation zwischen σ und absolutem Fehler. Bei konstanter σ und variablem Fehler liefert die Projektmetrik null.

SW bezeichnet strongweight. **C** nutzt eine konstante Streuung pro Kanal, **M** zusätzlich die Maskenart, **D** zusätzlich die Entfernung zur Messung. **F** erlaubt einen freien Faktor vor D. **A** ergänzt die Uneinigkeit aller Mitglieder, **B** nur die der aktiven. **P** vertauscht die Uneinigkeit von A räumlich innerhalb derselben Distanzklasse. Fourier läuft ausschließlich auf STEM. `patch_smooth` ist die Glättungskontrolle.

| Verfahren | Fälle | NRMSE | CRPS | Abdeckung (%) | Kalibrierfehler | r |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| axes · C | 3.660 | 0,066813 | 0,043166 | 91,18 | 0,1638 | 0,0000 |
| harmonic · C | 3.660 | 0,060021 | 0,037980 | 91,54 | 0,1570 | 0,0000 |
| patch_smooth · C | 3.660 | 0,062635 | 0,040655 | 91,38 | 0,1630 | 0,0000 |
| NLM · C | 3.660 | 0,064021 | 0,041456 | 91,35 | 0,1620 | 0,0000 |
| biharmonic · C | 3.660 | 0,064528 | 0,042003 | 91,56 | 0,1644 | 0,0000 |
| SW · C | 3.660 | 0,056302 | 0,036240 | 91,77 | 0,1615 | 0,0000 |
| SW · M | 3.660 | 0,056302 | 0,033999 | 88,96 | 0,1555 | 0,0000 |
| SW · D | 3.660 | 0,056302 | 0,033620 | 88,53 | 0,1573 | 0,1388 |
| SW · F | 3.660 | 0,056302 | 0,033620 | 88,53 | 0,1573 | 0,1388 |
| SW · A | 3.660 | 0,056302 | 0,033580 | 89,54 | 0,1526 | 0,1747 |
| **SW · B** | 3.660 | 0,056302 | 0,033572 | 89,27 | 0,1538 | 0,1694 |
| SW · P | 3.660 | 0,056302 | 0,033638 | 89,38 | 0,1522 | 0,1327 |

<details>
<summary>Quick und die STEM-Kontrolle mit Fourier</summary>

Quick mit eigener kleiner Calibration und einem Fall je Zelle.

| Verfahren | Fälle | NRMSE | CRPS | Abdeckung (%) | Kalibrierfehler | r |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| axes · C | 30 | 0,053956 | 0,035899 | 94,36 | 0,1712 | 0,0000 |
| harmonic · C | 30 | 0,048625 | 0,033409 | 94,52 | 0,1708 | 0,0000 |
| patch_smooth · C | 30 | 0,050900 | 0,034354 | 94,52 | 0,1705 | 0,0000 |
| NLM · C | 30 | 0,052644 | 0,035118 | 94,42 | 0,1700 | 0,0000 |
| biharmonic · C | 30 | 0,051526 | 0,035256 | 94,32 | 0,1724 | 0,0000 |
| SW · C | 30 | 0,046549 | 0,032162 | 94,41 | 0,1734 | 0,0000 |
| SW · M | 30 | 0,046549 | 0,028331 | 90,71 | 0,1634 | 0,0000 |
| SW · D | 30 | 0,046549 | 0,028108 | 89,30 | 0,1717 | 0,1121 |
| SW · F | 30 | 0,046549 | 0,028108 | 89,30 | 0,1717 | 0,1121 |
| SW · A | 30 | 0,046549 | 0,028108 | 89,30 | 0,1717 | 0,1121 |
| **SW · B** | 30 | 0,046549 | 0,028108 | 89,30 | 0,1717 | 0,1121 |
| SW · P | 30 | 0,046549 | 0,028108 | 89,30 | 0,1717 | 0,1121 |

Fourier ist nur auf STEM verfügbar. Hier stehen alle Methoden auf denselben 570 STEM-Fällen.

| Verfahren | Fälle | NRMSE | CRPS | Abdeckung (%) | Kalibrierfehler | r |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| axes · C | 570 | 0,106601 | 0,071116 | 91,60 | 0,1557 | 0,0000 |
| harmonic · C | 570 | 0,089245 | 0,055603 | 92,76 | 0,1296 | 0,0000 |
| patch_smooth · C | 570 | 0,098667 | 0,066262 | 91,84 | 0,1575 | 0,0000 |
| NLM · C | 570 | 0,096861 | 0,065300 | 92,05 | 0,1569 | 0,0000 |
| biharmonic · C | 570 | 0,111788 | 0,072809 | 91,84 | 0,1498 | 0,0000 |
| SW · C | 570 | 0,084185 | 0,052834 | 93,00 | 0,1350 | 0,0000 |
| SW · M | 570 | 0,084185 | 0,052933 | 84,74 | 0,1623 | 0,0000 |
| SW · D | 570 | 0,084185 | 0,052522 | 84,54 | 0,1599 | 0,0297 |
| SW · F | 570 | 0,084185 | 0,052522 | 84,54 | 0,1599 | 0,0297 |
| SW · A | 570 | 0,084185 | 0,052588 | 85,15 | 0,1567 | 0,0450 |
| **SW · B** | 570 | 0,084185 | 0,052502 | 84,80 | 0,1582 | 0,0436 |
| SW · P | 570 | 0,084185 | 0,052628 | 85,10 | 0,1567 | 0,0278 |
| Fourier · C | 570 | 0,088119 | 0,056677 | 92,50 | 0,1438 | 0,0000 |

</details>

## Hält der Zusatzgewinn bei Gruppenauslassung?

Jede Differenz ist links minus rechts auf identischen Fällen. Für jeden Durchgang entfällt eine ganze Herkunftsgruppe über alle Kanäle. Die verbleibenden Bilder und Zellen werden neu gewichtet. Parameter und Kalibrierung bleiben fest. Die Spannweite ist das Maximum minus das Minimum der so erhaltenen Differenzen. Alle 30 bzw. 24 Zellen bleiben vertreten.

Die vorab festgelegte Regel verlangt gegenüber F und D für Full und ohne STEM einen negativen Unterschied, der im Betrag die jeweilige Spannweite übersteigt und bei jeder Auslassung negativ bleibt. Außerdem darf der absolute Abstand von 90 % auf Full insgesamt und auf Cutoff gegenüber D nicht steigen. F und D sind hier identisch.

| Δ CRPS | Gruppen | Gesamt | Minimum | Maximum | Spannweite |
| --- | ---: | ---: | ---: | ---: | ---: |
| Full · A − F | 94 | −0,00003935 | −0,00005189 | −0,00002309 | 0,00002880 |
| Full · B − F | 94 | −0,00004802 | −0,00005363 | −0,00003570 | 0,00001792 |
| Full · A − P | 94 | −0,00005790 | −0,00006090 | −0,00005124 | 0,00000966 |
| Full · A − B | 94 | +0,00000867 | −0,00000240 | +0,00001401 | 0,00001642 |
| Ohne STEM · A − F | 75 | −0,00006549 | −0,00007251 | −0,00004517 | 0,00002734 |
| Ohne STEM · B − F | 75 | −0,00005491 | −0,00006192 | −0,00003951 | 0,00002240 |
| Ohne STEM · A − P | 75 | −0,00006224 | −0,00006599 | −0,00005392 | 0,00001207 |
| Ohne STEM · A − B | 75 | −0,00001058 | −0,00001190 | −0,00000391 | 0,00000799 |

**Beide Varianten erfüllen die Regel.** B hat den kleinsten Full-CRPS und braucht beim gemeinsamen Rechnen mit SW keine zusätzlichen Mitglieder. Das Vorzeichen von A − B wechselt auf Full bei Gruppenauslassung. Der kleine direkte Vorsprung von B ist damit nicht stabil. Ohne STEM hat A den besseren CRPS, überschreitet mit 90,64 % aber das Ziel stärker, als D es mit 89,53 % unterschreitet. B erreicht dort 90,39 % und auf Cutoff ohne STEM 85,81 % gegenüber 85,34 % bei D.

**Die Position der Uneinigkeit zählt.** A schlägt P auf Full und ohne STEM sowie in 29 der 30 Zellen. Nur bei STEM-Blobs ist P besser. Trotz ähnlicher Abdeckung fällt P auf Full hinter D zurück. Die Vertauschung prüft die räumliche Information von A innerhalb der Distanzklassen. Für B gibt es keinen eigenen Vertauschungstest.

## Was wurde vorab festgelegt?

[Versuchsplan](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/86#issuecomment-7793745386) · [Wahl vor der ersten Validation](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/86#issuecomment-7793924701) · [Train-Hinweis aus #81](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/blob/4a7cec3/docs/audit.md#streuung-bei-gleichem-bild)

Ausgangspunkt ist [strongweight (SW) aus #61](strongweight.md), Satz 3, zwei innere Prüfmasken und λ = 0,02. Die Rekonstruktion bleibt unverändert. Für die Streuung interessiert nur der Zusatznutzen von S bei gegebenem μ. Wie bei [Gneiting et al., EMOS](https://www.wavestoweather.de/publications/previous_publications/gneiting_2005a.pdf) geht die Ensemblevarianz in die Vorhersagevarianz ein. Hier liefert der vorhandene [Distanzkalibrator](../trustfill/calibration.py) die räumliche Basis D.

$$
\sigma^2(p) = a^2\,\sigma_D^2(p) + b^2\,S^2(p).
$$

- **A** nutzt alle finalen Mittelwerte von harmonic, NLM, biharmonic und ausschließlich auf STEM Fourier, auch bei Endgewicht null. **B** nutzt nur Mitglieder mit positivem Endgewicht. Bei weniger als zwei aktiven Mitgliedern gilt für B überall S = 0. Die Gewichte entscheiden nur über die Teilnahme. [NumPy std](https://numpy.org/doc/stable/reference/generated/numpy.std.html) berechnet S ungewichtet mit `ddof=0` und Float64-Akkumulation in Messeinheiten. Kein Mittelwert stammt aus einer inneren Prüfmaske.
- **F** erlaubt nur einen reinen Faktor für D (b = 0). **C** und **M** stehen in den Tabellen für `constant` und `mask`, **D** für `distance`. Alle drei Kalibratoren werden für SW separat auf Calibration geschätzt. Es gibt keinen weiteren `scale`-Schritt. Die Einzelverfahren und axes verwenden jeweils ihr eigenes C.
- **P** vertauscht für die Offline-Diagnose S von A auf den Prüfpixeln H innerhalb eines Falls und einer Distanzklasse. Unveränderte Faktoren, [NumPy-Permutation](https://numpy.org/doc/stable/reference/random/generated/numpy.random.Generator.permutation.html) mit `default_rng`, Seed aus den ersten acht Bytes des SHA-256 von `152026/` plus Fall-ID, Little Endian. Euklidischer Abstand zum nächsten sichtbaren Pixel, Klassen aufsteigend, Grenzen 2, 4, 8, 16, 32 einschließlich in der höheren Klasse. Nur diese Diagnose benötigt die Trennung von H und ursprünglicher Lücke. Sie ist von den gespeicherten Standardkarten ausgeschlossen.

Für Validation k dient ausschließlich Fold (k + 1) mod 5 als Calibration. Die übrigen drei Folds sind Train. Der trainingsfreie SW-Stand ist eingefroren. Für jedes innere Prüfbeispiel bleibt seine gesamte Herkunftsgruppe aus dem kanalweisen Fit von D heraus. KPFM hat je Rotation nur eine Gruppe, daher innen 24 Zellen. Getestet werden alle Kombinationen aus a ∈ {0,5 / 0,75 / 1 / 1,25 / 1,5} und b ∈ {0 / 0,5 / 1 / 2}, gemeinsam über alle Kanäle.

Ein Paar ist zulässig, wenn der absolute Abstand der **mittleren** Abdeckung zu 90 % weder insgesamt noch bei Cutoff größer ist als bei D. Pro Variante gewinnt der kleinste zulässige CRPS. Bis 0,1 % relativ über dem Minimum entscheiden kleineres b, dann kleineres |a − 1|, dann kleineres a. (1, 0) bleibt immer zulässig und gilt bei fehlender innerer Teilung. Nach der Wahl erfolgt der neue Fit auf ganz Calibration. Distanzklassen unter zwei Gruppen verwenden die Maskenstufe, bei unzureichender Maskenstütze die Kanalstufe. Außen erhält auch KPFM die globalen Faktoren.

| Validation | Calibration | Fälle innen | F (a, b) | A (a, b) | B (a, b) | Zulässig F / A / B |
|---|---|---:|---|---|---|---|
| Quick | 1, klein | 48 | (1, 0) | (1, 0) | (1, 0) | 1 / 1 / 1 |
| 0 = Standard | 1 | 660 | (1, 0) | (1, 1) | (1, 1) | 1 / 3 / 3 |
| 1 | 2 | 660 | (1, 0) | (1, 0) | (1, 0) | 1 / 1 / 1 |
| 2 | 3 | 660 | (1, 0) | (1, 1) | (1, 1) | 2 / 7 / 8 |
| 3 | 4 | 720 | (1, 0) | (1, 0) | (1, 0) | 1 / 1 / 1 |
| 4 | 0 | 660 | (1, 0) | (1, 0) | (1, 0) | 1 / 1 / 1 |

D und F sind damit in **jedem Fall** identisch. Nur 1.440 von 3.660 Fällen erhalten b > 0. In den übrigen 2.220 sind auch A, B und P identisch mit D. Die einmalige äußere Auswertung folgt dem [Vertrag](EVALUATION.md). Sie mittelt Wiederholungen je Bild und Maskenart, dann Bilder je Zelle, dann die vertretenen Kanal-Masken-Zellen gleich. Full fasst die Bilder vor der Zellmittelung zusammen. Ein Mittel der fünf Fold-Werte wäre hier falsch.

**Was die Abdeckungsregel aussortiert.** In allen fünf inneren Vergleichen hat der reine Faktor a = 0,75 den kleinsten unbeschränkten CRPS. Seine Cutoff-Abdeckung liegt aber nur zwischen 80,39 und 82,68 %. Für die Wahl vor Fold 0 sinkt das innere Cutoff-Ergebnis bei den unbeschränkten Minima von A und B auf 77,43 bzw. 85,00 % gegenüber 89,16 % bei D. Mit den zulässigen Paaren erreichen A und B dort 90,60 bzw. 90,06 %. Das sind Werte auf zurückgehaltenen Calibration-Gruppen.

## Folds, Masken und Kanäle

Die Spalten C bis P zeigen den SW-CRPS. Die Abdeckung folgt in der zweiten Tabelle. Nur in Fold 0 und 2 ändert sich die Streuung. In Fold 0 verbessert B die Abdeckung von 86,53 auf 89,46 %. In Fold 2 fällt der CRPS ebenfalls, die Überdeckung wächst aber von 93,38 auf 94,30 %. Die Auswahlregel für Calibration garantiert keine Verbesserung in jeder äußeren Teilmenge.

B verbessert den mittleren CRPS gegenüber D bei allen sechs Maskenarten und in 24 von 30 Zellen. Rund die Hälfte des Full-Gewinns stammt aus PFM-Amplitude. Vier KPFM-Zellen, PFM-Cutoff und STEM-Lakes werden schlechter. Bei STEM-Cutoff bleibt C trotz geringerer Abdeckung im CRPS vor D, A und B.

| Auswahl | Fälle | axes N / CRPS | SW N | C | M | D = F | A | B | P |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Quick | 30 | 0,053956 / 0,035899 | 0,046549 | 0,032162 | 0,028331 | 0,028108 | 0,028108 | 0,028108 | 0,028108 |
| Full | 3.660 | 0,066813 / 0,043166 | 0,056302 | 0,036240 | 0,033999 | 0,033620 | 0,033580 | 0,033572 | 0,033638 |
| 0 · Standard | 720 | 0,071539 / 0,047561 | 0,056679 | 0,037009 | 0,034092 | 0,033770 | 0,033622 | 0,033549 | 0,033763 |
| Fold 1 | 720 | 0,066604 / 0,041742 | 0,057136 | 0,036305 | 0,033377 | 0,032967 | 0,032967 | 0,032967 | 0,032967 |
| Fold 2 | 720 | 0,062139 / 0,040065 | 0,054160 | 0,035272 | 0,033004 | 0,032639 | 0,032564 | 0,032605 | 0,032722 |
| Fold 3 | 720 | 0,072279 / 0,045182 | 0,060712 | 0,038317 | 0,036441 | 0,036200 | 0,036200 | 0,036200 | 0,036200 |
| Fold 4 | 780 | 0,062456 / 0,041630 | 0,054072 | 0,035007 | 0,033674 | 0,033111 | 0,033111 | 0,033111 | 0,033111 |
| Ohne STEM | 3.090 | 0,056866 / 0,036178 | 0,049331 | 0,032091 | 0,029265 | 0,028894 | 0,028829 | 0,028839 | 0,028891 |
| Ohne Cutoff | 3.050 | 0,052334 / 0,034753 | 0,043950 | 0,029684 | 0,026831 | 0,026569 | 0,026520 | 0,026526 | 0,026570 |
| STEM-Cutoff | 95 | 0,208532 / 0,143403 | 0,145554 | 0,088277 | 0,096881 | 0,094409 | 0,094823 | 0,094293 | 0,095026 |
| Cutoff ohne STEM | 515 | 0,121878 / 0,070687 | 0,111191 | 0,064202 | 0,063077 | 0,062490 | 0,062396 | 0,062430 | 0,062471 |
| Scanlinien | 610 | 0,048283 / 0,032744 | 0,042490 | 0,028501 | 0,025841 | 0,025672 | 0,025634 | 0,025635 | 0,025683 |
| Zufallslinien | 610 | 0,047315 / 0,031350 | 0,036652 | 0,026523 | 0,022765 | 0,022655 | 0,022622 | 0,022623 | 0,022662 |
| Lakes | 610 | 0,080029 / 0,047709 | 0,068701 | 0,040417 | 0,040157 | 0,039349 | 0,039255 | 0,039269 | 0,039328 |
| Blobs | 610 | 0,051249 / 0,033930 | 0,042542 | 0,028710 | 0,026038 | 0,025816 | 0,025769 | 0,025778 | 0,025827 |
| Einzelpixel | 610 | 0,034793 / 0,028032 | 0,029364 | 0,024271 | 0,019354 | 0,019353 | 0,019322 | 0,019323 | 0,019347 |
| Cutoff | 610 | 0,139209 / 0,085230 | 0,118064 | 0,069017 | 0,069838 | 0,068873 | 0,068881 | 0,068803 | 0,068982 |

**Erreichte Abdeckung in Prozent** bei nominal 90 %.

| Auswahl | axes | C | M | D = F | A | B | P |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Quick | 94,36 | 94,41 | 90,71 | 89,30 | 89,30 | 89,30 | 89,30 |
| Full | 91,18 | 91,77 | 88,96 | 88,53 | 89,54 | 89,27 | 89,38 |
| 0 · Standard | 89,62 | 91,03 | 87,88 | 86,53 | 90,44 | 89,46 | 89,95 |
| Fold 1 | 88,34 | 89,74 | 89,42 | 89,39 | 89,39 | 89,39 | 89,39 |
| Fold 2 | 94,72 | 94,24 | 93,33 | 93,38 | 94,74 | 94,30 | 94,40 |
| Fold 3 | 88,33 | 88,64 | 87,61 | 87,29 | 87,29 | 87,29 | 87,29 |
| Fold 4 | 94,73 | 94,84 | 86,27 | 85,72 | 85,72 | 85,72 | 85,72 |
| Ohne STEM | 91,08 | 91,46 | 90,02 | 89,53 | 90,64 | 90,39 | 90,45 |
| Ohne Cutoff | 95,23 | 95,61 | 89,57 | 89,13 | 90,18 | 89,93 | 90,02 |
| STEM-Cutoff | 71,89 | 79,25 | 87,16 | 86,29 | 87,61 | 86,48 | 87,43 |
| Cutoff ohne STEM | 70,71 | 70,88 | 85,63 | 85,34 | 85,99 | 85,81 | 85,88 |
| Scanlinien | 96,21 | 96,23 | 89,59 | 89,09 | 90,08 | 89,98 | 89,94 |
| Zufallslinien | 97,03 | 97,46 | 90,38 | 90,05 | 90,94 | 90,68 | 90,79 |
| Lakes | 88,50 | 89,58 | 87,80 | 86,88 | 88,17 | 87,85 | 88,00 |
| Blobs | 96,00 | 96,45 | 90,03 | 89,61 | 90,75 | 90,34 | 90,55 |
| Einzelpixel | 98,40 | 98,35 | 90,04 | 90,02 | 90,98 | 90,82 | 90,82 |
| Cutoff | 70,95 | 72,55 | 85,94 | 85,53 | 86,32 | 85,95 | 86,19 |

<details>
<summary>Kalibrierfehler und Fehlerkorrelation je Teilmenge</summary>

| Auswahl | Kalibrierfehler D / A / B / P | r D / A / B / P |
| --- | ---: | ---: |
| Quick | 0,1717 / 0,1717 / 0,1717 / 0,1717 | 0,1121 / 0,1121 / 0,1121 / 0,1121 |
| Full | 0,1573 / 0,1526 / 0,1538 / 0,1522 | 0,1388 / 0,1747 / 0,1694 / 0,1327 |
| 0 · Standard | 0,1703 / 0,1485 / 0,1532 / 0,1476 | 0,1408 / 0,2234 / 0,2103 / 0,1214 |
| Fold 1 | 0,1407 / 0,1407 / 0,1407 / 0,1407 | 0,1545 / 0,1545 / 0,1545 / 0,1545 |
| Fold 2 | 0,1428 / 0,1396 / 0,1413 / 0,1382 | 0,1417 / 0,2429 / 0,2290 / 0,1290 |
| Fold 3 | 0,1621 / 0,1621 / 0,1621 / 0,1621 | 0,1405 / 0,1405 / 0,1405 / 0,1405 |
| Fold 4 | 0,1706 / 0,1706 / 0,1706 / 0,1706 | 0,1220 / 0,1220 / 0,1220 / 0,1220 |
| Ohne STEM | 0,1566 / 0,1516 / 0,1527 / 0,1511 | 0,1661 / 0,2071 / 0,2008 / 0,1589 |
| Ohne Cutoff | 0,1648 / 0,1596 / 0,1610 / 0,1591 | 0,1404 / 0,1818 / 0,1759 / 0,1343 |
| STEM-Cutoff | 0,1338 / 0,1338 / 0,1341 / 0,1343 | 0,0986 / 0,1111 / 0,1150 / 0,0921 |
| Cutoff ohne STEM | 0,1162 / 0,1137 / 0,1138 / 0,1136 | 0,1391 / 0,1458 / 0,1421 / 0,1323 |
| Scanlinien | 0,1647 / 0,1600 / 0,1604 / 0,1593 | 0,1645 / 0,1978 / 0,1940 / 0,1518 |
| Zufallslinien | 0,1719 / 0,1671 / 0,1686 / 0,1667 | 0,0857 / 0,1322 / 0,1227 / 0,0793 |
| Lakes | 0,1365 / 0,1305 / 0,1324 / 0,1302 | 0,2413 / 0,2602 / 0,2582 / 0,2383 |
| Blobs | 0,1651 / 0,1599 / 0,1623 / 0,1593 | 0,1895 / 0,2241 / 0,2203 / 0,1857 |
| Einzelpixel | 0,1858 / 0,1805 / 0,1814 / 0,1799 | 0,0211 / 0,0949 / 0,0844 / 0,0166 |
| Cutoff | 0,1198 / 0,1177 / 0,1179 / 0,1177 | 0,1310 / 0,1388 / 0,1367 / 0,1243 |

</details>

<details>
<summary>Einzelverfahren und reine Glättung mit constant, jeweils NRMSE / CRPS</summary>

| Auswahl | axes | harmonic | patch_smooth | NLM | biharmonic |
| --- | ---: | ---: | ---: | ---: | ---: |
| Quick | 0,053956 / 0,035899 | 0,048625 / 0,033409 | 0,050900 / 0,034354 | 0,052644 / 0,035118 | 0,051526 / 0,035256 |
| Full | 0,066813 / 0,043166 | 0,060021 / 0,037980 | 0,062635 / 0,040655 | 0,064021 / 0,041456 | 0,064528 / 0,042003 |
| 0 · Standard | 0,071539 / 0,047561 | 0,059568 / 0,038448 | 0,066786 / 0,044577 | 0,069539 / 0,045852 | 0,067815 / 0,045437 |
| Fold 1 | 0,066604 / 0,041742 | 0,060851 / 0,038191 | 0,062341 / 0,039236 | 0,063460 / 0,039803 | 0,064276 / 0,040559 |
| Fold 2 | 0,062139 / 0,040065 | 0,057926 / 0,036916 | 0,058252 / 0,037716 | 0,058753 / 0,038182 | 0,060325 / 0,039371 |
| Fold 3 | 0,072279 / 0,045182 | 0,065361 / 0,040435 | 0,067707 / 0,042462 | 0,069178 / 0,043277 | 0,068850 / 0,043840 |
| Fold 4 | 0,062456 / 0,041630 | 0,057751 / 0,036640 | 0,058911 / 0,039587 | 0,060026 / 0,040474 | 0,062239 / 0,041150 |
| Ohne STEM | 0,056866 / 0,036178 | 0,052715 / 0,033574 | 0,053626 / 0,034253 | 0,055810 / 0,035495 | 0,052714 / 0,034301 |
| Ohne Cutoff | 0,052334 / 0,034753 | 0,048329 / 0,031696 | 0,048473 / 0,032605 | 0,049818 / 0,033432 | 0,050016 / 0,033995 |
| STEM-Cutoff | 0,208532 / 0,143403 | 0,144423 / 0,087244 | 0,200867 / 0,136083 | 0,202852 / 0,137314 | 0,206700 / 0,135815 |
| Cutoff ohne STEM | 0,121878 / 0,070687 | 0,111996 / 0,064938 | 0,116585 / 0,067109 | 0,118078 / 0,067647 | 0,119688 / 0,068601 |
| Scanlinien | 0,048283 / 0,032744 | 0,045859 / 0,029904 | 0,045817 / 0,030734 | 0,050858 / 0,032836 | 0,046724 / 0,031954 |
| Zufallslinien | 0,047315 / 0,031350 | 0,040160 / 0,028069 | 0,040158 / 0,028970 | 0,040697 / 0,029399 | 0,040801 / 0,029976 |
| Lakes | 0,080029 / 0,047709 | 0,073741 / 0,043374 | 0,074492 / 0,044417 | 0,077958 / 0,046153 | 0,080135 / 0,047238 |
| Blobs | 0,051249 / 0,033930 | 0,048563 / 0,031252 | 0,048577 / 0,032113 | 0,047690 / 0,032090 | 0,048792 / 0,033068 |
| Einzelpixel | 0,034793 / 0,028032 | 0,033323 / 0,025882 | 0,033323 / 0,026791 | 0,031887 / 0,026678 | 0,033628 / 0,027738 |
| Cutoff | 0,139209 / 0,085230 | 0,118481 / 0,069399 | 0,133441 / 0,080903 | 0,135033 / 0,081580 | 0,137090 / 0,082044 |

</details>

<details>
<summary>Fourier auf denselben STEM-Fällen je Fold und Maske</summary>

Alle Spalten mit zwei Werten zeigen NRMSE / CRPS. Die letzte Spalte ergänzt die 90-%-Abdeckung von Fourier.

| STEM | Fälle | axes · C | Fourier · C | SW · D | SW · B | Fourier (%) |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Quick | 6 | 0,076194 / 0,047244 | 0,070674 / 0,046883 | 0,061373 / 0,036801 | 0,061373 / 0,036801 | 96,04 |
| Fold 0 | 120 | 0,104425 / 0,079280 | 0,075035 / 0,054120 | 0,061251 / 0,041299 | 0,061251 / 0,041343 | 92,81 |
| Fold 1 | 120 | 0,111783 / 0,065968 | 0,098860 / 0,057615 | 0,094973 / 0,055040 | 0,094973 / 0,055040 | 88,23 |
| Fold 2 | 90 | 0,109702 / 0,067284 | 0,094658 / 0,056873 | 0,095715 / 0,057104 | 0,095715 / 0,056915 | 95,16 |
| Fold 3 | 120 | 0,110948 / 0,070390 | 0,090972 / 0,055828 | 0,089990 / 0,055055 | 0,089990 / 0,055055 | 87,13 |
| Fold 4 | 120 | 0,096924 / 0,071700 | 0,082707 / 0,059000 | 0,081881 / 0,055260 | 0,081881 / 0,055260 | 99,83 |
| Scanlinien | 95 | 0,088772 / 0,057639 | 0,072357 / 0,046901 | 0,072289 / 0,044299 | 0,072289 / 0,044295 | 95,39 |
| Zufallslinien | 95 | 0,089838 / 0,057449 | 0,071878 / 0,047156 | 0,071423 / 0,043879 | 0,071423 / 0,043858 | 95,87 |
| Lakes | 95 | 0,093392 / 0,059838 | 0,079995 / 0,050189 | 0,076076 / 0,045939 | 0,076076 / 0,045970 | 94,95 |
| Blobs | 95 | 0,082805 / 0,055577 | 0,072681 / 0,047421 | 0,070687 / 0,043607 | 0,070687 / 0,043606 | 95,88 |
| Einzelpixel | 95 | 0,076270 / 0,052791 | 0,069763 / 0,046399 | 0,069083 / 0,043002 | 0,069083 / 0,042990 | 95,95 |
| Cutoff | 95 | 0,208532 / 0,143403 | 0,162044 / 0,101999 | 0,145554 / 0,094409 | 0,145554 / 0,094293 | 76,95 |

</details>

<details>
<summary>Alle 30 Kanal-Masken-Zellen mit Δ CRPS vor der Rundung</summary>

| Zelle | Fälle | axes N / CRPS | SW N | D = F | A | B | P | B − D |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| afm_height · blobs | 105 | 0,017651 / 0,017149 | 0,012692 | 0,007364 | 0,007268 | 0,007322 | 0,007331 | −0,0000423 |
| afm_height · cutoff | 105 | 0,119057 / 0,071281 | 0,095849 | 0,053496 | 0,053315 | 0,053462 | 0,053465 | −0,0000337 |
| afm_height · dropped_pixels | 105 | 0,008814 / 0,015425 | 0,006048 | 0,003869 | 0,003853 | 0,003856 | 0,003879 | −0,0000128 |
| afm_height · lakes | 105 | 0,036301 / 0,024212 | 0,030427 | 0,017165 | 0,016914 | 0,016985 | 0,016997 | −0,0001794 |
| afm_height · random_lines | 105 | 0,021779 / 0,017049 | 0,009419 | 0,005764 | 0,005705 | 0,005718 | 0,005760 | −0,0000453 |
| afm_height · scan_lines | 105 | 0,011936 / 0,016027 | 0,011063 | 0,006881 | 0,006812 | 0,006814 | 0,006865 | −0,0000672 |
| kpfm · blobs | 50 | 0,053761 / 0,031479 | 0,046476 | 0,027796 | 0,027872 | 0,027874 | 0,027892 | +0,0000784 |
| kpfm · cutoff | 50 | 0,124127 / 0,069698 | 0,120063 | 0,067805 | 0,067597 | 0,067597 | 0,067665 | −0,0002077 |
| kpfm · dropped_pixels | 50 | 0,032988 / 0,023615 | 0,027278 | 0,020986 | 0,021053 | 0,021053 | 0,021059 | +0,0000672 |
| kpfm · lakes | 50 | 0,098708 / 0,054594 | 0,087658 | 0,048087 | 0,048046 | 0,048042 | 0,048082 | −0,0000446 |
| kpfm · random_lines | 50 | 0,045310 / 0,027564 | 0,040609 | 0,025448 | 0,025503 | 0,025503 | 0,025516 | +0,0000554 |
| kpfm · scan_lines | 50 | 0,055922 / 0,032271 | 0,052868 | 0,030442 | 0,030507 | 0,030506 | 0,030523 | +0,0000640 |
| pfm_amplitude · blobs | 105 | 0,061523 / 0,038381 | 0,054440 | 0,034017 | 0,033837 | 0,033837 | 0,033953 | −0,0001797 |
| pfm_amplitude · cutoff | 105 | 0,115958 / 0,066749 | 0,109211 | 0,061708 | 0,061740 | 0,061735 | 0,061779 | +0,0000272 |
| pfm_amplitude · dropped_pixels | 105 | 0,038501 / 0,028364 | 0,033986 | 0,022396 | 0,022218 | 0,022219 | 0,022265 | −0,0001768 |
| pfm_amplitude · lakes | 105 | 0,086523 / 0,051629 | 0,077635 | 0,047253 | 0,047132 | 0,047146 | 0,047225 | −0,0001075 |
| pfm_amplitude · random_lines | 105 | 0,049343 / 0,032184 | 0,043327 | 0,027247 | 0,027118 | 0,027120 | 0,027176 | −0,0001267 |
| pfm_amplitude · scan_lines | 105 | 0,051570 / 0,033597 | 0,047708 | 0,030308 | 0,030150 | 0,030146 | 0,030224 | −0,0001617 |
| stem · blobs | 95 | 0,082805 / 0,055577 | 0,070687 | 0,043607 | 0,043611 | 0,043606 | 0,043610 | −0,0000014 |
| stem · cutoff | 95 | 0,208532 / 0,143403 | 0,145554 | 0,094409 | 0,094823 | 0,094293 | 0,095026 | −0,0001155 |
| stem · dropped_pixels | 95 | 0,076270 / 0,052791 | 0,069083 | 0,043002 | 0,042981 | 0,042990 | 0,042982 | −0,0000114 |
| stem · lakes | 95 | 0,093392 / 0,059838 | 0,076076 | 0,045939 | 0,045966 | 0,045970 | 0,045991 | +0,0000306 |
| stem · random_lines | 95 | 0,089838 / 0,057449 | 0,071423 | 0,043879 | 0,043862 | 0,043858 | 0,043870 | −0,0000207 |
| stem · scan_lines | 95 | 0,088772 / 0,057639 | 0,072289 | 0,044299 | 0,044283 | 0,044295 | 0,044291 | −0,0000044 |
| topography · blobs | 255 | 0,040505 / 0,027066 | 0,028416 | 0,016296 | 0,016256 | 0,016250 | 0,016350 | −0,0000454 |
| topography · cutoff | 255 | 0,128369 / 0,075022 | 0,119642 | 0,066950 | 0,066930 | 0,066928 | 0,066977 | −0,0000227 |
| topography · dropped_pixels | 255 | 0,017390 / 0,019962 | 0,010423 | 0,006514 | 0,006503 | 0,006498 | 0,006552 | −0,0000156 |
| topography · lakes | 255 | 0,085218 / 0,048272 | 0,071709 | 0,038302 | 0,038216 | 0,038200 | 0,038345 | −0,0001021 |
| topography · random_lines | 255 | 0,030307 / 0,022503 | 0,018482 | 0,010938 | 0,010921 | 0,010916 | 0,010988 | −0,0000222 |
| topography · scan_lines | 255 | 0,033215 / 0,024185 | 0,028521 | 0,016429 | 0,016419 | 0,016413 | 0,016513 | −0,0000165 |

</details>

## Woher kommt der Gewinn?

Die folgenden drei Gruppen sind disjunkt. Jeder Beitrag behält sein Gewicht im Full-Mittel, sodass sich die Beiträge zur gesamten Differenz summieren. „σ geändert“ zählt die Fälle mit mindestens einem geänderten Float32-Wert auf der endgültigen Maske gegenüber D.

| Endgewichte | Fälle | σ geändert A | σ geändert B | Beitrag A − D | Beitrag B − D |
| --- | ---: | ---: | ---: | ---: | ---: |
| Alle aktiv | 1.449 | 587 | 587 | −0,00003403 | −0,00003403 |
| Mindestens zwei aktiv, mindestens ein Nullgewicht | 1.770 | 689 | 689 | −0,00001734 | −0,00001399 |
| Genau eines aktiv | 441 | 164 | 0 | +0,00001202 | 0,00000000 |

Bei durchweg positiven Gewichten stimmen A und B überein. Aus diesen Fällen stammen 70,9 % des B-Gewinns. In 441 Fällen mit nur einem aktiven Mitglied lässt B die Streuung unverändert. A fügt dort in 164 Fällen Unsicherheit hinzu und verschlechtert den Gesamtwert. Insgesamt ändert B die Streuung in 1.276 von 3.660 Fällen.

### Pfade gegen axes

Jede Zeile verwendet für alle Methoden genau dieselben Fälle und Prüfpixel. Hier werden die vertretenen Wiederholungen, Bilder und Zellen **innerhalb** des Pfades gleich gewichtet. Die Werte der Zeilen lassen sich deshalb nicht zu Full addieren. Die Pfade überlappen sich. So kommen in 79 Fällen sowohl gestützte Distanzklassen als auch ein Rückfall auf die Maskenstufe vor. Bei allen 300 KPFM-Fällen greift die Kanalstufe. Ohne Distanzstütze ist B im Mittel besser, auf der Kanalstufe allein geringfügig schlechter als D.

| Pfad | Fälle | H-Pixel | Zellen | axes N / CRPS | SW N | D = F | A | B | P |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Mindestens ein Nullgewicht | 2.211 | 22.547.825 | 30 | 0,064665 / 0,042171 | 0,053755 | 0,032333 | 0,032321 | 0,032315 | 0,032371 |
| Alle aktiv | 1.449 | 17.286.162 | 30 | 0,064058 / 0,041016 | 0,056176 | 0,033495 | 0,033419 | 0,033419 | 0,033479 |
| Genau eines aktiv | 441 | 4.205.616 | 23 | 0,058759 / 0,041623 | 0,044687 | 0,027659 | 0,027692 | 0,027659 | 0,027739 |
| Mindestens zwei aktiv | 3.219 | 35.628.371 | 30 | 0,065620 / 0,042177 | 0,056155 | 0,033518 | 0,033462 | 0,033467 | 0,033521 |
| Distanz gestützt | 3.360 | 36.437.209 | 24 | 0,066371 / 0,043982 | 0,054732 | 0,032827 | 0,032778 | 0,032767 | 0,032844 |
| Distanz fehlt | 379 | 3.396.778 | 20 | 0,062082 / 0,041106 | 0,051294 | 0,033441 | 0,033561 | 0,033251 | 0,033614 |
| ↳ Rückfall Maske | 79 | 25.767 | 14 | 0,059345 / 0,041635 | 0,046496 | 0,032018 | 0,032189 | 0,031746 | 0,032253 |
| ↳ Rückfall Kanal | 300 | 3.371.011 | 6 | 0,068470 / 0,039870 | 0,062492 | 0,036761 | 0,036763 | 0,036763 | 0,036789 |
| b = 1 | 1.440 | 15.868.063 | 30 | 0,066802 / 0,043991 | 0,054965 | 0,032999 | 0,032898 | 0,032874 | 0,033047 |
| b = 0 | 2.220 | 23.965.924 | 30 | 0,066802 / 0,042668 | 0,057047 | 0,033965 | 0,033965 | 0,033965 | 0,033965 |

<details>
<summary>Nur die 1.440 Fälle mit b = 1</summary>

| Pfad | Fälle | H-Pixel | Zellen | axes N / CRPS | SW N | D = F | A | B | P |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Mindestens ein Nullgewicht | 853 | 8.648.728 | 27 | 0,064616 / 0,043416 | 0,051828 | 0,031142 | 0,031116 | 0,031091 | 0,031261 |
| Alle aktiv | 587 | 7.219.335 | 29 | 0,064025 / 0,041099 | 0,056914 | 0,034293 | 0,034093 | 0,034093 | 0,034260 |
| Genau eines aktiv | 164 | 1.515.422 | 18 | 0,073486 / 0,051071 | 0,052847 | 0,030976 | 0,030938 | 0,030976 | 0,031089 |
| Mindestens zwei aktiv | 1.276 | 14.352.641 | 30 | 0,063679 / 0,041124 | 0,054343 | 0,032490 | 0,032343 | 0,032354 | 0,032500 |
| Distanz gestützt | 1.320 | 14.393.828 | 24 | 0,067008 / 0,045144 | 0,053449 | 0,032160 | 0,032033 | 0,032003 | 0,032202 |
| Distanz fehlt | 137 | 1.474.235 | 14 | 0,071672 / 0,045583 | 0,058134 | 0,036772 | 0,036700 | 0,036253 | 0,036858 |
| ↳ Rückfall Maske | 17 | 2.134 | 8 | 0,075983 / 0,050248 | 0,056008 | 0,037101 | 0,036970 | 0,036188 | 0,037197 |
| ↳ Rückfall Kanal | 120 | 1.472.101 | 6 | 0,065925 / 0,039363 | 0,060967 | 0,036334 | 0,036340 | 0,036339 | 0,036406 |

</details>

<details>
<summary>Pfade der eingefrorenen SW-Rekonstruktion einschließlich Teilrückfällen</summary>

Die Biharmonik-Zeilen unter `pixels` und die NLM-Pfade nutzen jeweils nur den betroffenen Teil von H. Ein Pfadname mit mehreren aktiven Mitgliedern gibt die tatsächlich verwendete Kombination an.

| Pfad | Fälle | H-Pixel | Zellen | axes N / CRPS | SW N | D = F | A | B | P |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| `active/biharmonic` | 300 | 1.979.123 | 15 | 0,031604 / 0,023975 | 0,023532 | 0,014355 | 0,014266 | 0,014355 | 0,014315 |
| `active/biharmonic+fourier` | 2 | 8.038 | 2 | 0,123832 / 0,080085 | 0,097509 | 0,059641 | 0,059641 | 0,059641 | 0,059641 |
| `active/biharmonic+fourier+harmonic` | 6 | 95.662 | 3 | 0,111464 / 0,065948 | 0,092175 | 0,060619 | 0,060643 | 0,060640 | 0,060668 |
| `active/biharmonic+fourier+harmonic+nlm` | 149 | 1.705.740 | 6 | 0,090909 / 0,058846 | 0,078312 | 0,048861 | 0,048871 | 0,048871 | 0,048911 |
| `active/biharmonic+fourier+nlm` | 43 | 204.222 | 5 | 0,115444 / 0,070235 | 0,099551 | 0,059522 | 0,059260 | 0,059295 | 0,059462 |
| `active/biharmonic+harmonic` | 428 | 4.370.034 | 20 | 0,067536 / 0,042093 | 0,054364 | 0,031398 | 0,031346 | 0,031357 | 0,031412 |
| `active/biharmonic+harmonic+nlm` | 1.341 | 15.838.364 | 29 | 0,058706 / 0,038447 | 0,051287 | 0,031369 | 0,031293 | 0,031295 | 0,031363 |
| `active/biharmonic+nlm` | 892 | 9.148.595 | 24 | 0,046943 / 0,033687 | 0,039358 | 0,025027 | 0,024939 | 0,025025 | 0,025033 |
| `active/fourier` | 2 | 23.499 | 2 | 0,307933 / 0,241172 | 0,261648 | 0,195728 | 0,195728 | 0,195728 | 0,195728 |
| `active/fourier+harmonic` | 20 | 304.047 | 3 | 0,157767 / 0,099026 | 0,118050 | 0,071014 | 0,070816 | 0,070884 | 0,071107 |
| `active/fourier+harmonic+nlm` | 218 | 2.692.152 | 6 | 0,094292 / 0,060552 | 0,080774 | 0,050412 | 0,050406 | 0,050400 | 0,050409 |
| `active/fourier+nlm` | 43 | 199.427 | 5 | 0,117394 / 0,069722 | 0,100408 | 0,059834 | 0,059739 | 0,059818 | 0,059741 |
| `active/harmonic` | 137 | 2.189.990 | 10 | 0,096235 / 0,063003 | 0,073346 | 0,043491 | 0,043701 | 0,043491 | 0,043742 |
| `active/harmonic+nlm` | 77 | 1.062.090 | 21 | 0,056618 / 0,038039 | 0,052560 | 0,031449 | 0,031460 | 0,031447 | 0,031481 |
| `active/nlm` | 2 | 13.004 | 2 | 0,035976 / 0,027133 | 0,034806 | 0,029010 | 0,029010 | 0,029010 | 0,029010 |
| `biharmonic/depth` | 1.686 | 16.992.324 | 30 | 0,058920 / 0,038334 | 0,050756 | 0,030507 | 0,030427 | 0,030445 | 0,030492 |
| `biharmonic/excursion` | 40 | 597.891 | 11 | 0,091849 / 0,055612 | 0,087875 | 0,051133 | 0,050601 | 0,050655 | 0,050763 |
| `biharmonic/excursion+depth` | 5 | 17.621 | 1 | 0,084746 / 0,048071 | 0,081092 | 0,047157 | 0,047157 | 0,047157 | 0,047157 |
| `biharmonic/pixels/depth` | 966 | 5.688.808 | 17 | 0,091945 / 0,056953 | 0,084515 | 0,051074 | 0,050927 | 0,050944 | 0,050977 |
| `biharmonic/pixels/excursion` | 39 | 483.548 | 12 | 0,088718 / 0,054468 | 0,085081 | 0,050994 | 0,050499 | 0,050549 | 0,050630 |
| `biharmonic/pixels/solved` | 3.133 | 27.177.422 | 30 | 0,061712 / 0,040014 | 0,047184 | 0,028287 | 0,028227 | 0,028232 | 0,028300 |
| `biharmonic/solved` | 1.430 | 15.741.942 | 23 | 0,047731 / 0,032216 | 0,039535 | 0,024288 | 0,024267 | 0,024264 | 0,024319 |
| `checks/2` | 3.660 | 39.833.987 | 30 | 0,066813 / 0,043166 | 0,056302 | 0,033620 | 0,033580 | 0,033572 | 0,033638 |
| `fourier/collinear` | 20 | 254.085 | 6 | 0,071087 / 0,055799 | 0,058547 | 0,037032 | 0,037164 | 0,037139 | 0,037190 |
| `fourier/lattice` | 332 | 3.522.971 | 6 | 0,117795 / 0,070278 | 0,100415 | 0,059673 | 0,059612 | 0,059631 | 0,059614 |
| `fourier/weak_peaks` | 131 | 1.455.731 | 6 | 0,086645 / 0,067235 | 0,066994 | 0,045925 | 0,045958 | 0,045899 | 0,046133 |
| `harmonic/solved` | 2.376 | 28.258.079 | 30 | 0,067345 / 0,043331 | 0,057176 | 0,034043 | 0,033991 | 0,033978 | 0,034047 |
| `inner_fourier/0_fits` | 223 | 2.350.726 | 6 | 0,090672 / 0,071315 | 0,060312 | 0,041538 | 0,042054 | 0,041528 | 0,042180 |
| `inner_fourier/1_fits` | 5 | 75.674 | 3 | 0,209237 / 0,175806 | 0,067634 | 0,039609 | 0,044856 | 0,039757 | 0,044499 |
| `inner_fourier/2_fits` | 342 | 3.663.537 | 6 | 0,126609 / 0,078086 | 0,102860 | 0,061615 | 0,061545 | 0,061574 | 0,061545 |
| `nlm/fallback/both_axes` | 499 | 262.753 | 19 | 0,082154 / 0,057156 | 0,066240 | 0,046334 | 0,046001 | 0,046068 | 0,046285 |
| `nlm/fallback/cutoff_median` | 402 | 5.736.874 | 5 | 0,121680 / 0,071100 | 0,116367 | 0,068280 | 0,068120 | 0,068202 | 0,068240 |
| `nlm/fallback/no_axis_median` | 25 | 210 | 5 | 0,138197 / 0,100894 | 0,066510 | 0,043856 | 0,044066 | 0,044204 | 0,043545 |
| `nlm/fallback/one_axis` | 514 | 603.188 | 10 | 0,056435 / 0,038748 | 0,050653 | 0,031672 | 0,031623 | 0,031624 | 0,031670 |
| `nlm/supported` | 2.757 | 24.260.569 | 30 | 0,061164 / 0,039635 | 0,046001 | 0,027726 | 0,027653 | 0,027658 | 0,027735 |

</details>

## Wie weit reicht die Verbesserung bei Scanabbrüchen?

Tiefe 1 ist die erste Zeile mit Prüfpixeln des Abbruchs. Für den direkten Vergleich über die Tiefe bleiben 484 der 610 Fälle mit Pixeln in allen fünf Bändern. Innerhalb jedes Bandes ist die Auswertung wieder gepaart. Die Aufteilung nach Zeilen unterscheidet sich von den euklidischen Distanzklassen des Kalibrators.

B senkt den CRPS auf diesen Fällen in jedem Band leicht. Die Abdeckung steigt am Anfang von 89,42 auf 90,44 %, ab Zeile 33 nur von 84,35 auf 84,43 %. Die Korrelation mit dem absoluten Fehler beträgt dort 0,0216. Für tiefe Lücken liefert B damit kaum zusätzliche räumliche Information.

| Tiefe · Methode | Fälle | H-Pixel | NRMSE | CRPS | Abdeckung (%) | Kalibrierfehler | r |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1–4 · D | 484 | 421.866 | 0,060782 | 0,034954 | 89,42 | 0,1124 | 0,1621 |
| 1–4 · A | 484 | 421.866 | 0,060782 | 0,034915 | 90,78 | 0,1093 | 0,1980 |
| 1–4 · B | 484 | 421.866 | 0,060782 | 0,034887 | 90,44 | 0,1098 | 0,1831 |
| 1–4 · P | 484 | 421.866 | 0,060782 | 0,035108 | 90,61 | 0,1085 | 0,1594 |
| 5–8 · D | 484 | 421.016 | 0,088428 | 0,051235 | 86,30 | 0,1174 | 0,0472 |
| 5–8 · A | 484 | 421.016 | 0,088428 | 0,051317 | 88,60 | 0,1118 | 0,0999 |
| 5–8 · B | 484 | 421.016 | 0,088428 | 0,051086 | 87,98 | 0,1102 | 0,0764 |
| 5–8 · P | 484 | 421.016 | 0,088428 | 0,051485 | 87,89 | 0,1110 | 0,0405 |
| 9–16 · D | 484 | 838.868 | 0,105170 | 0,060934 | 86,10 | 0,1206 | 0,0108 |
| 9–16 · A | 484 | 838.868 | 0,105170 | 0,061078 | 86,86 | 0,1190 | 0,0582 |
| 9–16 · B | 484 | 838.868 | 0,105170 | 0,060843 | 86,53 | 0,1183 | 0,0362 |
| 9–16 · P | 484 | 838.868 | 0,105170 | 0,061221 | 86,81 | 0,1181 | 0,0096 |
| 17–32 · D | 484 | 1.666.802 | 0,116166 | 0,067946 | 85,17 | 0,1286 | 0,0087 |
| 17–32 · A | 484 | 1.666.802 | 0,116166 | 0,067960 | 85,76 | 0,1277 | 0,0445 |
| 17–32 · B | 484 | 1.666.802 | 0,116166 | 0,067904 | 85,40 | 0,1276 | 0,0229 |
| 17–32 · P | 484 | 1.666.802 | 0,116166 | 0,068079 | 85,61 | 0,1275 | 0,0096 |
| ab 33 · D | 484 | 5.561.789 | 0,130414 | 0,079999 | 84,35 | 0,1403 | 0,0000 |
| ab 33 · A | 484 | 5.561.789 | 0,130414 | 0,079818 | 84,85 | 0,1372 | 0,0382 |
| ab 33 · B | 484 | 5.561.789 | 0,130414 | 0,079970 | 84,43 | 0,1399 | 0,0216 |
| ab 33 · P | 484 | 5.561.789 | 0,130414 | 0,079881 | 84,80 | 0,1375 | 0,0001 |

<details>
<summary>Referenz axes und SW mit constant und mask auf denselben 484 Abbrüchen</summary>

| Tiefe · Methode | Fälle | H-Pixel | NRMSE | CRPS | Abdeckung (%) | Kalibrierfehler | r |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1–4 · axes | 484 | 421.866 | 0,129830 | 0,078363 | 71,12 | 0,1980 | 0,0000 |
| 1–4 · constant | 484 | 421.866 | 0,060782 | 0,035632 | 91,55 | 0,1148 | 0,0000 |
| 1–4 · mask | 484 | 421.866 | 0,060782 | 0,042605 | 96,07 | 0,1465 | 0,0000 |
| 5–8 · axes | 484 | 421.016 | 0,130333 | 0,078976 | 71,14 | 0,1979 | 0,0000 |
| 5–8 · constant | 484 | 421.016 | 0,088428 | 0,051217 | 81,33 | 0,1361 | 0,0000 |
| 5–8 · mask | 484 | 421.016 | 0,088428 | 0,054867 | 91,25 | 0,1342 | 0,0000 |
| 9–16 · axes | 484 | 838.868 | 0,130670 | 0,079254 | 71,61 | 0,1940 | 0,0000 |
| 9–16 · constant | 484 | 838.868 | 0,105170 | 0,061850 | 74,75 | 0,1725 | 0,0000 |
| 9–16 · mask | 484 | 838.868 | 0,105170 | 0,063183 | 88,20 | 0,1251 | 0,0000 |
| 17–32 · axes | 484 | 1.666.802 | 0,132537 | 0,080817 | 71,11 | 0,1966 | 0,0000 |
| 17–32 · constant | 484 | 1.666.802 | 0,116166 | 0,069089 | 70,75 | 0,1960 | 0,0000 |
| 17–32 · mask | 484 | 1.666.802 | 0,116166 | 0,069251 | 85,31 | 0,1304 | 0,0000 |
| ab 33 · axes | 484 | 5.561.789 | 0,140744 | 0,087206 | 70,35 | 0,2001 | 0,0000 |
| ab 33 · constant | 484 | 5.561.789 | 0,130414 | 0,079504 | 67,45 | 0,2228 | 0,0000 |
| ab 33 · mask | 484 | 5.561.789 | 0,130414 | 0,078643 | 82,62 | 0,1396 | 0,0000 |

</details>

<details>
<summary>Alle verfügbaren Abbrüche je Tiefenband mit wechselnder Fallzahl</summary>

| Tiefe · Methode | Fälle | H-Pixel | NRMSE | CRPS | Abdeckung (%) | Kalibrierfehler | r |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1–4 · axes | 610 | 531.932 | 0,131886 | 0,080340 | 71,19 | 0,1981 | 0,0000 |
| 1–4 · D | 610 | 531.932 | 0,060984 | 0,035250 | 89,47 | 0,1160 | 0,1639 |
| 1–4 · A | 610 | 531.932 | 0,060984 | 0,035222 | 90,85 | 0,1124 | 0,2048 |
| 1–4 · B | 610 | 531.932 | 0,060984 | 0,035162 | 90,55 | 0,1129 | 0,1905 |
| 1–4 · P | 610 | 531.932 | 0,060984 | 0,035451 | 90,65 | 0,1119 | 0,1609 |
| 5–8 · axes | 606 | 528.397 | 0,131939 | 0,080466 | 71,43 | 0,1967 | 0,0000 |
| 5–8 · D | 606 | 528.397 | 0,088369 | 0,051376 | 86,44 | 0,1194 | 0,0473 |
| 5–8 · A | 606 | 528.397 | 0,088369 | 0,051481 | 88,85 | 0,1131 | 0,1015 |
| 5–8 · B | 606 | 528.397 | 0,088369 | 0,051187 | 88,31 | 0,1113 | 0,0801 |
| 5–8 · P | 606 | 528.397 | 0,088369 | 0,051666 | 88,05 | 0,1127 | 0,0395 |
| 9–16 · axes | 609 | 1.057.115 | 0,133272 | 0,081353 | 71,61 | 0,1944 | 0,0000 |
| 9–16 · D | 609 | 1.057.115 | 0,105519 | 0,061165 | 86,26 | 0,1213 | 0,0101 |
| 9–16 · A | 609 | 1.057.115 | 0,105519 | 0,061370 | 87,08 | 0,1193 | 0,0571 |
| 9–16 · B | 609 | 1.057.115 | 0,105519 | 0,061060 | 86,70 | 0,1188 | 0,0372 |
| 9–16 · P | 609 | 1.057.115 | 0,105519 | 0,061525 | 87,02 | 0,1186 | 0,0093 |
| 17–32 · axes | 610 | 1.904.288 | 0,134352 | 0,082431 | 71,36 | 0,1957 | 0,0000 |
| 17–32 · D | 610 | 1.904.288 | 0,115140 | 0,067256 | 85,76 | 0,1270 | 0,0069 |
| 17–32 · A | 610 | 1.904.288 | 0,115140 | 0,067347 | 86,37 | 0,1263 | 0,0431 |
| 17–32 · B | 610 | 1.904.288 | 0,115140 | 0,067197 | 86,03 | 0,1256 | 0,0257 |
| 17–32 · P | 610 | 1.904.288 | 0,115140 | 0,067445 | 86,26 | 0,1261 | 0,0084 |
| ab 33 · axes | 488 | 5.584.317 | 0,140942 | 0,087397 | 70,35 | 0,2001 | 0,0000 |
| ab 33 · D | 488 | 5.584.317 | 0,130179 | 0,079714 | 84,47 | 0,1393 | 0,0000 |
| ab 33 · A | 488 | 5.584.317 | 0,130179 | 0,079560 | 84,97 | 0,1362 | 0,0359 |
| ab 33 · B | 488 | 5.584.317 | 0,130179 | 0,079685 | 84,55 | 0,1389 | 0,0216 |
| ab 33 · P | 488 | 5.584.317 | 0,130179 | 0,079606 | 84,92 | 0,1364 | 0,0002 |

</details>

## Nachweis und Rechenaufwand

Am 17.12.2026 um 03:15:09 UTC war der Plan veröffentlicht. Die Wahl wurde um 03:23:52 UTC gespeichert und um 03:24:31 UTC im Issue protokolliert. Der einmalige äußere Vergleich startete danach. Der SHA-256 der Wahldatei einschließlich Zeitstempel lautet `73fc0a4fbeb92ccc3c360e5022943453ee024e085e7190f488dace75236ef999`.

- Manifest v3 `a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615`, Seed 152026. Die [festen Prüfsummen](../research/spreadcal_source.py) binden Quick, Standard und Full an die vorgesehenen Fälle.
- Über alle 3.660 Fall-IDs und Mittelwert-Hashes ist der gemeinsame SHA-256 für alle sieben SW-Reihen `9e69f31fba26f602a10d26a11a267d5a7896b5ee469381b756f0ae246e6f469d`. Der byteweise Vergleich mit #61 und die NRMSE je Fall stimmen überein. Maximale absolute NRMSE-Differenz **0**. Dasselbe gilt für Quick und die 720 Fälle des separaten Standard-Archivs.
- Ein zusätzlicher Vergleich der gespeicherten Werte bestätigte alle neun Metriken je Fall für axes und SW mit C, M und D gegen #32 sowie die Einzelkontrollen gegen #61 einschließlich 570 Fourier-Fällen. Die [Projektmetrik](../trustfill/metrics.py) begrenzt die PSNR weiterhin auf 100 dB.

| Umfang | Fälle | axes aus #61 | SW aus #61 | Zusatzaufrufe A / B | Vergleich mit gespeicherten Bildern |
| --- | ---: | ---: | ---: | ---: | ---: |
| Quick | 30 | 0,10 s | 23,82 s | 0 / 0 | 8,87 s |
| Standard, Teil von Full | 720 | 2,76 s | 719,66 s | 555 / 0 | 106,18 s |
| Full | 3.660 | 13,30 s | 3.439,68 s | 1.053 / 0 | 356,86 s |

Die beiden Spalten aus #61 summieren die damaligen Inferenzzeiten. Die letzte Spalte misst hier die neuen Auswertungsschleifen **aller** Varianten samt Kontrollen und Pfaden. Quick enthält den Zeitversuch, Standard die Speicherung und Rückleseprüfung der Vorhersagen. Einschließlich Eingangsprüfungen dauerte der Befehl für Quick und Full 372,82 s. Separat benötigten die Quellenprüfung 44,74 s, die Wahl 176,79 s und der Bericht 11,36 s. Ein Rechenprozess, ein numerischer Thread, keine GPU. Die Spitze lag bei 509,4 MiB RSS für einen Einzelprozess und 0,75 GiB für den Prozessbaum. Die lokalen Ergebnisse einschließlich Testordnern belegten rund 594 MiB. Parallele Sitzungen können die Zeiten verzerren.

**Zusatzkosten bei der Rekonstruktion.** Von 11.550 möglichen finalen Mitgliedsaufrufen in Full haben 2.765 Gewicht null. Nur 1.053 davon auf 853 Fällen benötigt A bei der tatsächlichen Wahl. B kann alle aktiven Ergebnisse direkt weiterverwenden. Der Archivvergleich selbst lädt die gespeicherten Bilder.

Beim separaten Zeitversuch auf den 30 Quick-Eingaben mit festem (1, 1) wurden die 78 gemeinsamen aktiven Ergebnisse in 4,973 s erzeugt und byteweise gegen die Ablage geprüft. A brauchte zusätzlich 18 Aufrufe in 1,282 s und 0,0238 s für S und die Kombination, zusammen **1,3055 s**. B benötigte null Zusatzaufrufe und **0,0209 s**. Die beiden inneren Prüfmasken wurden nicht neu gerechnet. Dieser Zeitversuch blieb außerhalb der Wertung. Für die tatsächliche Wahl in Quick war b = 0.

## Lokale Vorschau für die Originale

Der [separate Export](../research/spreadcal_export.py) nutzt B aus Standard mit (1, 1) und der Distanzbasis aus Fold 1. Er ist eine Vorschau für den eingefrorenen Fold 0. Es gab keinen gemeinsamen Neufit auf mehreren Folds und keine Änderung bestehender Pakete.

Der Originalexport aus #32 enthält Mittelwerte und Gewichte. Um die fehlenden Einzelbilder zu ergänzen, wurden die 293 aktiven Endvorhersagen einmalig nachgerechnet. Das dauerte mit Verpacken und Rücklesen 24,35 s. Bei allen 122 Originalen stimmt μ byteweise mit #32 überein. Gegenüber der Fold-0-Distanzvorschau stieg σ bei 107 Bildern auf 1.455.515 von insgesamt 1.655.409 fehlenden Pixeln. Bei 15 Bildern mit nur einem aktiven Mitglied blieb σ exakt gleich. Alle fünf Kanäle bestanden die Rückleseprüfung von Reihenfolge, Form, endlichen Werten und positiver Streuung auf den Lücken. Der SHA-256 von `proposal.json` ist `99a5174cacc47ef25419c7ae6ee1438dbf419a04efba924ba779954410322d7d`.

## Grenzen und Reproduktion

Fold 0 ist Standard und für STEM untypisch. Die Basisresultate auf 0 und 1 sowie die Full-Werte aus [#32](finalists.md) waren bekannt. Folds 2–4 enthalten Bilder der Parameterwahl auf Train 0 und sind beschreibend. Die 19 STEM-Kacheln stammen aus nur zwei Frames ohne Einzelzuordnung. Weitere Abhängigkeiten über AFM/PFM-Gruppen hinweg sind möglich. Gruppenauslassungen zeigen Empfindlichkeit gegenüber einzelnen Gruppen, keine statistische Signifikanz. H liegt auf ursprünglich messbaren Stellen. Für die echten Lücken fehlen Zielwerte.

Der [Quellenadapter](../research/spreadcal_source.py) verknüpft den unkalibrierten Cache mit dem [Index von #61](strongweight_oof.md). Er prüft Modell- und Eingabehashes, Seed, Fall-IDs, Rollen, H, Endgewichte sowie die Mischung gegen die hinterlegten Float32-Vorhersagen. Die fünf Prüfsummen der Calibration-Mittelwerte stammen aus #32. Die Wahl verwendet ausschließlich die jeweiligen Calibration-Gruppen. Der Abgleich der äußeren Ergebniszeilen und Vorhersagearchive folgt nach dem Einfrieren. Der [Streuungsterm](../research/spreadcal.py) nimmt beliebige endgültige Mitgliedsbilder und optional ein Gewicht je Mitglied an. [Regionweight](regionweight.md) liefert Gewichte je Region und Mitglied. Variante A lässt sich dort direkt anwenden, B bräuchte zusätzlich die Teilnahme je Pixel. Der [Auswerter](../research/spreadcal_evaluate.py) übernimmt den übergebenen Mittelwert unverändert. Bei einem anderen Ensemble müssen die Herkunftsprüfung, die Pfadzuordnung und die Zeitmessung auf dessen Adapter abgestimmt werden. Hier wurde nur SW geprüft.

Der [Offline-Aufbau](OFFLINE.md) mit `requirements-eval.txt` genügt. Alle Pfade sind Platzhalter. Für `BANK` werden der vollständige #61-Index mit seinen verknüpften Mittelwerten, der Rohcache und die unveränderten drei Laufordner `quick-1a75c1ff27a5e49d`, `standard-b17925b40fdc9bf7` und `full-58d8efdf085e8c1f` von `9d70708` benötigt. `R` ist ein eigener, neuer Laufordner. Die Auswertung nutzt die gespeicherten Bildvorhersagen. Es gibt keinen neuen Runner-Lauf und keinen Serverkontakt.

```bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export NUMEXPR_NUM_THREADS=1 CUDA_VISIBLE_DEVICES=""
D='<lokale Challenge-Daten>'
BANK='<Laufordner von #61>'
R='<eigener Laufordner>'
python -m pytest -q
python -m trustfill prepare --source "$D" --root "$R"
test "$(cat "$R/dataset/manifest.sha256")" = a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615
ARGS=(--source "$D" --root "$R" --bank "$BANK")
python -m research.spreadcal_source "${ARGS[@]}"
python -m research.spreadcal "${ARGS[@]}"
# Erst alle Entscheidungen protokollieren, dann genau ein äußerer Durchgang.
python -m research.spreadcal_evaluate "${ARGS[@]}" --choice "$R"/choices-*.json
python -m research.spreadcal_report "${ARGS[@]}"
```

`verified.json` belegt die Quellen. `choices-*.json` enthält alle Rasterwerte, die gefrorenen Paare und die Kalibrierstände. Der Dateiname bindet den Inhalt einschließlich Zeitstempel. `comparison/quick` und `comparison/full` enthalten die Fallwerte, `comparison/standard` die 720 verlustfrei zurückgelesenen Archive mit einem gemeinsamen SW-Mittelwert, den σ-Karten und axes. Der [Bericht](../research/spreadcal_report.py) erzeugt aus den gespeicherten Fallwerten `comparison/summary.json` mit Teilmengen, Pfaden, Gruppendifferenzen, Zeitmessung und Entscheidung. Keine Ergebnisdatei gehört ins Repository.

Für die optionale Vorschau wird zusätzlich der ursprüngliche strongweight-Export mit konstanter Streuung aus #32 benötigt. `ORIGINALS` zeigt auf das Verzeichnis mit `export.json` und der Kennung `1c61430937fe766ff0628ff4e0a62ccb43092e0de66d96c34f75676bfb4252f5`. Der Export prüft die Entscheidung für B und schreibt ausschließlich nach `$R/preview-B-fold0`.

```bash
ORIGINALS='<unveränderter Originalexport von #32>'
python -m research.spreadcal_export "${ARGS[@]}" --originals "$ORIGINALS"
```
