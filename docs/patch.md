# PatchMatch und Glättung bei größeren Lücken · #18

**Die Glättung allein erreicht 81,8 % des NRMSE-Gewinns gegenüber `axes`.** Auf 720 Standard-Fällen sinkt der NRMSE von 0,071539 auf 0,066786 mit reiner Glättung und auf 0,065732 mit dem bisherigen Gesamtverfahren `patch`. **44,5 % des gesamten Gewinns entfallen auf Cutoff**, darin **31,6 % allein auf STEM-Cutoff** (0,3525 gegenüber 0,4075, nur zwei Ursprungsframes). Ohne Cutoff liegt `patch` bei 0,04579 gegenüber 0,04966 für `axes` und `axes_distance`. Reine Glättung ist dort mit 0,04571 knapp besser.

Auf derselben Stützfläche erklärt die Glättung 77,7 % des Gesamtgewinns, Patch-Start und Bindung zusammen 22,3 %. Die stärkere Bindung hat auf Train bei Lakes und Blobs den Fehler erhöht. Der vorab begrenzte Versuch endet damit.

## Was die Kontrollen messen

| Kürzel | Start in der Lücke | Wo wird 96-mal geglättet? | Bindung an Patch-Werte |
|---|---|---|---|
| `axes` | Achseninterpolation, bei Cutoff Median | Nirgends | Keine |
| `patch_smooth` | `axes` | Alle Lücken, ganz ohne Suche | Keine |
| `patch_support` | `axes` | Nur auf der Stützfläche der Suche | Keine |
| `patch` | Gewichtete Patch-Stimmen, sonst `axes` | Dieselbe Stützfläche | Schwach, kostenabhängig |

Die **Stützfläche** umfasst die fehlenden Pixel mit mindestens einer gültigen Stimme. Die [Kontrollen](../examples/patch_control.py) verwenden denselben Vier-Nachbarn-Schritt wie `patch`. `patch_support` berechnet die Suche nur für die Auswahl der Pixel und verwirft die Quellwerte und Bindungen. Außerhalb der Stützfläche bleiben fehlende Pixel dort wie bei `patch` auf `axes` und tragen nichts zum Nachbarmittel bei. Am Bildrand wird der Randwert wiederholt.

