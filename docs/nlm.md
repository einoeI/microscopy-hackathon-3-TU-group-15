# Maskierte Non-Local Means · #14

[Adapter](../examples/nlm.py) · [Experiment](../configs/nlm.json) · [Pfadauswertung](../research/nlm_paths.py) · [Offline-Vertrag](EVALUATION.md)

Auf **720 gepaarten Standard-Fällen** senkt NLM gegenüber `axes_distance` bei gleicher Distanzkalibrierung den normierten CRPS um **3,84 %** und die NRMSE um **2,80 %**. Für die Vorhersagen braucht NLM rund 33-mal so lange. Am deutlichsten hilft die Methode bei STEM. Bei PFM-Amplitude ist die NRMSE über alle Masken etwas höher als bei der Achseninterpolation.

## Reproduktion

Vom Repository-Stamm mit der [Offline-Umgebung](OFFLINE.md) und einem eigenen Laufordner starten. Der letzte Befehl erwartet genau einen Standard-Lauf im Ordner. Bei mehreren Läufen den ausgegebenen Laufnamen einsetzen.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -m pytest -q
python -m trustfill prepare --source challenge/data --root runs/nlm
python -m trustfill run --source challenge/data --root runs/nlm --config configs/nlm.json --mode quick --workers 1 --no-plots
python -m trustfill run --source challenge/data --root runs/nlm --config configs/nlm.json --mode standard --workers 1 --no-plots
python -m research.nlm_paths runs/nlm/standard-*
```

## Verfahren

Ein fehlendes Pixel erhält das gewichtete Mittel ähnlicher, gemessener Quellzentren desselben Bildes mit einer lokalen Niveaukorrektur. Das folgt der Idee von [Buades, Coll und Morel](https://www.ipol.im/pub/art/2011/bcm_nlm/) und [Wong und Orchard](https://cs.uwaterloo.ca/~jorchard/academic/Wong_ICIP08.pdf). [scikit-image 0.26](https://scikit-image.org/docs/stable/api/skimage.restoration.html#skimage.restoration.denoise_nl_means) bietet für den NLM-Entrauscher keine Eingabemaske. Der Adapter nutzt deshalb [SciPy-Korrelation](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.correlate.html) für die Suche und [Fenstermittel](https://docs.scipy.org/doc/scipy/reference/generated/scipy.ndimage.uniform_filter.html) für die Patchstatistik. Alle Abhängigkeiten sind in der Offline-Umgebung vorhanden.

1. Sichtbare Werte mit ihrem Mittel und ihrer Standardabweichung normieren. Bei konstanter Eingabe ist der Divisor eins. Ein fehlender Wert zählt weder als Messung noch als Vergleichspartner. Keine zyklischen Bildränder, keine iterative Ergänzung.
2. Alle Verschiebungen bis vier Pixel je Achse prüfen. Bis zu 36 weitere Paare entgegengesetzter Verschiebungen bis 48 Pixel je Achse nach kleinstem bildweitem mittlerem quadratischem Unterschied $G$ wählen. Dafür müssen mindestens 15 % der sichtbaren Pixel einen sichtbaren Partner haben.
3. Ein Quellzentrum muss sichtbar sein. Seine 13×13-Nachbarschaft muss mit der des Ziels **mindestens acht gemeinsam gemessene Positionen** teilen. Für die Differenzen $d$ (Ziel minus Quelle) gilt $D = \operatorname{mean}(d^2) - \operatorname{mean}(d)^2/2$. Das mittelt rohen und zentrierten quadratischen Unterschied. Das Quellzentrum erhält den Zuschlag $\operatorname{mean}(d)/2$ und das Gewicht $1/((D+10^{-7})(G+10^{-7})^3)$. Über alle zulässigen Quellen gewichtet mitteln und in Messeinheiten zurückrechnen.
4. Für Pixel ohne zulässige Quelle springt die [Achsenreferenz](../trustfill/reference.py) ein. Beim Scanabbruch oder ohne gestützte Achse ist das der sichtbare Median. Eine bitgepackte Maske in den lokalen Metadaten markiert jeden Rückfall. Erst die Auswertung schneidet sie mit der Prüfmaske H.

Patchgröße, Mindestüberlappung, Niveaukorrektur und Gewichtung wurden auf Train verglichen. Die letzte Stichprobe umfasste 74 Train-Bilder mit der ersten Realisierung aller sechs Masken und bis zu 512 Zielpixeln je Fall. Bei 13×13-Patches ergab eine Mindestüberlappung von acht statt vier Positionen fast dieselbe Train-NRMSE (0,06222 gegenüber 0,06217) und einen kleinen Vorteil bei Lakes (0,07516 gegenüber 0,07532). Der Adapter benötigt keine trainierten Gewichte, externen Daten oder Checkpoints. Die Streuung wird je Methode ausschließlich auf Calibration geschätzt.

## Vergleich auf v3

Methodenstand `8bf25dc` auf Basis `7873e16`, Seed 152026, Rotation 1. Manifest-SHA-256 `a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615`. Quick nutzt 60 Kalibrierfälle und ein Validierungsbild je Kanal. Standard nutzt 24 Kalibrierbilder und 24 andere Validierungsbilder mit je sechs Masken und fünf Realisierungen. Alle drei Methodeneinträge haben dieselben Fall-IDs und Seeds, jeweils 30 vollständige Gruppen und keine Fehler. SHA-256 der sortierten Standard-Validierungs-IDs mit je einem abschließenden LF ist `dc6e5098b5c0c4c7c49ae03f8f6a31af147a282cbaf52049b0a4679fa46808bf`.

| Lauf | Methode | Fälle | NRMSE ↓ | CRPS ↓ | SSIM ↑ | Inferenz gesamt |
|---|---|---:|---:|---:|---:|---:|
| Quick | nlm | 30 | 0,05264 | 0,03139 | 0,68225 | 3,371 s |
| Quick | axes_distance | 30 | 0,05396 | 0,03198 | 0,67521 | 0,093 s |
| Quick | axes | 30 | 0,05396 | 0,03590 | 0,67521 | 0,093 s |
| Standard | nlm | 720 | **0,06954** | **0,04241** | **0,66126** | 80,42 s |
| Standard | axes_distance | 720 | 0,07154 | 0,04411 | 0,65189 | 2,46 s |
| Standard | axes | 720 | 0,07154 | 0,04756 | 0,65189 | 2,46 s |

Die Zeitspalte summiert `inference_s` über alle Validierungsfälle einschließlich wiederverwendeter Vorhersagen. Die Achsenvarianten teilen sich den Rohcache. Quick dauerte 13,12 s, Standard anschließend 177,81 s inklusive Kalibrierung, aller drei Methoden und Berichten. Pro Rekonstruktor stammten 90 Rohvorhersagen aus Quick. Ein CPU-Worker, Ryzen 7 5800X, Python 3.14.4, höchstens 420,44 MiB RSS im Standard-Lauf, keine GPU. Die Standard-Vorhersagen und der Rohcache bleiben lokal für #34 und #38.

Bei gleicher Distanzkalibrierung liegt der CRPS von NLM in **23 von 30 Gruppen** unter dem von `axes_distance` (0,04241 gegenüber 0,04411, **−3,84 %**). Die 90-%-Intervalle decken 85,65 % der Zielwerte bei NLM und 86,11 % bei `axes_distance` ab. Gegenüber `axes` mit konstanter relativer Streuung je Kanal sinkt der CRPS in 27 von 30 Gruppen (0,04241 gegenüber 0,04756, −10,83 %). Hier trägt auch die andere Kalibrierung zum Unterschied bei. Die Abdeckung von `axes` beträgt 89,62 %.

Die NRMSE sinkt in 24 von 30 Gruppen. **In sechs Gruppen ist NLM ungenauer** als beide Achsenvarianten. Das betrifft Scanlinien bei AFM-Höhe, KPFM, PFM-Amplitude und Topographie sowie Lakes und ausgelassene Pixel bei PFM-Amplitude. Über alle sechs Masken ist NLM bei PFM-Amplitude damit insgesamt etwas schlechter (NRMSE 0,08767 gegenüber 0,08743).

## Struktur und Laufzeit

Jeweils 20 Standard-Fälle pro Zeile. Zahlenpaare bedeuten **NLM / axes**. Die SSIM verwendet je Gruppe die 15 Fälle mit gültigen 7×7-Fenstern. Die Zeit ist der Mittelwert pro Fall.

| Gruppe | Anteil Patchwerte auf H | NRMSE | SSIM | gültige Fenster | Inferenz in ms |
|---|---:|---:|---:|---:|---:|
| STEM · Blobs | 99,80 % | 0,03666 / 0,03945 | 0,7410 / 0,7111 | 11.189 | 112,6 / 3,4 |
| STEM · Lakes | 67,11 % | 0,04479 / 0,04598 | 0,5148 / 0,4967 | 27.353 | 111,7 / 3,3 |
| PFM-Amplitude · Lakes | 67,38 % | 0,12027 / 0,11711 | 0,3181 / 0,3108 | 37.880 | 112,9 / 3,2 |

Bei kleinen STEM-Lücken liefern wiederkehrende Nachbarschaften fast überall einen Quellwert. Bei großen Lücken fehlen im Inneren oft die acht gemeinsamen Positionen. Auf `stem/stem_0008`, Realisierung 0, verbessert sich die SSIM bei Blobs von 0,6734 auf 0,7049 und bei Lakes von 0,5103 auf 0,5476. Bei `pfm_amplitude/pfm_amplitude_0011/lakes/0` steigt die SSIM zwar leicht von 0,3284 auf 0,3321, zugleich wächst die NRMSE von 0,11837 auf 0,13406. Die lokale Ähnlichkeit allein belegt keine korrekte Signalamplitude.

Über alle fünf Kanäle sind die Gewinne bei Blobs (0,04648 / 0,04838 NRMSE) klarer als bei Lakes (0,08095 / 0,08109). Bei Scanlinien steigt die NRMSE auf 0,04858 / 0,04469. Die vertikale Interpolation nutzt die Messzeilen direkt ober- und unterhalb der Lücke. Für verschobene Patchpaare können gerade diese Zeilen auf einer Seite fehlen.

## Patchmittel und Rückfälle im Standard-Lauf

Die [Pfadauswertung](../research/nlm_paths.py) vergleicht beide Methoden auf denselben Zielpixeln der Prüfmaske H. Sie mittelt zuerst die Wiederholungen pro Bild, dann die Bilder pro Gruppe und schließlich die vorhandenen Gruppen mit gleichem Gewicht. Die Pixelanteile beschreiben die Häufigkeit der Pfade und sind keine Gewichte für das Gesamtergebnis.

**Der Scanabbruch erklärt 93,21 % des NRMSE-Vorsprungs auf dem Patchpfad.** Bei einem Scanabbruch setzt `axes` überall den Median der sichtbaren Messwerte ein. Nur auf 8,05 % der dort bewerteten Pixel findet NLM eine passende Quelle. Auf diesen Pixeln beträgt die NRMSE 0,07329 gegenüber 0,16218 für den Median. Ohne Scanabbruch schrumpft der Abstand auf **0,04579 gegenüber 0,04708**. Bei Scanlinien ist NLM mit 0,04813 gegenüber 0,04401 schlechter.

Die Tabelle zeigt nur Pixel mit Patchmittel. Die 93,21 % ergeben sich aus dem Anteil der fünf Scanabbruch-Gruppen an der Summe der 30 gruppenweisen NRMSE-Differenzen (`axes` minus NLM). Der CRPS in der Pfadauswertung vergleicht NLM mit dem konstant kalibrierten `axes`.

| Patchpfad nach Maskenart | Gruppen | Fälle | Zielpixel | NRMSE NLM / axes | CRPS NLM / axes |
|---|---:|---:|---:|---:|---:|
| Scanabbruch (Median als Referenz) | 5 | 118 | 153.057 | 0,07329 / 0,16218 | 0,04244 / 0,10312 |
| Scanlinien | 5 | 120 | 3.011.838 | 0,04813 / 0,04401 | 0,02839 / 0,03059 |
| Zufällige Linien | 5 | 120 | 544.645 | 0,03680 / 0,04264 | 0,02310 / 0,02899 |
| Blobs | 5 | 120 | 133.726 | 0,04639 / 0,04831 | 0,02775 / 0,03229 |
| Lakes | 5 | 120 | 194.627 | 0,06815 / 0,06927 | 0,03923 / 0,04234 |
| Ausgelassene Pixel | 5 | 120 | 1.888.762 | 0,02946 / 0,03119 | 0,01954 / 0,02603 |
| Ohne Scanabbruch | 25 | 600 | 5.773.598 | 0,04579 / 0,04708 | 0,02760 / 0,03205 |
| Alle Masken | 30 | 718 | 5.926.655 | 0,05037 / 0,06627 | 0,03007 / 0,04389 |

Auf den übrigen Zielpixeln übernimmt NLM exakt die Mittelwerte von `axes`. Die CRPS-Unterschiede entstehen dort allein durch die Kalibrierung.

| Rückfall nach verfügbarer Messung | Gruppen | Fälle | Zielpixel | NRMSE NLM / axes | CRPS NLM / axes |
|---|---:|---:|---:|---:|---:|
| Rückfall gesamt | 24 | 398 | 1.984.588 | 0,10262 / 0,10262 | 0,06767 / 0,06974 |
| davon beide Achsen | 12 | 151 | 99.823 | 0,09418 / 0,09418 | 0,06661 / 0,06794 |
| davon eine Achse | 7 | 127 | 135.378 | 0,05396 / 0,05396 | 0,03298 / 0,03597 |
| davon Median ohne Achse | 2 | 5 | 60 | 0,25326 / 0,25326 | 0,20048 / 0,19607 |
| davon Median bei Scanabbruch | 5 | 120 | 1.749.327 | 0,18159 / 0,18159 | 0,11634 / 0,11901 |

Auf 74,91 % der 7.911.243 Zielpixel greift das Patchmittel, bei Blobs auf 99,90 %, bei Lakes auf 66,18 % und beim Scanabbruch auf 8,05 %. Die folgende Aufteilung zählt jeden Fall einmal und bewertet jeweils die ganze Prüfmaske.

| Falltyp | Fälle | NRMSE NLM / axes | CRPS NLM / axes |
|---|---:|---:|---:|
| Nur Patchmittel | 322 | 0,03729 / 0,04035 | 0,02334 / 0,02901 |
| Gemischt | 396 | 0,07965 / 0,08174 | 0,04810 / 0,05316 |
| Nur Rückfall | 2 | 0,34366 / 0,34366 | 0,25632 / 0,27171 |

Bei `topography/topography_0012/cutoff/3` und `stem/stem_0012/cutoff/1` enthält kein 13×13-Zielfenster auf H auch nur einen beobachteten Pixel. Der sichtbare Median füllt beide Prüfflächen vollständig.

## Grenzen

Die [gemeinsame Kalibrierung](OFFLINE.md#eigene-methode) verwendet bei KPFM wegen nur einer Kalibriergruppe die Kanalstreuung für alle 60 Fälle. Bei den anderen Kanälen greift sie für 78 Zielpixel in vier Fällen auf die Streuung der Maskenart zurück. Die Einteilung folgt der Gruppenstützung aus `nlm/0/calibration.json` am Abstand zur nächsten Messung. Diese Aufteilung nach Streuung ist unabhängig vom Rückfall des Mittelwerts.

| Streuung im Standard-Lauf | Fälle | Zielpixel | NRMSE NLM / axes | CRPS NLM / axes |
|---|---:|---:|---:|---:|
| Distanzklasse | 660 | 7.221.112 | 0,06820 / 0,07036 | 0,04205 / 0,04826 |
| Maskenart | 4 | 78 | 0,03604 / 0,03575 | 0,02995 / 0,02866 |
| Kanal (KPFM) | 60 | 690.053 | 0,07488 / 0,07627 | 0,04387 / 0,04477 |

Die 19 STEM-Kacheln stammen aus nur zwei Frames mit unbekannter Einzelzuordnung. Auch weitere Abhängigkeiten bei AFM/PFM sind möglich. Die Ergebnisse dienen dem lokalen Entwicklungsvergleich. Auf den ursprünglichen Lücken liegen keine lokalen Zielwerte vor.
