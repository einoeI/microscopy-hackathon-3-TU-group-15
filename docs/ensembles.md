# Welche Modelle stecken in den Ensembles?

Stand 17.12.2026, 14:40 Uhr Wien · [Vergleich #32](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/32) · [Präsentation #110](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/110)

**DLBlend kombiniert vier Vorhersagen.** Drei kommen von neuronalen Netzen, die vierte von einem klassischen Ensemble. Zählt man dessen Einzelverfahren mit, sind es sechs Verfahren pro Bild, bei STEM sieben. Die Mitglieder liefern eigene Vorschläge für dieselbe Lücke. Ihre Anzahl sagt nichts darüber aus, wie viele Prozesse gleichzeitig laufen.

## Lokaler Vergleich auf 3.660 Fällen

Fünf Datensätze, 122 Bilder, je sechs Maskenarten mit fünf Wiederholungen, fünf Rotationen. Alle Zeilen verwenden v3 mit Manifest `a0640ec1…` und die abstandsabhängige Kalibrierung `distance`. Kleinere Werte sind besser. NRMSE misst den Pixelfehler, CRPS berücksichtigt auch die vorhergesagte Unsicherheit.

| Verfahren | Direkte Kandidaten pro Bild | NRMSE | CRPS | Stand |
|---|---:|---:|---:|---|
| DLBlend | 4 | 0,05368 | 0,03217 | [Philipps Bericht](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/32#issuecomment-7805473726) |
| Regionprobe mit AR und RTS | 5 oder 6 | 0,055118 | 0,032956 | Lokaler Erweiterungsversuch |
| Regionprobe mit AR | 5 oder 6 | 0,055141 | 0,032963 | Lokaler Erweiterungsversuch |
| Regionprobe #93 | 5 | 0,055503 | 0,033162 | [Eingefrorene klassische Referenz](regionprobe.md) |
| Regionweight #76 | 5 | 0,055662 | 0,033260 | [Eingefrorene Alternative](regionweight.md) |
| Achseninterpolation | 1 | 0,066813 | 0,040400 | [Vergleich mit gleicher Kalibrierung](audit_tables.md) |

Gegenüber der Achseninterpolation meldet DLBlend **19,7 % weniger NRMSE und 20,4 % weniger CRPS**. Gegenüber dem eingefrorenen Regionprobe sind es **3,3 % und 3,0 %**. Der Wert 0,0555 bezeichnet Regionprobe ohne die später getesteten Erweiterungen. Er eignet sich für die Beschriftung *Frozen classical baseline (Regionprobe)*.

## Was wird gemischt?

**[DLBlend #117](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/117)** verwendet pro Maskenart einen eigenen Satz von Mischungsanteilen. LaMa trägt bei großen Löchern und Scanabbrüchen am meisten bei. Bei einzelnen fehlenden Pixeln oder Zeilen tragen das klassische Ensemble und Diffusion zusammen den größten Anteil.

| Mitglied | Beitrag |
|---|---|
| [LaMa #49](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/113) | Ergänzt fehlende Bildbereiche mit einem Netz, das auch Informationen über große Abstände verarbeitet. |
| [Residual U-Net #43](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/114) | Korrigiert eine einfache Vorfüllung anhand der Maske und des Abstands zur nächsten Messung. |
| [Bedingte Diffusion #23](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/115) | Erzeugt mehrere mögliche Ergänzungen unter den sichtbaren Messungen und mittelt sie. |
| [Strongweight #61](strongweight.md) | Mischt harmonische und biharmonische Interpolation sowie Non-Local Means. Bei STEM kommt Fourier hinzu. Zwei zusätzliche Prüflücken im sichtbaren Bild bestimmen die internen Anteile. |

**Regionprobe #93** prüft fünf Kandidaten auf vier zusätzlichen Masken in den sichtbaren Messungen. Die Kandidaten sind harmonische Interpolation, Non-Local Means, Wavelets, ein richtungsabhängiges Gauß-Markow-Modell und ein Patch-Verfahren. Bei STEM ersetzt Fourier das Patch-Verfahren. Am Rand, in mittlerer Tiefe und tief in einer Lücke können unterschiedliche Verfahren mehr Gewicht erhalten. Regionweight #76 verwendet dafür zwei Prüfmasken.

**Die zwei Erweiterungen von #93** verwenden bei Scanabbrüchen zusätzlich Jans Autoregression (AR, [#33](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/33)). Sie schätzt neue Zeilen aus früheren. Die Variante mit RTS ergänzt bei `scan_lines` den Kalman-Glätter ([#24](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/24)), der Messungen auf beiden Seiten einer Lücke nutzt. Pro Maske kommt höchstens ein sechster Kandidat hinzu. Diese Versuche und die Netze gehören nicht zum eingefrorenen #93.

## Grenzen für die Interpretation

- Die Zahlen beschreiben lokale Entwicklungsvergleiche auf zusätzlich ausgeblendeten Messungen. Bei DLBlend wurden die Mischungsanteile je Rotation auf Calibration bestimmt. Schrittzahlen und Mischungsvarianten wurden auf denselben Validierungsfällen verglichen. Die Werte stammen aus dem Bericht der fünf Rotationen. Der Export mit über die Rotationen gemittelten Anteilen und gemeinsamer Kalibrierung hat keine eigene unabhängige Messung.
- Die nominellen 90-%-Intervalle von DLBlend deckten im lokalen Vergleich 88,52 % ab. Das ist ein Durchschnitt über die Fälle. Für einzelne Bilder oder tiefe Lücken kann die Abdeckung deutlich niedriger sein.
- Ein niedriger Pixelfehler garantiert keine korrekte Gitterlage. Bei STEM bleiben Scanabbrüche besonders schwierig. Die 19 Kacheln stammen aus nur zwei Aufnahmen. Die [Strukturprüfung](structure.md) ergänzt den Pixelvergleich.
- Separater STEM-Test auf Lakes und Scanabbrüchen mit je 95 Fällen. LaMa als sechster Kandidat von #93 senkte NRMSE und Strukturfehler zugleich bei 86 von 95 Lakes und 57 von 95 Scanabbrüchen. Der Strukturfehler vergleicht Helligkeitsdifferenzen mit Vorzeichen im Abstand von vier Pixeln, wenn beide Pixel in der Prüflücke liegen. Ein weiterer Pilot mit allen drei Netzen als sechstem bis achtem Kandidaten umfasste nur 38 Fälle. Beide Tests sind vom Full-Ergebnis des DLBlend zu trennen.
