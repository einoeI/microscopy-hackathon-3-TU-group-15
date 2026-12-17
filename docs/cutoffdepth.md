# Tiefere Streuung bei Scanabbrüchen · #105

**Feinere Tiefenklassen jenseits von 32 px schließen die Unterdeckung tiefer Scanabbrüche nicht.** Calibration wählt nach der Regel aus #32 in vier von fünf Folds weiter `distance`, nur in Fold 4 das Potenzgesetz mit α = 0,25. Auf 3.660 Validation-Fällen sinkt der CRPS von strongweight dadurch von 0,033620 auf **0,033604 (−0,05 %)**, ohne STEM steigt er von 0,028894 auf 0,028896 (+0,01 %). Ab der 33. Abbruchzeile bleibt die 90-%-Abdeckung bei **84,5 %**. Die Mittelwerte sind bitgleich, die NRMSE bleibt 0,056302. Vorschlag: `distance` beibehalten.

Der Grund steht in den Kalibrierdaten selbst. Über alle fünf Calibration-Folds wächst der relative RMSE jenseits von 32 px nur bei STEM deutlich (0,225 bei 32–48 px, 0,438 ab 96 px). AFM, PFM, KPFM und Topographie bleiben zwischen 0,125 und 0,156, Topographie fällt ab 96 px sogar auf 0,131. Die fehlende Abdeckung in der Tiefe ist daher keine Frage der Tiefenform von σ. Sie entsteht eher durch schwere Fehlerränder und Unterschiede zwischen Bildern.

## Varianten und Auswahl

[`research/cutoffdepth.py`](../research/cutoffdepth.py) erweitert den [Kalibrator](../trustfill/calibration.py) nur für die Maskenart `cutoff` und nur ab 32 px Abstand zur nächsten Messung. Darunter und bei allen anderen Maskenarten ist σ bitgleich mit `distance`.

- **edges** teilt die tiefste Klasse bei 48, 64 und 96 px. Eine neue Klasse braucht mindestens zwei Calibration-Gruppen, sonst gilt die Klasse ab 32 px mit ihrem üblichen Rückfall.
- **power** setzt rel(d) = rel₃₂ · (d / 32)^α für d ≥ 32. α ∈ {0; 0,25; 0,5; 0,75; 1; 1,5} minimiert die Gauß-Likelihood der eigenen Calibration-Fehler, gemittelt über die gestützten Kanäle. rel₃₂ passt je Kanal das mittlere Quadrat der skalierten Fehler an. α = 0 ist `distance`.

Gewählt wird je Rotation ausschließlich in Calibration, Fold (k + 1) mod 5: je Kanal eine ganze Herkunftsgruppe auslassen, mittlerer CRPS über 24 gestützte Zellen (KPFM hat je Fold nur eine Gruppe), innerhalb von 0,1 % gilt die Reihenfolge `distance`, `power`, `edges`. In Fold 0–3 liegen die inneren CRPS-Unterschiede höchstens bei 0,1 %, in Fold 4 gewinnt `power` mit −0,65 %. Danach werden alle Varianten auf der ganzen Calibration neu angepasst und auf Validation k einmal bewertet.

## Validation auf Full

Lauf `full-9e978e153b1696a1`, Manifest `a0640ec1…`, strongweight mit den Rohvorhersagen aus dem Cache. Mittel über Wiederholungen, dann Bilder, dann 30 gleich gewichtete Zellen. Abdeckung des 90-%-Intervalls in %. Die Abbruchzeilen zählen wie in `cutoff_depth.csv` ab der ersten zurückgehaltenen Zeile. Tiefenspalten mitteln nur über Scanabbrüche (610 Fälle, ab Zeile 33 noch 488).

