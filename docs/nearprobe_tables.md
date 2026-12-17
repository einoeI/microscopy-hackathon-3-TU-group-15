# Lochnähe 2 · Einzelvergleiche zu #78

[Befund und Reproduktion](nearprobe.md) · [Geometrie](#geometrie-auf-train-0) · [Auswahl](#auswahl-auf-train) · [Vergleiche](#gepaarte-vergleiche) · [Pfade](#rückfälle-und-sonderpfade)

## Was wurde verändert?

[Versuchsplan](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/78#issuecomment-7793175525) · [Ergänzung zur Formtreue](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/78#issuecomment-7793214212) · [Erste Messung](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/78#issuecomment-7793335268)

Die [Methode](../examples/nearprobe.py) sieht nur B = M ∪ H und die übrigen Messungen. Sie kann eine ursprüngliche Lücke M und eine künstliche Lücke H nicht auseinanderhalten. Bei der Selbstprüfung verdeckt sie eine zusätzliche bekannte Menge I. Die Kandidaten sehen B ∪ I. Erst der Vergleich mit den zurückgehaltenen Messungen auf I ergibt die Gewichte. Danach stehen die Werte auf I wieder zur Verfügung.

- **Kopieren.** Die [Platzierung](../examples/nearprobe_masks.py) findet 8-zusammenhängende Komponenten mit [SciPy label](https://docs.scipy.org/doc/scipy/reference/generated/scipy.ndimage.label.html), für Scanlinien zusammenhängende Bänder vollständig fehlender Zeilen. Eine [Kreuzkorrelation](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.correlate.html) zählt die gültigen Punkte je Verschiebung. Bei Zeilenbändern sind nur vertikale Verschiebungen zugelassen. So lassen sich ganze Formen bis 48 px Versatz ohne Spiegeln, Drehen oder Umklappen prüfen. Die Grenze greift die größere Reichweite aus [#77](nearweight.md) auf.
- **Form vor Nähe.** Zuerst große Lücken behandeln. Eine vollständige Kopie hat Vorrang. Andernfalls müssen mindestens 80 % der Fläche nach Ausschluss von Randüberständen, Puffer und belegten Stellen erhalten bleiben. Innerhalb beider Stufen gewinnt die kürzeste euklidische Verschiebung. Bei Gleichstand entscheidet der Seed aus 78, Fallseed und Prüfindex. Für jede weitere Maske die bereits verwendete Verschiebung dieser Lücke ausschließen. Zwischen verschiedenen Kopien bleibt mindestens ein Pixel frei.
- **Puffer und Ersatz.** Jeder kopierte Punkt hat [euklidischen Abstand](https://docs.scipy.org/doc/scipy/reference/generated/scipy.ndimage.distance_transform_edt.html) g ≥ 4 px zum nächsten Pixel von B. Das lässt drei Messpixel auf einer Achse frei. Die Fläche jeder Prüfmaske ist durch den zugehörigen Zufallsvorschlag begrenzt. Rest aus diesem Vorschlag mindestens vier Pixel von den Kopien entfernt ergänzen, bei Zeilen nur ganze vorgeschlagene Zeilen übernehmen. Ersatzpixel dürfen näher an B liegen. Findet keine Kopie Platz, gilt der unveränderte Zufallsvorschlag. Die Zahl der Prüfpixel kann kleiner als bei Zufall ausfallen. Cutoff bleibt ein einseitiger Horizont. Für verstreute Einzelpixel fehlt ein zusammenhängender Rand, dessen Kopie die Aufgabe gut beschreibt.
- **Vergleich.** Die Zufallskontrolle verwendet denselben Präfix aus [inner_masks](../examples/selfweight.py), zwei oder vier Prüfmasken und jeweils dasselbe r wie ihre Ringvariante. Die ersten beiden Zufallsmasken stammen aus #76/#77. Zusätzliche innere Vorhersagen liegen unter dem Hash der sichtbaren Eingabe, äußere Einzelmittel in der Ablage aus #61. Die Beschränkung in `strongweight.build` bleibt unverändert.
- **Gewichte.** Wie in [#61](strongweight.md) bleiben harmonic, biharmonic und NLM, dazu Fourier nur bei STEM. Jede Prüfmaske erhält unabhängig von ihrer Fläche dasselbe Gewicht. Dafür wird je Prüfmaske die gewichtete Summe der äußeren Produkte der normierten Residuen durch Σω geteilt. Der Simplexlöser normiert die gemittelte Matrix über ihre mittlere Diagonale, Ridge bleibt 0,02. Für ω = 1 entfällt der Tiefenabgleich. Für ω = r gilt [#77](../examples/nearweight.py) mit den Klassengrenzen 2, 4, 8, 16, 32 px und auf 0,2 bis 5 begrenztem Quotienten aus Ziel- und Prüfanteil. Die Anregung zum Distanzabgleich stammt aus [kNNDM](https://gmd.copernicus.org/articles/17/5897/2024/). Für r zählt bei Cutoff wie in #77 die Zeilentiefe hinter der letzten Messung. Die Geometriediagnose misst d durchgehend euklidisch. Nach Normierung jeder Prüfmaske auf Summe eins werden die Gewichte verkettet. Bei n_eff = (Σω)² / Σω² unter 64 gilt die Mischung aus #61 mit zwei ungewichteten Zufallsmasken, bei Nullverlust das arithmetische Mittel.

## Welche Geometrien rechtfertigen den Ring?

Auf Train 0 liegen 370 Fälle je Maskenart vor. Die beiden ursprünglichen Prüfmasken stimmten in allen 4.440 Vergleichen mit der Ablage überein. Das 90. Perzentil von g je Fall über beide Masken hat je nach Typ einen Median von 1,41 bis 14,31 px. Für Blobs und Lakes liegt dieser Wert über der ersten Stichprobenschätzung. Die vollständige [Nachmessung in #77](nearweight.md#frühdiagnose-für-78-und-79) liefert dieselben Werte.

Die [Diagnose](../research/nearprobe_geometry.py) vergleicht je Prüfmaske I mit B die Verteilung von vier Merkmalen. Dazu gehören die Tiefe d zur nächsten Messung nach Verdecken, log₂ der Komponentenfläche, der belegte Anteil des umschließenden Rechtecks und dessen kurze durch lange Seite. Für jedes Merkmal zählt ein zufällig gezogenes Lückenpixel, große Komponenten zählen also häufiger. Die [Wasserstein-1-Distanz](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.wasserstein_distance.html) misst die Abweichung von B. Gemittelt wird über vier Prüfmasken je Fall. Nur eine kleinere Distanz bei mindestens einem Merkmal mit Vorsprung über der Auslassungsspannweite und gleichbleibendem Vorzeichen aktiviert den Ring für diesen Maskentyp. g allein entscheidet nie. Diese Regel wird für jede Rotation ausschließlich auf ihrem eigenen Train angewandt.

[Messwerte zu g, d, Größe und Form je Maskenart](#geometrie-auf-train-0)

- Bei **Lakes** liegt die Verteilung der Prüftiefen um 0,607 px näher an der Verteilung in B. Gleichzeitig steigt das mediane 90. Perzentil von g über die ersten beiden Prüfmasken von 14,31 auf 15,00 px. Die Kopien sind hier im Schnitt flacher, passen aber fallweise in allen vier Verteilungen besser.
- Bei **Blobs** passen Tiefe, Größe und Seitenverhältnis besser, bei **zufälligen Linien** nur Tiefe und Seitenverhältnis. Bei **Scanlinien** verbessert sich kein Merkmal belastbar. Nur 439 von 1.480 vorgeschlagenen Masken enthalten überhaupt eine Bandkopie. Alle fünf Aufteilungen wählen daher die ersten drei Maskenarten für den Ring. Scanlinien, Einzelpixel und Cutoff behalten ihre Zufallsplatzierung.
- Über alle 3.660 vorbereiteten Fälle liegen bei Blobs 65,7 %, bei Lakes 51,4 % und bei zufälligen Linien nur 4,5 % der Prüfpixel außerhalb des jeweils gepaarten Zufallsvorschlags. Der Anteil ist die Summe der Pixel in Ring ∖ Zufall geteilt durch die Summe aller Ringpixel über die vier Masken und alle Fälle der Maskenart. Bei den drei übrigen Maskenarten sind nach der Geometrieentscheidung beide Platzierungen identisch.
- Formtreue ist kein verlässliches Maß für den Vorhersagefehler. Bei Lakes und Blobs erhöht der Ring auf Train 0 mit vier Prüfmasken und r die NRMSE um 0,000127 bzw. 0,000121 gegenüber dem gleich großen Zufallsvergleich.

## Helfen vier Prüfmasken?

[Train-Auswahl und Auslassungen](#auswahl-auf-train) · [Früher Stopp](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/78#issuecomment-7793653497) · [Festlegung vor der ersten Validation](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/78#issuecomment-7793899442)

Auf Train 0 verbessert sich die NRMSE mit vier statt zwei Zufallsmasken **ohne r** von 0,056059 auf 0,055943. Die Differenz von −0,000116 ist größer im Betrag als die Spannweite von 0,000038. Ohne STEM bleiben −0,000112, ohne Cutoff −0,000061. Die stärksten Beiträge kommen von Cutoff und Lakes. Für STEM-Cutoff allein gibt es bei dieser Frage **keinen belastbaren Unterschied**. Die vier weiteren Trainingsmengen zeigen ebenfalls einen Vorteil für vier Prüfmasken, auch ohne STEM. Sie überschneiden sich mit Train 0.

Je Außenfold bleiben Validation k und Calibration (k+1) mod 5 von der Wahl ausgeschlossen. Die Auswahl mittelt die NRMSE der drei Train-Folds erst über Wiederholungen, dann über Bilder und dann über alle 30 Zellen gleich. Innerhalb von 0,1 % des Minimums gilt die Reihenfolge zwei, zwei mit r, vier, vier mit r. Die Kontrolle übernimmt die Wahl, ohne selbst nach dem besten r zu suchen. Der direkte Vergleich mit den gespeicherten Verlusten für zwei Zufallsmasken aus #61 und dem reinen r aus #77 stimmt auf jeder Train-Aufteilung fallweise exakt überein.

Auf Train 0 schlägt keine der vier Ringvarianten ihre Kontrolle und strongweight. Damit greift der frühe Stopp. Nur die je Fold gewählte Ringregel und ihre Kontrolle werden neu mit axes ausgeführt. strongweight, nearweight und die Einzelkontrollen stammen aus den früheren, auf Fallgleichheit geprüften Läufen. **Fold 1 bevorzugt im freien Vergleich strongweight vor dem Ring** nach der 0,1-%-Regel. Dasselbe gilt für den separaten Quick-Test. Die feste Zufallskontrolle schlägt strongweight in allen fünf Trainingsmengen außerhalb dieses Toleranzbereichs.

## Geometrie auf Train 0

Je 370 Fälle. Die ersten zwei Prüfmasken eines Falls werden für g zusammengelegt. Angegeben ist der Median der fallweisen Perzentile in Pixeln. Zuerst Zufall, dann der Ringvorschlag einschließlich seiner Rückfälle, noch vor der Entscheidung über die Maskenart. Die letzten beiden Spalten beziehen sich auf alle vier Vorschläge je Fall.

| Maskenart | g50 Zufall / Ring | g90 Zufall / Ring | Mit Kopie / 1.480 | Ring aktiv |
| --- | ---: | ---: | ---: | ---: |
| Blobs | 5,00 / 6,71 | 14,09 / 11,70 | 1.172 | ja |
| Lakes | 5,38 / 6,00 | 14,31 / 15,00 | 988 | ja |
| Zufällige Linien | 3,08 / 3,08 | 9,35 / 9,35 | 520 | ja |
| Scanlinien | 1,00 / 1,00 | 2,00 / 2,00 | 439 | nein |
| Einzelpixel | 1,00 / 1,00 | 1,41 / 1,41 | 0 | nein |
| Cutoff | 5,00 / 5,00 | 12,76 / 12,76 | 0 | nein |

Für die folgenden Merkmale jeweils Ziel B / Zufall / Ring. Alle vier Prüfmasken gehen mit gleichem Gewicht ein. Innerhalb der Maske zählt jedes Pixel, danach werden Wiederholungen, Bilder und Datensätze gemittelt. Bei Scanlinien beschreibt die Form ganze Zeilenbänder. d misst die Tiefe in Pixeln, A die Fläche der jeweiligen zusammenhängenden Komponente in Pixeln.

| Maskenart | d | log₂ A | Füllgrad | Kurze / lange Seite |
| --- | ---: | ---: | ---: | ---: |
| Blobs | 5,36 / 1,99 / 2,05 | 9,43 / 5,26 / 6,16 | 0,516 / 0,676 / 0,676 | 0,661 / 0,788 / 0,731 |
| Lakes | 6,09 / 5,24 / 4,50 | 10,33 / 8,43 / 8,39 | 0,549 / 0,727 / 0,712 | 0,629 / 0,565 / 0,559 |
| Zufällige Linien | 4,59 / 1,28 / 1,31 | 13,02 / 6,12 / 5,94 | 0,284 / 0,548 / 0,569 | 0,986 / 0,379 / 0,393 |
| Scanlinien | 3,47 / 2,80 / 2,80 | 9,79 / 8,39 / 8,38 | 1,000 / 0,949 / 0,947 | 0,030 / 0,006 / 0,006 |
| Einzelpixel | 3,50 / 1,06 / 1,06 | 9,90 / 1,79 / 1,79 | 0,480 / 0,654 / 0,654 | 0,853 / 0,774 / 0,774 |
| Cutoff | 34,33 / 22,59 / 22,59 | 13,07 / 11,33 / 11,33 | 0,774 / 0,956 / 0,956 | 0,518 / 0,206 / 0,206 |

Entscheidend ist die Übereinstimmung der Verteilungen. Δ Wasserstein-1-Distanz Ring minus Zufall / Spannweite über die 57 Auslassungen. Fett markierte Merkmale passen nach der vorab festgelegten Regel besser zur echten Geometrie.

| Maskenart | Tiefe | log₂ A | Füllgrad | Seitenverhältnis |
| --- | ---: | ---: | ---: | ---: |
| Blobs | **−0,1207 / 0,0332** | **−0,3841 / 0,1803** | +0,0123 / 0,0069 | **−0,0441 / 0,0119** |
| Lakes | **−0,6065 / 0,1286** | **−0,2758 / 0,0476** | **−0,0063 / 0,0031** | **−0,0260 / 0,0046** |
| Zufällige Linien | **−0,0246 / 0,0068** | +0,1842 / 0,0559 | +0,0203 / 0,0052 | **−0,0139 / 0,0044** |
| Scanlinien | +0,0042 / 0,0027 | +0,0112 / 0,0016 | +0,0021 / 0,0004 | 0,0000 / 0,0000 |
| Einzelpixel | 0,0000 / 0,0000 | 0,0000 / 0,0000 | 0,0000 / 0,0000 | 0,0000 / 0,0000 |
| Cutoff | 0,0000 / 0,0000 | 0,0000 / 0,0000 | 0,0000 / 0,0000 | 0,0000 / 0,0000 |

## Auswahl auf Train

NRMSE über 30 Zellen, je Spalte Ring / gleich viele Zufallsmasken. Die erste Zufallsspalte enthält strongweight. r bezeichnet nur den Tiefenabgleich. Frei stellt strongweight vor die vier Ringverfahren, wenn es höchstens 0,1 % über dem besten Wert dieser fünf Verfahren liegt. Die Kontrolle folgt der Ringwahl, sie hat keine eigene Suche.

| Außenfold | Fälle | 2 | 2+r | 4 | 4+r | Wahl | Frei |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 2.220 | 0,0560952 / 0,0560588 | 0,0560464 / 0,0560063 | 0,0559899 / 0,0559426 | 0,0558965 / 0,0558516 | 4+r | 4+r |
| 1 | 2.220 | 0,0568588 / 0,0567882 | 0,0568427 / 0,0567732 | 0,0567816 / 0,0567128 | 0,0567435 / 0,0566799 | 4 | #61 |
| 2 | 2.220 | 0,0557649 / 0,0556986 | 0,0557346 / 0,0556579 | 0,0556463 / 0,0555903 | 0,0556184 / 0,0555481 | 4 | 4 |
| 3 | 2.160 | 0,0558758 / 0,0558185 | 0,0558169 / 0,0557369 | 0,0556999 / 0,0556455 | 0,0556145 / 0,0555338 | 4+r | 4+r |
| 4 | 2.160 | 0,0573670 / 0,0573342 | 0,0572924 / 0,0572366 | 0,0572341 / 0,0571797 | 0,0571306 / 0,0570554 | 4+r | 4+r |

Ab hier alle Differenzen und Spannweiten in Millionsteln. Negative Differenzen sprechen für die zuerst genannte Methode. Die Klammer reicht vom kleinsten bis zum größten Wert nach Auslassen einer ganzen Herkunftsgruppe. Nur Auslassungen mit unveränderten Zellen gehen ein. † bedeutet **kein belastbarer Unterschied** bei einem Betrag höchstens so groß wie die Spannweite, Vorzeichenwechsel oder fehlenden Auslassungen. Die Rechnungen verwenden ungerundete Werte.

### Vier minus zwei Zufallsmasken

Gepaarte Δ NRMSE je Train. Die fünf Trainingsmengen überlappen. Das sind keine fünf unabhängigen Tests.

| Außenfold | Auslassungen | Ohne r | Spannweite | Mit r | Spannweite | Ohne r, ohne STEM |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 57/57 | −116,3 [−126,6 … −88,2] | 38,4 | −154,7 [−162,5 … −111,5] | 51,0 | −111,8 [−121,3 … −80,7] |
| 1 | 58/58 | −75,4 [−83,4 … −65,4] | 18,0 | −93,2 [−101,4 … −79,5] | 21,8 | −79,4 [−88,5 … −67,5] |
| 2 | 57/57 | −108,4 [−115,0 … −92,9] | 22,1 | −109,8 [−116,7 … −95,8] | 21,0 | −93,5 [−101,8 … −81,9] |
| 3 | 55/55 | −173,0 [−186,3 … −148,3] | 37,9 | −203,1 [−220,8 … −159,4] | 61,3 | −139,5 [−156,1 … −109,1] |
| 4 | 55/55 | −154,6 [−167,9 … −128,1] | 39,8 | −181,2 [−197,2 … −135,9] | 61,3 | −139,0 [−155,6 … −108,6] |

### Zwei Fragen auf Train 0

Jeweils Δ NRMSE mit Auslassungsbereich. Die letzte Spalte verwendet vier Prüfmasken und r auf beiden Seiten. Für die Zelle STEM-Cutoff ist die Auslassungseinheit eine operative Kachelgruppe, keine der beiden unbekannten Frame-Zuordnungen.

| Teilmenge | Fälle | Auslassungen | 4 − 2 Zufall | 4 − 2 Zufall mit r | Ring − Zufall 4+r |
| --- | ---: | ---: | ---: | ---: | ---: |
| Alle | 2.220 | 57/57 | −116,3 [−126,6 … −88,2] | −154,7 [−162,5 … −111,5] | +44,9 [+33,6 … +57,1] |
| Ohne STEM | 1.890 | 46/46 | −111,8 [−121,3 … −80,7] | −131,9 [−141,7 … −77,9] | +55,7 [+41,6 … +70,9] |
| Ohne Cutoff | 1.850 | 57/57 | −60,8 [−69,4 … −50,6] | −59,0 [−64,2 … −53,7] | +53,9 [+40,3 … +68,5] |
| STEM-Cutoff | 55 | 11/11 | −982,0 † [−1255,1 … +78,0] | −1504,4 [−1663,6 … −324,1] | 0,0 † [0,0 … 0,0] |
| Blobs | 370 | 57/57 | −84,1 [−96,1 … −71,3] | −85,2 [−96,3 … −70,5] | +120,7 [+93,4 … +166,9] |
| Lakes | 370 | 57/57 | −181,7 [−226,5 … −151,1] | −162,9 [−187,0 … −130,9] | +127,0 [+83,8 … +196,3] |
| Zufällige Linien | 370 | 57/57 | −14,1 † [−24,7 … −9,0] | −22,9 [−31,7 … −17,0] | +21,7 [+12,9 … +24,4] |
| Scanlinien | 370 | 57/57 | −25,7 [−33,2 … −11,8] | −23,5 [−28,2 … −15,5] | 0,0 † [0,0 … 0,0] |
| Einzelpixel | 370 | 57/57 | +1,7 † [−0,9 … +2,4] | −0,2 † [−1,5 … +0,2] | 0,0 † [0,0 … 0,0] |
| Cutoff | 370 | 57/57 | −394,0 [−448,6 … −182,0] | −633,2 [−665,0 … −378,6] | 0,0 † [0,0 … 0,0] |

## Gepaarte Vergleiche

Die Kontrolle verwendet die festgelegte Ringwahl mit unveränderten Zufallsmasken. Jede Zeile vergleicht dieselben Fälle. Angegeben sind NRMSE / CRPS bei constant. Fold 0 ist Standard.

| Teilmenge | Fälle | Ring | Zufall | strongweight | nearweight | axes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Alle | 3.660 | 0,056210 / 0,036164 | 0,056157 / 0,036134 | 0,056302 / 0,036240 | 0,056288 / 0,036232 | 0,066813 / 0,043166 |
| Ohne STEM | 3.090 | 0,049264 / 0,032034 | 0,049213 / 0,032010 | 0,049331 / 0,032091 | 0,049328 / 0,032093 | 0,056866 / 0,036178 |
| Ohne Cutoff | 3.050 | 0,043953 / 0,029667 | 0,043890 / 0,029631 | 0,043950 / 0,029684 | 0,043947 / 0,029685 | 0,052334 / 0,034753 |
| STEM-Cutoff | 95 | 0,144047 / 0,087309 | 0,144047 / 0,087318 | 0,145554 / 0,088277 | 0,145188 / 0,088078 | 0,208532 / 0,143403 |
| Blobs | 610 | 0,042587 / 0,028701 | 0,042450 / 0,028644 | 0,042542 / 0,028710 | 0,042572 / 0,028716 | 0,051249 / 0,033930 |
| Lakes | 610 | 0,068749 / 0,040422 | 0,068584 / 0,040337 | 0,068701 / 0,040417 | 0,068724 / 0,040445 | 0,080029 / 0,047709 |
| Zufällige Linien | 610 | 0,036665 / 0,026505 | 0,036650 / 0,026489 | 0,036652 / 0,026523 | 0,036657 / 0,026522 | 0,047315 / 0,031350 |
| Scanlinien | 610 | 0,042397 / 0,028455 | 0,042397 / 0,028444 | 0,042490 / 0,028501 | 0,042416 / 0,028471 | 0,048283 / 0,032744 |
| Einzelpixel | 610 | 0,029368 / 0,024253 | 0,029368 / 0,024239 | 0,029364 / 0,024271 | 0,029368 / 0,024270 | 0,034793 / 0,028032 |
| Cutoff | 610 | 0,117495 / 0,068646 | 0,117495 / 0,068651 | 0,118064 / 0,069017 | 0,117990 / 0,068966 | 0,139209 / 0,085230 |
| Fold 0 | 720 | 0,056637 / 0,036947 | 0,056542 / 0,036892 | 0,056679 / 0,037009 | 0,056683 / 0,036996 | 0,071539 / 0,047561 |
| Fold 1 | 720 | 0,057027 / 0,036205 | 0,056976 / 0,036178 | 0,057136 / 0,036305 | 0,057108 / 0,036294 | 0,066604 / 0,041742 |
| Fold 2 | 720 | 0,053917 / 0,035136 | 0,053900 / 0,035119 | 0,054160 / 0,035272 | 0,054167 / 0,035281 | 0,062139 / 0,040065 |
| Fold 3 | 720 | 0,060670 / 0,038247 | 0,060590 / 0,038225 | 0,060712 / 0,038317 | 0,060668 / 0,038289 | 0,072279 / 0,045182 |
| Fold 4 | 780 | 0,054031 / 0,034976 | 0,054006 / 0,034951 | 0,054072 / 0,035007 | 0,054067 / 0,035012 | 0,062456 / 0,041630 |

### Streuung nach Distanz

CRPS mit distance. Der Mittelwert und damit die NRMSE bleiben unverändert. axes behält seine konstante Streuung.

| Teilmenge | Ring | Zufall | strongweight | nearweight |
| --- | ---: | ---: | ---: | ---: |
| Alle | 0,033566 | 0,033533 | 0,033620 | 0,033615 |
| Ohne STEM | 0,028851 | 0,028822 | 0,028894 | 0,028893 |
| Ohne Cutoff | 0,026575 | 0,026534 | 0,026569 | 0,026571 |
| STEM-Cutoff | 0,093516 | 0,093516 | 0,094409 | 0,094259 |
| Blobs | 0,025848 | 0,025767 | 0,025816 | 0,025827 |
| Lakes | 0,039377 | 0,039275 | 0,039349 | 0,039385 |
| Zufällige Linien | 0,022660 | 0,022648 | 0,022655 | 0,022655 |
| Scanlinien | 0,025633 | 0,025630 | 0,025672 | 0,025633 |
| Einzelpixel | 0,019356 | 0,019350 | 0,019353 | 0,019355 |
| Cutoff | 0,068524 | 0,068526 | 0,068873 | 0,068835 |
| Fold 0 | 0,033766 | 0,033702 | 0,033770 | 0,033786 |
| Fold 1 | 0,032906 | 0,032878 | 0,032967 | 0,032957 |
| Fold 2 | 0,032515 | 0,032500 | 0,032639 | 0,032647 |
| Fold 3 | 0,036131 | 0,036102 | 0,036200 | 0,036166 |
| Fold 4 | 0,033088 | 0,033060 | 0,033111 | 0,033110 |

### Einzelverfahren und bisherige Mischungen

Gleiche Vergleichsfälle, constant. Der Einzelkandidat Fourier gehört nur zu STEM und wird nur dort ausgewiesen. Für alle Verfahren NRMSE / CRPS.

| Verfahren | Full | Ohne STEM | Ohne Cutoff | STEM-Cutoff | Nur STEM |
| --- | ---: | ---: | ---: | ---: | ---: |
| axes | 0,066813 / 0,043166 | 0,056866 / 0,036178 | 0,052334 / 0,034753 | 0,208532 / 0,143403 | 0,106601 / 0,071116 |
| patch_smooth | 0,062635 / 0,040655 | 0,053626 / 0,034253 | 0,048473 / 0,032605 | 0,200867 / 0,136083 | 0,098667 / 0,066262 |
| harmonic | 0,060021 / 0,037980 | 0,052715 / 0,033574 | 0,048329 / 0,031696 | 0,144423 / 0,087244 | 0,089245 / 0,055603 |
| biharmonic | 0,064528 / 0,042003 | 0,052714 / 0,034301 | 0,050016 / 0,033995 | 0,206700 / 0,135815 | 0,111788 / 0,072809 |
| nlm | 0,064021 / 0,041456 | 0,055810 / 0,035495 | 0,049818 / 0,033432 | 0,202852 / 0,137314 | 0,096861 / 0,065300 |
| fourier | — | — | — | 0,162044 / 0,101999 | 0,088119 / 0,056677 |
| wavelet | 0,059252 / 0,037683 | 0,051956 / 0,033306 | 0,047413 / 0,031339 | 0,144393 / 0,087260 | 0,088437 / 0,055192 |
| equal | 0,058987 / 0,038145 | 0,050767 / 0,032763 | 0,045728 / 0,030877 | 0,173445 / 0,111912 | 0,091871 / 0,059675 |
| hard | 0,057093 / 0,036718 | 0,050211 / 0,032621 | 0,044626 / 0,030068 | 0,147363 / 0,089476 | 0,084623 / 0,053106 |
| fixedweight | 0,057541 / 0,037128 | 0,049868 / 0,032291 | 0,044923 / 0,030361 | 0,157678 / 0,098488 | 0,088232 / 0,056473 |
| finalmix | 0,057076 / 0,036947 | 0,049310 / 0,032086 | 0,044382 / 0,030150 | 0,157603 / 0,098295 | 0,088139 / 0,056392 |
| strongweight | 0,056302 / 0,036240 | 0,049331 / 0,032091 | 0,043950 / 0,029684 | 0,145554 / 0,088277 | 0,084185 / 0,052834 |
| nearweight | 0,056288 / 0,036232 | 0,049328 / 0,032093 | 0,043947 / 0,029685 | 0,145188 / 0,088078 | 0,084126 / 0,052785 |
| Zufall | 0,056157 / 0,036134 | 0,049213 / 0,032010 | 0,043890 / 0,029631 | 0,144047 / 0,087318 | 0,083936 / 0,052631 |
| Ring | 0,056210 / 0,036164 | 0,049264 / 0,032034 | 0,043953 / 0,029667 | 0,144047 / 0,087309 | 0,083995 / 0,052681 |

Die folgenden Paare geben jeweils Δ [kleinste … größte Differenz nach Gruppenauslassung] und die zugehörige Spannweite S in Millionsteln an. † bedeutet **kein belastbarer Unterschied**. Die Differenzen nach Fold, Maskenart und Teilmenge sind getrennte Vergleiche. Weitere Kreuzungen liegen in der lokalen Vergleichsdatei.

### Ring minus Zufall

| Teilmenge | Fälle | Auslassungen | Δ NRMSE | S | Δ CRPS constant | S | Δ CRPS distance | S |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Alle | 3.660 | 94/94 | +52,8 [+40,5 … +61,0] | 20,5 | +29,7 [+24,1 … +32,4] | 8,3 | +33,6 [+27,0 … +36,3] | 9,3 |
| Ohne STEM | 3.090 | 75/75 | +51,3 [+35,9 … +61,4] | 25,6 | +24,7 [+20,0 … +28,1] | 8,1 | +28,5 [+20,4 … +31,9] | 11,6 |
| Ohne Cutoff | 3.050 | 94/94 | +63,4 [+48,6 … +73,2] | 24,5 | +36,4 [+29,8 … +39,5] | 9,8 | +40,8 [+32,9 … +43,9] | 10,9 |
| STEM-Cutoff | 95 | 19/19 | 0,0 † [0,0 … 0,0] | 0,0 | −8,7 [−9,5 … −4,9] | 4,6 | 0,0 † [0,0 … 0,0] | 0,0 |
| Blobs | 610 | 94/94 | +137,1 [+87,6 … +156,2] | 68,6 | +56,3 [+42,9 … +63,0] | 20,1 | +80,9 [+49,1 … +88,0] | 38,9 |
| Lakes | 610 | 94/94 | +165,0 [+95,5 … +209,4] | 113,9 | +85,0 [+49,5 … +100,0] | 50,5 | +102,1 [+66,8 … +114,2] | 47,3 |
| Zufällige Linien | 610 | 94/94 | +15,0 [+9,6 … +16,5] | 6,9 | +16,2 [+14,6 … +17,2] | 2,6 | +12,1 [+8,8 … +13,1] | 4,3 |
| Scanlinien | 610 | 94/94 | 0,0 † [0,0 … 0,0] | 0,0 | +10,8 [+9,6 … +11,6] | 1,9 | +3,2 [+2,1 … +4,1] | 1,9 |
| Einzelpixel | 610 | 94/94 | 0,0 † [0,0 … 0,0] | 0,0 | +14,0 [+12,1 … +15,4] | 3,3 | +5,7 [+3,8 … +7,1] | 3,3 |
| Cutoff | 610 | 94/94 | 0,0 † [0,0 … 0,0] | 0,0 | −4,3 [−4,9 … −3,5] | 1,4 | −2,5 [−3,1 … −1,7] | 1,4 |
| Folds 0+1 | 1.440 | 37/37 | +73,4 [+42,8 … +88,7] | 45,9 | +40,9 [+28,4 … +48,1] | 19,6 | +46,6 [+29,7 … +55,6] | 25,9 |
| Folds 0+1 ohne STEM | 1.200 | 29/29 | +55,8 † [+17,5 … +74,9] | 57,4 | +22,1 [+10,4 … +31,0] | 20,6 | +26,2 † [+5,1 … +37,5] | 32,3 |
| Fold 0 | 720 | 18/19 | +95,4 † [+35,6 … +136,4] | 100,8 | +55,0 [+37,7 … +68,3] | 30,6 | +64,4 [+31,2 … +85,4] | 54,2 |
| Fold 1 | 720 | 17/18 | +51,4 † [−1,6 … +70,8] | 72,3 | +26,8 † [−0,9 … +36,8] | 37,7 | +28,8 † [+0,2 … +39,1] | 38,9 |
| Fold 2 | 720 | 17/18 | +17,0 † [+9,2 … +28,3] | 19,1 | +17,2 [+14,2 … +21,2] | 7,0 | +15,6 [+11,9 … +20,3] | 8,4 |
| Fold 3 | 720 | 18/19 | +80,0 [+67,0 … +85,8] | 18,8 | +22,3 [+17,3 … +25,8] | 8,5 | +28,9 [+20,8 … +33,0] | 12,3 |
| Fold 4 | 780 | 19/20 | +24,5 † [+13,8 … +56,6] | 42,8 | +24,8 [+21,1 … +35,7] | 14,6 | +28,2 [+22,2 … +36,7] | 14,5 |

### Zufall minus strongweight

| Teilmenge | Fälle | Auslassungen | Δ NRMSE | S | Δ CRPS constant | S | Δ CRPS distance | S |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Alle | 3.660 | 94/94 | −144,8 [−151,3 … −129,9] | 21,3 | −105,9 [−109,6 … −95,5] | 14,1 | −87,0 [−90,8 … −78,7] | 12,1 |
| Ohne STEM | 3.090 | 75/75 | −118,7 [−126,8 … −100,1] | 26,7 | −81,7 [−86,4 … −71,6] | 14,8 | −71,7 [−76,4 … −61,3] | 15,1 |
| Ohne Cutoff | 3.050 | 94/94 | −60,0 [−67,2 … −47,5] | 19,7 | −53,8 [−58,0 … −49,7] | 8,4 | −34,9 [−39,2 … −30,8] | 8,4 |
| STEM-Cutoff | 95 | 19/19 | −1506,6 [−1610,5 … −946,9] | 663,6 | −959,7 [−1038,9 … −578,8] | 460,0 | −893,2 [−977,0 … −598,3] | 378,8 |
| Blobs | 610 | 94/94 | −92,2 [−100,9 … −79,7] | 21,3 | −66,1 [−70,6 … −56,2] | 14,4 | −48,5 [−53,3 … −39,5] | 13,8 |
| Lakes | 610 | 94/94 | −117,5 [−153,9 … −82,2] | 71,8 | −79,4 [−96,4 … −69,3] | 27,1 | −73,9 [−90,9 … −63,8] | 27,1 |
| Zufällige Linien | 610 | 94/94 | −2,0 † [−7,0 … +1,2] | 8,2 | −34,1 [−36,2 … −32,6] | 3,6 | −7,4 [−10,8 … −5,9] | 4,8 |
| Scanlinien | 610 | 94/94 | −92,5 [−99,4 … −73,9] | 25,5 | −57,2 [−60,3 … −50,3] | 10,1 | −41,6 [−47,1 … −34,7] | 12,3 |
| Einzelpixel | 610 | 94/94 | +4,4 [+2,6 … +5,0] | 2,4 | −32,3 [−33,8 … −29,9] | 3,9 | −3,3 [−4,8 … −2,1] | 2,7 |
| Cutoff | 610 | 94/94 | −569,3 [−590,0 … −457,3] | 132,7 | −366,0 [−381,9 … −289,8] | 92,1 | −347,3 [−364,1 … −288,4] | 75,8 |
| Folds 0+1 | 1.440 | 37/37 | −149,1 [−161,9 … −116,4] | 45,5 | −121,9 [−129,3 … −101,9] | 27,4 | −79,0 [−86,0 … −60,8] | 25,1 |
| Folds 0+1 ohne STEM | 1.200 | 29/29 | −108,4 [−124,5 … −91,4] | 33,1 | −95,8 [−102,8 … −84,3] | 18,5 | −65,2 [−71,0 … −55,7] | 15,3 |
| Fold 0 | 720 | 18/19 | −137,7 [−165,0 … −64,4] | 100,6 | −117,0 [−133,8 … −75,6] | 58,2 | −68,6 [−87,1 … −28,5] | 58,7 |
| Fold 1 | 720 | 17/18 | −160,4 [−216,1 … −110,4] | 105,7 | −126,9 [−154,6 … −98,6] | 56,0 | −89,5 [−111,7 … −73,6] | 38,1 |
| Fold 2 | 720 | 17/18 | −259,3 [−313,2 … −156,3] | 156,9 | −152,4 [−191,9 … −75,9] | 116,1 | −139,3 [−169,6 … −81,7] | 87,9 |
| Fold 3 | 720 | 18/19 | −122,7 [−134,9 … −98,3] | 36,6 | −91,6 [−102,6 … −60,7] | 41,9 | −97,7 [−108,4 … −67,2] | 41,1 |
| Fold 4 | 780 | 19/20 | −66,0 [−77,4 … −53,0] | 24,3 | −56,2 [−62,5 … −49,9] | 12,6 | −51,6 [−60,6 … −46,0] | 14,6 |

### Ring minus strongweight

| Teilmenge | Fälle | Auslassungen | Δ NRMSE | S | Δ CRPS constant | S | Δ CRPS distance | S |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Alle | 3.660 | 94/94 | −92,0 [−105,6 … −75,2] | 30,4 | −76,2 [−80,6 … −64,7] | 16,0 | −53,4 [−60,9 … −44,1] | 16,8 |
| Ohne STEM | 3.090 | 75/75 | −67,5 [−84,5 … −48,3] | 36,2 | −56,9 [−62,5 … −46,8] | 15,6 | −43,2 [−52,5 … −32,3] | 20,2 |
| Ohne Cutoff | 3.050 | 94/94 | +3,4 † [−14,0 … +14,5] | 28,5 | −17,4 [−23,1 … −14,4] | 8,7 | +5,8 † [−3,8 … +8,8] | 12,7 |
| STEM-Cutoff | 95 | 19/19 | −1506,6 [−1610,5 … −946,9] | 663,6 | −968,5 [−1043,7 … −588,0] | 455,7 | −893,2 [−977,0 … −598,3] | 378,8 |
| Blobs | 610 | 94/94 | +44,9 † [−7,3 … +61,4] | 68,7 | −9,8 † [−24,1 … −1,3] | 22,8 | +32,4 † [+0,5 … +43,5] | 43,0 |
| Lakes | 610 | 94/94 | +47,5 † [−12,3 … +99,3] | 111,5 | +5,6 † [−24,2 … +23,2] | 47,4 | +28,2 † [−2,7 … +42,8] | 45,6 |
| Zufällige Linien | 610 | 94/94 | +12,9 [+7,6 … +17,2] | 9,7 | −17,9 [−19,6 … −16,2] | 3,4 | +4,6 [+1,3 … +5,7] | 4,4 |
| Scanlinien | 610 | 94/94 | −92,5 [−99,4 … −73,9] | 25,5 | −46,4 [−49,5 … −40,2] | 9,3 | −38,4 [−43,8 … −32,2] | 11,6 |
| Einzelpixel | 610 | 94/94 | +4,4 [+2,6 … +5,0] | 2,4 | −18,3 [−19,4 … −15,7] | 3,7 | +2,4 [+1,7 … +3,0] | 1,3 |
| Cutoff | 610 | 94/94 | −569,3 [−590,0 … −457,3] | 132,7 | −370,3 [−385,4 … −294,2] | 91,2 | −349,8 [−366,6 … −290,8] | 75,8 |
| Folds 0+1 | 1.440 | 37/37 | −75,7 [−108,9 … −40,2] | 68,7 | −81,0 [−93,6 … −60,6] | 33,0 | −32,5 † [−51,4 … −14,1] | 37,4 |
| Folds 0+1 ohne STEM | 1.200 | 29/29 | −52,7 † [−94,3 … −31,8] | 62,4 | −73,7 [−89,4 … −61,3] | 28,1 | −39,0 [−62,7 … −27,8] | 34,9 |
| Fold 0 | 720 | 18/19 | −42,3 † [−102,7 … +29,9] | 132,6 | −61,9 [−80,4 … −20,9] | 59,5 | −4,2 † [−36,2 … +35,4] | 71,5 |
| Fold 1 | 720 | 17/18 | −109,0 [−153,3 … −77,9] | 75,4 | −100,1 [−119,6 … −79,9] | 39,7 | −60,7 [−75,0 … −43,3] | 31,7 |
| Fold 2 | 720 | 17/18 | −242,4 [−304,1 … −128,0] | 176,1 | −135,2 [−177,8 … −54,7] | 123,1 | −123,7 [−157,7 … −61,4] | 96,3 |
| Fold 3 | 720 | 18/19 | −42,7 [−55,8 … −18,1] | 37,8 | −69,3 [−81,4 … −38,2] | 43,3 | −68,9 [−80,7 … −38,2] | 42,5 |
| Fold 4 | 780 | 19/20 | −41,5 † [−60,9 … −11,4] | 49,4 | −31,4 [−37,7 … −22,8] | 14,9 | −23,4 [−29,2 … −16,5] | 12,7 |

### Ring minus nearweight

| Teilmenge | Fälle | Auslassungen | Δ NRMSE | S | Δ CRPS constant | S | Δ CRPS distance | S |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Alle | 3.660 | 94/94 | −77,7 [−90,5 … −58,5] | 32,0 | −68,0 [−74,4 … −54,2] | 20,2 | −48,6 [−57,4 … −37,9] | 19,5 |
| Ohne STEM | 3.090 | 75/75 | −64,4 [−79,9 … −46,2] | 33,7 | −59,0 [−63,6 … −49,7] | 13,9 | −42,2 [−50,5 … −32,1] | 18,5 |
| Ohne Cutoff | 3.050 | 94/94 | +5,7 † [−10,7 … +17,2] | 27,9 | −17,6 [−23,0 … −14,3] | 8,7 | +4,0 † [−5,0 … +7,4] | 12,3 |
| STEM-Cutoff | 95 | 19/19 | −1141,1 [−1215,2 … −507,6] | 707,6 | −769,4 [−864,1 … −344,4] | 519,8 | −743,4 [−850,0 … −407,2] | 442,9 |
| Blobs | 610 | 94/94 | +14,6 † [−35,0 … +29,0] | 64,0 | −15,0 † [−28,8 … −7,2] | 21,6 | +21,9 † [−8,7 … +30,4] | 39,2 |
| Lakes | 610 | 94/94 | +24,8 † [−46,8 … +77,9] | 124,7 | −22,8 † [−55,2 … −5,6] | 49,6 | −7,5 † [−42,0 … +7,4] | 49,5 |
| Zufällige Linien | 610 | 94/94 | +7,9 † [+2,5 … +12,1] | 9,5 | −16,8 [−18,7 … −14,8] | 3,9 | +4,2 † [+0,9 … +5,2] | 4,3 |
| Scanlinien | 610 | 94/94 | −18,6 [−24,4 … −14,3] | 10,1 | −16,1 [−18,9 … −13,8] | 5,1 | +0,6 † [−4,4 … +2,2] | 6,6 |
| Einzelpixel | 610 | 94/94 | −0,1 † [−0,9 … +0,1] | 1,0 | −17,6 [−19,2 … −14,8] | 4,4 | +0,8 † [−0,8 … +2,5] | 3,3 |
| Cutoff | 610 | 94/94 | −495,1 [−509,9 … −368,4] | 141,5 | −319,7 [−338,7 … −234,7] | 104,0 | −311,6 [−332,9 … −244,3] | 88,6 |
| Folds 0+1 | 1.440 | 37/37 | −63,2 [−93,9 … −38,8] | 55,1 | −69,1 [−81,8 … −56,3] | 25,4 | −35,1 [−54,2 … −22,5] | 31,8 |
| Folds 0+1 ohne STEM | 1.200 | 29/29 | −77,2 [−115,6 … −52,2] | 63,4 | −94,2 [−107,9 … −78,3] | 29,6 | −57,4 [−79,4 … −43,6] | 35,8 |
| Fold 0 | 720 | 18/19 | −45,9 † [−103,4 … −5,1] | 98,4 | −49,4 [−66,0 … −26,1] | 39,9 | −20,0 † [−52,0 … +2,8] | 54,8 |
| Fold 1 | 720 | 17/18 | −80,5 † [−132,9 … −41,8] | 91,1 | −88,7 [−113,0 … −63,3] | 49,7 | −50,3 † [−88,1 … −28,3] | 59,8 |
| Fold 2 | 720 | 17/18 | −249,2 [−316,4 … −124,0] | 192,4 | −144,2 [−191,3 … −54,6] | 136,7 | −132,1 [−168,6 … −64,9] | 103,7 |
| Fold 3 | 720 | 18/19 | +1,4 † [−10,4 … +14,3] | 24,7 | −41,8 [−51,0 … −22,6] | 28,4 | −34,8 [−43,8 … −15,9] | 27,8 |
| Fold 4 | 780 | 19/20 | −36,1 † [−51,8 … +4,0] | 55,8 | −36,7 [−44,6 … −25,3] | 19,3 | −22,3 [−28,6 … −12,7] | 16,0 |

### Zufall minus nearweight

| Teilmenge | Fälle | Auslassungen | Δ NRMSE | S | Δ CRPS constant | S | Δ CRPS distance | S |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Alle | 3.660 | 94/94 | −130,6 [−135,4 … −113,8] | 21,6 | −97,7 [−99,9 … −85,1] | 14,8 | −82,2 [−85,3 … −72,8] | 12,5 |
| Ohne STEM | 3.090 | 75/75 | −115,7 [−121,7 … −98,0] | 23,7 | −83,7 [−86,5 … −74,5] | 12,1 | −70,7 [−73,5 … −61,1] | 12,5 |
| Ohne Cutoff | 3.050 | 94/94 | −57,7 [−62,8 … −54,0] | 8,9 | −54,1 [−56,0 … −50,9] | 5,1 | −36,8 [−39,0 … −34,7] | 4,4 |
| STEM-Cutoff | 95 | 19/19 | −1141,1 [−1215,2 … −507,6] | 707,6 | −760,7 [−854,8 … −335,2] | 519,6 | −743,4 [−850,0 … −407,2] | 442,9 |
| Blobs | 610 | 94/94 | −122,4 [−131,0 … −106,9] | 24,1 | −71,3 [−76,1 … −61,7] | 14,4 | −59,0 [−64,4 … −50,6] | 13,8 |
| Lakes | 610 | 94/94 | −140,2 [−166,2 … −126,9] | 39,3 | −107,8 [−117,0 … −100,8] | 16,1 | −109,6 [−121,1 … −103,0] | 18,1 |
| Zufällige Linien | 610 | 94/94 | −7,1 † [−12,1 … −3,0] | 9,0 | −33,0 [−35,2 … −31,4] | 3,8 | −7,9 [−11,0 … −6,4] | 4,6 |
| Scanlinien | 610 | 94/94 | −18,6 [−24,4 … −14,3] | 10,1 | −26,8 [−29,7 … −24,7] | 5,0 | −2,6 † [−7,6 … −1,0] | 6,6 |
| Einzelpixel | 610 | 94/94 | −0,1 † [−0,9 … +0,1] | 1,0 | −31,5 [−33,2 … −29,1] | 4,1 | −4,8 [−5,7 … −3,8] | 1,9 |
| Cutoff | 610 | 94/94 | −495,1 [−509,9 … −368,4] | 141,5 | −315,5 [−334,3 … −230,4] | 103,9 | −309,1 [−330,4 … −241,8] | 88,6 |
| Folds 0+1 | 1.440 | 37/37 | −136,6 [−151,8 … −115,0] | 36,8 | −110,0 [−115,3 … −98,0] | 17,3 | −81,7 [−88,2 … −69,2] | 18,9 |
| Folds 0+1 ohne STEM | 1.200 | 29/29 | −132,9 [−151,9 … −110,2] | 41,7 | −116,3 [−122,9 … −101,3] | 21,6 | −83,6 [−90,2 … −70,8] | 19,4 |
| Fold 0 | 720 | 18/19 | −141,3 [−160,1 … −99,4] | 60,7 | −104,4 [−115,1 … −80,8] | 34,3 | −84,3 [−95,1 … −61,1] | 34,1 |
| Fold 1 | 720 | 17/18 | −131,9 [−185,4 … −96,6] | 88,8 | −115,5 [−141,6 … −91,3] | 50,3 | −79,1 [−99,5 … −58,6] | 40,9 |
| Fold 2 | 720 | 17/18 | −266,2 [−325,6 … −152,3] | 173,3 | −161,4 [−205,5 … −75,8] | 129,7 | −147,7 [−180,5 … −85,2] | 95,3 |
| Fold 3 | 720 | 18/19 | −78,5 [−85,8 … −65,9] | 19,9 | −64,1 [−72,1 … −45,1] | 27,0 | −63,7 [−71,5 … −44,9] | 26,5 |
| Fold 4 | 780 | 19/20 | −60,6 [−72,6 … −52,6] | 19,9 | −61,5 [−67,9 … −55,3] | 12,6 | −50,4 [−55,2 … −46,2] | 9,0 |

### Einfachere Kontrollen

Full mit 94 Gruppenauslassungen. Entscheidend für die Reihenfolge ist die gepaarte NRMSE. Die Kontrolle hard wählt je Bild einen Kandidaten, equal mittelt die Mitglieder gleich.

| Vergleich | Ring Δ NRMSE | S | Zufall Δ NRMSE | S |
| --- | ---: | ---: | ---: | ---: |
| axes | −10602,8 [−10787,5 … −10235,6] | 551,9 | −10655,7 [−10842,8 … −10289,1] | 553,7 |
| patch_smooth | −6424,5 [−6583,6 … −6067,4] | 516,2 | −6477,4 [−6638,9 … −6120,9] | 518,0 |
| equal | −2777,3 [−2895,6 … −2577,4] | 318,2 | −2830,2 [−2950,9 … −2630,9] | 320,0 |
| hard | −882,9 [−904,4 … −827,4] | 77,0 | −935,7 [−952,9 … −882,7] | 70,1 |
| harmonic | −3811,1 [−3891,1 … −3670,8] | 220,3 | −3864,0 [−3946,4 … −3714,5] | 231,9 |
| wavelet | −3042,3 [−3119,5 … −2937,6] | 182,0 | −3095,1 [−3174,8 … −2981,3] | 193,5 |
| fixedweight | −1331,2 [−1407,6 … −1202,3] | 205,3 | −1384,0 [−1462,9 … −1255,8] | 207,1 |
| strongweight | −92,0 [−105,6 … −75,2] | 30,4 | −144,8 [−151,3 … −129,9] | 21,3 |

## Rückfälle und Sonderpfade

Die erste Tabelle zählt Fälle und die zweite Vorschläge pro Komponente und Prüfmaske. Die Lücken am Rand sind eine Teilmenge aller Lücken. Die Grenzen für Fläche und Platz berücksichtigen die Mindestdeckung von 80 %. Bei zu kleiner wirksamer Pixelzahl gilt die unveränderte Mischung aus #61.

| Maskenart | Fälle | Kopie pur | Gemischt | Nur Ersatz | Unverändert | Minimum n_eff Ring / Zufall | Unter 64 Ring / Zufall |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Blobs | 610 | 13 | 464 | 133 | 0 | 1685,7 / 1520,9 | 0 / 0 |
| Lakes | 610 | 2 | 416 | 192 | 0 | 1092,7 / 1092,7 | 0 / 0 |
| Zufällige Linien | 610 | 0 | 221 | 389 | 0 | 7410,6 / 7410,6 | 0 / 0 |
| Scanlinien | 610 | 0 | 0 | 0 | 610 | 14070,9 / 14070,9 | 0 / 0 |
| Einzelpixel | 610 | 0 | 0 | 0 | 610 | 19767,0 / 19767,0 | 0 / 0 |
| Cutoff | 610 | 0 | 0 | 0 | 610 | 3221,0 / 3221,0 | 0 / 0 |

| Maskenart | Lücken | Rand, davon platziert | Intakt | Teilweise | Flächenlimit | Kein Platz | Kopierte Prüfpixel | Verdeckte Pixel / Obergrenze |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Blobs | 1.162.372 | 81.188, 1.960 | 22.308 | 1.180 | 46.327 | 1.092.557 | 1.796.530 | 2.670.306 / 2.670.307 |
| Lakes | 1.112.236 | 84.660, 940 | 8.813 | 1.169 | 15.392 | 1.086.862 | 3.074.519 | 5.633.529 / 5.636.728 |
| Zufällige Linien | 847.304 | 50.788, 994 | 9.935 | 73 | 2.042 | 835.254 | 503.729 | 10.326.041 / 10.326.912 |

Gemischt umfasst sowohl einzelne Masken mit Ergänzungen als auch verschiedene Platzierungen innerhalb desselben Falls. Nur Ersatz bedeutet, dass jede Prüfmaske auf den Zufallsvorschlag zurückfällt. Die Spalten unter dem Flächenlimit und ohne Platz zählen abgelehnte Komponenten, keine ganzen Fälle.

| Maskenart | Prüfmasken | Kopie pur | Gemischt | Nur Ersatz | Unverändert | Duplikatersatz |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Blobs | 2.440 | 465 | 1.443 | 532 | 0 | 0 |
| Lakes | 2.440 | 184 | 1.487 | 769 | 0 | 0 |
| Zufällige Linien | 2.440 | 1 | 883 | 1.556 | 0 | 0 |
| Scanlinien | 2.440 | 0 | 0 | 0 | 2.440 | 0 |
| Einzelpixel | 2.440 | 0 | 0 | 0 | 2.440 | 0 |
| Cutoff | 2.440 | 0 | 0 | 0 | 2.440 | 0 |

Für jede beobachtete Route NRMSE / CRPS gegen axes auf exakt denselben Fällen und gegebenenfalls nur den betroffenen Pixeln. Modellpfade verwenden constant. Die Zeilen für σ trennen die tatsächlich verwendete Stufe je Pixel bei constant und distance. Die Pfade für Randlage, Komponenten, aktive Kandidaten und deren Rückfälle können sich überlappen. Die Pfadnamen entsprechen dem gespeicherten Bericht.

### Ring

| Pfad | Fälle | Zellen | Pixel | Ring | axes |
| --- | ---: | ---: | ---: | ---: | ---: |
| `active/biharmonic` | 305 | 13 | 1.909.202 | 0,017875 / 0,017600 | 0,027692 / 0,021695 |
| `active/biharmonic+fourier+harmonic` | 7 | 2 | 135.820 | 0,107422 / 0,063211 | 0,127972 / 0,074159 |
| `active/biharmonic+fourier+harmonic+nlm` | 174 | 6 | 1.791.554 | 0,080956 / 0,049832 | 0,094379 / 0,060853 |
| `active/biharmonic+fourier+nlm` | 39 | 4 | 121.121 | 0,101962 / 0,058981 | 0,119621 / 0,071439 |
| `active/biharmonic+harmonic` | 406 | 20 | 4.349.189 | 0,061841 / 0,037715 | 0,074886 / 0,046043 |
| `active/biharmonic+harmonic+nlm` | 1.405 | 29 | 16.564.900 | 0,054339 / 0,036200 | 0,059916 / 0,038995 |
| `active/biharmonic+nlm` | 870 | 24 | 8.925.223 | 0,041481 / 0,030891 | 0,048692 / 0,034571 |
| `active/fourier` | 2 | 2 | 6.189 | 0,077597 / 0,044665 | 0,100160 / 0,059911 |
| `active/fourier+harmonic` | 16 | 3 | 262.158 | 0,147982 / 0,094885 | 0,188105 / 0,124169 |
| `active/fourier+harmonic+nlm` | 229 | 6 | 2.961.846 | 0,079111 / 0,049151 | 0,091744 / 0,059339 |
| `active/fourier+nlm` | 32 | 5 | 146.610 | 0,098903 / 0,057332 | 0,114784 / 0,068127 |
| `active/harmonic` | 120 | 10 | 1.882.983 | 0,078101 / 0,044278 | 0,110404 / 0,069623 |
| `active/harmonic+nlm` | 54 | 16 | 776.094 | 0,064466 / 0,040150 | 0,069315 / 0,043362 |
| `active/nlm` | 1 | 1 | 1.098 | 0,060503 / 0,035179 | 0,065507 / 0,038127 |
| `biharmonic/depth` | 1.729 | 30 | 17.490.876 | 0,051942 / 0,033706 | 0,060167 / 0,038940 |
| `biharmonic/excursion` | 37 | 11 | 560.234 | 0,091109 / 0,056756 | 0,095260 / 0,057668 |
| `biharmonic/excursion+depth` | 4 | 1 | 14.009 | 0,081226 / 0,046164 | 0,087549 / 0,049761 |
| `biharmonic/pixels/depth` | 1.012 | 17 | 6.084.645 | 0,085258 / 0,052337 | 0,092744 / 0,057238 |
| `biharmonic/pixels/excursion` | 35 | 12 | 446.919 | 0,089465 / 0,055946 | 0,093377 / 0,056937 |
| `biharmonic/pixels/solved` | 3.179 | 30 | 27.265.445 | 0,047601 / 0,031200 | 0,062344 / 0,040302 |
| `biharmonic/solved` | 1.436 | 23 | 15.731.890 | 0,039341 / 0,027520 | 0,047925 / 0,032347 |
| `checks/4` | 3.660 | 30 | 39.833.987 | 0,056210 / 0,036164 | 0,066813 / 0,043166 |
| `choice/four` | 1.440 | 30 | 15.764.622 | 0,055521 / 0,035662 | 0,064455 / 0,040901 |
| `choice/four_r` | 2.220 | 30 | 24.069.365 | 0,056744 / 0,036527 | 0,068352 / 0,044568 |
| `event/area_limit` | 1.622 | 15 | 4.325.793 | 0,049225 / 0,031747 | 0,059239 / 0,037457 |
| `event/clipped` | 659 | 14 | 1.284.453 | 0,047887 / 0,030989 | 0,056414 / 0,035867 |
| `event/edge` | 1.810 | 15 | 4.836.373 | 0,049275 / 0,031867 | 0,059419 / 0,037610 |
| `event/edge_placed` | 766 | 15 | 1.774.653 | 0,048449 / 0,031454 | 0,057606 / 0,036705 |
| `event/no_space` | 633 | 15 | 1.590.525 | 0,051024 / 0,032586 | 0,061878 / 0,038575 |
| `fourier/collinear` | 23 | 6 | 233.422 | 0,059611 / 0,041360 | 0,074875 / 0,054650 |
| `fourier/lattice` | 333 | 6 | 3.539.099 | 0,103819 / 0,061061 | 0,121762 / 0,073898 |
| `fourier/weak_peaks` | 143 | 6 | 1.652.777 | 0,067577 / 0,049986 | 0,087412 / 0,068719 |
| `harmonic/solved` | 2.411 | 30 | 28.724.544 | 0,057220 / 0,036463 | 0,067444 / 0,043380 |
| `inner_fourier/0_fits` | 220 | 6 | 2.313.511 | 0,063240 / 0,046193 | 0,085686 / 0,066724 |
| `inner_fourier/1_fits` | 4 | 3 | 67.826 | 0,053012 / 0,038232 | 0,194973 / 0,158036 |
| `inner_fourier/2_fits` | 4 | 3 | 45.063 | 0,061512 / 0,040855 | 0,205756 / 0,169415 |
| `inner_fourier/3_fits` | 2 | 1 | 20.450 | 0,146655 / 0,081294 | 0,502322 / 0,413229 |
| `inner_fourier/4_fits` | 340 | 6 | 3.643.087 | 0,103848 / 0,061118 | 0,126378 / 0,077849 |
| `mask/blobs/copy` | 13 | 4 | 17.467 | 0,048728 / 0,031827 | 0,057961 / 0,037615 |
| `mask/blobs/mixed` | 464 | 5 | 543.156 | 0,042213 / 0,028543 | 0,050659 / 0,033686 |
| `mask/blobs/random` | 133 | 5 | 116.288 | 0,045414 / 0,029721 | 0,055439 / 0,035434 |
| `mask/cutoff/unchanged` | 610 | 5 | 9.606.049 | 0,117495 / 0,068646 | 0,139209 / 0,085230 |
| `mask/dropped_pixels/unchanged` | 610 | 5 | 9.509.910 | 0,029368 / 0,024253 | 0,034793 / 0,028032 |
| `mask/lakes/copy` | 2 | 1 | 6.349 | 0,037251 / 0,025481 | 0,052433 / 0,033361 |
| `mask/lakes/mixed` | 416 | 5 | 1.022.851 | 0,068301 / 0,040387 | 0,078680 / 0,047278 |
| `mask/lakes/random` | 192 | 5 | 410.182 | 0,068368 / 0,040151 | 0,080367 / 0,047945 |
| `mask/random_lines/mixed` | 221 | 5 | 1.171.036 | 0,036591 / 0,026937 | 0,046296 / 0,031685 |
| `mask/random_lines/random` | 389 | 5 | 1.598.053 | 0,035810 / 0,026152 | 0,046913 / 0,031136 |
| `mask/scan_lines/unchanged` | 610 | 5 | 15.832.646 | 0,042397 / 0,028455 | 0,048283 / 0,032744 |
| `nlm/fallback/both_axes` | 553 | 19 | 300.326 | 0,067253 / 0,046823 | 0,081319 / 0,056328 |
| `nlm/fallback/cutoff_median` | 397 | 5 | 5.812.902 | 0,115718 / 0,067542 | 0,121282 / 0,070699 |
| `nlm/fallback/no_axis_median` | 27 | 5 | 227 | 0,071327 / 0,047077 | 0,137741 / 0,100444 |
| `nlm/fallback/one_axis` | 530 | 10 | 650.448 | 0,050913 / 0,034228 | 0,057117 / 0,039097 |
| `nlm/supported` | 2.798 | 30 | 24.524.543 | 0,045931 / 0,030383 | 0,060779 / 0,039340 |
| `placement/copy` | 15 | 5 | 23.816 | 0,046433 / 0,030558 | 0,056856 / 0,036764 |
| `placement/mixed` | 1.101 | 15 | 2.737.043 | 0,049035 / 0,031956 | 0,058545 / 0,037550 |
| `placement/random` | 714 | 15 | 2.124.523 | 0,049864 / 0,032008 | 0,060906 / 0,038172 |
| `placement/unchanged` | 1.830 | 15 | 34.948.605 | 0,063087 / 0,040451 | 0,074095 / 0,048669 |
| `support/fit` | 3.660 | 30 | 39.833.987 | 0,056210 / 0,036164 | 0,066813 / 0,043166 |
| `constant/sigma/channel` | 3.660 | 30 | 39.833.987 | 0,056210 / 0,036164 | 0,066813 / 0,043166 |
| `distance/sigma/channel` | 300 | 6 | 3.371.011 | 0,062502 / 0,036746 | 0,068470 / 0,039870 |
| `distance/sigma/distance` | 3.360 | 24 | 36.437.209 | 0,054614 / 0,032764 | 0,066371 / 0,043982 |
| `distance/sigma/mask` | 79 | 14 | 25.767 | 0,046717 / 0,031987 | 0,059345 / 0,041635 |

### Zufall

| Pfad | Fälle | Zellen | Pixel | Zufall | axes |
| --- | ---: | ---: | ---: | ---: | ---: |
| `active/biharmonic` | 286 | 12 | 1.892.136 | 0,017221 / 0,017302 | 0,025841 / 0,021065 |
| `active/biharmonic+fourier+harmonic` | 9 | 3 | 140.599 | 0,100688 / 0,060294 | 0,124161 / 0,075338 |
| `active/biharmonic+fourier+harmonic+nlm` | 160 | 6 | 1.763.838 | 0,081661 / 0,050078 | 0,095256 / 0,061305 |
| `active/biharmonic+fourier+nlm` | 40 | 4 | 114.260 | 0,099618 / 0,057961 | 0,118510 / 0,070780 |
| `active/biharmonic+harmonic` | 410 | 19 | 4.353.727 | 0,053288 / 0,033802 | 0,068567 / 0,043310 |
| `active/biharmonic+harmonic+nlm` | 1.425 | 29 | 16.605.514 | 0,054446 / 0,036247 | 0,060021 / 0,039079 |
| `active/biharmonic+nlm` | 883 | 22 | 8.925.956 | 0,041896 / 0,031367 | 0,048814 / 0,035261 |
| `active/fourier` | 1 | 1 | 4.095 | 0,069254 / 0,036662 | 0,082660 / 0,043867 |
| `active/fourier+harmonic` | 17 | 3 | 264.039 | 0,151763 / 0,095813 | 0,185008 / 0,121170 |
| `active/fourier+harmonic+nlm` | 242 | 6 | 2.999.815 | 0,077888 / 0,048584 | 0,090688 / 0,058909 |
| `active/fourier+nlm` | 24 | 5 | 123.546 | 0,100475 / 0,057728 | 0,116276 / 0,068121 |
| `active/harmonic` | 117 | 8 | 1.875.211 | 0,071818 / 0,043672 | 0,106773 / 0,073052 |
| `active/harmonic+nlm` | 45 | 15 | 770.382 | 0,064797 / 0,040521 | 0,070468 / 0,044087 |
| `active/nlm` | 1 | 1 | 869 | 0,026855 / 0,027145 | 0,029053 / 0,030785 |
| `biharmonic/depth` | 1.735 | 30 | 17.483.677 | 0,051622 / 0,033559 | 0,059972 / 0,038854 |
| `biharmonic/excursion` | 38 | 11 | 561.332 | 0,091286 / 0,056818 | 0,095375 / 0,057711 |
| `biharmonic/excursion+depth` | 4 | 1 | 13.662 | 0,069591 / 0,038813 | 0,074158 / 0,041877 |
| `biharmonic/pixels/depth` | 1.008 | 17 | 6.080.551 | 0,084831 / 0,052132 | 0,092413 / 0,057142 |
| `biharmonic/pixels/excursion` | 37 | 12 | 446.989 | 0,088307 / 0,055503 | 0,091951 / 0,056393 |
| `biharmonic/pixels/solved` | 3.186 | 30 | 27.268.490 | 0,047364 / 0,031082 | 0,062170 / 0,040236 |
| `biharmonic/solved` | 1.436 | 23 | 15.737.359 | 0,039558 / 0,027601 | 0,048138 / 0,032451 |
| `checks/4` | 3.660 | 30 | 39.833.987 | 0,056157 / 0,036134 | 0,066813 / 0,043166 |
| `choice/four` | 1.440 | 30 | 15.764.622 | 0,055483 / 0,035637 | 0,064455 / 0,040901 |
| `choice/four_r` | 2.220 | 30 | 24.069.365 | 0,056680 / 0,036494 | 0,068352 / 0,044568 |
| `fourier/collinear` | 19 | 5 | 227.612 | 0,061313 / 0,043043 | 0,078186 / 0,057875 |
| `fourier/lattice` | 333 | 6 | 3.539.099 | 0,103811 / 0,061058 | 0,121762 / 0,073898 |
| `fourier/weak_peaks` | 141 | 6 | 1.643.481 | 0,068215 / 0,050251 | 0,089010 / 0,069235 |
| `harmonic/solved` | 2.425 | 30 | 28.773.125 | 0,057065 / 0,036411 | 0,067411 / 0,043389 |
| `inner_fourier/0_fits` | 221 | 6 | 2.315.712 | 0,062947 / 0,046013 | 0,085600 / 0,066678 |
| `inner_fourier/1_fits` | 4 | 3 | 67.826 | 0,053012 / 0,038207 | 0,194973 / 0,158036 |
| `inner_fourier/2_fits` | 3 | 2 | 42.862 | 0,075493 / 0,046978 | 0,281424 / 0,235653 |
| `inner_fourier/3_fits` | 2 | 1 | 20.450 | 0,146655 / 0,081341 | 0,502322 / 0,413229 |
| `inner_fourier/4_fits` | 340 | 6 | 3.643.087 | 0,103839 / 0,061116 | 0,126378 / 0,077849 |
| `mask/blobs/control` | 610 | 5 | 676.911 | 0,042450 / 0,028644 | 0,051249 / 0,033930 |
| `mask/cutoff/control` | 610 | 5 | 9.606.049 | 0,117495 / 0,068651 | 0,139209 / 0,085230 |
| `mask/dropped_pixels/control` | 610 | 5 | 9.509.910 | 0,029368 / 0,024239 | 0,034793 / 0,028032 |
| `mask/lakes/control` | 610 | 5 | 1.439.382 | 0,068584 / 0,040337 | 0,080029 / 0,047709 |
| `mask/random_lines/control` | 610 | 5 | 2.769.089 | 0,036650 / 0,026489 | 0,047315 / 0,031350 |
| `mask/scan_lines/control` | 610 | 5 | 15.832.646 | 0,042397 / 0,028444 | 0,048283 / 0,032744 |
| `nlm/fallback/both_axes` | 545 | 19 | 292.480 | 0,067387 / 0,046660 | 0,081297 / 0,056141 |
| `nlm/fallback/cutoff_median` | 397 | 5 | 5.812.902 | 0,115718 / 0,067545 | 0,121282 / 0,070699 |
| `nlm/fallback/no_axis_median` | 27 | 5 | 227 | 0,071327 / 0,047075 | 0,137741 / 0,100444 |
| `nlm/fallback/one_axis` | 530 | 10 | 650.448 | 0,050530 / 0,034000 | 0,057117 / 0,039097 |
| `nlm/supported` | 2.814 | 30 | 24.548.123 | 0,045826 / 0,030323 | 0,060768 / 0,039310 |
| `placement/control` | 3.660 | 30 | 39.833.987 | 0,056157 / 0,036134 | 0,066813 / 0,043166 |
| `support/fit` | 3.660 | 30 | 39.833.987 | 0,056157 / 0,036134 | 0,066813 / 0,043166 |
| `constant/sigma/channel` | 3.660 | 30 | 39.833.987 | 0,056157 / 0,036134 | 0,066813 / 0,043166 |
| `distance/sigma/channel` | 300 | 6 | 3.371.011 | 0,062364 / 0,036679 | 0,068470 / 0,039870 |
| `distance/sigma/distance` | 3.360 | 24 | 36.437.209 | 0,054582 / 0,032739 | 0,066371 / 0,043982 |
| `distance/sigma/mask` | 79 | 14 | 25.767 | 0,046510 / 0,031919 | 0,059345 / 0,041635 |
