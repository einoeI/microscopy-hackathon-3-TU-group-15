# Wo sich weitere Arbeit lohnt · Bestandsaufnahme #81

**Zuerst die Unsicherheit von `strongweight` prüfen. Für einen kleineren Bildfehler verspricht ein einziger zusätzlicher GMRF-Anteil am meisten.** Bei Scanabbrüchen außerhalb von STEM erklärt eine harmonische Beimischung schon rund 72 % des beobachteten Gewinns.

| Rang | Idee | Erwartbare Größenordnung auf 30 Zellen | Aufwand mit vorhandenen Mittelwerten¹ | Risiko und Beleg |
| ---: | --- | --- | --- | --- |
| 1 | [Uneinigkeit zusätzlich zur Distanz](#streuung-bei-gleichem-bild) | CRPS −0,000458 gegenüber reiner Neuskalierung, −0,000873 gegenüber `distance`. NRMSE unverändert. | 90–150 min | 87,06 % statt 90,32 % Abdeckung. Vorhersagen mit Gewicht null kosten Zeit. Die richtige räumliche Zuordnung gewinnt in allen 30 Zellen gegen die Vertauschung. |
| 2 | [`strongweight` + `gmrf_aniso`](#ein-zusätzlicher-anteil) in 20 Zellen ohne STEM und Cutoff | NRMSE −0,000304 gegenüber `strongweight`, davon −0,000143 über 1:1 hinaus. Optimistische Grenze −0,000365. | 60–100 min | Alle drei inneren Folds besser. Nur drei KPFM-Gruppen. Den zusätzlichen Fit gegen die einfache Halbierung prüfen. |
| 3 | [Ein Zusatz pro Kanal bei Cutoff](#scanabbruch) außerhalb STEM | NRMSE −0,000093 gegenüber `strongweight`, nur −0,000025 über die Wavelet-Kontrolle hinaus. Optimistische Grenze −0,000101. | 45–75 min | Der Großteil entfällt auf AFM-Höhe. Hier kommt die harmonische Beimischung bis auf 0,000006 an die beste heran. Bei Zeitdruck weglassen. |

¹ Planwerte für je eine eigenständige Offline-Prüfung mit vorhandenen Vorhersagen. Die Beträge sind **Hinweise aus Train 0**, keine Vorhersage für unbekannte Bilder. Ein negatives Ergebnis bleibt möglich. Die Größenordnungen der Ränge 2 und 3 setzen für alle übrigen Zellen unveränderte Ergebnisse voraus. NRMSE und CRPS lassen sich nicht gegeneinander aufrechnen.

[Vorabfestlegung](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/81#issuecomment-7792655004) · [Rangfolge vor der beschreibenden Auswertung](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/81#issuecomment-7792845986) · [30 Zellen](#wo-der-restfehler-liegt) · [Alle Verfahren und Fälle](audit_tables.md) · [Train-Diagnosen](#spielraum-auf-train-0) · [Literatur](#literaturabgleich) · [Reproduktion](#reproduktion)

## Stand der Verfahren

Stand 17.12.2026. **SW** steht für den eingefrorenen `strongweight`-Mittelwert aus [#61](strongweight.md). „Ausgereizt“ gilt für den geprüften Suchraum und die verbleibende Zeit. „Offen“ bezeichnet eine prüfbare Lücke. „Lohnt nicht“ bedeutet, dass der Zusatznutzen den nächsten Versuch derzeit nicht rechtfertigt. Die [größten absoluten und relativen Fehler](audit_tables.md#größte-fehler) und [Pfade im Vergleich mit axes](audit_tables.md#pfade) stehen neben den Ergebnissen für [AFM-Höhe](audit_tables.md#afm-höhe), [PFM-Amplitude](audit_tables.md#pfm-amplitude), [Topografie](audit_tables.md#topografie), [KPFM](audit_tables.md#kpfm) und [STEM](audit_tables.md#stem). Die genannten offenen Einstellungen sind im jeweiligen Versuchsplan nicht als geprüft dokumentiert.

### Einzelverfahren

**[Median, linear und axes](../trustfill/reference.py) · als Referenzen ausgereizt.** `median` setzt den Median aller sichtbaren Werte ein. `linear` interpoliert spaltenweise. `axes` mittelt die gestützten Achsen. Fehlt die Stütze, bleibt der Median. `axes` nutzt ihn bei Cutoff direkt. Kein Parametersuchraum. Median und linear verlieren am stärksten relativ zu SW bei zufälligen AFM-Linien, `axes` bei STEM-Cutoff (+0,062978). Eine datenabhängige Richtungswahl fehlt. [Richtungsinformation](#diffusion-und-richtung) ist bei GMRF besser untersucht. Einen Trend hinter der letzten Messung behandeln bereits #20, #25 und #33.

**[Harmonisch #16](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/58) · als Basis ausgereizt.** Fünfpunkt-Laplace mit festen Messpunkten und Nullfluss am Rand, bei Fehler oder Residuum über 10⁻⁶ zurück auf `axes`. Keine Parametersuche, alle 3.660 Fälle gelöst. Größter Rückstand bei STEM-Lakes (+0,010110). Eine lokale, iterativ angepasste Leitfähigkeit fehlt. [Die Literatur](#diffusion-und-richtung) gibt dafür einen Hinweis. Zunächst bleibt die einfache Lösung als Start und Kontrolle gesetzt.

**[Biharmonisch #17](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/54) · weiterer eigener Fit lohnt nicht.** Regionsweise Δ²u = 0 in Float64. Maximal 65.536 Pixel je Region, Ausschlaggrenze eine sichtbare Spannweite, kein Clipping. Auf Train war Cutoff ohne Tiefengrenze mit 0,244 NRMSE schlechter als `axes` mit 0,141. Ab mehr als acht Pixeln Tiefe gilt jetzt `axes`. Der harte Übergang kann Nähte erzeugen. Ein weich auslaufender Übergang blieb offen. Der [direkte Vergleich](#ein-zusätzlicher-anteil) spricht bei neuen Varianten für `gmrf_aniso`.

**[TV #10](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/57) · offen, nachrangig.** Isotrope Totalvariation ab `axes`, Chambolle–Pock mit τ = σ = 0,35 und θ = 1. Projektion auf die Messwerte, alle zehn Schritte Änderung unter 10⁻⁴ prüfen, maximal 2.000 Schritte. Fest vorgegeben. 876 Fälle erreichen das Limit, dort liegt die NRMSE mit 0,065603 über `axes` mit 0,065051. Größter Abstand zu SW bei Topografie-Lakes. [Richtungsabhängige TV](#diffusion-und-richtung) fehlt, zusätzliche Iterationen allein sind durch diese Fallteilung nicht begründet.

**[GMRF #59](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/67) · Mittelwert offen, native Streuung lohnt derzeit nicht.** Isotrop entspricht der Mittelwert #17. Anisotrop bestimmen sichtbare zweite Differenzen das Verhältnis wₓ/wᵧ = RMS(Dᵧᵧ)/RMS(Dₓₓ), begrenzt auf 0,1 bis 10 bei Summe 2. Mindestens 32 Stützstellen, Ridge 10⁻⁴, Tiefenlimit acht. Drei Fälle brauchen das Standardverhältnis. Exakte Varianz bis 1.000 Pixel pro Region, sonst 128 Monte-Carlo-Proben mit Seed 59. Die Rechengrenzen stammen aus synthetischen Laufzeittests, die übrigen Werte waren fest. In Standard liefert die isotrope Streuung nach `scale` 0,05929 CRPS gegenüber 0,04179 mit `distance` am gleichen Bild. Anisotrop sind es 0,06790 mit `scale`. Die native Streuung ist besonders bei PFM zu breit. Ein räumlich variierender Richtungstensor fehlt. [Rang 2](#ein-zusätzlicher-anteil) braucht nur die vorhandenen Mittelwerte.

**[NLM #14](nlm.md) · als Mitglied sinnvoll, größere Suche lohnt derzeit nicht.** Nichtlokales Mittel aus sichtbaren Nachbarschaften, 13×13 mit mindestens acht gemeinsamen Messungen, halber Niveauausgleich. Alle Verschiebungen bis vier und bis zu 36 weitere Paare bis 48 Pixel je Achse. Lokale Kosten und die dritte Potenz der globalen Kosten gehen invers ein. Untersucht wurden Breiten von 7 bis 15, vier oder acht Stützen, Niveau und Gewichtung, zuletzt 444 Train-Fälle mit bis zu 512 Zielpixeln je Fall. Bei Scanabbruch deckt die Suche in Standard nur 8,05 % von H. [Rotation und Skalierung](#ähnliche-bildausschnitte) helfen nur, wenn vergleichbare gemessene Ausschnitte existieren. 14 Full-Fälle fallen ganz auf `axes` zurück.

**[PatchMatch #18](patch.md) · in dieser Form ausgereizt.** Verschiebungssuche mit zwei Startvorschlägen, drei Durchgängen, ≥12 gemeinsamen Messpunkten und mindestens einem Viertel der sichtbaren Zielstütze. Für Lakes auf 74 Train-Bildern gewann 21×21 auf Raster 4 gegen 13×13 auf Raster 3 wegen der Stützfläche. Nach der Abstimmung 96 Nachbarschritte mit Bindung 10⁻⁶/(Kosten + 10⁻⁶). Die auf Train geprüfte stärkere Bindung mit einem aus dem Median der effektiven Kosten abgeleiteten Faktor schadete. **`patch_smooth`** allein erklärt 81,8 % des Standard-Gewinns gegen `axes`. **`patch_support`** überträgt nur die Stützfläche. Ohne Cutoff ist `patch` in Full schwächer als Glättung (0,048595 gegen 0,048473). [Gruppen ähnlicher Patches mit Rangreduktion](#ähnliche-bildausschnitte) blieben offen. Für neue Verfahren ersetzt `harmonic` die reine Glättung, die als Kontrolle erhalten bleibt.

**[Stationäre Wavelets #15](wavelet.md) · als Einzelverfahren vorerst ausgereizt.** 444 Train-Fälle, Starts `axes` und `harmonic`, db2 mit ein oder zwei Ebenen und sym4 mit zwei, Endschwellen 0,003 oder 0,03. Gewählt wurde sym4 nach harmonischem Start, weiche Schwelle 0,12 bis 0,03 in acht Schritten, Toleranz 10⁻⁴, maximal zwölf Schritte. 3.654 Fälle erreichen dieses Limit. 93,7 % des Standard-Gewinns gegen `axes` stammen vom Start. Bei STEM-Lakes bleibt der größte Rückstand. [Gerichtete Filter](#dünn-besetzte-darstellungen) fehlen. Eine zweite Schrumpfung nach einer starken Mischung schadete in #69.

**[DCT und Compressed Sensing #19](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/64) · außerhalb STEM lohnt nicht.** Globale 2D-DCT, FISTA in acht Stufen ab 0,25 des maximalen Nicht-DC-Koeffizienten, Toleranz 10⁻⁴. Auf 90 Train-Fällen standen Endschwelle und Iterationslimit 0,02/50, 0,005/150 und **0,08/150** zur Wahl. Standard verliert besonders bei Scanlinien. [Die STEM-Kontrolle](audit_tables.md#stem) liegt mit 0,102577 NRMSE über Wavelet mit 0,088437. Im Train von Fold 0 liegt CS auf STEM sogar hinter `axes`. [Ein maskiert gelerntes Wörterbuch](#dünn-besetzte-darstellungen) wäre ein anderes Modell. Vorerst hat Wavelet Vorrang.

**[Fourier #9](fourier.md) · auf STEM offen.** Bis zu zwölf Frequenzen mit übereinstimmender Phase in drei von vier Quadranten, zwei Richtungen mit |cos| ≤ 0,92, lokale Phasenanpassung mit σ = 4 Zeilen. Die letzten acht beobachteten Zeilenkoeffizienten bestimmen das Abklingen. Train umfasste elf Kacheln, die Streifenprobe Breiten 1, 2, 3, 4, 6, 9 und 16. Bei schwachen oder kollinearen Peaks greift die Gaußglättung mit σ = 24, 8, 3 und 1,3. Nur 9/120 Gitterfits in Fold 0 gegenüber 339/570 in Full. Eine lokale Verzerrungskarte mit Defektprüfung fehlt. [Die Mehrbildliteratur](#gitter-und-neuronale-verfahren) belegt dafür keinen Gewinn auf einzelnen Kacheln.

### Auswahl und Mischungen

**[Gleichgewichtung #38](equal.md) · als Kontrolle ausgereizt.** Ohne Suche je 50:50 `axes` und NLM in Standard, Fourier und NLM auf STEM. Das zweite Paar verliert in Full gegen Fourier (0,090744 statt 0,088119), besonders bei Abbruch. Andere Anteile wurden im selben Versuch nicht optimiert. [#34](selfweight.md) prüft sie auf demselben Bild.

**[Lookup #37](lookup.md) · lohnt mit diesem Satz nicht weiter.** Pro Kanal und Maske gewinnt auf Train das kleinste Mittel aus `axes`, Glättung, NLM, Patch und zusätzlich Fourier auf STEM. Unter vier Gruppen gilt der Kanalgewinner, ohne Stütze `axes`. Kontrolliert gegen Kanalwahl und einziges festes Verfahren. KPFM hat nur drei Trainingspaare. Der Standardvorteil gegen Patch verschwindet ohne STEM-Cutoff. Eine graduelle Annäherung an das Kanalgewicht fehlt bei Lookup und ist bei [#39](fixedweight.md) besser aufgehoben.

**[Selektor #35](selector.md) · in dieser Form ausgereizt.** 22 Merkmale schätzen Kandidatenfehler desselben Satzes pro Bild. Ridge mit n × {1, 0,1, 0,01} oder 96 Extra Trees mit Tiefe bis acht und mindestens 30, 10 oder 3 Fällen je Blatt. Gewählt wurden Bäume mit 3 Fällen in Fold 0–2 und 10 in Fold 3–4. Die Gruppenregel aus Lookup bleibt. Ohne STEM gewinnt er nur 0,000142 gegen Lookup. Insgesamt ist `harmonic` allein praktisch gleichauf. Gewichte aus der Unsicherheit der Rangfolge fehlen. [Die Wahl je Zelle](#spielraum-auf-train-0) begrenzt den Spielraum einer starren Tabelle.

**[Selbstprüfung #34](selfweight.md) · für die beiden Paare ausgereizt.** Eine bis drei Prüfmasken und λ aus 0,005, 0,02, 0,1 und 0,5. Gewählt wurden zwei und 0,005 für beide Paare aus #38. Die quadratische Fehlermatrix bestimmt konvexe Gewichte mit Ridge zum Mittel. Die harte Kontrolle nimmt die kleinste Diagonale. Beide Zweierpaare lassen große STEM-Abbrüche schlecht gestützt. Eine [räumliche Selbstprüfung](#mischungen-und-räumliche-prüfung) ist bereits Gegenstand von #76–#79.

**[Kaskaden #62](cascade.md) · lohnen derzeit nicht.** Vier feste Paare ohne weitere Suche. Auf Train gewann Patch vor NLM mit harmonischer Ergänzung ungestützter Stellen. Auf STEM gewann ein Gittertrend vor dem Gaußtrend mit harmonischer Restkorrektur. Die erste Kaskade verliert gegen `harmonic` in allen Folds. Die zweite verliert gegen das jeweilige parallele Halbmittel in allen sechs STEM-Zellen. Eine ortsabhängige Übergabe wäre neu, fällt aber in die bereits untersuchte [lokale Gewichtung](#mischungen-und-räumliche-prüfung).

**[strongweight #61](strongweight.md) · offen, Referenz für alle drei Vorschläge.** Jeweils harmonisch und NLM, zusätzlich Patch, Biharmonik, beide oder keines davon, auf STEM jeweils auch Fourier. Mit dem Raster aus #34 sind das 48 Varianten. Innerhalb 0,1 % vom Minimum gewinnt der kleinere Satz mit weniger Prüfungen. Eingefroren sind Satz 3 mit Biharmonik, zwei Prüfungen und λ = 0,02. Die harte Wahl erklärt 78,7 % des NRMSE-Vorsprungs gegen `harmonic`. Bei AFM- und STEM-Cutoff liegt harmonisch vorn. [Uneinigkeit](#streuung-bei-gleichem-bild) als eigener Unsicherheitsterm und ein [zusätzlicher GMRF-Anteil](#ein-zusätzlicher-anteil) wurden damit noch nicht geprüft.

**[Feste Gewichte #39](fixedweight.md) · als fester Satz ausgereizt.** Konvexe Mischung der Lookup-Kandidaten plus harmonisch und biharmonisch, optional TV. 24 Optionen aus drei Ebenen (gemeinsam, Kanal, Zelle), vier Ridge-Werten (0,001, 0,01, 0,05, 0,2) und TV an/aus. Die Zellgewichte werden zum Kanalvektor regularisiert. Unter vier Gruppen gilt der Kanalvektor, auch auf STEM mit nur zwei belegten Frames. Gewählt wurde stets die Zelle, λ je Fold 0,001 / 0,01 / 0,01 / 0,05 / 0,001, TV nur in Fold 3. STEM-Cutoff bleibt schwach. [#69](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/75) ergänzt den fehlenden GMRF- und Wavelet-Vergleich.

**[Pixelgewichte #40](pixel.md) · größeres Netz lohnt derzeit nicht.** Harmonisch, NLM, Patch und auf STEM Fourier. Punktweise 1×1 mit 556 Parametern gegen CNN mit Feld 17×17 und 33.092 Parametern, jeweils 2, 4 oder 8 Epochen. Die innere Wahl ergab Punkt/8, CNN/8, CNN/4, CNN/2, CNN/4. 61,2 % des Full-Gewinns gegen bildgemittelte Gewichte stammen aus STEM-Cutoff. Ohne STEM sind es nur 0,000229 NRMSE Vorteil. Größter Rückstand zu SW bei Topografie-Blobs. Ein explizites Unsicherheitsziel fehlt. [Rang 1](#streuung-bei-gleichem-bild) kommt dafür ohne Netz aus.

**[Finalmix #69](finalmix.md) · weitere Vergrößerung lohnt derzeit nicht.** B erweitert #39 um Wavelet und `gmrf_aniso`. CS kommt nur auf STEM hinzu, falls es dort auf Train `axes` schlägt (Folds 1–3). Gleiches Raster, Zellwahl in allen Folds, λ = 0,001 / 0,05 / 0,05 / 0,05 / 0,001, TV nur in Fold 3. B4 passt die vier stärksten Mitglieder je Kanal neu an. Nachbearbeitung C wählte unter Halbmittel (harmonisch mit NLM, auf STEM mit Fourier), #39 und B in allen Folds B als Start. B4 spart 25,85 % Inferenzzeit bei +0,000052 NRMSE. C verliert 0,000535 gegen B. Ohne STEM liegen B und SW bei 0,049310 und 0,049331 praktisch gleichauf. Ein [fester Zusatz zu den dynamischen SW-Gewichten](#ein-zusätzlicher-anteil) ist eine andere, noch offene Frage.

**[Unsicherheit #32](finalists.md) · offen.** `constant` schätzt je Kanal, `mask` verfeinert nach Maske und `distance` zusätzlich nach Abstand. Unter zwei Gruppen erfolgt der Rückfall auf die gröbere Stufe. Auf Calibration je eine Gruppe auslassen, bei höchstens 0,1 % Mehrfehler die einfachere Variante bevorzugen. Alle 20 Entscheidungen der vier Kandidaten ergaben `distance`. Damit sinkt der Full-CRPS von SW von 0,036240 auf 0,033620, die 90-%-Abdeckung von 91,77 % auf 88,53 %. [Rang 1](#streuung-bei-gleichem-bild) ergänzt die fehlende Streuung zwischen Mitgliedern und hält den Mittelwert fest. #29 bleibt der Vergleich der vorhandenen Kalibratoren.

## Wo der Restfehler liegt

**34,95 % der SW-NRMSE entfallen auf fünf Cutoff-Zellen, 20,34 % auf Lakes.** Die größte Zelle ist STEM-Cutoff (8,62 %). Ihr Rückstand zum besten Einzelverfahren macht aber nur 0,001161 / 30 ≈ 0,000039 im Gesamtmittel aus. Bei einem neuen Verfahren zählen sowohl das Fehlerniveau als auch der belegte Abstand.

Die [vorab benannte Auswahl](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/81#issuecomment-7792655004) umfasst `axes`, `harmonic`, `biharmonic`, `tv`, `nlm`, `patch`, `wavelet` und `gmrf_aniso`, auf STEM zusätzlich `fourier` und `cs`. Niedrigste ungerundete NRMSE, Gleichstand alphabetisch. SW schlägt den Einzelsieger in **18/30** Zellen. Die Einzelspitzen verteilen sich auf GMRF (17), Wavelet (8), Fourier (4) und NLM (1). Die Glättung bleibt Kontrolle. Sie wäre nur bei KPFM-Cutoff besser als der aufgeführte Einzelgewinner (0,120449), dort bleibt SW mit 0,120063 vorn.

Anteil = Zellwert von SW geteilt durch die Summe der 30 SW-Zellwerte. **Positive Δ** bedeuten niedrigeren Fehler beim Einzelverfahren. Die Summe der ungerundeten Anteile ist 100 %. Dieser beschreibende Vergleich bestimmt keine neue Einsatzregel.

| Kanal | Maske | Fälle | Einzelsieger | NRMSE | SW | Δ SW − Einzel | Anteil |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| STEM | Cutoff | 95 | `wavelet` | 0,144393 | 0,145554 | +0,001161 | 8,62 % |
| KPFM | Cutoff | 50 | `wavelet` | 0,121641 | 0,120063 | −0,001579 | 7,11 % |
| Topografie | Cutoff | 255 | `wavelet` | 0,120991 | 0,119642 | −0,001350 | 7,08 % |
| PFM-Amplitude | Cutoff | 105 | `wavelet` | 0,110304 | 0,109211 | −0,001092 | 6,47 % |
| AFM-Höhe | Cutoff | 105 | `wavelet` | 0,094911 | 0,095849 | +0,000938 | 5,67 % |
| KPFM | Lakes | 50 | `gmrf_aniso` | 0,090097 | 0,087658 | −0,002439 | 5,19 % |
| PFM-Amplitude | Lakes | 105 | `wavelet` | 0,078994 | 0,077635 | −0,001359 | 4,60 % |
| STEM | Lakes | 95 | `fourier` | 0,079995 | 0,076076 | −0,003919 | 4,50 % |
| STEM | Scanlinien | 95 | `fourier` | 0,072357 | 0,072289 | −0,000069 | 4,28 % |
| Topografie | Lakes | 255 | `gmrf_aniso` | 0,072527 | 0,071709 | −0,000818 | 4,25 % |
| STEM | Zufallslinien | 95 | `fourier` | 0,071878 | 0,071423 | −0,000454 | 4,23 % |
| STEM | Blobs | 95 | `nlm` | 0,072601 | 0,070687 | −0,001914 | 4,18 % |
| STEM | Einzelpixel | 95 | `fourier` | 0,069763 | 0,069083 | −0,000679 | 4,09 % |
| PFM-Amplitude | Blobs | 105 | `gmrf_aniso` | 0,057268 | 0,054440 | −0,002828 | 3,22 % |
| KPFM | Scanlinien | 50 | `wavelet` | 0,053296 | 0,052868 | −0,000428 | 3,13 % |
| PFM-Amplitude | Scanlinien | 105 | `gmrf_aniso` | 0,048982 | 0,047708 | −0,001273 | 2,82 % |
| KPFM | Blobs | 50 | `gmrf_aniso` | 0,045490 | 0,046476 | +0,000987 | 2,75 % |
| PFM-Amplitude | Zufallslinien | 105 | `gmrf_aniso` | 0,044855 | 0,043327 | −0,001528 | 2,57 % |
| KPFM | Zufallslinien | 50 | `wavelet` | 0,042064 | 0,040609 | −0,001456 | 2,40 % |
| PFM-Amplitude | Einzelpixel | 105 | `gmrf_aniso` | 0,033789 | 0,033986 | +0,000197 | 2,01 % |
| AFM-Höhe | Lakes | 105 | `gmrf_aniso` | 0,031349 | 0,030427 | −0,000921 | 1,80 % |
| Topografie | Scanlinien | 255 | `gmrf_aniso` | 0,028679 | 0,028521 | −0,000158 | 1,69 % |
| Topografie | Blobs | 255 | `gmrf_aniso` | 0,027356 | 0,028416 | +0,001060 | 1,68 % |
| KPFM | Einzelpixel | 50 | `gmrf_aniso` | 0,027212 | 0,027278 | +0,000066 | 1,61 % |
| Topografie | Zufallslinien | 255 | `gmrf_aniso` | 0,018331 | 0,018482 | +0,000152 | 1,09 % |
| AFM-Höhe | Blobs | 105 | `gmrf_aniso` | 0,012000 | 0,012692 | +0,000692 | 0,75 % |
| AFM-Höhe | Scanlinien | 105 | `gmrf_aniso` | 0,010735 | 0,011063 | +0,000328 | 0,65 % |
| Topografie | Einzelpixel | 255 | `gmrf_aniso` | 0,009577 | 0,010423 | +0,000846 | 0,62 % |
| AFM-Höhe | Zufallslinien | 105 | `gmrf_aniso` | 0,009087 | 0,009419 | +0,000332 | 0,56 % |
| AFM-Höhe | Einzelpixel | 105 | `gmrf_aniso` | 0,005190 | 0,006048 | +0,000858 | 0,36 % |

## Vergleich der archivierten Läufe

**NRMSE / normalisierter Gauß-CRPS**, kleiner ist besser. Alle Reihen hier verwenden `constant` auf denselben Fällen. [Alle Folds](audit_tables.md#folds) und [Teilmengen](audit_tables.md#teilmengen) enthalten auch die übrigen Varianten. Die [Full-Pfade](audit_tables.md#pfade) trennen etwa die 339 Gitterfits von 195 schwachen und 36 kollinearen Peak-Fällen. Bei SW kommen 441 Fälle mit genau einem aktiven Mitglied auf 0,044687 / 0,031800 gegen 0,058759 / 0,041623 für `axes`. In den übrigen 3.219 sind es 0,056155 / 0,036130 gegen 0,065620 / 0,042177. Die Fallmengen sind unterschiedlich schwer.

| Auswahl | Fälle | strongweight | axes | harmonic | patch_smooth | wavelet |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Full | 3.660 | 0,056302 / 0,036240 | 0,066813 / 0,043166 | 0,060021 / 0,037980 | 0,062635 / 0,040655 | 0,059252 / 0,037683 |
| 0 · Standard | 720 | 0,056679 / 0,037009 | 0,071539 / 0,047561 | 0,059568 / 0,038448 | 0,066786 / 0,044577 | 0,058764 / 0,038163 |
| 1 | 720 | 0,057136 / 0,036305 | 0,066604 / 0,041742 | 0,060851 / 0,038191 | 0,062341 / 0,039236 | 0,060136 / 0,037885 |
| 2 | 720 | 0,054160 / 0,035272 | 0,062139 / 0,040065 | 0,057926 / 0,036916 | 0,058252 / 0,037716 | 0,057135 / 0,036618 |
| 3 | 720 | 0,060712 / 0,038317 | 0,072279 / 0,045182 | 0,065361 / 0,040435 | 0,067707 / 0,042462 | 0,064425 / 0,040076 |
| 4 | 780 | 0,054072 / 0,035007 | 0,062456 / 0,041630 | 0,057751 / 0,036640 | 0,058911 / 0,039587 | 0,057113 / 0,036392 |
| Ohne STEM | 3.090 | 0,049331 / 0,032091 | 0,056866 / 0,036178 | 0,052715 / 0,033574 | 0,053626 / 0,034253 | 0,051956 / 0,033306 |
| Ohne Cutoff | 3.050 | 0,043950 / 0,029684 | 0,052334 / 0,034753 | 0,048329 / 0,031696 | 0,048473 / 0,032605 | 0,047413 / 0,031339 |
| STEM-Cutoff | 95 | 0,145554 / 0,088277 | 0,208532 / 0,143403 | 0,144423 / 0,087244 | 0,200867 / 0,136083 | 0,144393 / 0,087260 |

**Laufzeiten aus [#61](strongweight.md).** Quick mit 30 Fällen ergab 0,046549 / 0,032162 gegen 0,053956 / 0,035899 für `axes`, bei 23,82 gegen 0,10 s summierter Inferenz. Standard benötigte 719,66 gegen 2,76 s, Full 3.439,68 gegen 13,30 s. Das sind gespeicherte Einzelzeiten unter paralleler Last. Laufzeit mit Cache, CPU-Zeit und Inferenzsumme sind verschiedene Größen. Quick prüft die technische Vergleichbarkeit und hat eine eigene kleine Kalibrierstichprobe. Die unveränderten Lauf-IDs sind `quick-1a75c1ff27a5e49d`, `standard-b17925b40fdc9bf7` und `full-58d8efdf085e8c1f` (Stand `9d70708`).

## Spielraum auf Train 0

Hier werden nur die **2.220 Train-Fälle von Fold 0** verwendet. Das sind 74 Bilder, 57 operative Herkunftsgruppen und 24.114.942 zusätzliche Zielpixel H. Die drei Teilfolds 2, 3 und 4 wurden abwechselnd zurückgehalten. Für die jeweils andere Seite blieben zwei vollständige Teilfolds. Zielwerte von Validation 0 und Calibration 1 spielen hier keine Rolle. Die Verfahren waren bereits eingefroren, mehrere hatten genau diese Bilder bei der Parameterwahl gesehen. Die Eingrenzung auf Teilmengen erfolgte ebenfalls auf Train 0. Die internen Vergleiche sind deshalb explorativ.

### Streuung bei gleichem Bild

**Die Ensemblemitglieder liefern räumliche Information über den Fehler. Der niedrigere CRPS geht mit zu engen Intervallen einher.** Ausgangspunkt sind die drei festen Mitglieder von SW, auf STEM vier. Der Mittelwert μ und seine Gewichte bleiben für jeden Fall unverändert. S ist je Pixel die ungewichtete Standardabweichung aller Mitgliedsmittelwerte in Messeinheiten, einschließlich Nullgewichten, mit Divisor Anzahl der Mitglieder. Es gilt

$$
\sigma^2(p)=a^2\sigma_{\mathrm{distance}}^2(p)+b^2 S^2(p).
$$

Die [Projektkalibratoren](../trustfill/calibration.py) für `constant`, `mask` und `distance` wurden je Teilung ausschließlich auf den beiden inneren Anpassungsfolds neu geschätzt. Auf denselben zwei Folds minimiert ein gemeinsames Paar den CRPS über 30 gleich gewichtete Zellen. Getestet wurden a ∈ {0,5 / 0,75 / 1 / 1,25 / 1,5} und b ∈ {0 / 0,5 / 1 / 2}. Bei Gleichstand gewinnen kleineres b, geringerer Abstand von a zu 1 und zuletzt kleineres a. Die einfachere Kontrolle „Faktor“ erlaubt nur b = 0. Sie ist eine Neuskalierung von `distance` und hat eine andere Bedeutung als die Framework-Option `scale` für native Streuungen.

| Train 0 | Fälle | Distanz | Faktor | + Streuung | Vertauscht¹ | Abdeckung Distanz | Abdeckung + Streuung |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Alle | 2.220 | 0,032509 | 0,032094 | 0,031636 | 0,031926 | 90,32 % | 87,06 % |
| Ohne STEM | 1.890 | 0,027365 | 0,026895 | 0,026451 | 0,026791 | 90,50 % | 88,03 % |
| Ohne Cutoff | 1.850 | 0,025924 | 0,025552 | 0,025093 | 0,025358 | 90,36 % | 87,89 % |
| STEM-Cutoff | 55 | 0,087494 | 0,085251 | 0,083079 | 0,083435 | 89,93 % | 84,32 % |
| Cutoff ohne STEM | 315 | 0,059917 | 0,059694 | 0,059666 | 0,060103 | 90,22 % | 82,57 % |
| Fold 2 | 720 | 0,031288 | 0,030726 | 0,030359 | 0,030597 | 92,52 % | 89,61 % |
| Fold 3 | 720 | 0,035488 | 0,035429 | 0,034796 | 0,034986 | 87,73 % | 85,69 % |
| Fold 4 | 780 | 0,031227 | 0,030674 | 0,030292 | 0,030718 | 90,29 % | 85,66 % |

¹ Die Vertauschung ordnet S **innerhalb desselben Falls und derselben Abstandsklasse** auf H zufällig um und lässt a und b unverändert. Die Pixelverteilung von S innerhalb dieser Klassen bleibt gleich. Die räumliche Zuordnung geht verloren. Diese Negativkontrolle kennt H und ist allein für die Auswertung geeignet. Für jeden Fall initialisiert der Little-Endian-Wert der ersten acht Bytes von SHA-256 über `152026/` plus Fall-ID den NumPy-Generator `default_rng`. Klassen aufsteigend, Grenzen 2, 4, 8, 16, 32 mit Gleichheit in der höheren Klasse.

- **Was erklärt den Gewinn?** `constant` erreicht 0,035377, `mask` 0,032908, `distance` 0,032509. Ein Faktor von 0,75 in allen drei Teilungen senkt den CRPS auf 0,032094, aber die Abdeckung auf 84,25 %. Die zusätzliche Streuung senkt den CRPS in 28 von 30 Zellen, im Gesamtmittel um weitere 0,000458 (1,43 %). Die beiden Ausnahmen sind KPFM- und Topografie-Cutoff. Die Rundung erfolgt erst nach der Differenzbildung.
- **Wie viel ist ortsspezifisch?** Für die zurückgehaltenen Folds 2 / 3 / 4 werden die Faktoren a = 0,75 / 0,75 / 0,5 und b = 1 / 1 / 2 gewählt. Gegen die Vertauschung mit gleichen Faktoren sinkt der CRPS in 30/30 Zellen um im Mittel 0,000291. Lässt man auch die vertauschte Kontrolle ihr Paar selbst bestimmen, erreicht sie 0,031869. Es bleiben 0,000234 Vorteil. Eine feste Permutation prüft die Richtung, sie liefert keinen Signifikanztest.
- **Wie stabil ist das?** Bei Auslassung jeweils einer der 57 Gruppen liegt Δ CRPS gegenüber dem Faktor zwischen −0,000490 und −0,000392, gegenüber der gleich skalierten Vertauschung zwischen −0,000306 und −0,000262. Die Schätzungen bleiben dabei fest. Ohne STEM beträgt der Vorteil gegen den Faktor 0,000444. Bei Cutoff insgesamt sinkt die Abdeckung auf 82,92 %. [Aufschlüsselung nach Kanal und Maske](audit_tables.md#zusatznutzen-der-streuung).
- **Wie weit könnte es höchstens gehen?** Für festen Mittelwert minimiert σ = |y − μ| / √(ln 2) den Gauß-CRPS eines einzelnen Pixels. Die Ableitung nach σ ist 2φ((y − μ)/σ) − 1/√π mit φ als Standardnormaldichte. Mit dem numerischen Boden der [Metrik](../trustfill/metrics.py) ergibt das hier 0,024735. Diese unrealistische Untergrenze nutzt die unbekannten Fehler jedes Pixels. Sie sagt nichts darüber, welcher Anteil erlernbar ist.

**Rückfall bei geringer Stütze.** Unter zwei verschiedenen Gruppen pro Distanzklasse bleibt der Maskenwert, nötigenfalls der Kanalwert. Die Formel nutzt dann diese gröbere Streuung als Basis. Jede Zeile vergleicht dieselben H-Pixel gegen `axes` mit eigener innerer Distanzkalibrierung. Die Fallzahlen überschneiden sich. Im kleinen Rückfallpfad verschlechtert die zusätzliche Streuung den CRPS um 0,000398 gegenüber Distanz allein.

| Stütze | Fälle | Pixel in H | Zellen | SW + Streuung | SW Distanz | axes Distanz |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Klasse | 2.220 | 24.100.325 | 30 | 0,056029 / 0,031623 | 0,056029 / 0,032496 | 0,065347 / 0,037908 |
| Rückfall | 34 | 14.617 | 11 | 0,052173 / 0,030965 | 0,052173 / 0,030568 | 0,069085 / 0,041696 |

**Kosten.** Mit den vorhandenen Mittelwerten dauerte die Streuungsdiagnose einschließlich Raster, Kontrollen und Nachprüfung rund 64 s, die Bereitstellung der Train-Statistiken zuvor rund 61 s. Bei neuer Inferenz überspringt SW in 1.325 von 2.220 Train-Fällen mindestens ein Mitglied. Für S wären dort **1.641 zusätzliche Einzelvorhersagen** nötig. Im archivierten Full sind es 2.765 fehlende von 11.550 möglichen Endvorhersagen. Die inneren Selbstprüfungen liefern keine Endvorhersagen. Deshalb gehören eine Variante nur mit aktiven Mitgliedern, ein Laufzeitvergleich und eine Kontrolle gegen Unterdeckung in einen Folgeversuch. Aus dem CRPS allein folgt keine Freigabe.

### Was ein Orakel leisten könnte

Die ersten fünf Vergleichsspalten nach SW benutzen die wahren Train-Ziele **auch bei der Entscheidung**. Sie geben optimistische Untergrenzen für den Fehler innerhalb der genannten Klasse. „Zelle“ wählt SW oder ein Einzelverfahren pro Kanal und Maske. „Bild × Maske“ hält diese Wahl über alle fünf Wiederholungen fest. „Fall“ darf sie je Wiederholung ändern. „Paar“ mischt SW konvex mit höchstens einem weiteren Mitglied. Die beiden rechten Spalten bestimmen Wahl bzw. Paar je Zelle auf den jeweils anderen zwei Teilfolds.

| Train 0 | SW | Zelle | Bild × Maske | Fall | Paar pro Zelle | Paar pro Fall | Wahl innen | Paar innen |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Alle | 0,056059 | 0,055770 | 0,055122 | 0,054524 | 0,055522 | 0,054215 | 0,056004 | 0,055776 |
| Ohne STEM | 0,047923 | 0,047600 | 0,047069 | 0,046487 | 0,047322 | 0,046147 | 0,047759 | 0,047481 |
| Ohne Cutoff | 0,044440 | 0,044199 | 0,043787 | 0,043418 | 0,043969 | 0,043138 | 0,044352 | 0,044114 |
| STEM-Cutoff | 0,137416 | 0,136524 | 0,131151 | 0,127487 | 0,136117 | 0,127068 | 0,139713 | 0,139900 |
| Cutoff ohne STEM | 0,108334 | 0,107902 | 0,106964 | 0,105698 | 0,107578 | 0,105234 | 0,107902 | 0,107638 |
| Fold 2 | 0,054160 | 0,053338 | 0,052501 | 0,051782 | 0,053218 | 0,051507 | 0,053842 | 0,053611 |
| Fold 3 | 0,060712 | 0,060574 | 0,059966 | 0,059324 | 0,060357 | 0,059011 | 0,060861 | 0,060620 |
| Fold 4 | 0,054072 | 0,054060 | 0,053547 | 0,053100 | 0,053692 | 0,052767 | 0,054062 | 0,053840 |

**Ein reiner Wechsel bringt wenig.** Muss sich das Orakel je Zelle auf ein Einzelverfahren festlegen, kommt es auf 0,056488 und liegt damit hinter SW. Darf es SW behalten, sinkt der Fehler gegenüber SW um höchstens 0,000289. Bei innerer Wahl bleiben 0,000054. Eine Mischung je Zelle lässt höchstens 0,000537 zu, intern bleiben 0,000282. Mit Kenntnis der Ziele pro Fall liegt die optimistische Grenze für den Gewinn unter den getesteten Paaren bei 0,001843. Diese Grenzen gelten weder für neue Kandidaten noch für pixelweise Gewichte. [Zellweise Orakel](audit_tables.md#orakel-je-zelle).

Für ein Mitglied v und Anteil t ∈ [0,1] ist die gemischte Vorhersage μ + t(v − μ). Pro Fall genügen die Mittel von e², eu und u² auf H mit e = (μ − y)/R und u = (v − μ)/R bei der Referenzspannweite R. Minimiert wird das Mittel der **Fallwurzeln** √(⟨e²⟩ + 2t⟨eu⟩ + t²⟨u²⟩). Pro Zelle haben alle Bilder fünf Wiederholungen. [SciPy, beschränkte skalare Minimierung](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.minimize_scalar.html) mit `xatol=1e-10` und Prüfung beider Endpunkte genügt. Bei Gleichstand kleinerer Anteil, dann Name. Für das Fallorakel genügt −⟨eu⟩/⟨u²⟩, auf das Intervall begrenzt, bei identischen Bildern t = 0.

### Ein zusätzlicher Anteil

**GMRF vor Biharmonik ist auf Train direkt belegt.** Auf 30 Zellen erreicht `gmrf_aniso` 0,062220 gegenüber 0,063601 für `biharmonic`. Es gewinnt in allen 30, ohne STEM um 0,001579 und nach Auslassung einzelner Gruppen insgesamt um 0,001288 bis 0,001521. Das ist der Vergleich der vollständigen Adapter einschließlich ihrer Rückfälle. Das historische SW behält seinen bisherigen Satz.

Als **einziger fester Zusatzkandidat** mit innen bestimmtem Anteil pro Zelle verbessert GMRF die NRMSE über alle 30 Zellen um 0,000221. Jede andere vorab zugelassene und über alle Kanäle verfügbare Einzelergänzung verliert im selben Vergleich. Selbst bei GMRF ist der 30-Zellen-Vorteil in Teilfold 3 weg (Δ +0,000005). Bei STEM-Cutoff schadet GMRF um 0,001951. Auf den **20 Zellen ohne Cutoff und STEM** sinkt die NRMSE bei 1.575 Fällen von 0,035841 auf 0,035385. Ein 50:50-Mittel kommt auf 0,035600, derselbe Fit mit Biharmonik auf 0,035835, mit Wavelet auf 0,035937 und mit harmonisch auf 0,035979. Die gegenüber SW eingesparten 0,000456 entsprechen × 20/30 rund 0,000304 im Gesamtmittel.

Bei 46 einzelnen Gruppenauslassungen liegen die Differenzen zu SW zwischen −0,000520 und −0,000421, zum 50:50-Mittel zwischen −0,000294 und −0,000151. Der beste Anteil bei Kenntnis der ganzen Zelle ergäbe 0,035293. Ein aufwendigeres Modell hat wenig Spielraum, wenn es bei demselben Paar bleibt. [Kontrollen je Fold und Kanal](audit_tables.md#ein-weiteres-mitglied-für-strongweight).

### Scanabbruch

**Vier Nicht-STEM-Zellen, 315 Fälle.** Die innere Paarwahl erreicht 0,107638 gegenüber 0,108334 für SW. Bei Auslassung einzelner Gruppen bleibt Δ zwischen −0,000778 und −0,000263. Alle drei inneren Teilungen wählen Wavelet für AFM-Höhe, Patch für PFM und Topografie sowie `axes` für KPFM. Dies beschreibt die Diagnose. Es legt keine künftige Kanaltabelle fest.

Allein bei AFM-Höhe sinkt der Fehler von 0,095551 auf 0,093562. Eine harmonische Beimischung erreicht dort 0,093568. Über alle vier Zellen erreicht SW mit harmonischer Ergänzung 0,107830 und mit Wavelet 0,107827. Nach Gewichtung mit 4/30 bleiben der freien Wahl nur etwa 0,000025 gegenüber der einfachen Wavelet-Ergänzung. Das erklärt den dritten Rang.

**STEM-Cutoff getrennt lassen.** Das Paarorakel liegt bei 0,136117 gegen SW mit 0,137416. Die inneren Entscheidungen springen zwischen CS, TV und Fourier und verschlechtern den zurückgehaltenen Fehler auf 0,139900. Bei nur elf Train-Kacheln aus höchstens zwei Frames gibt es keine belastbare Grundlage für eine Sonderregel.

## Literaturabgleich

Ausgangspunkt waren die [Forschungsnotizen](../research/Vault/Start.md), insbesondere [Inpainting](../research/Vault/Inpainting.md), [STEM](../research/Vault/STEM.md), [SPM](../research/Vault/Reddy-Kalinin.md) und [Unsicherheit](../research/Vault/Unsicherheit.md). Die Befunde sind mit den Originalarbeiten verlinkt. Der Stichtag für den Verfahrensvergleich ist die Vorabfestlegung in #81. Für laufende Arbeiten werden nur Hinweise gegeben. **Kein dB-Wert, RMSE oder CRPS eines Papers geht in die lokale Rangliste ein.** Beurteilt wird die Übertragbarkeit auf ein einzelnes 256×256-Messbild mit bekannter Maske. Die genannten Bibliotheken bieten Bausteine dafür. Ihre Lizenzen gelten jeweils für die Bibliothek, eine vollständige Referenzimplementierung des Papers ist damit nicht zugesichert.

### Diffusion und Richtung

- [Lenzen und Berger, Tab. 1](https://ipa.math.uni-heidelberg.de/ipa-bib-generate/Papers/lenzen_berger_ssvm2015.pdf#page=6) vergleichen fünf Testbilder. Bei Inpainting steigt das Ähnlichkeitsmaß durch vier äußere Schritte einer aus der Lösung aktualisierten anisotropen TV gegenüber Standard-TV um 0,017–0,046, bei Cameraman von 0,945 auf 0,973. Die Parameter wurden mit bekannter Referenz per hierarchischer Rastersuche optimiert. Lokale Richtungen wären aus einer ersten Füllung schätzbar. Große Löcher können dabei schon den falschen Verlauf vorgeben.
- [Barbu, Tab. 2](https://mss.academiaromana-is.ro/mem_sc_st_2019/4_Barbu_MSS%202019.pdf#page=13) berichtet 36,13 dB für anisotrope Diffusion, 29,69 für harmonische Fortsetzung und 34,26 für TV. TV in der H⁻¹-Norm erreicht 36,38 dB. Die Abgrenzung der Bild- und Maskenstichprobe ist zu knapp für eine Prognose im Rastermikroskop. Für #16 und #10 spricht das für eine gemeinsame Richtungs- und Startkontrolle.
- [Mikroskopie mit Lissajous-Abtastung, Abb. 6](https://charlesbouman.org/publications/orig-pdf/oe-2014.pdf#page=5) verwendet ein verallgemeinertes Gauß-Markov-Feld über Raum **und Zeit**. Im CCD-Video mit simulierter 250-Hz-Abtastung beträgt der berichtete mittlere Fehler 3,4 Graustufen auf 0–255. Die anderen Zeitpunkte messen zuvor verfehlte Stellen. Das Ergebnis enthält keinen isolierten Gewinn für ein zweidimensionales anisotropes GMRF. Maßgeblich für Rang 2 ist darum der gepaarte Train-Vergleich samt [Trennung von Rand, Ridge und Anisotropie in #59](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/67).

Für dünn besetzte lineare Systeme und Richtungsfilter eignet sich [SciPy, BSD-3-Clause](https://raw.githubusercontent.com/scipy/scipy/main/LICENSE.txt). #17 nutzt bereits einen privaten Regionslöser aus [scikit-image 0.26, dateispezifische Lizenzen, überwiegend BSD-3-Clause](https://scikit-image.org/docs/stable/license.html). Ein Wechsel der Version bräuchte einen Vergleich mit der eingefrorenen Diskretisierung.

### Ähnliche Bildausschnitte

- [Wong und Orchard, Tab. 1](https://cs.uwaterloo.ca/~jorchard/academic/Wong_ICIP08.pdf#page=3) erzielen auf vier Bildern mit 10×10-Patches durch gewichtete Beiträge mehrerer Quellen 1,03–2,46 dB mehr als mit einer einzelnen. NLM und Patch verwenden diesen Grundgedanken bereits. Bei fehlender Überlappung bleibt auch mehreren Quellen die Information über die Lücke verborgen.
- [Generalized PatchMatch, Abschnitt 3.4 und Abb. 3](https://gfx.cs.princeton.edu/pubs/Barnes_2010_TGP/generalized_pm.pdf#page=1) erweitert die Suche von zwei auf vier Parameter mit Drehung und Maßstab. Gezeigt wird die Konvergenz der Korrespondenzsuche. Ein gesicherter Gewinn für maskierte Messwerte lässt sich daraus nicht ablesen. Die Transformation müsste auch die Gültigkeitsmaske beachten. Interpolierte Quellwerte dürfen keine zusätzlichen Messpunkte vortäuschen.
- [Lokale Blockoperatoren und TV, Tab. 1](https://www.aimsciences.org/article/doi/10.3934/ipi.2018058?viewType=HTML) erreichen mit der ℓ₀-Variante auf Monarch bei zufällig fehlenden Pixeln 27,25 dB gegenüber 26,63 bei IDI-BM3D. Das ist ein Vergleich mit einem Inpainting-Verfahren auf BM3D-Basis. Ein gewöhnlicher Entrauscher auf Nullfüllung wäre keine gleichwertige Kontrolle.
- [SPG-SC, Abschnitt 4.2](https://mdpi-res.com/d_attachment/micromachines/micromachines-12-01205/article_deploy/micromachines-12-01205-v2.pdf#page=10) gewinnt bei 13 Farbbildern mit zufälligem Ausfall von 50–80 % der Pixel und Textmasken im Mittel 0,45 dB gegen gewichtete Kernnormminimierung und 2,79 dB gegen BPFA. Für niedrig-rangige Patchgruppen braucht es genügend wiederkehrende Strukturen. Gerade bei einseitigen Abbrüchen ist das zweifelhaft. Die naheliegende Kontrolle wäre identische Gruppierung ohne Rangreduktion.

Für maskierte Abstände, Faltungen und Singulärwerte genügen [NumPy, BSD-3-Clause](https://numpy.org/doc/stable/license.html) und [SciPy, BSD-3-Clause](https://raw.githubusercontent.com/scipy/scipy/main/LICENSE.txt). Den Aufwand für eine Transformationssuche rechtfertigt der bisher kleine Zusatz gegenüber Glättung nicht.

### Dünn besetzte Darstellungen

- [Gerichtete komplexe Framelets, Tab. 3](https://www.cambridge.org/core/services/aop-cambridge-core/content/view/8F79ED004D4AE6C29616341B6932B00A/S1446181117000219a.pdf/image_inpainting_from_partial_noisy_data_by_directional_complex_tight_framelets.pdf#page=6) erreichen auf Barbara (512×512, rauschfrei) bei 50 % zufälligem Ausfall 35,69 dB gegenüber 34,13 mit der Shearlet-Referenz. Bei 80 % sind es 28,11 gegenüber 28,08. Das spricht für eine Prüfung nach Maskengeometrie. Der Vergleich isoliert weder den Start von #15 noch die Wirkung bei fehlenden Zeilen.
- [BPFA bei dünn abgetastetem STEM, Abb. 2](https://arxiv.org/pdf/2112.11955#page=5) rekonstruiert einen 256×256-Ausschnitt mit bildinternem Wörterbuch. Zehn künstliche Masken, vorher mit BPFA entrauschte Referenz und 10 % Abtastung ergeben bei Zeilensprüngen 36,74 dB. Gleichmäßig zufällige Messpositionen liegen ungefähr 1 dB höher. Verändert wurde hier das **Abtastmuster**. Unsere Maske steht fest. Für einen Wörterbuchgewinn gegenüber Wavelet liefert diese Zahl keinen Nachweis.

[PyWavelets 1.10.0, MIT und BSD-3-Clause](https://pypi.org/project/PyWavelets/1.10.0/) deckt die vorhandene stationäre Transformation ab. [scikit-learn, BSD-3-Clause](https://raw.githubusercontent.com/scikit-learn/scikit-learn/main/COPYING) bietet Wörterbuchlernen für vollständige Merkmalsvektoren. Eine maskierte Zielfunktion oder die volle Bayes-Schätzung von BPFA erfordert zusätzliche Arbeit.

### Gitter und neuronale Verfahren

[FSHNet, Tab. 1 und 4](https://openaccess.thecvf.com/content/ICCV2021/papers/He_A_Hybrid_Frequency-Spatial_Domain_Model_for_Sparse_Image_Reconstruction_in_ICCV_2021_paper.pdf#page=1) kombiniert Frequenzinitialisierung, lokale Verarbeitung und nichtlokale Nachbesserung. Der Test umfasst 45 synthetische Beispiele mit jeweils vier dünn abgetasteten Eingaben und Poisson-Rauschen. Bei 3,125 % Abtastung und Dosis 10 pro ausgewähltem Pixel liegen PSNR/SSIM bei 25,85 dB / 0,847 gegen 18,38 / 0,652 für CSNet. In der separaten Ablation mit Training bei 5 % und Test bei 3,125 % sinkt der PSNR von 25,39 auf 22,10 dB ohne Frequenzinitialisierung und auf 23,89 ohne nichtlokale Stufe.

Für #9, die Kaskaden #62 und die neuronalen Arbeiten #43 und #49 ist die getrennte Kontrolle von Initialisierung und Nachbearbeitung wertvoll. Bei #26 sollten Bildfehler und Qualität der gelernten Streuung getrennt ausgewiesen werden. Es fehlen bei uns die drei weiteren Aufnahmen. Die Studie liefert keinen quantitativen Nachweis zur Erhaltung lokaler Defekte oder zur Driftkorrektur hinter einem Scanabbruch. Eine schöne Periodizität allein belegt keine Strukturtreue. Die [Analyse der Strukturtreue aus #30](structure.md) behandelt das gesondert. FFT-Bausteine liefert [NumPy, BSD-3-Clause](https://numpy.org/doc/stable/license.html), neuronale Bausteine [PyTorch, BSD-artige Lizenz mit Einzelhinweisen](https://raw.githubusercontent.com/pytorch/pytorch/main/LICENSE).

### Zeilenlücken, Scanabbruch und Zustandsmodelle

[Reddy und Kalinin, Supplement S4–S6](https://arxiv.org/pdf/2609.10638#page=30) berichten für fünf synthetische Oberflächenfamilien und sechs Lückenbreiten bei **bekannter Maske** einen RMSE in den Lücken von 0,071 für TV, 0,080 für CS, 0,082 für NLM und 0,091 für den Gaußprozess. Kalman + RTS liegt im selben Vergleich bei 0,086. In der getrennten Komponentenstudie senkt die Rückwärtsglättung den RMSE gegenüber dem Filter um 6,61 %. Bei einem anderen Modell und separaten 54 Testfällen steigt die Abdeckung nomineller 95-%-Intervalle auf beschädigten Pixeln nach Kalibrierung von 72,23 % auf 90,87 %.

Für die GP- und Kalman-Arbeiten #12, #13 und #24 ist der [Unterschied zwischen innerer Lücke und Abbruch](../research/Vault/Reddy-Kalinin.md) entscheidend. Hinter dem letzten Messpunkt fehlen spätere Beobachtungen für die Rückwärtskorrektur. Im Einzelbild lässt sich auch keine zweite Messrichtung voraussetzen. Bei GP nur sichtbare Werte zur Schätzung der Längenskala heranziehen und unsichere Extrapolation getrennt ausweisen. Für einseitigen Cutoff fand sich kein unmittelbar vergleichbarer, quantifizierter Gewinn. Der [SPM-Referenzcode, MIT](https://github.com/SergeiVKalinin/spm-reconstruction) ist eine Lesequelle. Die vorhandenen SciPy-Werkzeuge genügen für kleine lineare Systeme. Keine fremden Skripte wurden ausgeführt.

### Mischungen und räumliche Prüfung

- [Stacked Regressions, Tab. 1](https://statistics.berkeley.edu/sites/default/files/tech-reports/367.pdf#page=6) verbindet Teilbäume mit nichtnegativen Gewichten aus zurückgehaltenen Prognosen. Im Housing-Versuch mit 506 Fällen, 100 Wiederholungen, 50 Testfällen und zehn inneren Folds sinkt der mittlere quadratische Testfehler von 20,9 auf 19,0. Übertragbar auf #39, #61 und #69 ist die Trennung von Anpassung und Prüfung. Die Höhe des Gewinns sagt für ein Pixelbild nichts aus.
- [Noise2Self, Tab. 1](https://proceedings.mlr.press/v97/batson19a/batson19a.pdf#page=5) erhält bei synthetischer Entrauschung für selbstgeprüftes, J-invariantes NLM 30,4 dB gegenüber 28,9 mit Standardeinstellungen. Die Unabhängigkeitsannahme über Messfehler ist bei benachbarten Scanwerten fraglich. Bei #34 und #61 kann eine Prüfmaske außerdem den Gitterfit oder die Stütze eines Patches verändern. Ein ortsnaher Prüfwert ersetzt keine unabhängige Prüfung.
- [Räumlich korrelierte Trainings- und Testkacheln](https://www.biom.uni-freiburg.de/mitarbeiter/dormann/kattenborn-2022-isprs-open-journal-of-photogrammetry-and-remote-sensing.pdf) führen bei der Auswertung eines CNN auf Luftbildern von 47 Standorten zu einer um bis zu knapp 30 % überschätzten Leistung. Das betrifft den Vergleich einer zufälligen Kachelteilung mit dem Zurückhalten ganzer Standorte. Für #35 und #40 folgt daraus die Gruppierung nach Herkunft. Zwei STEM-Frames erlauben hier keine verlässliche Aufteilung nach Frame.

[scikit-learn, BSD-3-Clause](https://raw.githubusercontent.com/scikit-learn/scikit-learn/main/COPYING) kann vorgegebene Gruppensplits verwenden. Die vorhandenen Projektaufteilungen bleiben maßgeblich. Eine weitere Suche nach Regionen, Prüfstellen oder lokalen Gewichten würde #76–#79 doppeln.

### Streuung und Kalibrierung

- [EMOS, Tab. 3 und 5](https://www.wavestoweather.de/publications/previous_publications/gneiting_2005a.pdf#page=1) passt eine Gauß-Verteilung mit einem Ensemble-Varianzterm durch Minimierung des CRPS an. Für Luftdruck im pazifischen Nordwesten nach rollendem 40-Tage-Fit sinkt der CRPS von 1,66 beim biasbereinigten Ensemble auf 1,39. Dabei ändert sich auch der Mittelwert. In einem 40-Tage-Fenster war die Korrelation von Ensemblevarianz und quadriertem Fehler nur 0,11 statt 0,33 im Gesamtzeitraum. Der geschätzte Varianzkoeffizient war fast null. Deshalb enthält [unser Raster](#streuung-bei-gleichem-bild) ausdrücklich b = 0 und eine räumliche Negativkontrolle.
- [Conformalized Quantile Regression, Abb. 2](https://arxiv.org/pdf/1905.03222#page=5) senkt im heteroskedastischen Simulationsbeispiel bei Zielabdeckung 90 % die mittlere Intervalllänge von 2,91 auf 1,99, bei 91,4 % und 91,06 % beobachteter Abdeckung. Die Aussage für die Abdeckung im Mittel setzt Austauschbarkeit voraus. Viele räumlich abhängige Pixel ersetzen keine unabhängigen Bilder. Daraus folgt weder eine Garantie pro Pixel noch ein niedrigerer Gauß-CRPS.

Die vorhandenen [Metriken](../trustfill/metrics.py) und [SciPy, BSD-3-Clause](https://raw.githubusercontent.com/scipy/scipy/main/LICENSE.txt) reichen für die CRPS-Rechnung aus. Eigene Kalibriergruppen nach Maske und Tiefe wären bei der dünnen KPFM-Stütze riskant. Deshalb zunächst ein einziges Paar von Faktoren und die Abdeckung getrennt prüfen.

## Reproduktion

1. **Datenstand prüfen.** Der Bericht bezieht sich auf den gemeinsamen Code in `e4866f6` und die [archivierten Methodenstände](audit_tables.md#herkunft). [Offline-Anleitung](OFFLINE.md) und [Auswertungsvertrag](EVALUATION.md) verwenden. In einem eigenen Laufordner `python -m trustfill prepare --source "$SOURCE" --root "$OUT"` ausführen. Erwartet werden Manifest v3 `a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615`, Seed 152026, 122 Bilder und 94 operative Gruppen. Keine externen Daten, keine neue Inferenz und keine Serverwertung.
2. **Läufe zuordnen.** [Quelltabelle](audit_tables.md#herkunft) mit `run.json` und `results.json` abgleichen. Nur Fälle mit Status `ok` übernehmen. Zuerst pro Reihe die vollständige Menge an Fall-IDs und ihre Eindeutigkeit prüfen. Für gemeinsam vorliegende Felder außerdem Fold, Herkunft, Bild, Kanal, Maske, Replikat, Seed und H-Größe prüfen. Die sechs zentralen Dateihashes der verglichenen Runner-Läufe stimmten überein. Sekundärberichte ohne diese Metadaten wurden über Fall-ID, Vollständigkeit und Überlappung der Kontrollen geprüft. Größte Abweichung doppelter Metriken 1,95 × 10⁻¹¹ oder kleiner. PSNR-Grenze 100 dB unverändert.
3. **Mittelung nachrechnen.** Pro Methode und Teilmenge die fünf Wiederholungen eines Bildes je Maskenart mitteln, dann die Bilder je Kanal und Maske, dann die vertretenen Zellen gleich. Bei Pfaden nur vorhandene Wiederholungen bzw. Bilder zählen. Die [Fall-ID-Prüfsumme](../research/lookup_fit.py) ist SHA-256 der sortierten UTF-8-IDs mit je einem abschließenden LF. Quick gegen #61 auf NRMSE, Standard gegen Full Fold 0 auf NRMSE und CRPS geprüft. Die 65 Reihen ergeben 180.240 eindeutige Paare aus Reihe und Fall.
4. **Train isolieren.** [`inner_rows` aus #61](strongweight_oof.md) mit `mode="full"` und `fold=0` liefert die drei Train-Partitionen. Die zugehörigen unkalibrierten Mittelwerte aus #69 sind `wavelet` und `gmrf_aniso`, auf STEM zusätzlich `cs`. Der [Nachweis zu #69](finalmix.md) dokumentiert den GMRF-Mittelwertadapter zu `bab9298` mit 30 identischen Pilotfällen sowie den CS-Abgleich von `412c354` zu `f0fb879` auf allen 570 STEM-Fällen. Keine trainierten Mischungen fremder Folds, keine gespeicherten kalibrierten Streuungen. Der SW-Mittelwert hat keinen Checkpoint und denselben Satz in allen fünf Rotationen. Fallidentität, Partitions- und Mittelwert-Prüfsummen, NRMSE je Mitglied und gewichtete Summe gegen die gespeicherte SW-Prognose prüfen. Nach einem Pilot mit einem Fall je Zelle wurden alle 2.220 Fälle einbezogen.
5. **Diagnosen nachvollziehen.** [Formel und Raster](#streuung-bei-gleichem-bild) sowie [Orakel und innere Teilungen](#was-ein-orakel-leisten-könnte) anwenden. Alle Varianten behalten bei der Streuungsdiagnose dasselbe μ. Auf mindestens einem Fall je Teilfold und Zelle wurden sechs Varianten gegen `trustfill.metrics.evaluate` geprüft, insgesamt 90 Fälle. Die drei eingebauten Kalibratoren wurden zusätzlich mit `Calibrator.predict` abgeglichen. Gruppenspannweiten sind Minimum und Maximum bei Auslassung je einer bekannten Gruppe **ohne Neuanpassung**. Sie sind keine Konfidenzintervalle.

| Auswahl | Fälle | SHA-256 über die Fall-IDs |
| --- | ---: | --- |
| Standard, Fold 0 | 720 | `dc6e5098b5c0c4c7c49ae03f8f6a31af147a282cbaf52049b0a4679fa46808bf` |
| Train 0 | 2.220 | `0c36ac15990e4445bb78b5805ce2dec2037e8ed12f3c4be2a8ea67a5282930a2` |
| Full | 3.660 | `2cfd5b3a51930dcbab93ed0fc7c5111ddf8386996f7f9aa517d486805471dc9f` |

**Grenzen.** Außen ist Fold 0 Standard (Rotation 1). Für Validation k dient (k + 1) mod 5 als Calibration, die übrigen drei bilden Train. Die Basiswerte auf Folds 0 und 1 waren bekannt. Folds 2–4 enthalten Bilder der Parameterwahl. Die 19 STEM-Kacheln stammen aus zwei Frames mit unbekannter Zuordnung, Fold 0 ist untypisch. Auch AFM und PFM können weitere Abhängigkeiten enthalten. H simuliert Lücken an zuvor gemessenen Stellen, für die echten fehlenden Werte M gibt es keine Referenz. Die vielen Vergleiche auf denselben Bildern erzeugen keinen unabhängigen Nachweis. Die [Entscheidungsregel aus #32](finalists.md) bleibt bestehen. Kein eingefrorener Lauf und keine bisherige Gewichts- oder Modellwahl wurden verändert.