Die reine Glättung entspricht 96 Jacobi-Schritten in Richtung einer diskret harmonischen Interpolation. Sie dient hier als Kontrolle. Leonies [harmonische Interpolation in #16](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/16) ist ein eigener Ansatz. Die feste Schrittzahl garantiert keine Konvergenz.

Jede Rekonstruktion hat zwei getrennt auf Calibration geschätzte Streuungen. `constant` verwendet einen relativen Wert je Kanal. `distance` berücksichtigt zusätzlich Maskenart und Abstand zum nächsten sichtbaren Pixel, bei zu wenigen Kalibriergruppen fällt die Schätzung auf gröbere Stufen zurück. Bei KPFM gibt es nur eine Gruppe. Das Suffix `_distance` ändert allein die Streuung. Die gespeicherten Mittelwerte wurden für jedes Paar auf exakte Gleichheit geprüft.

## Gepaarte Ergebnisse

Alle Verfahren liefen auf denselben 720 Standard- und 30 Quick-Fällen, je fünf Kanäle und sechs Masken. Die Werte sind NRMSE und normierter Gauß-CRPS. Kleinere Werte sind besser. Die letzte Spalte summiert die gespeicherten Inferenzzeiten auf Validation. Beide Kalibrierungen teilen sich die Rohvorhersage.

| Lauf | Rekonstruktion | NRMSE | CRPS konstant | CRPS mit Distanz | Inferenz in s |
|---|---|---:|---:|---:|---:|
| Standard | `axes` | 0,071539 | 0,047561 | 0,044106 | 2,48 |
| Standard | `patch_smooth` | 0,066786 | 0,044577 | 0,041188 | 26,67 |
| Standard | `patch_support` | 0,067027 | 0,044676 | 0,041275 | 91,30 |
| Standard | `patch` | 0,065732 | 0,043145 | 0,039962 | 81,92 |
| Quick | `axes` | 0,053956 | 0,035899 | 0,031979 | 0,09 |
| Quick | `patch_smooth` | 0,050900 | 0,034354 | 0,030502 | 1,08 |
| Quick | `patch_support` | 0,051063 | 0,034370 | 0,030505 | 3,23 |
| Quick | `patch` | 0,050987 | 0,034108 | 0,030509 | 3,25 |

Der NRMSE von `patch` liegt in 26 von 30 Gruppen unter `axes`, in 13 unter der reinen Glättung und in 19 unter der Kontrolle auf gleicher Stützfläche. Gegenüber reiner Glättung verbessert sich `patch` bei Lakes in vier von fünf Kanälen, bei Blobs nur in einem. AFM-Höhe mit Lakes bleibt hinter `axes` (0,052464 gegenüber 0,049820). Der CRPS liegt in 29 Gruppen unter `axes` bei konstanter Kalibrierung. Mit Distanzkalibrierung liegt `patch_distance` in 27 Gruppen unter `axes_distance`.

Der ursprüngliche Vergleich des Gesamtverfahrens mit `axes` ergibt weiter 8,1 % weniger NRMSE und 9,3 % weniger CRPS mit konstanter Kalibrierung. SSIM beträgt 0,66845 / 0,65189. Die 90-%-Abdeckung liegt bei 90,30 % / 89,62 %, bei Cutoff nur bei 64,84 % / 62,22 %.

### Aufteilung des Gewinns

Die Tabelle zieht in jeder Zeile den Fehler des nächsten Schritts vom vorigen ab. Positive Werte sind Verbesserungen. Die Anteile beziehen sich auf den jeweiligen Gesamtgewinn von `axes` bis `patch` bei gleicher Kalibrierung. Sie beschreiben diese Reihenfolge der Vergleiche. Die Wirkung einer anderen Kombination lässt sich daraus nicht ableiten.

| Schritt in Standard | Δ NRMSE | Anteil | Δ CRPS konstant | Δ CRPS mit Distanz |
|---|---:|---:|---:|---:|
| `axes` → reine Glättung | +0,0047526 | 81,8 % | +0,0029838 | +0,0029179 |
| Glättung auf die Stützfläche beschränken | −0,0002402 | −4,1 % | −0,0000986 | −0,0000864 |
| Patch-Start und Bindung auf derselben Fläche | +0,0012945 | 22,3 % | +0,0015309 | +0,0013127 |
| **Gesamt** | **+0,0058069** | **100 %** | **+0,0044162** | **+0,0041442** |

Auf identischer Stützfläche erreicht die Glättung ab `axes` also **77,7 %** des NRMSE-Gewinns. Die restlichen **22,3 %** enthalten den Patch-Start und die fortlaufende Bindung gemeinsam, einschließlich Normierung und Begrenzung auf die sichtbare Spannweite. Nach dem Verlust durch die kleinere Stützfläche beträgt der Nettovorteil von `patch` gegenüber reiner Glättung **0,0010544** bzw. **18,2 %** des Gesamtgewinns. Die CRPS-Vergleiche schließen die jeweils neu auf Calibration bestimmte Streuung ein.

### Verteilung über die Masken

Die vier Einzelwerte je Zeile sind NRMSE. Beim CRPS steht jeweils **`patch` vor `axes`** mit derselben Kalibrierung.

| Standard | Fälle | `axes` | Glättung | Gleiche Stützfläche | `patch` | CRPS konstant | CRPS mit Distanz |
|---|---:|---:|---:|---:|---:|---:|---:|
| Lakes | 120 | 0,081087 | 0,075224 | 0,075308 | 0,074628 | 0,044994 / 0,048916 | 0,044010 / 0,047663 |
| Blobs | 120 | 0,048384 | 0,045474 | 0,045551 | 0,045509 | 0,030342 / 0,032319 | 0,027505 / 0,029184 |
| Cutoff | 120 | 0,180939 | 0,172167 | 0,172591 | 0,165430 | 0,103292 / 0,118212 | 0,100652 / 0,115505 |
| davon STEM | 20 | 0,407477 | 0,385442 | 0,387084 | 0,352497 | 0,240425 / 0,301285 | 0,231216 / 0,290085 |
| Ohne Cutoff | 600 | 0,049659 | 0,045710 | 0,045914 | 0,045793 | 0,031116 / 0,033431 | 0,027824 / 0,029826 |
| Random Lines | 120 | 0,042941 | 0,035768 | 0,036409 | 0,036410 | 0,026678 / 0,029059 | 0,022508 / 0,024768 |
| Scan Lines | 120 | 0,044689 | 0,042178 | 0,042386 | 0,042514 | 0,028900 / 0,030832 | 0,025614 / 0,027224 |
| Dropped Pixels | 120 | 0,031194 | 0,029907 | 0,029915 | 0,029902 | 0,024663 / 0,026030 | 0,019483 / 0,020294 |

Die Aufteilung nach Masken beantwortet eine andere Frage als die nach Verfahrensschritten. Der Beitrag einer Teilmenge ist ihr mittlerer Fehlerunterschied mal Gruppenzahl geteilt durch 30. STEM-Cutoff zählt bereits zu den fünf Cutoff-Gruppen.

| Anteil am Gesamtgewinn | NRMSE beider Kalibrierungen | CRPS konstant | CRPS mit Distanz |
|---|---:|---:|---:|
| Cutoff, fünf Gruppen | 44,5 % | 56,3 % | 59,7 % |
| darin STEM-Cutoff, eine Gruppe | 31,6 % | 45,9 % | 47,3 % |

Bei gleicher Stützfläche stammen sogar **89,1 %** des NRMSE-Vorteils der Patch-Werte gegenüber `patch_support` allein aus STEM-Cutoff. Lässt man nur diese eine Gruppe weg, liegen die übrigen 29 Gruppen bei 0,055844 für `patch` und 0,055798 für reine Glättung. Die 20 STEM-Cutoff-Fälle verteilen sich auf vier Kacheln mit je fünf Maskenreplikaten. Die Zahl unabhängiger Aufnahmen ist dadurch stark begrenzt.

Der direkte Vergleich der bisherigen Variante mit `axes_distance` mischt zwei Kalibrierungen. Im Standard liegt `patch` beim CRPS mit 0,043145 vor `axes_distance` mit 0,044106. Ohne Cutoff kehrt sich das um (0,031116 gegenüber 0,029826). Darum übersteigt der Cutoff-Beitrag von +0,002035 den Gesamtgewinn von +0,000961. Allein STEM-Cutoff trägt +0,001655 bei. Mit derselben Distanzkalibrierung erreichen `patch_distance` und `patch_smooth_distance` ohne Cutoff 0,027824 und 0,027815.

### Laufzeit und Speicher

Je ein CPU-Prozess ohne GPU. Quick dauerte 17,30 s, der einzige gemeinsame Standard-Lauf mit acht Kombinationen 274,79 s einschließlich Calibration, Auswertung und Bericht. Spitzen-RSS im Standard 427,2 MiB, beim Train-Versuch 446,7 MiB und beim Erstellen der Abbildungen 465,4 MiB. Parallelbetrieb kann die Zeiten verzerren.

Die ursprünglichen Rohvorhersagen von `patch` und `axes` wurden wiederverwendet, ebenso je 90 aus Quick für beide Kontrollen. Die gemessenen Inferenzzeiten stammen daher aus unterschiedlichen Zeitfenstern. `patch_support` führt die vollständige Suche aus, um die Stützfläche zu bestimmen. Die ursprünglichen Läufe mit nur `patch` und `axes` dauerten 12,19 s und 173,56 s. Die Inferenzzeiten für `patch` / `axes` bei Lakes, Blobs und Cutoff betragen 11,54 / 0,40 s, 12,53 / 0,43 s und 9,25 / 0,12 s.

## Wie stark binden die Patch-Stimmen?

Für jede Quelle gilt `α = 10⁻⁶ / (Kosten + 10⁻⁶)`. Die Bindung eines Pixels ist das gewichtete Mittel dieser α-Werte. Die Patch-Abstimmung liefert den Startwert. In jedem der 96 Schritte erhält das Pixel den Anteil seiner Bindung aus der Abstimmung und den Rest aus dem Mittel seiner direkten Nachbarn. Messwerte bleiben fest. Die schwache Bindung lässt der Glättung viel Gewicht. In großen Lücken kann selbst nach 96 Schritten noch der Startwert wirken.

**Gegenprobe auf Train.** Die ersten drei Bilder je Kanal in Manifestreihenfolge, sechs Masken und Replikat 0 ergeben 90 Fälle. Die ersten vier Zahlenspalten zeigen den NRMSE. Die letzten beiden beschreiben die Bindung pro gefundenem Quellpatch über alle Treffer der jeweiligen Maskenart.

| Maske | `axes` | Glättung | Gleiche Stützfläche | `patch` | Median α | 99. Perzentil α |
|---|---:|---:|---:|---:|---:|---:|
| Lakes | 0,08037 | 0,07517 | 0,07540 | 0,07675 | 0,000441 | 0,0642 |
| Blobs | 0,05241 | 0,04978 | 0,04981 | 0,04966 | 0,000399 | 0,0819 |
| Random Lines | 0,05087 | 0,04434 | 0,04466 | 0,04465 | 0,000329 | 0,0907 |
| Scan Lines | 0,05176 | 0,04831 | 0,04854 | 0,04867 | 0,000205 | 0,0488 |
| Dropped Pixels | 0,03699 | 0,03565 | 0,03566 | 0,03565 | 0,000248 | 0,0891 |
| Cutoff | 0,12235 | 0,11993 | 0,11995 | 0,11896 | 0,000395 | 0,0812 |

**Ein Versuch mit stärkerer Bindung, nur auf Train von Fold 0.** [Vorab festgelegt](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/18#issuecomment-7780294455) war eine einzige Änderung. Aus der bisherigen Pixelbindung `b` folgt die effektive Kostengröße `c = 1/b − 1` in Einheiten von 10⁻⁶. Pro Eingabe wird `s = max(1, Median(c)/16)` über alle gestützten Lückenpixel bestimmt. Die neue Bindung beträgt `s/(s+c)`. Bei Lakes steigt der Median der Pixelbindung in der Gegenprobe von 0,00083 auf 0,05882, bei Blobs von 0,00092 auf 0,05882. Suche, Stützfläche, Rohstimmen und 96 Schritte bleiben gleich.

| Train-NRMSE, Replikat 0 | `axes` | Glättung | Gleiche Stützfläche | `patch` | Stärker gebunden |
|---|---:|---:|---:|---:|---:|
| Lakes, 74 Fälle | 0,078880 | 0,073063 | 0,073141 | 0,073672 | 0,075835 |
| Blobs, 74 Fälle | 0,050350 | 0,048105 | 0,048155 | 0,048048 | 0,048377 |
| **Primär, zehn Gruppen** | **0,064615** | **0,060584** | **0,060648** | **0,060860** | **0,062106** |

Der [Train-Versuch](../research/patch_train.py) umfasst alle 444 Fälle mit Replikat 0. Entscheidend war vorab das gleichgewichtete Mittel der zehn Lakes- und Blobs-Gruppen. Die stärkere Bindung verändert die Vorhersagen dort messbar (mittlere normierte RMS-Differenz zur alten Variante 0,01267), erhöht aber den NRMSE gegenüber beiden Kontrollen und der alten Variante. Damit endet der Versuch. Diese Variante erhielt keine Kalibrierung und keinen Validierungslauf. Es gab keine weitere Anpassung.

## Suche und Rückfall der bisherigen Variante

Der [Adapter](../examples/patch.py) sucht wie [Barnes et al.](https://gfx.cs.princeton.edu/pubs/Barnes_2009_PAR/index.php) zufällig nach Verschiebungen und übernimmt gute Vorschläge von Nachbarn. [PyPatchMatch 2.2.0](https://pypi.org/project/PyPatchMatch/2.2.0/) (MIT) dokumentiert 8-Bit-RGB-Eingaben. Das würde kleine Unterschiede der Messwerte quantisieren. [NumPy-Fenster](https://numpy.org/doc/stable/reference/generated/numpy.lib.stride_tricks.sliding_window_view.html) und [SciPy-Faltung](https://docs.scipy.org/doc/scipy/reference/generated/scipy.ndimage.convolve.html) erlauben die maskierte Suche und Randanpassung lokal mit den vorhandenen Abhängigkeiten.

1. Sichtbare Werte auf ihre Spannweite normieren. Zielpatches von 21 × 21 Pixeln liegen auf einem Vierer-Raster. Zwei zufällige Startvorschläge, drei Durchgänge mit wechselnder Richtung und eine Suche mit halbiertem Radius benutzen ausschließlich den Fallseed.
2. Quelle und Ziel brauchen mindestens zwölf gemeinsam sichtbare Positionen, mindestens ein Viertel der sichtbaren Zielstützen und mindestens einen messbaren Beitrag zu einer Lücke. Die Kosten sind die Varianz der Differenzen plus 5 % ihres quadrierten Mittelwerts, geteilt durch den Anteil gemeinsamer Stützen.
3. Überlappende Quellen stimmen nur mit gemessenen Werten ab. Der mittlere Niveauunterschied korrigiert ihren Versatz. Räumliche Nähe zum Patchzentrum und niedrige Kosten erhöhen das Gewicht. Die geglätteten Schätzungen werden auf die sichtbare Spannweite begrenzt.
4. Ohne Stimme übernimmt der Adapter pixelweise [`axes`](../trustfill/reference.py), bei Scanabbruch also den Median. Schätzungen werden nie zu Messungen oder Patchquellen. Pixel ohne Stimme bleiben auch aus der Glättung ausgeschlossen. Ein vollständig unbeobachtetes Bild lässt keine Schätzung zu.

Bei der ursprünglichen Wahl der Patchgröße auf den 74 Train-Bildern (Lakes, Replikat 0) deckten 21 × 21 Pixel große Patches im Vierer-Raster im Kanalmittel 98,15 % der Zielpixel ab (NRMSE 0,07367). Mit 13 × 13 Pixeln im Dreier-Raster waren es 88,68 % (NRMSE 0,07325). Für die größeren Lücken gab die Abdeckung den Ausschlag.

## Rückfälle auf denselben Zielpixeln

Der [Diagnosebericht](../research/patch_report.py) liest die gepackten Rückfallbits in der Reihenfolge von `x.mask` und beschränkt die Auswertung auf die Zusatzmaske H. Die Zahlenpaare vergleichen **`patch` / `axes`** auf denselben Pixeln mit jeweils konstanter Kalibrierung pro Kanal. Eine vorhandene Stimme bestimmt die Stützfläche, ihre Wirkung kann trotzdem sehr klein sein. Nur vertretene Fälle und Gruppen zählen. Die Fallzahlen der Pixelpfade überschneiden sich. Pixelanteile beziehen sich auf alle Ziele der jeweiligen Auswahl.

| Standard-Pfad | Fälle | Zielpixel | Anteil | NRMSE | CRPS |
|---|---:|---:|---:|---:|---:|
| Mit Stimme, gesamt | 720 | 6.413.209 | 81,06 % | 0,054402 / 0,068242 | 0,035419 / 0,044832 |
| Rückfall gesamt | 554 | 1.498.034 | 18,94 % | 0,078934 / 0,078934 | 0,053157 / 0,053499 |
| Lakes mit Stimme | 120 | 289.725 | 98,52 % | 0,074521 / 0,081020 | 0,044927 / 0,048870 |
| Lakes mit Rückfall | 51 | 4.351 | 1,48 % | 0,078265 / 0,078265 | 0,052594 / 0,052712 |
| Blobs mit Stimme | 120 | 132.412 | 98,92 % | 0,045413 / 0,048316 | 0,030315 / 0,032298 |
| Blobs mit Rückfall | 70 | 1.445 | 1,08 % | 0,040468 / 0,040468 | 0,029798 / 0,030610 |
| Cutoff mit Stimme | 120 | 457.514 | 24,05 % | 0,098463 / 0,161755 | 0,057154 / 0,101993 |
| Cutoff mit Median | 120 | 1.444.870 | 75,95 % | 0,184165 / 0,184165 | 0,123857 / 0,122891 |
| Rückfall bei allen Masken außer Cutoff | 434 | 53.164 | 0,88 % | 0,057888 / 0,057888 | 0,039017 / 0,039621 |

Auf H kamen 166 Fälle ohne Rückfall aus (19 Gruppen, NRMSE 0,050222 / 0,054121, CRPS 0,033259 / 0,035560). 554 Fälle waren gemischt (30 Gruppen, 0,063791 / 0,069517 und 0,042140 / 0,046500). Kein Fall bestand nur aus Rückfällen. Auf Rückfallpixeln stimmen die Mittelwerte exakt überein. CRPS-Unterschiede dort stammen allein aus der separaten Kalibrierung.

Bei Quick gab es 316.277 Pixel mit Stimme in 30 Fällen (NRMSE 0,044200 / 0,050385, CRPS 0,030932 / 0,034169) und 73.507 Rückfallpixel in 23 Fällen (0,080792 / 0,080792 und 0,049012 / 0,049504).

Auf denselben Pixeln liefert die reine Glättung bei den Rückfällen eigene Schätzungen. Bei `patch_support` gilt derselbe Rückfall wie bei `patch`. Die Vierergruppen zeigen **`patch` / `patch_support` / `patch_smooth` / `axes`**. Die Distanzspalte verwendet jeweils die `_distance`-Variante.

| Standard-Pfad | Fälle | NRMSE | CRPS mit Distanz |
|---|---:|---:|---:|
| Mit Stimme | 720 | 0,054402 / 0,060506 / 0,060473 / 0,068242 | 0,032604 / 0,036227 / 0,036236 / 0,041370 |
| Rückfall | 554 | 0,078934 / 0,078934 / 0,070244 / 0,078934 | 0,051130 / 0,051148 / 0,046332 / 0,051394 |
| Cutoff mit Stimme | 120 | 0,098463 / 0,134489 / 0,134556 / 0,161755 | 0,056768 / 0,078341 / 0,078474 / 0,099286 |
| Cutoff mit Rückfall | 120 | 0,184165 / 0,184165 / 0,183146 / 0,184165 | 0,119934 / 0,120144 / 0,119209 / 0,119993 |

## Nahtfehler und unpassende Strukturen

Für jede horizontale oder vertikale Nachbarschaft messen wir den **positiven Kontrastüberschuss** `max(0, |Δ Schätzung| − |Δ Wahrheit|) / Spannweite`. Die Naht verbindet H mit einem sichtbaren Pixel. Im Inneren müssen beide Pixel zu H gehören und Stimmen haben. Die Tabelle mittelt über Kanten, jede zählt einmal. Die letzte Spalte zählt Kanten, deren Überschuss bei `patch` mindestens fünf Prozentpunkte der Spannweite höher ist als bei `axes`. Die Diagnose erfasst keine zu stark geglätteten Kanten.

| Standard | Kanten | Mittlerer Überschuss `patch` / `axes` | Deutlich schlechter |
|---|---:|---:|---:|
| Lakes, Naht | 49.679 | 0,005347 / 0,006632 | 50 |
| Blobs, Naht | 89.989 | 0,004736 / 0,005418 | 39 |
| Lakes, innen | 507.730 | 0,000951 / 0,003712 | 2 |
| Blobs, innen | 198.101 | 0,001608 / 0,003550 | 6 |

Beim ursprünglichen Vergleich mit `axes` tauchten zwei vermeintliche Kopierfehler auf. Der größte Teil des Sprungs entsteht in beiden Beispielen schon durch die Glättung. Eine zweite Auswahl verlangt deshalb, dass der Betrag des Kontrasts auch die beiden Glättungskontrollen übertrifft.

Der Bericht sucht je Fall und Achse die stärkste Überhöhung gegenüber den genannten Vergleichswerten und der Wahrheit bei höchstens 1 % wahrem Kontrast. Aus diesen Kandidaten wählt er pro Maskentyp den größten Überschuss mit einer nachprüfbaren Quelle. Dazu wiederholt er die Suche mit demselben Seed. Die rohe Abstimmung und mindestens eine Messquelle für beide Pixel müssen das Vorzeichen der geschätzten Kante haben und mindestens so stark sein. Die gezielt gewählten Beispiele zeigen mögliche Fehler, keine Häufigkeiten.

| Auswahl | Bild · Maske und Replikat | Pixelpaar | Wahrheit | `axes` | Glättung | Gleiche Stützfläche | `patch` | Rohe Abstimmung | Quellversatz · Kontrast |
|---|---|---|---:|---:|---:|---:|---:|---:|---|
| Gegen `axes` | `afm_height_0011` · Lakes 0 | (136, 157) → (137, 157) | 0,495 | 0,511 | 4,415 | 4,415 | 4,695 | 16,255 | (+15, −8) · 6,679 |
| Gegen `axes` | `pfm_amplitude_0011` · Blobs 0 | (119, 69) → (119, 70) | 0,128 | −0,504 | −4,809 | −4,809 | −4,813 | −8,742 | (−8, +134) · −15,655 |
| Gegen beide Kontrollen und `axes` | `topography_0033` · Lakes 3 | (189, 88) → (189, 89) | 0,288 | −0,274 | 0,276 | 0,284 | 2,245 | 3,001 | (−13, −41) · 3,001 |
| Gegen beide Kontrollen und `axes` | `pfm_amplitude_0011` · Blobs 0 | (177, 131) → (178, 131) | −0,308 | −0,583 | −2,018 | −2,019 | −2,599 | −4,473 | (−59, −105) · −3,224 |

Kontraste in Prozent der Spannweite, Zeile und Spalte ab null. Bei `topography_0033` beträgt der Sprung nach Glättung auf identischer Stützfläche 0,284 %. Mit den Patch-Werten steigt er auf 2,245 %, obwohl die Messung nur 0,288 % zeigt. Bei `pfm_amplitude_0011` verstärken die Patch-Werte den zweiten Sprung um 0,580 Prozentpunkte im Betrag. Die Beiträge einer einzelnen Quelle lassen sich bei überlappenden Stimmen und Glättung nicht isolieren.

## Reproduktion

Voraussetzungen und Datenrollen stehen in der [Offline-Anleitung](OFFLINE.md). Ab Repository-Stamm mit den lokalen Archiven ausführen. Die Variablen bezeichnen frei wählbare lokale Verzeichnisse.

```bash
SOURCE=challenge/data
OUT=runs/patch
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python -m trustfill prepare --source "$SOURCE" --root "$OUT"
python -m research.patch_train --source "$SOURCE" --root "$OUT"
for mode in quick standard; do
  python -m trustfill run --source "$SOURCE" --root "$OUT" --config configs/patch.json \
    --mode "$mode" --workers 1 --no-plots
done
# Beide Kennungen bei Bedarf an die lokalen Ausgaben anpassen.
RUN="$OUT/standard-8ca1ff8233c8efdd"
python -m research.patch_report "$OUT/quick-5bccc41a38c7a125"
python -m research.patch_report "$RUN"
python -m trustfill plot "$RUN" --case afm_height/afm_height_0011/lakes/0
python -m trustfill plot "$RUN" --case pfm_amplitude/pfm_amplitude_0011/blobs/0
python -m trustfill plot "$RUN" --case topography/topography_0033/lakes/3
python -m pytest -q
```

- [Konfiguration](../configs/patch.json) und Kontrollen bei `cd59514327f4b9498490782fdf5249d4477ad3e6`, Seed 152026, Python 3.14.4 und `requirements-eval.txt`. Quick `quick-5bccc41a38c7a125`, Standard `standard-8ca1ff8233c8efdd`. Laufkennungen hängen auch von der Umgebung ab.
- v3-Manifest `a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615`. Fold 0, 74 Train-, 24 Calibration- und 24 Validation-Bilder. Auf Validation pro Bild sechs Maskentypen mit je fünf Wiederholungen in Standard. Der Bericht mittelt zuerst Wiederholungen, dann Bilder, dann die 30 Gruppen gleichgewichtet.
- Die ursprünglichen Läufe bei `7154eb46405cc726399b960e05f8e77e64550cbd` bleiben erhalten (`quick-8f6ab4c5b16ecc57` und `standard-1d3379371469ac23`). Der [ursprüngliche Bericht](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/blob/58f2f8e61c0774f6462b6692ccee77d5b639b2de/docs/patch.md) dokumentiert den gemeinsamen Effekt von Suche und Glättung. Alle gespeicherten Mittelwerte und Streuungen für `patch` und `axes` stimmen in den beiden Vergleichen exakt überein.
- Weitere Abhängigkeiten über AFM/PFM-Nummern hinweg sind möglich. Die Zuordnung der 19 STEM-Kacheln zu den zwei Frames ist unbekannt. Die Zahlen sind lokale Entwicklungsvergleiche auf zusätzlich verdeckten Messungen. Vorhersagen und Abbildungen bleiben lokal.
