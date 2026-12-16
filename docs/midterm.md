# Wie weit tragen die letzten Messzeilen? · Zwischenstand am 17.12.2026

**Nach einem Scanabbruch steigt bei Wavelet die NRMSE von 0,0632 auf 0,1306. Die vorhergesagte Streuung bleibt im Mittel bei 0,0735 der Bildspanne.** Vom ersten Tiefenbereich (Zeilen 1–4) zum letzten (ab Zeile 33) fällt die Abdeckung der 90-%-Intervalle von 91,5 % auf 68,0 %. Ohne STEM fällt sie von 91,2 % auf 66,7 %. Die mittlere Abdeckung über alle 30 Aufgaben von 91,55 % verdeckt diese Unterabdeckung.

[Festlegung vor der Auswertung](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/31#issuecomment-7788249489) · [Skript](../research/midterm.py) · [Läufe und Legende](../configs/midterm.json) · [Auswertungsvertrag](EVALUATION.md)

## Vier Abbildungen für die Jury

1. **Bildpaar.** PFM 0009 hat in Fold 1 die wenigsten ursprünglichen Fehlpixel (bei Gleichstand kleinste ID). Zeilenlücken und Scanabbruch jeweils mit Wiederholung 0. Die Referenz ist das bereits lückenhafte Original. Die Eingabe verbirgt Originalmaske M und zusätzlich bekannte Werte H. Nur auf H vergleichen wir Fehler und σ. Die 90-%-Intervalle decken bei Zeilenlücken 97,1 % der 32.234 Prüfwerte ab, beim Abbruch 49,6 % der 19.538 Prüfwerte. Beide Zeilen nutzen dieselbe Originalspanne für das Signal und dieselbe Farbskala für |Fehler| und σ (ab 30 % gesättigt).
2. **Tiefe.** Ab der ersten Zeile mit H zählt jede Zeile, auch eine ohne Messwert. Dieselben 484 von 610 Cutoff-Fällen aus 122 Bildern haben H in allen fünf [Tiefenbereichen](../trustfill/runner.py). Ohne STEM sind es 410 Fälle. Kurze Abbrüche ohne vollständiges Profil bleiben in der Rangliste. Die Abdeckung zählt Treffer in Mittelwert ± 1,645 σ.
3. **5 × 6 Einzelvergleiche.** Pro Kanal und Maskenart stehen die kleinste NRMSE und der absolute Abstand zu Platz zwei. ≈ markiert höchstens 1 % Abstand relativ zum Bestwert vor Rundung, ohne Signifikanzanspruch. Das betrifft 11 Zellen, darunter alle fünf Scanabbrüche. Wavelet führt rechnerisch in 20 Zellen. [Fourier](fourier.md) tritt nur auf den 570 STEM-Fällen an.
4. **Rangliste.** Acht vollständige Verfahren, inklusive [Lookup](lookup.md) und [Selektor](selector.md), sortiert nach Full-NRMSE. Full und Fold 1 jeweils mit und ohne STEM. Der Selektor hat in Fold 1 mit STEM den kleinsten CRPS (0,037810 gegenüber 0,037885 bei Wavelet).

## Vergleich auf denselben Fällen

NRMSE / normierter Gauß-CRPS, kleiner ist besser. Je Methode eigene konstante relative Streuung pro Kanal aus Fold (k+1) mod 5 für Validation auf Fold k. Erst Wiederholungen je Bild und Maske, dann Bilder je Zelle, dann Zellen gleich gewichten. Full führt alle Bilder vor dem Mitteln zusammen.

| Auswahl | Fälle | Wavelet | Harmonisch | Achsen |
|---|---:|---:|---:|---:|
| Fold 0 · Standard | 720 | 0,058764 / 0,038163 | 0,059568 / 0,038448 | 0,071539 / 0,047561 |
| Fold 1 | 720 | 0,060136 / 0,037885 | 0,060851 / 0,038191 | 0,066604 / 0,041742 |
| Fold 2 | 720 | 0,057135 / 0,036618 | 0,057926 / 0,036916 | 0,062139 / 0,040065 |
| Fold 3 | 720 | 0,064425 / 0,040076 | 0,065361 / 0,040435 | 0,072279 / 0,045182 |
| Fold 4 | 780 | 0,057113 / 0,036392 | 0,057751 / 0,036640 | 0,062456 / 0,041630 |
| **Full** | **3.660** | **0,059252 / 0,037683** | 0,060021 / 0,037980 | 0,066813 / 0,043166 |
| Ohne STEM | 3.090 | 0,051956 / 0,033306 | 0,052715 / 0,033574 | 0,056866 / 0,036178 |
| Ohne Cutoff | 3.050 | 0,047413 / 0,031339 | 0,048329 / 0,031696 | 0,052334 / 0,034753 |
| Nur STEM-Cutoff | 95 | 0,144393 / 0,087260 | 0,144423 / 0,087244 | 0,208532 / 0,143403 |

**Woher kommt der Gewinn?** Die harmonische Interpolation hält Messungen fest und setzt fehlende Werte auf das Mittel ihrer Nachbarn. Sie erreicht bereits 89,8 % des Full-NRMSE-Vorsprungs von Wavelet gegenüber `axes`. Die anschließende Wavelet-Schrumpfung senkt die NRMSE nochmals um 1,28 % (ohne STEM 1,44 %). [Glättung allein](patch.md) erreicht 0,062635 / 0,040655. Die gespeicherten Inferenzzeiten summieren sich auf 621,69 s für Wavelet, 102,79 s für den harmonischen Start und 12,23 s für `axes`. Parallelbetrieb und unterschiedliche Messzeitpunkte schränken den Zeitvergleich ein.

**Grenzen.** Die echte Lücke M ist unbekannt. Die Doppelmaskierung lässt weniger Messpunkte zur Rekonstruktion übrig. Die Basisresultate aus Fold 0 und 1 waren bekannt. Fold 0 ist für STEM untypisch, Folds 2–4 enthalten Bilder der Parameterwahl. Die 19 STEM-Kacheln stammen aus nur zwei Frames ohne Einzelzuordnung. Full ist beschreibend. Keine Nachwahl, kein Serverkontakt.

<details>
<summary>Abbruchpfade aus dem geprüften Wavelet-Bericht, jeweils gegen dieselben Achsenfälle</summary>

| Pfad | Fälle | Wavelet | Achsen |
|---|---:|---:|---:|
| 12 Schritte | 3.654 | 0,059281 / 0,037734 | 0,066807 / 0,043158 |
| Toleranz erreicht | 6 | 0,111696 / 0,057879 | 0,160861 / 0,102367 |

Kein Rückfall. Die Schrittgrenze belegt keine Konvergenz. [Sonderwege und Fourier-Kontrollen in #63](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/blob/eb2c6f72f6cb631301f1f656423e6ee489e730f5/docs/wavelet.md#abbruch-und-rückfälle).

</details>

## Lokal reproduzieren

Ab Projektstamm in der [Offline-Umgebung](OFFLINE.md). `D` bezeichnet die lokalen Challenge-Dateien, `R` einen eigenen Ausgabeordner. Die übrigen Variablen zeigen jeweils auf den Elternordner der Full-Läufe aus [#37](lookup.md), [#58](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/58) (`f0fd88e`), [#63](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/63) (`f3a9ec4`) und [#35](selector.md). Der gemeinsame Index aus #61 verweist auf Mittelwerte ohne σ. Für die kalibrierten Ergebnisse die Quellläufe verwenden. Die Skripte der offenen PRs müssen dafür nicht installiert sein.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -m trustfill prepare --source "$D" --root "$R"
python -m research.midterm --source "$D" --root "$R" \
  --runs "$LOOKUP" "$HARMONIC" "$WAVELET" "$SELECTOR"
```

Der [v3-Datensatz](../configs/lookup.json) muss mit Manifest `a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615` übereinstimmen. Pro Lauf sind `run.json`, `splits.json`, `results.json` und die Kalibrierdateien erforderlich, für Wavelet auch die NPZ-Vorhersagen der Abbrüche und des Bildpaars. Der Abgleich prüft u. a. Laufkennung, Framework, Rollen, Seeds, Fallmenge und Kalibrierung.

Unter `$R/midterm/` entstehen vier PNGs (200 dpi), vier Einzel-PDFs, [ein gemeinsames PDF](https://matplotlib.org/stable/gallery/misc/multipage_pdf.html) namens `Zwischenstand.pdf` und `summary.json` mit Quellen, Fällen, Tiefen und Teilmengen je Fold. Alles bleibt lokal.

**Ergänzen.** Für eine weitere geprüfte Zeile eine Kopie der Konfiguration über `--config` angeben, z. B. um `"fixedweight": {"run": "full-<Kennung>", "label": "Fest", "kind": "ensemble"}` erweitern und den Elternordner bei `--runs` ergänzen. Einträge vom Typ `ensemble` ändern nur die Rangliste. Unvollständige oder anders kalibrierte Zeilen führen zum Abbruch.

**Prüfung.** Die neu gerechnete Achsenreferenz stimmt in Quick (30) und Standard (720) bei allen neun Metriken und beiden Vorhersagearrays exakt mit der Kontrolle aus #63 überein. Alle Zell- und Gesamtwerte wurden gegen die gespeicherten Berichte geprüft. Für `python -m pytest -q` inklusive der optionalen Selektor-Tests gibt es [eine gemeinsame Paketliste](../configs/midterm-requirements.txt).
