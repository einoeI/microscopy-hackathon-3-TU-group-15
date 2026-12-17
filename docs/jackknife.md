# Jackknife-Standardfehler statt Spannweite · #103

**Lokal liegt strongweight auf Full um 0,010511 NRMSE vor axes, das sind 13,9 Jackknife-Standardfehler (SE 0,000758, Spannweite 0,000571).** Ohne STEM sind es 0,007535 bei SE 0,000457, also 16,5 SE. Der SE ist hier 1,0- bis 1,5-mal so groß wie die Spannweite. Für regionprobe gegen regionweight ergibt die Näherung damit rund 3 bis 6 SE, bei lokalem Verhältnis 4,3 SE. Das gilt bis zur Nachrechnung auf den Originaldaten.

[Issue #103](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/103) · [Regel aus #32](finalists.md#wer-gewinnt-nach-der-vorgeschlagenen-regel) · [Code](../research/regionweight_stats.py) · [Tests](../tests/test_jackknife.py)

## Spannweite und Standardfehler

Jede Auslassung entfernt alle Fälle einer Herkunftsgruppe aus beiden Verfahren, normiert die Bildgewichte der betroffenen Zellen neu und mittelt wieder alle 30 Zellen gleich. So entstehen n Abstände θᵢ. Auslassungen, die eine Zelle leeren würden, entfallen wie bisher. n zählt die gültigen Auslassungen.

- **Spannweite** = max θᵢ − min θᵢ. Sie hängt allein an den beiden extremsten Gruppen und wächst mit n. Sie ist kein Fehlerbalken.
- **Jackknife-SE** = √((n − 1)/n · Σ(θᵢ − θ̄)²). Er schätzt die Standardabweichung des Full-Abstands, wenn die Herkunftsgruppen neu gezogen würden. Der Faktor n − 1 gleicht aus, dass sich zwei Auslassungen in allen übrigen Gruppen überschneiden.
- Bei normalverteilten θᵢ und n = 94 ist der SE im Median **1,95-mal** so groß wie die Spannweite (Simulation, 5–95 %: 1,63–2,25). Bei schweren Rändern (t mit drei Freiheitsgraden) sind es 1,37, bei einer einzigen dominanten Gruppe etwa 1.
- **Vorschlag:** |Abstand| < 2 SE gilt als Gleichstand. Diese Grenze ist strenger als die Spannweitenregel, solange der SE größer als die halbe Spannweite ist.

## Lokale Zahlen

Lauf `full-9e978e153b1696a1` auf `1b10a7f`, Manifest `a0640ec1…3615`, 3.660 Fälle. strongweight mit `distance`, axes mit `constant`, gleiche Mittelwerte wie in [finalists.md](finalists.md). Abstand = strongweight minus axes, negativ bevorzugt strongweight. Auswertung aus `cases.csv` in 7 s mit 109 MiB Spitzen-RSS.

| Teilmenge | Kennzahl | Fälle | n | Abstand | Spannweite | SE | Abstand/SE | SE/Spannweite |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| alle 30 Zellen | NRMSE | 3.660 | 94 | −0,010511 | 0,000571 | 0,000758 | −13,9 | 1,33 |
| alle 30 Zellen | CRPS | 3.660 | 94 | −0,009546 | 0,000476 | 0,000711 | −13,4 | 1,49 |
| ohne STEM | NRMSE | 3.090 | 75 | −0,007535 | 0,000447 | 0,000457 | −16,5 | 1,02 |
| ohne STEM | CRPS | 3.090 | 75 | −0,007284 | 0,000288 | 0,000337 | −21,6 | 1,17 |
| STEM-Cutoff | NRMSE | 95 | 19 | −0,062978 | 0,016819 | 0,023587 | −2,7 | 1,40 |

Die Full-Werte stimmen mit den bekannten 0,056302 / 0,066813 NRMSE und 0,033620 / 0,043166 CRPS überein. Das lokale Verhältnis von SE zu Spannweite liegt nahe dem Fall schwerer Ränder, nicht bei 1,95.

## Aufruf für die sechs Paare

Die Eingaben sind die Dateien aus [Lokal reproduzieren](finalists.md#lokal-reproduzieren). Die Pfade sind Platzhalter. `cases.json` aus #32 liefert Bild, Maske und `group_id` je `case_id`. Mit `DATEI#a,b` liest der Aufruf aus einer Datei nur die Verfahren a und b. Das verhindert Konflikte, wenn eine Quelle andere Kalibriervarianten unter demselben Namen führt. Derselbe Wert aus zwei Dateien muss exakt übereinstimmen, sonst bricht der Aufruf ab.

```bash
C32='<Laufordner von #32>'          # enthält comparison/ und comparison-strongweight/
R76='<#76>/full-2d5380123a07afb4'   # regionweight_report/case_scores.json
R93='<Full-Laufordner von #93>'     # regionprobe_report/case_scores.json
G87='<Laufordner von #87>'          # scores/full-0.jsonl.gz … full-4.jsonl.gz
P=regionprobe_distance
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m research.regionweight_stats \
  --scores "$C32/comparison/cases.json#harmonic_distance,wavelet_distance,fixedweight_distance" \
           "$C32/comparison-strongweight/cases.json#strongweight_distance" \
           "$R76/regionweight_report/case_scores.json#regionweight_distance" \
           "$R93/regionprobe_report/case_scores.json#$P" \
           "$G87"/scores/full-{0,1,2,3,4}.jsonl.gz"#gmrfpair_distance" \
  --pair harmonic_distance $P --pair wavelet_distance $P \
  --pair fixedweight_distance $P --pair strongweight_distance $P \
  --pair gmrfpair_distance $P --pair regionweight_distance $P \
  --json '<eigener Ordner>/jackknife.json'
```

Die Tabelle nennt je Paar und Teilmenge (`all`, `without_stem`, `without_cutoff`, `stem_cutoff`) die Fälle, n, den Abstand links minus rechts, Spannweite, SE und Abstand/SE. Ein positiver Abstand bevorzugt regionprobe. Vor dem Lesen prüfen: `all` mit 3.660 Fällen und n = 94, `without_stem` mit 3.090 Fällen und n = 75. Ein `trustfill`-Lauf lässt sich direkt mit seinem `reports/*/cases.csv` auswerten. Im Code liefert `paired(rows, jackknife_se=True)` zusätzlich `se` und `gap_over_se`. Ohne die Option bleibt die Ausgabe unverändert.

## Näherung für die Finalisten

**Bis zur Nachrechnung auf den Originaldaten sind das Schätzungen.** Sie skalieren die gerundeten Spannweiten aus [finalists.md](finalists.md#wer-gewinnt-nach-der-vorgeschlagenen-regel) mit dem SE/Spannweite-Verhältnis 1,95 (normalverteilt) und 1,37 (schwere Ränder, nahe dem lokalen Wert 1,33). Abstand und Spannweite sind NRMSE mit allen 30 Zellen.

| Einfacher Kandidat gegen regionprobe | Abstand | Spannweite | Abstand/Spannweite | SE bei 1,95 | Abstand/SE | SE bei 1,37 | Abstand/SE |
|---|---:|---:|---:|---:|---:|---:|---:|
| regionweight | 0,000159 | 0,000028 | 5,7 | 0,000055 | **2,9** | 0,000038 | 4,1 |
| gmrfpair | 0,000514 | 0,000046 | 11,2 | 0,000090 | 5,7 | 0,000063 | 8,2 |
| strongweight | 0,000799 | 0,000062 | 12,9 | 0,000121 | 6,6 | 0,000085 | 9,4 |
| fixedweight | 0,002038 | 0,000204 | 10,0 | 0,000398 | 5,1 | 0,000279 | 7,3 |
| wavelet | 0,003749 | 0,000181 | 20,7 | 0,000353 | 10,6 | 0,000248 | 15,1 |
| harmonic | 0,004518 | 0,000238 | 19,0 | 0,000464 | 9,7 | 0,000326 | 13,9 |

- **Die Reihenfolge bleibt.** In beiden Annahmen liegen alle sechs Abstände über 2 SE. Am knappsten ist regionweight mit rund 2,9 SE vor jeder Auswahlverzerrung.
- **Grenzfall.** Liegen die Auslassungen in zwei getrennten Haufen, kann der SE bis zu (n − 1)/(2√n) ≈ 4,8 Spannweiten erreichen. Dann blieben für regionweight nur 1,2 SE, ein Gleichstand. Erst die Nachrechnung mit dem Aufruf oben entscheidet.

## Grenzen

- **Mehrfachvergleich.** Alle Kandidaten wurden auf denselben 3.660 Fällen entwickelt und ausgewählt. Der SE beschreibt nur die Streuung über Herkunftsgruppen. Die [Auswahlverzerrung](finalists.md) deckt er nicht ab. Ein Abstand von 2 SE beim besten von sieben Kandidaten ist schwächer als bei einem einzelnen vorab festgelegten Vergleich.
- **Kein Neulernen.** Gewichte, Mitglieder und Kalibrierung bleiben bei jeder Auslassung unverändert. Der SE enthält die Unsicherheit der Modellanpassung nicht.
- **STEM.** Die 19 Kacheln stammen aus zwei Frames, gelten aber als 19 Gruppen. Ihre Auslassungen sind nicht unabhängig, der SE unterschätzt die STEM-Unsicherheit. Deshalb steht jede Zahl auch ohne STEM. Weitere Abhängigkeiten bei AFM und PFM sind möglich.
- **Näherung.** Die Gruppen sind unterschiedlich groß, und die Zellgewichte werden neu normiert. Der Jackknife ist für solche gewichteten Mittel nur näherungsweise gültig. Er ist kein Konfidenzintervall für die offizielle Wertung mit echten Lücken M.
