# Übertragbarkeit der Streuung nach Originalmaske · #104

**Die Vermutung, σ werde offiziell zu groß, bestätigt sich nicht: Mit `distance` decken Bilder mit leichter Originalmaske lokal 87,56 % ab, Bilder mit schwerer 89,49 % (alle 88,53 %). Samt größerer Spannweite beim Export erwarten wir offiziell eher etwa 88 % statt 88,5 % 90-%-Abdeckung, also σ leicht zu klein. CRPS ändert sich kaum (0,03392 gegenüber 0,03362).**

Lokal fehlt in jedem Bild M ∪ H, offiziell nur M. Leichte Originalmasken (blobs, lakes, random_lines) lassen lokal fast nur H fehlen und ähneln damit der offiziellen Lage. Schwere Originalmasken (scan_lines, dropped_pixels, cutoff) verdecken zusätzlich viele Pixel ohne Bezug zu H. [research/maskshift.py](../research/maskshift.py) teilt die gespeicherten Full-Fälle danach auf. σ wird nicht verändert.

Schwere M vergrößern den Abstand der H-Pixel zur nächsten Messung. `distance` gibt diesen Pixeln ein größeres σ, das den Mehrfehler überkompensiert (RMS-Fehler/σ 0,94 gegenüber 1,02 bei leichter M). Bei `constant` ist der Unterschied klein (91,40 % gegenüber 92,05 %).

## Abdeckung nach Originalmaske

strongweight mit `distance`, Full-Lauf `full-9e978e153b1696a1`, 3.660 Fälle (1.890 leicht, 63 Bilder · 1.770 schwer, 59 Bilder). Je H-Art 5 Kanalzellen. Gewichtung wie die [Auswertung](EVALUATION.md): Wiederholungen → Bilder → Kanal-Masken-Zellen gleich. **Proxy offiziell** = leichte M mit σ × Spannweitenfaktor des Falls.

| H-Art | Abdeckung 90 leicht / schwer / alle | Abdeckung 50 leicht / schwer | CRPS leicht / schwer | RMS-Fehler/σ leicht / schwer | Proxy offiziell Abd. 90 / 50 / CRPS |
|---|---:|---:|---:|---:|---:|
| scan_lines | 87,67 / 90,53 / 89,09 % | 65,79 / 71,49 % | 0,02584 / 0,02567 | 1,021 / 0,896 | 88,25 / 66,66 % / 0,02591 |
| random_lines | 88,88 / 91,27 / 90,05 % | 69,75 / 73,96 % | 0,02301 / 0,02239 | 0,955 / 0,861 | 88,97 / 69,87 % / 0,02302 |
| lakes | 86,11 / 87,48 / 86,88 % | 59,93 / 64,26 % | 0,03911 / 0,03997 | 1,057 / 1,020 | 86,19 / 60,03 % / 0,03912 |
| blobs | 88,22 / 91,10 / 89,61 % | 66,93 / 72,23 % | 0,02649 / 0,02515 | 0,990 / 0,870 | 88,23 / 66,95 % / 0,02650 |
| dropped_pixels | 88,46 / 91,71 / 90,02 % | 71,35 / 76,61 % | 0,02015 / 0,01855 | 0,970 / 0,814 | 88,68 / 71,62 % / 0,02017 |
| cutoff | 85,99 / 84,86 / 85,53 % | 56,45 / 55,84 % | 0,06839 / 0,06988 | 1,145 / 1,181 | 87,26 / 58,82 % / 0,06883 |
| **Alle** | **87,56 / 89,49 / 88,53 %** | 65,03 / 69,07 % | 0,03383 / 0,03360 | 1,023 / 0,940 | **87,93 / 65,66 % / 0,03392** |

Mit `constant`: Abdeckung 90 leicht / schwer / alle 91,40 / 92,05 / 91,77 %, Proxy 91,83 %, CRPS 0,03640 / 0,03629, Proxy 0,03642. Die neu berechneten Kennzahlen stimmen mit `results.json` exakt überein (maximale Abweichung 0). RMS-Fehler/σ ist je Fall √mittel(e²)/√mittel(σ²) auf H.

## Sichtbare Spannweite beim Export

Exportiert wird σ = relative Streuung × sichtbare Spannweite. Offiziell ist nur M verdeckt, die Spannweite also größer oder gleich der lokalen. Faktor je Fall `Spannweite(nur M verdeckt) / Spannweite(M ∪ H verdeckt)`, alle 3.660 Fälle unabhängig von der Methode, gleiche Gewichtung wie oben.

| H-Art | Mittel | Median | 90-%-Quantil | Maximum | Anteil > 1 |
|---|---:|---:|---:|---:|---:|
| scan_lines | +2,85 % | +1,06 % | +7,16 % | +79,8 % | 77,0 % |
| random_lines | +0,47 % | 0,00 % | +0,93 % | +34,9 % | 18,7 % |
| lakes | +0,24 % | 0,00 % | 0,00 % | +14,7 % | 8,2 % |
| blobs | +0,06 % | 0,00 % | 0,00 % | +10,5 % | 4,4 % |
| dropped_pixels | +0,86 % | 0,00 % | +2,21 % | +15,0 % | 47,7 % |
| cutoff | +10,13 % | +0,91 % | +16,89 % | +269,3 % | 53,4 % |
| Alle | +2,44 % | 0,00 % | +4,18 % | +269,3 % | 34,9 % |

Der Faktor hebt die Abdeckung des Proxys um 0,37 Prozentpunkte (87,56 → 87,93 %), bei Cutoff um 1,27 Punkte. Er gleicht den Abstand zur lokalen Gesamtabdeckung nicht aus.

## Folgerung

Offiziell ist mit `distance` eine 90-%-Abdeckung um 88 % zu erwarten (lokal 88,53 %), bei 50 % eher 66 % statt 67 %. Die Richtung ist „leicht zu schmal“, die Größe etwa −0,5 bis −1 Prozentpunkt. Ein globales Verkleinern von σ ist damit nicht begründet. Falls überhaupt, wäre eine Vergrößerung um wenige Prozent angezeigt. Diese Entscheidung gehört in die Folgeissues.

## Grenzen

- Nur Proxy. Leichte und schwere M betreffen verschiedene Bilder, Bildinhalt und Maskenart sind vermischt. Kanäle sind ausgeglichen vertreten (KPFM 6 leicht, 4 schwer).
- Offiziell ist das Ziel M selbst. Der Proxy nimmt an, dass H-Art k auf Bildern mit leichter M die offizielle Zielmaske k abbildet. Die offizielle Gewichtung über Bilder und Maskenarten ist unbekannt.
- strongweight ist nicht der gewählte Finalist regionweight. Mittelwerte und Kalibrierung können sich anders verhalten.
- Keine offiziellen Daten, kein Serverkontakt. STEM bleibt explorativ (19 Kacheln aus zwei Frames).

<details>
<summary>Lokal reproduzieren</summary>

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -m research.maskshift --run "$R"/full-9e978e153b1696a1 --source "$D" --out "$OUT"
python -m pytest -q tests/test_maskshift.py
```

`R` ist das Laufverzeichnis mit `dataset/`, `D` das Challenge-Datenverzeichnis. Ausgaben `maskshift.json`, `range_ratio.csv` sowie Fall- und Tabellen-CSV je Methode bleiben lokal. Manifest `a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615`, Code `1b10a7f`. Laufzeit 79 s auf einem CPU-Thread, Spitze 406 MiB RSS.

</details>
