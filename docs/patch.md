# PatchMatch für größere Lücken · #18

**Standard, Rotation 1.** Auf 720 identischen Validierungsfällen sinken NRMSE um 8,1 % und normierter Gauß-CRPS um 9,3 % gegenüber `axes`. Die Inferenz dauert etwa 33-mal so lange. Bei Lakes verbessert sich der NRMSE in vier von fünf Kanälen, bei Blobs in allen fünf. Die Ausnahme bei Lakes ist AFM-Höhe (0,052464 gegenüber 0,049820).

## Reproduktion

Voraussetzungen und Datenrollen stehen in der [Offline-Anleitung](OFFLINE.md). Ab Repository-Stamm mit den lokalen Archiven ausführen. Die Variablen bezeichnen frei wählbare lokale Verzeichnisse.

```bash
SOURCE=challenge/data
OUT=runs/patch
export OMP_NUM_THREADS=1 OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1
python -m trustfill prepare --source "$SOURCE" --root "$OUT"
for mode in quick standard; do
  python -m trustfill run --source "$SOURCE" --root "$OUT" --config configs/patch.json \
    --mode "$mode" --workers 1 --no-plots
done
# Die Kennung ggf. an die Ausgabe des Standard-Laufs anpassen.
RUN="$OUT/standard-1d3379371469ac23"
python -m research.patch_report "$RUN"
python -m trustfill plot "$RUN" --case afm_height/afm_height_0011/lakes/0
python -m trustfill plot "$RUN" --case pfm_amplitude/pfm_amplitude_0011/blobs/0
python -m pytest -q
```

- Adapter und Konfiguration bei `7154eb46405cc726399b960e05f8e77e64550cbd`, Seed 152026, Python 3.14.4 und `requirements-eval.txt`. Die Auswertung im PR ergänzt diesen unveränderten Stand.
- v3-Manifest `a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615`. Lokale Laufkennungen `quick-8f6ab4c5b16ecc57` und `standard-1d3379371469ac23`. Die Kennungen hängen auch von der Umgebung ab.
- Die Parameter wurden mit Train gewählt. Beide Methoden erhalten pro Kanal eine eigene konstante relative Streuung aus Calibration. Standard umfasst 74 Train-, 24 Calibration- und 24 Validation-Bilder. Pro Validierungsbild gibt es sechs Maskentypen mit je fünf Wiederholungen. Die Auswertung mittelt zuerst Wiederholungen, dann Bilder, dann die 30 Gruppen gleichgewichtet.
- Die 19 STEM-Kacheln stammen aus zwei nicht einzeln zugeordneten Frames. Weitere Abhängigkeiten über AFM/PFM-Nummern hinweg sind möglich. KPFM hat in Calibration nur eine Gruppe. Die Ergebnisse sind lokale Entwicklungsvergleiche auf zusätzlich verdeckten Messungen.

## Methode und Grenzen