| σ | NRMSE | CRPS | CRPS ohne STEM | Abdeckung | Cutoff | Zeile 1–32 | 33–64 | ≥ 65 | ≥ 33 | CRPS Cutoff ≥ 33 | Kalibrierfehler |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| `distance` = strongweight_distance | 0,056302 | 0,033620 | 0,028894 | 88,53 | 85,53 | 86,45 | 85,20 | 83,19 | 84,47 | 0,079714 | 0,1573 |
| power, fest | 0,056302 | 0,033606 | 0,028898 | 88,54 | 85,58 | 86,40 | 84,74 | 84,04 | 84,46 | 0,079449 | 0,1573 |
| edges, fest | 0,056302 | 0,033630 | 0,028899 | 88,53 | 85,50 | 86,43 | 84,97 | 83,45 | 84,36 | 0,079615 | 0,1573 |
| **Wahl je Fold** | 0,056302 | **0,033604** | 0,028896 | 88,54 | 85,55 | 86,44 | 85,10 | 83,43 | 84,48 | 0,079439 | 0,1573 |

Ohne STEM (3.090 Fälle) liegen Abdeckung und Kalibrierfehler aller Varianten innerhalb von 0,01 Prozentpunkten beziehungsweise 0,0001 von `distance` (89,53 %, 0,1566), ab Zeile 33 bei 85,0 %. Der kleine Gewinn mit STEM stammt also aus den STEM-Abbrüchen. Für alle 3.660 Fälle sind Mittelwert und σ der Zeile `distance` bitgleich mit den Ausgaben von `strongweight_distance` im Lauf, die Calibration-Zustände aller fünf Folds ebenso. Sie reproduziert damit auch SW · D aus [spreadcal](spreadcal.md) (0,033620, 88,53 %, Cutoff 85,53 %).

## Eingefrorene Streuung und Übertragung

Für Pakete passt der Befehl jede Variante zusätzlich auf alle fünf Calibration-Folds zusammen an (3.660 Fälle, jedes Bild genau einmal) und schreibt `frozen-<Methode>-<Lauf>.json` mit `proposed_variant` (Mehrheit der fünf Entscheidungen, hier `distance` mit 4 : 1) und `pooled_calibration`. Gepoolt wählt `power` α = 0,25. Für diese gemeinsame Streuung fehlt wie in [#32](finalists.md#streuung-und-endmodell) eine unabhängige lokale Messung. Die Datei bleibt lokal.

Für einen anderen fertigen Full-Lauf, zum Beispiel regionweight auf einem anderen Rechner, ohne Schreibzugriff auf den Lauf:

```bash
python -m research.cutoffdepth --run <root>/full-<hash> --method regionweight \
  --source <challenge/data> --out <eigener Ordner außerhalb von root>
```

Der Befehl liest nur `run.json`, den Rohcache der Methode und `<root>/dataset`. Er verarbeitet jede Rotation, sobald ihre Rohvorhersagen vollständig sind, und darf wiederholt werden. Hat die Methode im Lauf selbst `distance`, prüft er Zustand und σ bitweise gegen dessen Ausgaben (`distance_reproduced` in `summary-*.json`). Im Export statt `Calibrator.from_state(state)` dann `CutoffDepthCalibrator.from_state(frozen["pooled_calibration"][variant])` verwenden, die Mittelwerte bleiben unberührt. Laufzeit hier 1–2 min je Rotation und 42 s für Pooling und Bericht auf einem Kern, unter 400 MiB.

## Grenzen

- Nur strongweight auf einem lokalen Full-Lauf. Die Aussage gilt für die lokalen Abbruchmasken, echte Abbrüche können tiefer oder anders verteilt sein.
- Ab 96 px stützen bei AFM, PFM und STEM 16 von 19 Gruppen die Klasse, bei Topographie 43 von 51. Die STEM-Gruppen sind wegen der unbekannten Frame-Zuordnung unsicher, und der Gewinn kommt fast nur von dort.
- Die Abbruchzeilen folgen der Zählung von `cutoff_depth.csv`. Ab Zeile 33 sind es hier 488 Fälle statt der 484 in [spread](spread.md#wo-die-90-intervalle-versagen). Die Spalten dienen dem Vergleich der Varianten untereinander.
- Die Unterdeckung in der Tiefe bleibt. Eine Lösung müsste die Fehlerverteilung (schwere Ränder, Streuung je Bild) statt der Tiefenform ändern.
