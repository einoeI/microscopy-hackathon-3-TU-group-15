# Wie weit tragen die letzten Messzeilen? · Zwischenstand am 17.12.2026

**Ab Zeile 33 steigt die Abdeckung der 90-%-Intervalle von 67,45 % auf 84,35 %.** Wir vergleichen dieselben 484 Scanabbrüche mit denselben Strongweight-Mittelwerten. Nur die Streuung ändert sich. Das Ziel von 90 % bleibt verfehlt. Der normierte Gauß-CRPS wird dort sogar etwas schlechter (0,079504 → 0,079999). Über alle 3.660 Fälle sinkt er von 0,036240 auf 0,033620 (−7,23 %).

[Festlegung](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/31#issuecomment-7788249489) · [Aktualisierung auf bekannten Ergebnissen](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/31#issuecomment-7790425118) · [Skript](../research/midterm.py) · [Läufe](../configs/midterm.json) · [Auswertungsvertrag](EVALUATION.md)

## Vier Abbildungen für die Jury

1. **Bildpaar.** PFM 0009 hat in Fold 1 die wenigsten ursprünglichen Fehlpixel (bei Gleichstand kleinste ID). Beide Masken verwenden Wiederholung 0. Die Referenz ist das lückenhafte Original. Die Schraffur zeigt verdeckte Werte. In der Maske ist Weiß sichtbar, Dunkelblau die ursprüngliche Lücke M und Orange die zusätzliche Prüfmaske H. Fehler und Abdeckung prüfen wir nur auf H. Bei Zeilenlücken fällt die Abdeckung von 97,7 % auf 74,5 % (32.234 Prüfwerte). Beim Abbruch steigt sie von 49,3 % auf 79,6 % (19.538). Gleiche Signalspanne und gemeinsame Skala für |Fehler| und beide Streuungen σ, ab 30 % gesättigt.
2. **Scanabbruch.** Ab der ersten Zeile mit H zählt jede Zeile, auch eine ohne Messwert. 484 von 610 Abbrüchen aus 122 Bildern haben H in allen fünf [Tiefenbereichen](../trustfill/runner.py). 122 erreichen keine 33 verdeckten Zeilen. Bei vier längeren fehlt H in einem früheren Bereich (dreimal Zeilen 5–8, einmal 9–16). Alle 610 zählen in der Rangliste. Die fünf Kanäle wiegen gleich, STEM also ein Fünftel trotz nur 74 von 484 Fällen. Ohne STEM steigt die Abdeckung ab Zeile 33 von 66,43 % auf 84,98 % (410 Fälle).
3. **5 × 6 Einzelvergleiche.** Unverändert kleinste NRMSE je Zelle und absoluter Abstand zu Platz zwei. ≈ markiert höchstens 1 % Abstand relativ zum Bestwert vor Rundung, ohne Signifikanzanspruch. Das betrifft 11 Zellen, darunter alle fünf Scanabbrüche. Wavelet führt rechnerisch in 20 Zellen. [Fourier](fourier.md) tritt nur auf den 570 STEM-Fällen an.
4. **Rangliste.** Full und Fold 1 mit und ohne STEM. Oben vier Verfahren mit `distance`, unten zehn mit `constant`, darunter `axes`. Einzelverfahren und Ensembles sind getrennt. Innerhalb jeder Gruppe sortieren wir nach angezeigter Full-NRMSE, bei Gleichstand alphabetisch. Alle sichtbaren Bestwerte je Kalibrierung und Spalte stehen fett. Prozentvergleiche verwenden ungerundete Werte.

## Was ändert die Streuung?

[Strongweight](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/blob/d1302d39d28c9eb20fcea524b30235fa0b3a3f9e/docs/strongweight.md) verdeckt weitere sichtbare Werte im selben Bild und schätzt dort die Gewichte für harmonische und biharmonische Interpolation, NLM und auf STEM zusätzlich Fourier. M und H bleiben verborgen. Schon die Wahl des besten Mitglieds nach derselben Selbstprüfung erklärt 78,7 % des NRMSE-Vorsprungs gegenüber harmonischer Interpolation.

Für Fold k stammt die [Kalibrierung](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/blob/5a1f557b2af92ac4011c24ddaa026266f8f42d77/docs/finalists.md) aus Fold (k+1) mod 5. `constant` gibt je Kanal eine feste relative Streuung vor. `distance` berücksichtigt zusätzlich Maskenart und euklidischen Abstand zur nächsten Messung. Die Abbruchtiefe auf der x-Achse kann davon abweichen. Die Balken zeigen die mittlere pixelweise Streuung relativ zur Bildspanne. Die Abdeckung zählt Treffer in Mittelwert ± 1,645 σ.

**Grenze des Vergleichs.** Ab Zeile 33 erreicht schon die Maskenart allein 82,62 % Abdeckung und 0,078643 CRPS. Der Zuwachs auf 84,35 % lässt sich also nur teilweise dem Abstand zuschreiben. Über alle Aufgaben ändert sich die Abdeckung von 91,77 % auf 88,53 %. Die Wahl von `distance` in #32 beruhte auf dem CRPS innerhalb der Kalibrierungsdaten.

## Vergleich bei gleicher Kalibrierung

**Nach Abstand.** NRMSE / normierter Gauß-CRPS, kleiner ist besser. Erst Wiederholungen je Bild und Maske, dann Bilder je Zelle, dann Zellen gleich gewichten. Full führt alle Bilder vor dem Zellmittel zusammen.

| Auswahl | Fälle | Strongweight | Fixedweight | Wavelet | Harmonisch |
|---|---:|---:|---:|---:|---:|
| Fold 0 · Standard | 720 | 0,056679 / 0,033770 | 0,059428 / 0,035641 | 0,058764 / 0,035245 | 0,059568 / 0,035713 |
| Fold 1 | 720 | 0,057136 / 0,032967 | 0,058061 / 0,033469 | 0,060136 / 0,034943 | 0,060851 / 0,035336 |
| Fold 2 | 720 | 0,054160 / 0,032639 | 0,054335 / 0,032718 | 0,057135 / 0,034194 | 0,057926 / 0,034576 |
| Fold 3 | 720 | 0,060712 / 0,036200 | 0,062479 / 0,036971 | 0,064425 / 0,038123 | 0,065361 / 0,038564 |
| Fold 4 | 780 | 0,054072 / 0,033111 | 0,054524 / 0,033827 | 0,057113 / 0,035001 | 0,057751 / 0,035375 |
| **Full** | 3.660 | **0,056302 / 0,033620** | 0,057541 / 0,034431 | 0,059252 / 0,035382 | 0,060021 / 0,035791 |
| Ohne STEM | 3.090 | 0,049331 / 0,028894 | 0,049868 / 0,029153 | 0,051956 / 0,030395 | 0,052715 / 0,030785 |
| Ohne Cutoff | 3.050 | 0,043950 / 0,026569 | 0,044923 / 0,027092 | 0,047413 / 0,028607 | 0,048329 / 0,029091 |
| Nur Cutoff | 610 | 0,118064 / 0,068873 | 0,120633 / 0,071127 | 0,118448 / 0,069258 | 0,118481 / 0,069290 |
| Nur STEM-Cutoff | 95 | 0,145554 / 0,094409 | 0,157678 / 0,105851 | 0,144393 / 0,093284 | 0,144423 / 0,093308 |

Gegenüber harmonischer Interpolation sinken NRMSE und CRPS mit Strongweight um 6,20 % und 6,07 %. Ohne STEM sinken beide in allen fünf Folds, insgesamt um 6,42 % und 6,14 %. Auf STEM-Cutoff allein ist die harmonische Lösung genauer.

**Feste Streuung.** Bei gleicher Kalibrierart erreicht Strongweight 0,056302 / 0,036240 gegenüber 0,066813 / 0,043166 bei `axes` und 0,062635 / 0,040655 bei [Glättung allein](patch.md). Die gespeicherten Inferenzzeiten summieren sich auf 3.439,68 s für Strongweight, 102,79 s für harmonic und 12,23 s für `axes`. Parallelbetrieb und unterschiedliche Messzeitpunkte schränken den Zeitvergleich ein.

**Grenzen.** Die echte Lücke M ist unbekannt. Die Doppelmaskierung lässt weniger Messpunkte übrig. Basisresultate aus Fold 0 und 1 waren bekannt. Fold 0 ist für STEM untypisch, Folds 2–4 enthalten Bilder der Parameterwahl. Die 19 STEM-Kacheln stammen aus nur zwei Frames ohne Einzelzuordnung. Full ist beschreibend. Keine Nachwahl, kein Serverkontakt.

<details>
<summary>Streuung von Strongweight und Rückfälle auf denselben H-Pixeln wie die Achsenkontrolle</summary>

Bei weniger als zwei Herkunftsgruppen fällt die Streuung auf Maskenart oder Kanal zurück. Die Pixelgruppen sind disjunkt. Ein Fall kann mehrere Gruppen enthalten. Der CRPS der Achsenkontrolle verwendet durchgehend `constant`.

| Quelle für σ | Fälle | H-Pixel | Strongweight mit Abstand | Achsen mit fester Streuung |
|---|---:|---:|---:|---:|
| Abstand | 3.360 | 36.437.209 | 0,054732 / 0,032827 | 0,066371 / 0,043982 |
| Maskenart | 79 | 25.767 | 0,046496 / 0,032018 | 0,059345 / 0,041635 |
| Kanal (KPFM) | 300 | 3.371.011 | 0,062492 / 0,036761 | 0,068470 / 0,039870 |

Weitere Pfade mit Fallzahlen und Achsenkontrollen stehen in den Berichten zu [Abstand und Mitgliedern](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/blob/5a1f557b2af92ac4011c24ddaa026266f8f42d77/docs/finalists_tables.md#rückfälle-und-sonderpfade), [Selbstprüfung](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/blob/d1302d39d28c9eb20fcea524b30235fa0b3a3f9e/docs/strongweight_tables.md#pfade-im-full-lauf), [festen Gewichten](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/blob/38a387d9831edaeb3b6b633c332493e9447a6747/docs/fixedweight_paths.md) und [Wavelet](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/blob/eb2c6f72f6cb631301f1f656423e6ee489e730f5/docs/wavelet.md#abbruch-und-rückfälle).

</details>

## Lokal reproduzieren

Ab Projektstamm in der [Offline-Umgebung](OFFLINE.md). `D` bezeichnet die Challenge-Dateien, `R` einen eigenen Ausgabeordner. Die Variablen nach `--runs` zeigen auf die Elternordner der Full-Läufe aus [#37](lookup.md), [#58](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/58) (`f0fd88e`), [#63](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/63) (`f3a9ec4`), [#35](selector.md), [#66](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/66) (`3774ee1`) und [#72](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/72) (Lauf `9d70708`, Bericht `d1302d3`). `FINALISTS` enthält die beiden passenden `calibration-*.json` und je `cases.json` und `summary.json` in `comparison` und `comparison-strongweight` aus [#74](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/74) (`5a1f557`).

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -m trustfill prepare --source "$D" --root "$R"
python -m research.midterm --source "$D" --root "$R" --finalists "$FINALISTS" \
  --runs "$LOOKUP" "$HARMONIC" "$WAVELET" "$SELECTOR" "$FIXEDWEIGHT" "$STRONGWEIGHT"
```

Der [v3-Datensatz](../configs/lookup.json) muss mit Manifest `a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615` übereinstimmen. Pro Lauf sind `run.json`, `splits.json`, `results.json` und die Kalibrierdateien erforderlich, für Strongweight alle NPZ-Vorhersagen. Das Skript prüft Laufkennung, Rollen, Seeds, Fälle, Kalibrierung und die gemeinsame Prüfsumme der 3.660 Mittelwertbilder. Es berechnet beide Tiefenprofile nach und gleicht sie mit #74 ab. Das Skript liest gespeicherte Ergebnisse und benötigt keine Installation der Modelladapter.

Unter `$R/midterm/` entstehen vier PNGs (200 dpi), vier Einzel-PDFs, `Zwischenstand.pdf` und `summary.json` mit Quellen, Fällen, Tiefen und Teilmengen je Fold. Alles bleibt lokal.

**Ergänzen.** Nach Prüfung von #69 eine Kopie der Konfiguration über `--config` angeben, um `"finalmix": {"run": "full-<Kennung>", "label": "Finalmix", "kind": "ensemble"}` erweitern und den Elternordner bei `--runs` ergänzen. Für die zusätzliche Abstandszeile muss `"distance": "<Vergleichsordner>"` auf einen passenden Vergleich im Format von #74 verweisen. Die Einzelübersicht bleibt gleich.

**Prüfung.** Die Achsenreferenz stimmt in Quick (30) und Standard (720) bei allen neun Metriken und beiden Vorhersagearrays exakt mit der Kontrolle aus #63 überein. Die [Paketliste](../configs/midterm-requirements.txt) deckt den Generator und die Selektor-Tests ab. Die Prüfung für #31 läuft mit `python -m pytest -q tests/test_midterm.py`.
