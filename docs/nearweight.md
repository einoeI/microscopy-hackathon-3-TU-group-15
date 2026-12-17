# Lochnähe 1 · nearweight · #77

[Ergebnisse nach Maske](nearweight_tables.md#außenvergleich) · [Gepaarte Differenzen](nearweight_tables.md#gruppenauslassungen) · [Rückfälle](nearweight_tables.md#pfade) · [Frühdiagnose](#frühdiagnose-für-78-und-79) · [Reproduktion](#reproduktion)

**Mit den Prüfmasken aus #61 zeigt nearweight keinen belastbaren Vorteil gegenüber strongweight.** Viele Prüfstellen liegen schon dicht an einer Lücke. Bei der gewählten Reichweite von 48 Pixeln konnte die Nähegewichtung daher meist wenig ändern. Wie viel Nähe bei anders verteilten Prüfstellen bringt, bleibt offen.

Auf 3.660 Fällen sinkt die NRMSE um 0,00001426 (0,025 %). Die Spannweite beim Auslassen je einer der 94 Herkunftsgruppen ist mit 0,00001777 größer. Ohne STEM bleiben 0,00000302 Vorteil auf 3.090 Fällen. Bei den 75 Auslassungen reicht die Differenz von −0,00001237 bis +0,00000738. **Keine Einsatzempfehlung und kein neues Paket.**

## Woher kommt der kleine Vorsprung?

Die Mischung aus [#61](strongweight.md) erklärt bereits 99,62 % des NRMSE-Vorsprungs von nearweight gegenüber harmonic, ohne STEM 99,91 %. Die reine Glättung `patch_smooth`, gleiche Gewichte und die harte Wahl eines Mitglieds bleiben hinter beiden Mischungen. Nach der [Regel aus #32](finalists.md) bleibt die einfachere Mischung aus #61 vorn.

| Verfahren | Full NRMSE / CRPS constant | CRPS distance | Ohne STEM NRMSE / CRPS constant | CRPS distance |
| --- | ---: | ---: | ---: | ---: |
| **nearweight** | 0,056288 / 0,036232 | 0,033615 | 0,049328 / 0,032093 | 0,028893 |
| Gewichte vertauscht | 0,056304 / 0,036241 | 0,033621 | 0,049333 / 0,032092 | 0,028895 |
| **strongweight** | 0,056302 / 0,036240 | 0,033620 | 0,049331 / 0,032091 | 0,028894 |
| Endliches ℓ | 0,056290 / 0,036236 | 0,033614 | 0,049323 / 0,032089 | 0,028888 |
| Endliches ℓ vertauscht | 0,056303 / 0,036240 | 0,033620 | 0,049332 / 0,032092 | 0,028895 |
| harmonic | 0,060021 / 0,037980 | – | 0,052715 / 0,033574 | – |
| Mittel #61 | 0,058987 / 0,038145 | – | 0,050767 / 0,032763 | – |
| Harte Wahl #61 | 0,057093 / 0,036718 | – | 0,050211 / 0,032621 | – |
| patch_smooth | 0,062635 / 0,040655 | – | 0,053626 / 0,034253 | – |
| axes | 0,066813 / 0,043166 | – | 0,056866 / 0,036178 | – |

Die 90-%-Abdeckung von nearweight beträgt 91,77 % bei `constant` und 88,53 % bei `distance`. Für strongweight sind es ebenfalls 91,77 % und 88,53 % auf zwei Nachkommastellen. Bei `constant` sinkt der Full-CRPS gegenüber #61 um 0,00000820, bei `distance` um 0,00000484. Beide Beträge liegen unter der jeweiligen Spannweite. [Alle Einzelverfahren und Kontrollen](nearweight_tables.md#kontrollen) verwenden dieselben Fälle.

- **STEM-Cutoff erklärt 85,4 % der gesamten NRMSE-Differenz** zu #61. Die Differenz dieser einen Zelle beträgt −0,00036545 und geht mit 1/30 in Full ein. Auf den 95 Fällen bleibt harmonic allein besser (0,144423 gegenüber 0,145188 bei nearweight). Ohne Cutoff bleiben über 3.050 Fälle nur 0,00000228 Vorteil bei der NRMSE und 0,00000027 Nachteil beim CRPS mit `constant`.
- **Scanlinien profitieren vom Tiefenabgleich.** Die NRMSE sinkt im Mittel um 0,00007389, ohne STEM sogar um 0,00008781. In Fold 0, 3 und 4 mit reinem r liegen die Differenzen bei −117,12, −149,54 und −103,42 Millionsteln. Bei reiner Nähe in Fold 1 und 2 sind es −0,01 und +0,24 Millionstel. Die Folds enthalten unterschiedliche Bilder. In der separaten Train-Diagnose wurden alle Varianten auf denselben Fällen verglichen. Auch dort erklärt r den Anstieg der Trefferquote.
- **Große Lücken zeigen keinen einheitlichen Vorteil.** Die NRMSE steigt bei Lakes um 0,00002269 und bei Blobs um 0,00003023. Bei Einzelpixeln steigt sie um 0,00000454. Für die auf endliches ℓ beschränkte Wahl beträgt der Full-Vorsprung gegenüber #61 nur 0,00001242 bei einer Spannweite von 0,00001550. Gegen die eigene Permutation sind es 0,00001373 bei 0,00001543 Spannweite.
- **Die Permutationskontrolle** liegt in der NRMSE um 0,00001592 hinter der Hauptwahl. Die Spannweite beträgt 0,00001748. Beim CRPS mit `constant` übertrifft der kleine Vorteil von 0,00000910 die Spannweite von 0,00000821. Ohne STEM kehrt sich diese CRPS-Differenz um. Mit `distance` ergibt sich in Full kein belastbarer Unterschied.

## Vergleich je Fold

| Fold | Fälle | Wahl | Frei | nearweight | strongweight | axes | CRPS distance #77 / #61 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 720 | nur r | #61 | 0,056683 / 0,036996 | 0,056679 / 0,037009 | 0,071539 / 0,047561 | 0,033786 / 0,033770 |
| 1 | 720 | ℓ48 | #61 | 0,057108 / 0,036294 | 0,057136 / 0,036305 | 0,066604 / 0,041742 | 0,032957 / 0,032967 |
| 2 | 720 | ℓ48 | #61 | 0,054167 / 0,035281 | 0,054160 / 0,035272 | 0,062139 / 0,040065 | 0,032647 / 0,032639 |
| 3 | 720 | nur r | nur r | 0,060668 / 0,038289 | 0,060712 / 0,038317 | 0,072279 / 0,045182 | 0,036166 / 0,036200 |
| 4 | 780 | nur r | nur r | 0,054067 / 0,035012 | 0,054072 / 0,035007 | 0,062456 / 0,041630 | 0,033110 / 0,033111 |

Für die drei Methodenspalten gilt NRMSE / CRPS bei `constant`. Fold 0 entspricht Standard. [Im Anhang](nearweight_tables.md#außenvergleich) stehen zusätzlich die Permutationen sowie die Ergebnisse ohne STEM, ohne Cutoff und für STEM-Cutoff je Fold. Die gepaarten Differenzen verwenden nur Gruppenauslassungen, bei denen alle Zellen der jeweiligen Teilmenge vertreten bleiben. Die Spannweite zeigt die Abhängigkeit von einzelnen Gruppen. Sie ist kein Konfidenzintervall.

## Welche Prüfstellen zählen?

[Versuchsplan vom 17.12.2026 um 03:01 Uhr in Wien](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/77#issuecomment-7792327481) und [Festlegung nach Train um 03:17 Uhr](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/77#issuecomment-7792656110) lagen vor der ersten Validation vor. Ein Außenvergleich, keine Nachwahl.

- **Unverändert gegenüber [strongweight](strongweight.md)** bleiben zwei innere Prüfmasken, harmonic, biharmonic und NLM, dazu auf STEM Fourier, die Simplexoptimierung und die relative Ridge-Strafe 0,02. Damit unterscheiden sich die Verfahren nur in der Gewichtung der Prüfstellen. Die Ablage aus #76 liefert die vorhandenen Vorhersagen für beide Prüfmasken. Nur die fehlende Spalte für biharmonic wurde ergänzt. Die äußeren Einzelmittel kommen aus #61.
- **Nähe** misst auf jeder sichtbaren Prüfmenge I den [euklidischen Abstand](https://docs.scipy.org/doc/scipy/reference/generated/scipy.ndimage.distance_transform_edt.html) g zum nächsten Pixel der gemeinsamen Lückenmaske B = M ∪ H. Der Faktor exp(−g/ℓ) verwendet ℓ = 16 oder 48 Pixel.
- **Tiefenabgleich** vergleicht den Anteil der Zielpixel auf B mit dem Anteil der Prüfpixel auf I je Klasse. Die Tiefe d ist der Abstand zur nächsten Messung, auf B vor und auf I nach Verdecken von I. Bei Cutoff gilt die Zeilenzahl hinter der letzten noch gemessenen Zeile, mindestens null. Die Klassengrenzen 2, 4, 8, 16 und 32 zählen jeweils zur höheren Klasse. r ist der auf 0,2 bis 5 begrenzte Quotient Zielanteil durch Prüfanteil. Die Idee der angeglichenen Distanzverteilungen stammt aus [kNNDM](https://gmd.copernicus.org/articles/17/5897/2024/). Hier bleiben die Prüfmasken fest.
- **Verlust** je Prüfmaske ist Σ ω eeᵀ / Σ ω mit ω = exp(−g/ℓ) · r. Abgeschaltete Faktoren haben Wert 1. Die Residuen e auf I sind durch die Spannweite der verbleibenden sichtbaren Messungen geteilt. Beide Matrizen zählen gleich. Wie in #61 normiert der Löser durch den Mittelwert der Diagonale. Eine Skalierung der Gewichte verändert die Ridge-Stärke dadurch nicht. Der Adapter bekommt weder die Werte auf H noch die Aufteilung von B in M und H.
- **Kontrolle und Rückfall.** Die Permutation vertauscht dieselben Gewichte innerhalb jeder Prüfmaske mit NumPy-Seed `[77, Eingabeseed, Prüfindex]`. Für n_eff = (Σω)² / Σω² zählt die Verkettung beider jeweils auf Summe eins normierten Masken. Unter 64 gilt die ungewichtete Mischung von #61. Bei vollständig verschwindendem Verlust gilt wie dort die Gleichverteilung.

## Wie wurde gewählt?

Pro Außenfold k stammen alle Auswahlwerte aus den drei Train-Folds außerhalb von k und (k + 1) mod 5. Herkunftsgruppen bleiben zusammen. Jede der fünf Varianten bestimmt Gewichte nur aus der eigenen Eingabe. Die [Train-Auswertung](../research/nearweight_fit.py) nutzt einen bereits berechneten Fallverlust nur bei erneut belegter Train-Zugehörigkeit. Die Auswertung mittelt zuerst die Wiederholungen pro Bild, dann die Bilder pro Zelle und zuletzt die 30 Kombinationen aus Datensatz und Maskenart mit gleichem Gewicht. Das gilt auch für Full über alle fünf Folds hinweg. Bei Teilmengen zählen die enthaltenen Zellen gleich.

Innerhalb von 0,1 % der kleinsten Train-NRMSE gewinnt die einfachere Variante. Die Reihenfolge ist ℓ48, ℓ16, nur r, ℓ48+r, ℓ16+r. Bei der freien Wahl steht #61 davor. **Bei freier Wahl gewinnt #61 in drei Folds.** Die Hauptwahl enthält wie vereinbart immer die beste der fünf nach dieser Regel. Weil dreimal nur r gewinnt, zeigt der vorab festgelegte Zusatzvergleich auch die beste der vier Varianten mit endlichem ℓ und ihre Permutation. In Fold 1 und 2 sind das dieselben Vorhersagen wie bei der Hauptwahl.

Calibration verwendet allein Fold (k + 1) mod 5. Die [Regel aus #32](finalists.md) vergleicht dort `constant`, `mask` und `distance` per CRPS mit gruppenweiser Auslassung auf 24 gestützten Zellen. Innerhalb von 0,1 % des kleinsten CRPS gewinnt die einfachere Kalibrierung. KPFM hat je Rotation nur ein Paar. Außen zählen alle 30 Zellen. Alle Auswahlen fielen auf `distance`. Die rekonstruierten Mittel blieben dabei gleich. Diese Kalibrierung betrifft die Streuung und ist unabhängig vom Faktor r für den Mittelwert.

## Frühdiagnose für #78 und #79

**Wie nah liegen die Prüfstellen schon vor der Gewichtung?** Die nachträgliche Abstandsmessung umfasst alle 2.220 Train-Fälle von Fold 0. Von 30.040.491 Prüfpixeln liegen 58,1 % direkt neben einer Lücke (g = 1) und 82,1 % höchstens sechs Pixel entfernt. Diese Anteile zählen jedes Vorkommen in den beiden [Prüfmasken](../examples/regionweight_probes.py). Die Tabelle gewichtet dagegen jeden Fall gleich.

Pro Fall ist g₉₀ das 90. Perzentil der Abstände zu B = M ∪ H über beide Prüfmasken. Gezeigt sind der Median und in Klammern das 25. und 75. Perzentil von g₉₀ über die Fälle. Die letzten drei Spalten zeigen den Median von n_eff/N für N Prüfpixel pro Fall, jeweils ohne Tiefenabgleich r.

| Maskenart | Fälle | g₉₀ in Pixeln [Q1–Q3] | ω = 1 | ℓ16 | ℓ48 |
| --- | ---: | ---: | ---: | ---: | ---: |
| Scanlinien | 370 | 2,00 [1,00–2,00] | 100,00 % | 99,90 % | 99,99 % |
| Zufallszeilen | 370 | 9,35 [2,00–16,00] | 99,94 % | 96,35 % | 99,20 % |
| Lakes | 370 | 14,31 [2,00–36,36] | 96,62 % | 85,91 % | 93,41 % |
| Blobs | 370 | 14,09 [2,00–27,95] | 99,47 % | 90,97 % | 97,49 % |
| Einzelpixel | 370 | 1,41 [1,00–1,41] | 100,00 % | 99,97 % | 100,00 % |
| Cutoff | 370 | 12,76 [2,00–27,00] | 96,15 % | 90,69 % | 95,05 % |
| Alle | 2.220 | 2,00 [1,41–18,00] | 99,87 % | 96,86 % | 98,91 % |

Die [Gewichtung](../examples/nearweight.py) gibt beiden Prüfmasken dieselbe Gesamtmasse. Bei unterschiedlicher Größe kann n_eff deshalb schon für ω = 1 unter N liegen. Vergleicht man n_eff bei ℓ48 je Fall direkt mit n_eff bei ω = 1, bleiben je nach Maskenart im Median 98,92 bis 100,00 % erhalten. Bei Scanlinien und Einzelpixeln ändert selbst ℓ16 kaum etwas. Bei Lakes, Blobs und Cutoff streuen die Abstände deutlich stärker. **Für #78 und #79 bleibt offen, ob eine gezielte Auswahl näherer Prüfstellen hilft.**

**Rangfolge auf denselben Train-Fällen.** Wir vergleichen die Rangfolge der inneren Fehler mit der tatsächlichen Rangfolge der Einzelverfahren auf H. [Kendall τ-b](https://docs.scipy.org/doc/scipy/reference/generated/scipy.stats.kendalltau.html) steigt von 0,62214 auf 0,62345 bei ℓ48 und 0,62410 bei ℓ16. Ohne STEM steigt τ-b auf 1.890 Fällen von 0,58248 auf 0,58487 bzw. 0,58568. Bei ℓ16 trifft die harte Auswahl den besten Kandidaten in 77,89 % statt 77,65 % der Fälle nach Zellmittelung. Ihr mittlerer NRMSE-Abstand zum jeweils Besten sinkt von 0,001288 auf 0,001262.

Bei Lakes steigt τ-b für ℓ16 von 0,54379 auf 0,54871, während der Abstand zum Besten von 0,001767 auf 0,001774 wächst. Bei Cutoff sinkt τ-b von 0,45816 auf 0,45521 und mit ℓ16+r auf 0,43492. Bei Scanlinien erklärt r allein den Anstieg der Trefferquote von 84,72 % auf 89,63 %. Für die folgenden Stufen ist also die Unterscheidung zwischen Nähe und ähnlicher Tiefe wichtig. Die Diagnose liefert keinen allgemeinen Beleg für bessere Entscheidungen an großen Lücken und floss nicht in die Wahl ein.

## Grenzen der Aussage

Diese Auswertung ist explorativ. Zu Versuchsbeginn lagen bereits **sieben Ensemble-Vergleiche mit allen 3.660 Fällen** vor. Jeweils einmal gezählt sind [#35](selector.md), [#37](lookup.md), [#39](fixedweight.md), [#40](pixel.md), [#61](strongweight.md), [#62](cascade.md) und [#69](finalmix.md). [#34](selfweight.md) und [#38](equal.md) nutzten überlappende Teilmengen. #76 lief parallel. Die Zahl der tatsächlich verglichenen Varianten ist größer.

Die Basisergebnisse der Folds 0 und 1 waren bekannt. Fold 0 ist für STEM untypisch. Für Fold 0+1 zusammen liegt die NRMSE von nearweight gegenüber #61 um 12,47 Millionstel niedriger, mit Auslassungen zwischen −21,83 und +11,10 Millionsteln. **Ohne STEM schneidet nearweight in Fold 0+1 schlechter ab.** Auf 1.200 Fällen beträgt die Differenz +24,50 Millionstel. Bei allen 29 Gruppenauslassungen bleibt der Nachteil bestehen (+14,22 bis +34,78 Millionstel).

Die Folds 2–4 enthalten Bilder aus der Parameterwahl der Basismethoden und sind nur beschreibend. Die 19 STEM-Kacheln stammen aus nur zwei Frames ohne Einzelzuordnung. Eine Auslassung pro Kachel misst daher keine Robustheit gegenüber neuen Frames. Weitere Abhängigkeiten zwischen AFM und PFM sind möglich.

## Prüfungen und Aufwand

| Lauf | Fälle | nearweight | axes | Inferenz #77 / axes in s | Gesamt in s | Fallliste SHA-256, Präfix |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Quick | 30 | 0,046512 / 0,032105 | 0,053956 / 0,035899 | 0,60 / 0,10 | 7,56 | `0ca354ffdd83ba51` |
| Standard | 720 | 0,056683 / 0,036996 | 0,071539 / 0,047561 | 21,56 / 2,90 | 65,91 | `dc6e5098b5c0c4c7` |
| Full | 3660 | 0,056288 / 0,036232 | 0,066813 / 0,043166 | 89,35 / 13,97 | 269,06 | `2cfd5b3a51930dcb` |

NRMSE / CRPS mit `constant`. Die Inferenz summiert die gespeicherten Zeiten auf Validation. **nearweight liest vorhandene Einzelvorhersagen**, axes lief direkt. Die Gesamtzeit des Runner-Aufrufs umfasst axes, Hauptwahl und Permutation inklusive Kalibrierung und Bericht. Vorbereitungsaufwand und nachgelagerte Diagnose sind separat. Parallele Sitzungen können die Zeiten verzerren.

- Für Full stecken in den verwendeten Vorhersagen zusätzlich rund 965 s äußere Einzelverfahren und 3.153 s innere Prüfungen aus mehreren Läufen. Das sind aufsummierte Einzelzeiten. Auf 30 Train-Fällen dauerte der direkte Adapter 36,16 s, mit Ablage 0,79 s. Der Vergleich der beiden Pfade war für Hauptwahl und Permutation bitgleich.
- Bei ω = 1 stimmten zuerst 30 Train-Fälle, dann alle 3.660 Full-Fälle in Gram-Matrix, Simplexgewichten und Float32-Mittel exakt mit #61 überein. Sämtliche 720 Standard-Fälle stimmen mit Fold 0 überein. Die unabhängige Nachrechnung aus den Fallwerten bestätigte alle 856 gepaarten Auswertungen samt Auslassungen.
- Bei keiner der sechs Maskenarten lag **n_eff unter 64** (je 0/610). Das Minimum beträgt 486,9. [Alle Pfade gegen axes](nearweight_tables.md#pfade) zeigen auch die betroffenen Pixel einzelner Kandidaten und die Rückfälle von `distance` auf Masken- oder Kanalstreuung.
- Höchstens vier Prozesse mit jeweils einem Rechenthread. Die alle zwei Sekunden erfasste Summe des residenten Speichers (RSS) erreichte 3,34 GiB. Die Summe der vier Einzelspitzen lag bei 3,37 GiB. Keine GPU. Einschließlich der Standard-Vorhersagen blieben die lokalen Dateien unter 8 GiB.
- 496 Tests bestanden in der Referenzumgebung. Von den 38 übersprungenen Tests bestanden 37 mit den [optionalen Testabhängigkeiten von #76](../configs/nearweight-requirements.txt) in einer eigenen Umgebung. Das PyTorch-Testmodul für #40 blieb ausgelassen. Alle 20 #77-Tests liefen mit der Referenzumgebung.

## Reproduktion

Die [Offline-Anleitung](OFFLINE.md) gilt mit `requirements-eval.txt`. Der Methodenstand ist `a7d91a3` auf #76 `10638fefe72b1b86d13ff1261acb55a54de076d0`. Die [Konfiguration](../configs/nearweight.json) enthält die Quellen. [Adapter](../examples/nearweight.py) und [Leser](../examples/nearweight_memo.py) funktionieren mit unverändertem Runner. Ohne den optionalen Parameter `memo` verwendet der Adapter direkt die sichtbaren Messungen. Die übrigen Schritte nutzen fertig geprüfte lokale Daten.

Für einen neuen Lauf die folgenden Variablen in Bash auf die jeweiligen lokalen Eingaben setzen.

| Variable | Inhalt |
| --- | --- |
| `R`, `S` | Neues eigenes Ausgabeverzeichnis und lokale Challenge-Daten |
| `B`, `F61`, `T61` | [Ablage #61](strongweight_oof.md) mit `strongweight/results`, zugehöriges Full und Standard |
| `P` | Fertige Prüfmasken aus #76, Verzeichnis `regionweight/probes` mit Index |
| `C` | JSON der eingefrorenen [Kalibrierung #32](finalists.md) für genau dieses strongweight-Full |
| `F69` | [Full #69](finalmix.md) mit `finalmix_report` und zugehöriger Kandidatenablage im Elternverzeichnis |

Die Auswertung liest die Quellen ausschließlich. Erst das Manifest `a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615` prüfen. Die Pilotprüfung muss vor der Ergänzung der Ablage bestehen.

```bash
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export NUMEXPR_NUM_THREADS=1 BLIS_NUM_THREADS=1 CUDA_VISIBLE_DEVICES=""
args=(--root "$R" --source "$S")
python -m trustfill prepare "${args[@]}"
probes=(python -m research.nearweight_probes)
src=("${args[@]}" --base "$B" --parent "$P")
"${probes[@]}" pilot "${src[@]}" --reference "$F61"
for i in 0 1 2 3; do
  "${probes[@]}" generate "${src[@]}" --shard "$i" --shards 4
done
"${probes[@]}" index "${src[@]}" --shards 4
python -m research.nearweight_fit "${args[@]}" --base "$B"
python -m research.nearweight_spatial prepare "${args[@]}"
python -m research.nearweight_check "${args[@]}"
```

`nearweight/diagnosis.json` enthält die Frühdiagnose. Pro Fold liegen `model.pt` und `training.json` nebeneinander. Die SHA-256-Präfixe sind `5df0224c23e4c476` für nur r, `08948fe4645c031c` für ℓ48 und `e0538174fb9f2549` für ℓ48+r. Standard verwendet exakt den Fit von Full-Fold 0. Die anschließenden Auswertungen lesen dieselben eingefrorenen Modelle. Die Einzelbefehle lassen sich nacheinander ausführen.

```bash
for mode in quick standard full; do
  workers=2
  if [[ "$mode" == quick ]]; then
    workers=1
  fi
  python -m trustfill run "${args[@]}" --config "$R/nearweight/$mode.json" \
    --mode "$mode" --workers "$workers" --no-plots
done
# Q, T, F auf die vom Runner gemeldeten Verzeichnisse für Quick, Standard, Full setzen.
report=(python -m research.nearweight_report)
shared=("${args[@]}" --full "$F")
for variant in nearweight nearweight_shuffled; do
  "${report[@]}" calibrate "${shared[@]}" --method "$variant"
done
for variant in spatial spatial_shuffled; do
  python -m research.nearweight_spatial "$variant" "${args[@]}"
done
for k in 0 1 2 3 4; do
  "${report[@]}" check "${shared[@]}" --standard "$T" --fold "$k" \
    --strong "$F61" --strong-standard "$T61" --strong-choice "$C"
done
"${report[@]}" combine "${shared[@]}" --quick "$Q" --standard "$T" \
  --strong "$F61" --finalmix "$F69"
python -m pytest -q
```

Die [Auswertung](../research/nearweight_report.py) schreibt `nearweight_report/comparison.json` und `case_scores.json` ins eigene Full-Verzeichnis. Für den Zusatzvergleich liegen die Standard-Vorhersagen darunter in `standard`. Die Hauptwahl und ihre Kontrolle stehen in den regulären Standard-Verzeichnissen. Alle Vorhersagen, Fallwerte, Modelle und Indizes bleiben lokal. Für diesen Lauf wurden fertige NPZ-Archive verlustfrei komprimiert und identische Kopien aus dem eigenen Rohcache entfernt. Unkomprimierte Wiederholungen benötigen mehr Platz.