Der [Adapter](../examples/patch.py) sucht wie [Barnes et al.](https://gfx.cs.princeton.edu/pubs/Barnes_2009_PAR/index.php) zufällig nach Verschiebungen und übernimmt gute Vorschläge von Nachbarn. [PyPatchMatch 2.2.0](https://pypi.org/project/PyPatchMatch/2.2.0/) (MIT) dokumentiert 8-Bit-RGB-Eingaben. Das würde kleine Unterschiede der Messwerte quantisieren. [NumPy-Fenster](https://numpy.org/doc/stable/reference/generated/numpy.lib.stride_tricks.sliding_window_view.html) und [SciPy-Faltung](https://docs.scipy.org/doc/scipy/reference/generated/scipy.ndimage.convolve.html) erlauben die maskierte Suche und Randanpassung lokal mit den vorhandenen Abhängigkeiten.

1. Sichtbare Werte auf ihre Spannweite normieren. Zielpatches von 21 × 21 Pixeln liegen auf einem Vierer-Raster. Zwei zufällige Startvorschläge, drei Durchgänge mit wechselnder Richtung und eine Suche mit halbiertem Radius benutzen ausschließlich den Fallseed.
2. Quelle und Ziel brauchen mindestens zwölf gemeinsam sichtbare Positionen, mindestens ein Viertel der sichtbaren Zielstützen und mindestens einen messbaren Beitrag zu einer Lücke. Die Kosten sind die Varianz der Differenzen plus 5 % ihres quadrierten Mittelwerts, geteilt durch den Anteil gemeinsamer Stützen.
3. Überlappende Quellen stimmen nur mit gemessenen Werten ab. Der mittlere Niveauunterschied korrigiert ihren Versatz. Räumliche Nähe zum Patchzentrum und niedrige Kosten erhöhen das Gewicht. Bei kleinen Kosten bleibt die Abstimmung maßgeblich. Bei höheren Kosten glätten 96 Iterationen mit den vier direkten Nachbarn den Übergang zu den Messungen. Die mittlere Bindung an die Quellen verwendet pro Stimme `10⁻⁶ / (Kosten + 10⁻⁶)`. Die Ausgabe bleibt in der sichtbaren Spannweite. Der Vergleich misst Suche und Glättung gemeinsam.
4. Ohne Stimme übernimmt der Adapter pixelweise [`axes`](../trustfill/reference.py), bei Scanabbruch also den Median. Schätzungen werden nie zu Messungen oder Patchquellen. Pixel ohne Stimme bleiben auch aus der Glättung ausgeschlossen. Ein vollständig unbeobachtetes Bild lässt keine Schätzung zu.

Auf den 74 Train-Bildern (Lakes, Replikat 0) deckten 21 × 21 Pixel große Patches im Vierer-Raster im Kanalmittel 98,15 % der Zielpixel ab (NRMSE 0,07367). Mit 13 × 13 Pixeln im Dreier-Raster waren es 88,68 % (NRMSE 0,07325). Für die größeren Lücken gab die Abdeckung den Ausschlag.

## Vergleich mit `axes`

In jeder Zahlenpaarung steht **PatchMatch vor axes**. Die Zeit ist die Summe der Inferenzzeiten auf Validation einschließlich der Messzeiten wiederverwendeter Rohvorhersagen. Quick dient dem Funktionstest.

| Auswahl | Paare | NRMSE | CRPS | Inferenz in s |
|---|---:|---:|---:|---:|
| Quick | 30 | 0,050987 / 0,053956 | 0,034108 / 0,035899 | 3,25 / 0,09 |
| Standard | 720 | 0,065732 / 0,071539 | 0,043145 / 0,047561 | 81,92 / 2,48 |
| davon Lakes | 120 | 0,074628 / 0,081087 | 0,044994 / 0,048916 | 11,54 / 0,40 |
| davon Blobs | 120 | 0,045509 / 0,048384 | 0,030342 / 0,032319 | 12,53 / 0,43 |
| davon Cutoff | 120 | 0,165430 / 0,180939 | 0,103292 / 0,118212 | 9,25 / 0,12 |

Standard verbessert den NRMSE in 26 und den CRPS in 29 von 30 Gruppen. Der NRMSE steigt bei AFM-Höhe mit Lakes oder Scanlinien, Topografie mit Scanlinien und KPFM mit Pixelausfällen. Der CRPS steigt bei AFM-Höhe mit Lakes. SSIM insgesamt 0,66845 / 0,65189. Die 90-%-Abdeckung liegt bei 90,30 % / 89,62 %, bei Cutoff nur bei 64,84 % / 62,22 %.

Ein CPU-Prozess, keine GPU. Quick dauerte 12,19 s, Standard 173,56 s einschließlich Calibration, Auswertung und Bericht. Davon entfielen im Standard 162,84 / 9,26 s auf die beiden Methoden einschließlich Calibration und Auswertung, je 90 Rohvorhersagen aus Quick wurden wiederverwendet. Spitzen-RSS im Standard 416,5 MiB. Parallelbetrieb kann die Zeiten verzerren.

## Rückfälle auf denselben Zielpixeln

Der [Diagnosebericht](../research/patch_report.py) liest die gepackten Rückfallbits in der Reihenfolge von `x.mask` und beschränkt die Auswertung auf die Zusatzmaske H. Für jede Teilmenge werden dieselben Pixel beider Methoden mit den bereits kalibrierten Streuungen bewertet. Nur vertretene Fälle und Gruppen zählen. Die Fallzahlen der Pixelpfade überschneiden sich. Pixelanteile beziehen sich auf alle Ziele der jeweiligen Auswahl.

| Standard-Pfad | Fälle | Zielpixel | Anteil | NRMSE | CRPS |
|---|---:|---:|---:|---:|---:|
| Patch mit Randabgleich | 720 | 6.413.209 | 81,06 % | 0,054402 / 0,068242 | 0,035419 / 0,044832 |
| Rückfall gesamt | 554 | 1.498.034 | 18,94 % | 0,078934 / 0,078934 | 0,053157 / 0,053499 |
| Lakes mit Patch | 120 | 289.725 | 98,52 % | 0,074521 / 0,081020 | 0,044927 / 0,048870 |
| Lakes mit Rückfall | 51 | 4.351 | 1,48 % | 0,078265 / 0,078265 | 0,052594 / 0,052712 |
| Blobs mit Patch | 120 | 132.412 | 98,92 % | 0,045413 / 0,048316 | 0,030315 / 0,032298 |
| Blobs mit Rückfall | 70 | 1.445 | 1,08 % | 0,040468 / 0,040468 | 0,029798 / 0,030610 |
| Cutoff mit Patch | 120 | 457.514 | 24,05 % | 0,098463 / 0,161755 | 0,057154 / 0,101993 |
| Cutoff mit Median | 120 | 1.444.870 | 75,95 % | 0,184165 / 0,184165 | 0,123857 / 0,122891 |
| Rückfall bei allen Masken außer Cutoff | 434 | 53.164 | 0,88 % | 0,057888 / 0,057888 | 0,039017 / 0,039621 |

Auf H kamen 166 Fälle ohne Rückfall aus (19 Gruppen, NRMSE 0,050222 / 0,054121, CRPS 0,033259 / 0,035560). 554 Fälle waren gemischt (30 Gruppen, 0,063791 / 0,069517 und 0,042140 / 0,046500). Kein Fall bestand nur aus Rückfällen. Auf Rückfallpixeln stimmen die Mittelwerte exakt überein. CRPS-Unterschiede dort stammen allein aus der separaten Kalibrierung.

Bei Quick gab es 316.277 Pixel mit Patch in 30 Fällen (NRMSE 0,044200 / 0,050385, CRPS 0,030932 / 0,034169) und 73.507 Rückfallpixel in 23 Fällen (0,080792 / 0,080792 und 0,049012 / 0,049504).

## Nahtfehler und unpassende Strukturen

Für jede horizontale oder vertikale Nachbarschaft messen wir den **positiven Kontrastüberschuss** `max(0, |Δ Schätzung| − |Δ Wahrheit|) / Spannweite`. Die Naht verbindet H mit einem sichtbaren Pixel. Im Inneren müssen beide Pixel zu H gehören und Stimmen haben. Die Tabelle mittelt über Kanten, jede zählt einmal. Die letzte Spalte zählt Kanten, deren Überschuss bei PatchMatch mindestens fünf Prozentpunkte der Spannweite höher ist als bei `axes`. Die Diagnose erfasst keine zu stark geglätteten Kanten.

| Standard | Kanten | Mittlerer Überschuss Patch / axes | Deutlich schlechter |
|---|---:|---:|---:|
| Lakes, Naht | 49.679 | 0,005347 / 0,006632 | 50 |
| Blobs, Naht | 89.989 | 0,004736 / 0,005418 | 39 |
| Lakes, innen | 507.730 | 0,000951 / 0,003712 | 2 |
| Blobs, innen | 198.101 | 0,001608 / 0,003550 | 6 |

Zwei bewusst ausgewählte Fehlstellen aus Standard zeigen, wie ein unpassender Kontrast trotz Glättung erhalten bleibt. Der Bericht sucht je Bildfall und Achse die stärkste Überhöhung gegenüber Wahrheit und `axes` bei höchstens 1 % wahrem Kontrast. Er prüft durch erneute Suche mit demselben Seed, dass die ungeglättete Abstimmung und mindestens eine tatsächlich beitragende Quelle denselben Richtungssinn und mindestens die Stärke der geschätzten Kante haben. Mehrere Quellen und der Randabgleich wirken zusammen. Die Beispiele belegen keine alleinige Ursache.

- **AFM-Höhe, Lakes** · `afm_height_0011`, Replikat 0, von (136, 157) nach (137, 157). Die Quelle mit Versatz (+15, −8) steigt um 6,68 % der Spannweite. Die rohe Abstimmung steigt um 16,25 %, nach dem Abgleich bleibt ein Sprung von 4,69 %. Gemessen sind nur 0,50 %, `axes` ergibt 0,51 %. Auch der Fall-NRMSE steigt von 0,10169 auf 0,10898.
- **PFM-Amplitude, Blobs** · `pfm_amplitude_0011`, Replikat 0, von (119, 69) nach (119, 70). Eine Quelle mit Versatz (−8, +134) fällt um 15,66 %. Aus −8,74 % vor dem Abgleich werden −4,81 %. Gemessen sind +0,13 %, `axes` ergibt −0,50 %. Trotz dieser Fehlstelle sinkt der Fall-NRMSE von 0,08084 auf 0,07450.

Alle Koordinaten sind nullbasiert in der Reihenfolge Zeile, Spalte. Vorhersagen und Abbildungen bleiben lokal.
