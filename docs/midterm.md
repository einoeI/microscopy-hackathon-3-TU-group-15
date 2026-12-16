# Wie weit tragen die letzten Messzeilen? · Zwischenstand am 17.12.2026

**Nach einem Scanabbruch steigt bei Wavelet die NRMSE von 0,0632 auf 0,1306. Die Kalibrierung gibt jedem Bild eine feste Streuung vor, im Mittel 0,0735 der Bildspanne.** Vom ersten Tiefenbereich (Zeilen 1–4) zum letzten (ab Zeile 33) fällt die Abdeckung der 90-%-Intervalle von 91,5 % auf 68,0 %. Ohne STEM fällt sie von 91,2 % auf 66,7 %. Die mittlere Abdeckung über alle 30 Aufgaben von 91,55 % verdeckt diese Unterabdeckung.

[Festlegung vor der Auswertung](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/31#issuecomment-7788249489) · [Skript](../research/midterm.py) · [Läufe und Legende](../configs/midterm.json) · [Auswertungsvertrag](EVALUATION.md)

## Vier Abbildungen für die Jury

1. **Bildpaar.** PFM 0009 hat in Fold 1 die wenigsten ursprünglichen Fehlpixel (bei Gleichstand kleinste ID). Beide Masken verwenden Wiederholung 0. Schraffiert sind die verdeckten Werte. In der Maske ist Weiß sichtbar, Dunkelblau die ursprüngliche Lücke M und Orange die zusätzliche Prüfmaske H. Die Referenz ist das lückenhafte Original. Fehler und Abdeckung prüfen wir nur auf H. Die 90-%-Intervalle decken bei Zeilenlücken 97,1 % der 32.234 Prüfwerte ab, beim Abbruch 49,6 % der 19.538 Prüfwerte. Beide Zeilen nutzen dieselbe Originalspanne für das Signal und dieselbe Farbskala für |Fehler| und σ (ab 30 % gesättigt).
2. **Tiefe.** Ab der ersten Zeile mit H zählt jede Zeile, auch eine ohne Messwert. Dieselben 484 von 610 Abbrüchen aus 122 Bildern haben H in allen fünf [Tiefenbereichen](../trustfill/runner.py). Von den 126 übrigen erreichen 122 keine 33 verdeckten Zeilen. Bei vier längeren Abbrüchen fehlt H in einem früheren Bereich (dreimal Zeilen 5–8, einmal 9–16). Alle 610 zählen in der Rangliste. Jeder Kanal zählt gleich, STEM also ein Fünftel trotz nur 74 von 484 Fällen. Ohne STEM bleiben 410 Fälle. Die Abdeckung zählt Treffer in Mittelwert ± 1,645 σ.
3. **5 × 6 Einzelvergleiche.** Pro Kanal und Maskenart stehen die kleinste NRMSE und der absolute Abstand zu Platz zwei. ≈ markiert höchstens 1 % Abstand relativ zum Bestwert vor Rundung, ohne Signifikanzanspruch. Das betrifft 11 Zellen, darunter alle fünf Scanabbrüche. Wavelet führt rechnerisch in 20 Zellen. [Fourier](fourier.md) tritt nur auf den 570 STEM-Fällen an.
4. **Rangliste.** Sechs Einzelverfahren sowie die [feste Mischung](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/blob/38a387d9831edaeb3b6b633c332493e9447a6747/docs/fixedweight.md), [Selektor](selector.md) und [Lookup](lookup.md). Full und Fold 1 jeweils mit und ohne STEM. Innerhalb der beiden Gruppen sortieren wir nach der angezeigten Full-NRMSE (vier Nachkommastellen), bei Gleichstand alphabetisch. Alle sichtbaren Bestwerte je Gruppe und Spalte stehen fett. Prozentvergleiche beruhen auf ungerundeten Werten.

## Vergleich auf denselben Fällen

NRMSE / normierter Gauß-CRPS, kleiner ist besser. Je Methode eigene konstante relative Streuung pro Kanal aus Fold (k+1) mod 5 für Validation auf Fold k. Erst Wiederholungen je Bild und Maske, dann Bilder je Zelle, dann Zellen gleich gewichten. Full führt alle Bilder vor dem Mitteln zusammen.

| Auswahl | Fälle | Feste Mischung | Wavelet | Harmonisch | Achsen |
|---|---:|---:|---:|---:|---:|
| Fold 0 · Standard | 720 | 0,059428 / 0,038949 | 0,058764 / 0,038163 | 0,059568 / 0,038448 | 0,071539 / 0,047561 |
| Fold 1 | 720 | 0,058061 / 0,036654 | 0,060136 / 0,037885 | 0,060851 / 0,038191 | 0,066604 / 0,041742 |
| Fold 2 | 720 | 0,054335 / 0,035295 | 0,057135 / 0,036618 | 0,057926 / 0,036916 | 0,062139 / 0,040065 |
| Fold 3 | 720 | 0,062479 / 0,039142 | 0,064425 / 0,040076 | 0,065361 / 0,040435 | 0,072279 / 0,045182 |
| Fold 4 | 780 | 0,054524 / 0,036146 | 0,057113 / 0,036392 | 0,057751 / 0,036640 | 0,062456 / 0,041630 |
| **Full** | **3.660** | **0,057541 / 0,037128** | 0,059252 / 0,037683 | 0,060021 / 0,037980 | 0,066813 / 0,043166 |
| Ohne STEM | 3.090 | 0,049868 / 0,032291 | 0,051956 / 0,033306 | 0,052715 / 0,033574 | 0,056866 / 0,036178 |
| Ohne Cutoff | 3.050 | 0,044923 / 0,030361 | 0,047413 / 0,031339 | 0,048329 / 0,031696 | 0,052334 / 0,034753 |
| Nur Cutoff | 610 | 0,120633 / 0,070963 | 0,118448 / 0,069402 | 0,118481 / 0,069399 | 0,139209 / 0,085230 |
| Nur STEM-Cutoff | 95 | 0,157678 / 0,098488 | 0,144393 / 0,087260 | 0,144423 / 0,087244 | 0,208532 / 0,143403 |

**Woher kommt der Gewinn?** Wavelet senkt die NRMSE gegenüber `axes` um 11,32 %, ohne STEM um 8,63 %. Die harmonische Interpolation liefert schon 89,8 % des Gesamtvorsprungs. [Glättung allein](patch.md) erreicht 0,062635 / 0,040655.

**Feste Mischung.** `fixedweight` kombiniert mehrere Verfahren mit Gewichten aus den Trainingsbildern des jeweiligen Folds. Gegenüber harmonischer Interpolation sinken NRMSE und CRPS um 4,13 % und 2,24 %. Ohne STEM sinken beide in allen fünf Folds, insgesamt um 5,40 % und 3,82 %. Bei Scanabbruch allein ist die harmonische Lösung genauer, vor allem auf STEM. Die gespeicherten Inferenzzeiten betragen 1.414,85 s für die Mischung, 621,69 s für Wavelet, 102,79 s für harmonische Interpolation und 12,23 s für `axes`. Parallelbetrieb und unterschiedliche Messzeitpunkte schränken den Zeitvergleich ein.

**Grenzen.** Die echte Lücke M ist unbekannt. Die Doppelmaskierung lässt weniger Messpunkte zur Rekonstruktion übrig. Die Basisresultate aus Fold 0 und 1 waren bekannt. Fold 0 ist für STEM untypisch, Folds 2–4 enthalten Bilder der Parameterwahl. Die 19 STEM-Kacheln stammen aus nur zwei Frames ohne Einzelzuordnung. Full ist beschreibend. Keine Nachwahl, kein Serverkontakt.

<details>
<summary>Pfade der Mischung und Abbruchpfade von Wavelet, jeweils gegen dieselben Achsenfälle</summary>

| Gewichte | Fälle | Feste Mischung | Achsen |
|---|---:|---:|---:|
| Kanal und Maske | 2.790 | 0,045330 / 0,030669 | 0,052998 / 0,034948 |
| Rückfall auf Kanal (KPFM, STEM) | 870 | 0,075857 / 0,046816 | 0,087536 / 0,055493 |

Bei weniger als vier Herkunftsgruppen gelten gemeinsame Gewichte für alle Masken des Kanals. [Alle Pfade aus #66](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/blob/38a387d9831edaeb3b6b633c332493e9447a6747/docs/fixedweight_paths.md).

| Pfad | Fälle | Wavelet | Achsen |
|---|---:|---:|---:|
| 12 Schritte | 3.654 | 0,059281 / 0,037734 | 0,066807 / 0,043158 |
| Toleranz erreicht | 6 | 0,111696 / 0,057879 | 0,160861 / 0,102367 |

Kein Rückfall. Die Schrittgrenze belegt keine Konvergenz. [Sonderwege und Fourier-Kontrollen in #63](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/blob/eb2c6f72f6cb631301f1f656423e6ee489e730f5/docs/wavelet.md#abbruch-und-rückfälle).

</details>

## Lokal reproduzieren

Ab Projektstamm in der [Offline-Umgebung](OFFLINE.md). `D` bezeichnet die lokalen Challenge-Dateien, `R` einen eigenen Ausgabeordner. Die übrigen Variablen zeigen jeweils auf den Elternordner der Full-Läufe aus [#37](lookup.md), [#58](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/58) (`f0fd88e`), [#63](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/63) (`f3a9ec4`), [#35](selector.md) und [#66](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/66) (Lauf `3774ee1`, Bericht `38a387d`). Der gemeinsame Index aus #61 verweist auf Mittelwerte ohne σ. Für die kalibrierten Ergebnisse die Quellläufe verwenden. Die Skripte der offenen PRs müssen dafür nicht installiert sein.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -m trustfill prepare --source "$D" --root "$R"
python -m research.midterm --source "$D" --root "$R" \
  --runs "$LOOKUP" "$HARMONIC" "$WAVELET" "$SELECTOR" "$FIXEDWEIGHT"
```

Der [v3-Datensatz](../configs/lookup.json) muss mit Manifest `a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615` übereinstimmen. Pro Lauf sind `run.json`, `splits.json`, `results.json` und die Kalibrierdateien erforderlich, für Wavelet auch die NPZ-Vorhersagen der Abbrüche und des Bildpaars. Der Abgleich prüft u. a. Laufkennung, Framework, Rollen, Seeds, Fallmenge und Kalibrierung.

Unter `$R/midterm/` entstehen vier PNGs (200 dpi), vier Einzel-PDFs, [ein gemeinsames PDF](https://matplotlib.org/stable/gallery/misc/multipage_pdf.html) namens `Zwischenstand.pdf` und `summary.json` mit Quellen, Fällen, Tiefen und Teilmengen je Fold. Alles bleibt lokal.

**Ergänzen.** Für #69 nach Prüfung eine Kopie der Konfiguration über `--config` angeben, um `"finalmix": {"run": "full-<Kennung>", "label": "Finalmix", "kind": "ensemble"}` erweitern und den Elternordner bei `--runs` ergänzen. Einträge vom Typ `ensemble` ändern nur die Rangliste. Unvollständige oder anders kalibrierte Zeilen führen zum Abbruch.

**Prüfung.** Die neu gerechnete Achsenreferenz stimmt in Quick (30) und Standard (720) bei allen neun Metriken und beiden Vorhersagearrays exakt mit der Kontrolle aus #63 überein. Alle Zell- und Gesamtwerte wurden gegen die gespeicherten Berichte geprüft. Für `python -m pytest -q` inklusive der optionalen Selektor-Tests gibt es [eine gemeinsame Paketliste](../configs/midterm-requirements.txt).
