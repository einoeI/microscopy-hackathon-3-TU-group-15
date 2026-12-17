# Lohnt ein fester Faktor auf die Distanzstreuung?

**Empfehlung aus [#107](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/107): kein Faktor, a = 1 bleibt, und KPFM behält `distance`.** Ein kleineres a senkt auf Full den CRPS von strongweight · D nur um 1,35 % (a = 0,85) bzw. 1,72 % (a = 0,75), von 0,033620 auf 0,033166 bzw. 0,033041. Dafür steigt `calib_error` von 0,1573 auf 0,1633 bzw. 0,1711. Die 90-%-Abdeckung fällt von 88,53 auf 85,42 bzw. 82,74 %, bei Cutoff von 85,53 auf 81,05 bzw. 77,19 %. Der Teamscore gegen axes ändert sich kaum (0,1171 → 0,1190 bzw. 0,1181). Innerhalb von Calibration wählen die Teamgewichte in vier von fünf Folds a = 1, die Abdeckungsregel aus #86 in allen fünf.

Die Annahme des Issues trifft nicht zu. Bei a = 1 deckt das 50-%-Intervall auf Full im Mittel 67,07 % ab, innen 62–67 %. `calib_error` mittelt |Abdeckung − Nominal| **je Fall**. Der Wert von rund 0,16 stammt überwiegend aus der Streuung zwischen zu sicheren und zu unsicheren Fällen. Ein globaler Faktor gleicht das nicht aus. Innen und außen wächst `calib_error` mit kleinerem a in jedem Fold monoton. Die Mittelwerte sind in allen Varianten byte-identisch, NRMSE 0,056302.

## Wahl in Calibration

Fälle innen ohne KPFM, 24 Zellen. Gewählt wird aus {0,75; 0,85; 1,0}. Die letzte Spalte zeigt zur Information die Wahl auf dem feinen Raster 0,70–1,00.

| Validation | Calibration | Fälle innen | CRPS | Teamgewichte | Abdeckungsregel | Feines Raster CRPS / Gewichte / Regel |
|---|---|---:|---:|---:|---:|---|
| 0 | 1 | 660 | 0,75 | 0,85 | 1,00 | 0,75 / 0,90 / 1,00 |
| 1 | 2 | 660 | 0,85 | 1,00 | 1,00 | 0,80 / 0,95 / 1,00 |
| 2 | 3 | 660 | 0,75 | 1,00 | 1,00 | 0,70 / 0,95 / 1,00 |
| 3 | 4 | 720 | 0,75 | 1,00 | 1,00 | 0,80 / 0,95 / 1,00 |
| 4 | 0 | 660 | 0,85 | 1,00 | 1,00 | 0,80 / 1,00 / 1,00 |

Das CRPS-Minimum ist innen flach. Zwischen dem besten Faktor und a = 1 liegen je Fold 0,6–1,9 %. Die Teamgewichte haben ihr Maximum bei 0,90–1,00, weil der Anstieg von `calib_error` den CRPS-Gewinn aufwiegt. Beispiel Fold 0 innen:

| a | CRPS | calib_error | Abdeckung 50 % | 90 % | Cutoff 90 % | Teamscore |
|---|---:|---:|---:|---:|---:|---:|
| 0,75 | 0,032424 | 0,1763 | 59,27 | 82,36 | 81,24 | 0,1662 |
| 0,85 | 0,032475 | 0,1678 | 62,71 | 85,12 | 84,96 | 0,1694 |
| 0,90 | 0,032559 | 0,1653 | 64,29 | 86,31 | 86,52 | 0,1696 |
| 1,00 | 0,032830 | 0,1612 | 67,15 | 88,37 | 89,16 | 0,1693 |

Die Cutoff-Werte bei a = 1 stimmen mit #86 überein (Fold 0: 89,16 %).

## Validation

Full, 3.660 Fälle, 30 gleich gewichtete Zellen, Calibration für Validation k aus Fold (k + 1) mod 5. Alle 10.980 archivierten Validation-Streuungen von C, M und D wurden byte-gleich reproduziert. Der Score ist die probabilistische Teamwertung aus `trustfill.report` gegen axes. Die Zeilen „Regel“ verwenden je Fold die Wahl aus der Tabelle oben.

| σ | CRPS | calib_error | 50 % | 80 % | 90 % | 95 % | Cutoff 90 % | Cutoff CRPS | Score |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| axes · C | 0,043166 | 0,1638 | 73,75 | 87,31 | 91,18 | 93,40 | 70,95 | 0,085230 | 0 |
| SW · C | 0,036240 | 0,1615 | 74,41 | 87,89 | 91,77 | 93,95 | 72,55 | 0,069017 | 0,0695 |
| SW · M | 0,033999 | 0,1555 | 68,15 | 84,15 | 88,96 | 91,75 | 85,94 | 0,069838 | 0,1072 |
| a = 0,70 | 0,033042 | 0,1767 | 56,44 | 74,97 | 81,17 | 85,02 | 74,95 | 0,068933 | 0,1166 |
| **a = 0,75** | 0,033041 | 0,1711 | 58,53 | 76,76 | 82,74 | 86,42 | 77,19 | 0,068717 | 0,1181 |
| a = 0,80 | 0,033084 | 0,1667 | 60,47 | 78,39 | 84,16 | 87,66 | 79,23 | 0,068593 | 0,1188 |
| **a = 0,85** | 0,033166 | 0,1633 | 62,28 | 79,87 | 85,42 | 88,76 | 81,05 | 0,068553 | 0,1190 |
| a = 0,90 | 0,033285 | 0,1606 | 63,98 | 81,21 | 86,56 | 89,74 | 82,70 | 0,068590 | 0,1187 |
| a = 0,95 | 0,033437 | 0,1586 | 65,58 | 82,44 | 87,60 | 90,62 | 84,19 | 0,068699 | 0,1181 |
| **a = 1 = SW · D** | 0,033620 | 0,1573 | 67,07 | 83,58 | 88,53 | 91,41 | 85,53 | 0,068873 | 0,1171 |
| Regel CRPS | 0,033082 | 0,1673 | 60,05 | 78,11 | 83,93 | 87,46 | 78,72 | 0,068789 | 0,1187 |
| Regel Teamgewichte | 0,033531 | 0,1576 | 66,01 | 82,86 | 87,93 | 90,89 | 84,64 | 0,068915 | 0,1176 |
| Regel Abdeckung | 0,033620 | 0,1573 | 67,07 | 83,58 | 88,53 | 91,41 | 85,53 | 0,068873 | 0,1171 |

**Ohne STEM** (24 Zellen, 3.090 Fälle). Der CRPS-Gewinn schrumpft auf 2,0 % bzw. 1,5 %. Der Teamscore steigt um höchstens 0,005.

| σ | CRPS | calib_error | 50 % | 80 % | 90 % | 95 % | Cutoff 90 % | Cutoff CRPS | Score |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| axes · C | 0,036178 | 0,1658 | 74,36 | 87,30 | 91,08 | 93,30 | 70,71 | 0,070687 | 0 |
| a = 0,75 | 0,028316 | 0,1628 | 60,82 | 78,60 | 84,25 | 87,62 | 76,69 | 0,062980 | 0,1295 |
| a = 0,85 | 0,028455 | 0,1587 | 64,52 | 81,55 | 86,71 | 89,73 | 80,69 | 0,062566 | 0,1285 |
| a = 1 = SW · D | 0,028894 | 0,1566 | 69,23 | 85,03 | 89,53 | 92,10 | 85,34 | 0,062490 | 0,1242 |
| Regel CRPS | 0,028382 | 0,1615 | 62,37 | 79,83 | 85,27 | 88,48 | 78,27 | 0,062826 | 0,1289 |
| Regel Teamgewichte | 0,028884 | 0,1575 | 68,18 | 84,18 | 88,81 | 91,48 | 84,40 | 0,062511 | 0,1241 |

a = 0,75 und a = 0,85 verbessern den CRPS in 28 der 30 Zellen. Nur KPFM-Cutoff und KPFM-Lakes werden schlechter. Mit kleinerem a fallen alle vier Abdeckungen, am stärksten bei Cutoff. Die Abdeckungsregel aus #86 verhindert diesen Verlust und behält a = 1.

## KPFM mit gepoolter Calibration

Alle 300 KPFM-Fälle aus fünf Paaren, jede Gruppe einmal ausgelassen, Fit auf den übrigen vier. Aggregation über Wiederholungen, Bilder und die sechs Maskenzellen.

| σ für KPFM | CRPS | 90 % | calib_error | Cutoff CRPS | Cutoff 90 % |
|---|---:|---:|---:|---:|---:|
| `constant` | 0,036743 | 91,65 | 0,1329 | 0,067644 | 72,77 |
| `mask` | 0,034671 | 90,43 | 0,0736 | 0,065993 | 90,67 |
| **`distance`** | 0,034260 | 89,93 | 0,0693 | 0,065772 | 90,28 |

| Ausgelassen | CRPS `constant` | CRPS `distance` | 90 % `constant` | 90 % `distance` |
|---|---:|---:|---:|---:|
| kpfm-pair-0 | 0,040011 | 0,038814 | 89,47 | 82,72 |
| kpfm-pair-1 | 0,032001 | 0,029645 | 95,11 | 93,73 |
| kpfm-pair-2 | 0,036206 | 0,033129 | 91,81 | 92,42 |
| kpfm-pair-3 | 0,040586 | 0,038202 | 88,73 | 85,24 |
| kpfm-pair-4 | 0,034912 | 0,031510 | 93,13 | 95,55 |

`distance` senkt den CRPS um 6,8 % und ist in allen fünf Gruppen besser. Die Cutoff-Abdeckung steigt von 72,77 auf 90,28 %, `calib_error` halbiert sich. Bei pair-0 und pair-3 sinkt die 90-%-Abdeckung auf 82,72 bzw. 85,24 %. Der Vorteil ist klar, das Paket behält `distance` für KPFM.

## Empfehlung

1. **Kein Faktor im Paket.** Der reine CRPS-Gewinn von höchstens 1,7 % kostet Kalibrierung und vor allem Cutoff-Abdeckung (−8,3 Punkte bei a = 0,75). Die Teamgewichte wählen innen überwiegend a = 1. Außen liegt der Unterschied im Score bei höchstens +0,002 und damit innerhalb der Foldschwankung der Wahl. Die Abdeckungsregel aus #86 bleibt gültig.
2. **KPFM behält `distance`** aus den fünf gepoolten Gruppen. Der Vorteil ist in jeder Gruppe sichtbar.
3. `calib_error` lässt sich nicht über einen globalen Faktor senken. Er ist Folge fallweiser Fehlkalibrierung. Dafür sind die σ-Varianten je Bild (#106) und je Abbruchtiefe (#105) zuständig.

## Vorgehen

[Modul](../research/sigmafactor.py) · [Tests](../tests/test_sigmafactor.py) · [#86](spreadcal.md#was-wurde-vorab-festgelegt) · [Rankingkonfiguration](../configs/ranking.json)

Grundlage ist strongweight (Satz 3, zwei Prüfmasken, λ = 0,02) mit der Distanzkalibrierung D aus dem lokalen Full-Lauf auf `1b10a7f`. Nur σ ändert sich: σ_a = a · σ_D, angewandt in Float32 wie die Nutzlast. Der Mittelwert ist für jedes a byte-identisch, NRMSE und SSIM bleiben fest. `unc_err_corr` ist skaleninvariant. Es bewegen sich nur CRPS, `calib_error` und die Abdeckungen. Bewertet werden a ∈ {0,75; 0,85; 1,0}, für die Kurve zusätzlich 0,70 bis 1,00 in Schritten von 0,05.

**Auswahl nur in Calibration.** Für Validation k dient ausschließlich Fold (k + 1) mod 5. Für jedes innere Prüfbeispiel bleibt seine ganze Herkunftsgruppe aus dem kanalweisen Fit von D heraus, wie in #32 und #86. KPFM hat je Fold nur eine Gruppe und fehlt deshalb innen (24 Zellen). axes erhält auf denselben inneren Fällen seine eigene konstante Streuung mit derselben Auslassung. Drei Regeln wählen aus {0,75; 0,85; 1,0}:

1. **CRPS** allein, kleinster mittlerer CRPS über die 24 Zellen.
2. **Teamgewichte** aus `configs/ranking.json` (40 % CRPS, 20 % NRMSE, 15 % SSIM, 15 % `calib_error`, 10 % `unc_err_corr`), relativ zu axes je Zelle, berechnet mit [`trustfill.report`](../trustfill/report.py). Größter mittlerer Zellscore.
3. **Abdeckungsregel aus #86.** Zulässig ist a nur, wenn der Abstand der mittleren 90-%-Abdeckung zu 90 % weder insgesamt noch bei Cutoff gegenüber a = 1 wächst. Danach kleinster CRPS, bis 0,1 % gleichauf entscheidet |a − 1|.

Gleichstände gehen an den Faktor näher bei eins. Erst danach liest das Modul Validation. Dort wird D wie im Runner auf der ganzen Calibration neu angepasst. Jede bereits archivierte Validation-Streuung des Laufs muss byte-gleich reproduziert werden. Die Aggregation folgt dem [Vertrag](EVALUATION.md#auswertung-und-rankings): Wiederholungen je Bild und Maskenart, dann Bilder je Zelle, dann die 30 Zellen gleich. Der gewichtete Score stammt aus `trustfill.report` gegen axes mit konstanter Streuung.

**KPFM.** Wie in den Paketen werden alle fünf Calibration-Folds zusammengeführt. Weil strongweight trainingsfrei ist, ist jeder KPFM-Mittelwert unabhängig von der Rotation, insgesamt 300 Fälle aus fünf Paaren. Für jede der fünf Gruppen werden `constant`, `mask` und `distance` auf den übrigen vier angepasst und auf der ausgelassenen bewertet.

```bash
python -m research.sigmafactor --root RUNROOT --run full-9e978e153b1696a1 \
  --source challenge/data --out OUTDIR
```

## Grenzen

- Die Validation-Zahlen sind lokal und dienen der Entwicklung. Dieselben Fälle lagen schon den Entscheidungen in #32 und #86 zugrunde. Full ist keine unabhängige Testschätzung.
- Das Raster endet bei a = 1. `calib_error` sinkt bis dorthin monoton. Ein Faktor über eins wurde hier nicht geprüft.
- KPFM fehlt innen. Außen erhält es den globalen Faktor. Der KPFM-Vergleich nutzt Fits aus vier statt fünf Gruppen. Fünf Paare sind wenig, und STEM bleibt wegen der unbekannten Frame-Zuordnung explorativ.
- **Wechselwirkung mit #105 und #106.** Feinere Cutoff-Tiefen und Bildfaktoren ändern σ_D und damit den optimalen globalen Faktor. Eine spätere Kombination muss ihre Faktoren gemeinsam innerhalb von Calibration wählen. Nicht die hier gewählten a mit den Ergebnissen anderer σ-Issues auf denselben Fällen nachträglich kombinieren oder nachoptimieren.
- Laufzeit 518 s auf einem Kern, Spitzenspeicher 0,43 GiB, aus dem gemeinsamen Vorhersage-Cache des Laufs `full-9e978e153b1696a1` (Manifest `a0640ec1…`).
