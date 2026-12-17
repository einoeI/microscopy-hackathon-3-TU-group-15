# dlblend: Deep Learning und strongweight je Maskenart gemischt · #32

[Vergleich](../research/dlblend_compare.py) · [Gewichte](../research/dlblend_weights.py) · [Paket](../research/dlblend_package.py) · [Bilder für #109](../research/dlblend_figures.py) · [Offline-Vertrag](EVALUATION.md)

**dlblend erreicht auf allen 3.660 Full-Fällen mit `distance` 0,05368 NRMSE und 0,03217 CRPS.** [regionprobe](regionprobe.md) liegt bei 0,05550 und 0,03316. Die NRMSE ist in allen fünf Folds kleiner. Der Vorschlag als Finalist ist mit Tobias abgesprochen.

## Verfahren

dlblend mischt die Mittelwerte von vier Mitgliedern pixelweise mit festen, nichtnegativen Gewichten, die sich zu eins summieren:

| Mitglied | Variante | Quelle |
| --- | --- | --- |
| LaMa | `lama_s4000` | #49, PR #113 |
| Residual U-Net | `resunet_s1000` | #43, PR #114 |
| Diffusion | `diffusion_s5000` | #23, PR #115 |
| strongweight | `strongweight` | #61, ohne Training |

Alle drei Netze nutzen das gemeinsame Vortraining aus #22 (PR #112). Pro Rotation und Maskenart gibt es einen Gewichtssatz. Er minimiert auf den Calibration-Bildern dieser Rotation die NRMSE, gemittelt über Wiederholungen, dann Bilder, dann Zellen. Ein Ridge-Term (λ = 0,02) zieht ihn zum gemeinsamen Gewichtssatz über alle Masken. Die Streuung schätzt die Team-Kalibrierung `distance` auf denselben Calibration-Bildern aus dem gemischten Mittelwert. Validation dient nur der Bewertung.

`research/dlblend_weights.py` rechnet drei Varianten: einen globalen Gewichtssatz, einen je Maskenart (dlblend) und einen je Maskenart und Tiefe in der Lücke. Die Tiefenvariante teilt jedes Lückenpixel weich auf drei Bereiche auf (Zentren 1/4/12 Pixel, bei Cutoff 4/16/48 Zeilen). `research/dlblend_compare.py` vergleicht zusätzlich die einzelnen Mitglieder sowie feste und global gelernte Mischungen.

## Vergleich auf v3

Full, fünf Rotationen, 3.660 Validierungsfälle, Kalibrierung `distance`, Manifest-SHA-256 `a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615`.

| Methode | NRMSE ↓ | CRPS ↓ | SSIM ↑ | Abdeckung 90 % |
| --- | ---: | ---: | ---: | ---: |
| dlblend | **0,05368** | **0,03217** | 0,7103 | 0,8852 |
| regionprobe | 0,05550 | 0,03316 | – | – |

Für regionprobe sind hier nur NRMSE und CRPS übernommen. Die Gewichte stammen je Rotation nur aus Calibration.

## Reproduktion

Vom Repository-Stamm mit der [Offline-Umgebung](OFFLINE.md). Die Skripte lesen die gespeicherten Full-Vorhersagen der drei Netze aus deren Laufordnern und rechnen selbst nichts neu, außer strongweight. `BLEND_HOME` ist der Ordner, der den Checkout und die Arbeitskopien der Netze enthält (Standard: Home-Verzeichnis). `BLEND_WORKERS` setzt die Prozesse für strongweight (Standard 12).

```bash
python -m research.dlblend_compare   # strongweight je Fall, Laufzeiten, Mitglieder und feste Mischungen
python -m research.dlblend_weights   # Gewichte global, je Maske, je Maske + Tiefe
python -m research.dlblend_package   # lokales Paket für die 122 Originalbilder
python -m research.dlblend_figures   # Bilder für #109 aus Rotation 1
```

Die Reihenfolge ist fest. `dlblend_weights` braucht die strongweight-Vorhersagen aus `dlblend_compare`, `dlblend_package` und `dlblend_figures` die Gewichte aus `dlblend_weights`. **Vor `dlblend_package` müssen die Originale mit `python -m trustfill export` für alle fünf Rotationen von `lama_s4000`, `resunet_s1000` und `diffusion_s5000_distance` exportiert sein**, jeweils im Full-Lauf der Methode, z. B. `python -m trustfill export "$RUN" --method lama_s4000 --fold 0` für die Folds 0 bis 4. Je Methode und Rotation muss genau ein Export vorliegen. Alle Ausgaben landen unter `$BLEND_HOME/blend/` und bleiben lokal.

## Annahmen

- Die Full-Läufe aus #43, #49 und #23 liegen mit Rohcache unter `$BLEND_HOME/microscopy-hackathon-43`, `-49` und `-23`. Je Methode und Rotation gilt der neueste Full-Lauf. Splits und Fall-IDs stammen aus diesem Lauf.
- Der gemeinsame Datensatz liegt unter `$BLEND_HOME/microscopy-hackathon/runs/v3/dataset`, die Challenge-Daten unter `$BLEND_HOME/microscopy-hackathon/challenge/data`.
- strongweight folgt `configs/strongweight.json` und braucht kein Training.
- Das Paket mittelt die Gewichte je Maskenart über die fünf Rotationen und die exportierten Netzvorhersagen ebenfalls über die fünf Rotationen. strongweight rechnet es auf den Originalen neu. Die Streuung `distance` schätzt es aus den Validierungsvorhersagen aller fünf Rotationen, je Fall einmal mit den Gewichten seiner Rotation. Das Paket ist eine lokale Vorschau ohne Upload.
- Die Bilder für #109 verwenden Rotation 1, Replikat 0 und die kleinste Bild-ID. Die Kalibrierung für die Bilder nutzt nur die Calibration-Fälle der beiden gezeigten Kanäle.

## Grenzen

- Schrittzahlen der Netze und die Gewichtsvariante wurden auf denselben Validierungsfällen verglichen, auf denen die Tabelle beruht. Der Vorsprung kann deshalb zu günstig ausfallen.
- Bei `pfm_amplitude_0001` mit Lakes (Fold 1, Replikat 0) deckt das 90-%-Intervall nur 41 % der Zielwerte ab.
- Die Abdeckung liegt mit 88,5 % insgesamt leicht unter 90 %.
- Die Tabelle bewertet die Gewichte und Kalibrierung je Rotation. Für das Paket mit gemittelten Gewichten und gemeinsamer Kalibrierung gibt es keine lokale OOF-Messung.
- Nur lokale Zahlen, kein Kontakt zum Scoring-Server. Auf den ursprünglichen Lücken liegen keine lokalen Zielwerte vor.
- Die 19 STEM-Kacheln stammen aus zwei Frames mit unbekannter Einzelzuordnung. STEM-Ergebnisse sind nur explorativ. Weitere AFM/PFM-Abhängigkeiten sind möglich.
- dlblend setzt die Modell-PRs #112 bis #115 voraus. Ohne sie fehlen die Netze.
