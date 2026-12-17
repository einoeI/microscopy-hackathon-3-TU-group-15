# Finalisten vor der Teamentscheidung · #32

> [!WARNING]
> **Mehrfachvergleich auf denselben Bildern.** Die Idee für #93 entstand aus den Ergebnissen von [#76](regionweight.md) und [#78](nearprobe.md). Auch für frühere Versuche waren viele Vergleichswerte schon bekannt. Der lokale Vorsprung kann dadurch zu groß wirken. Die Gruppenauslassungen erfassen diese Auswahlverzerrung nicht.

## Wer gewinnt nach der vorgeschlagenen Regel?

**Lokal gewinnt regionprobe unter den sieben Kandidaten.** Vier statt zwei Prüfmasken senken die NRMSE gegenüber regionweight um 0,29 %. Gegenüber allen sechs einfacheren Kandidaten übersteigt der Full-Vorsprung die jeweilige Spannweite. Bei keiner Auslassung wechselt das Vorzeichen.

**Dem Team schlagen wir regionweight vor.** Nach der Regel aus #32 läge regionprobe vorn. Der Vorschlag für regionweight beruht nur auf lokalen Gründen. [Offizielle Wertungen](official.md) finden erst statt, wenn alle Ansätze gepusht und eingefroren sind. Vor dem vollständigen Kandidatenfeld wurden am 17.12. zwischen 02:46 und 05:39 Uhr bereits harmonic, strongweight, regionweight und regionprobe je einmal auf allen fünf Datensätzen bewertet. Paket-IDs und Zeitpunkte stehen in [#102](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/102#issuecomment-7802174291). Diese Wertungen zählen bis zur Schlussbewertung nicht für die Auswahl. Beim Entwurf von regionprobe waren frühere offizielle Werte bekannt. Regionweight benötigt zwei Prüfmasken und auf den Originalen [1,46 statt 2,25 Sekunden pro Bild](regionprobe.md#laufzeit-und-lokale-prüfung). Parallele Arbeit kann die Zeitmessung verzerren. Das Team entscheidet, ob der kleine lokale Vorteil von regionprobe den Mehraufwand rechtfertigt.

**Bis 17:30 Uhr am 17.12. (Wien) zu klären** sind die Wahl des Finalisten, der Abgabekanal, die Zuständigkeit, die Gegenprüfung und die Urheberangaben.

| Kandidat | Full NRMSE | CRPS | Abdeckung 90 % | NRMSE-Abstand zur Spitze | NRMSE-Spannweite |
|---|---:|---:|---:|---:|---:|
| **[regionprobe](regionprobe.md)** | **0,055503** | **0,033162** | 88,55 % | — | — |
| [regionweight](regionweight.md) | 0,055662 | 0,033260 | 88,54 % | 0,000159 | 0,000028 |
| [gmrfpair](gmrfpair.md) | 0,056017 | 0,033475 | 88,55 % | 0,000514 | 0,000046 |
| [strongweight](strongweight.md) | 0,056302 | 0,033620 | 88,53 % | 0,000799 | 0,000062 |
| [fixedweight](fixedweight.md) | 0,057541 | 0,034431 | 88,55 % | 0,002038 | 0,000204 |
| [wavelet](wavelet.md) | 0,059252 | 0,035382 | 88,47 % | 0,003749 | 0,000181 |
| harmonic | 0,060021 | 0,035791 | 88,41 % | 0,004518 | 0,000238 |

**Gleiche Grundlage.** Alle sieben Verfahren nutzen dieselben 3.660 Fälle auf 122 Bildern und `distance` bei unverändertem Mittelwert. Full fasst alle fünf Folds zusammen. Erst die fünf Wiederholungen je Bild und Maskenart mitteln, dann die Bilder je Zelle, zuletzt die 30 Kombinationen aus Datensatz und Maskenart gleich. Kleinere NRMSE und CRPS sind besser. Die [Challenge](../challenge/Introduction.md#scoring) gewichtet die Maskenarten je Datensatz gleich und nennt neun Kennzahlen ohne Gesamtscore. Die gleiche Gewichtung der Datensätze und der Vorrang der NRMSE sind Teamvorschläge.

**Regel aus #32.** Mit der kleinsten Full-NRMSE starten. Für jeden einfacheren Kandidaten den gepaarten Abstand zur Spitze bilden. Jeweils eine der 94 Herkunftsgruppen mit allen ihren Bildern auslassen und neu mitteln, ohne das Modell neu zu lernen. Wechselt das Vorzeichen oder ist der Full-Abstand höchstens so groß wie die Spannweite der Differenzen (Maximum minus Minimum), hat das einfachere Verfahren Vorrang. Bei gleichem Aufwand entscheiden kleinerer CRPS, dann Nähe zu 90 % Abdeckung. Alle Differenzen beruhen auf ungerundeten Fallwerten.

**Reihenfolge vom einfachsten zum aufwendigsten Verfahren**

harmonic → wavelet → fixedweight → strongweight → gmrfpair → regionweight → regionprobe

Entscheidend sind die Verfahrensschritte. Auf strongweight folgt gmrfpair. Es ergänzt die Bildmischung um einen auf Train bestimmten GMRF-Anteil. Regionweight bestimmt für fünf Mitglieder eigene Gewichte in drei Tiefenbereichen. Regionprobe verdoppelt dafür die Zahl der Prüfmasken.

[Vergleich nach Fold und Teilmenge](#wie-stabil-ist-der-vorsprung) · [Streuung](#streuung-und-endmodell) · [Checkliste](#checkliste-bis-19-uhr) · [Reproduktion](#lokal-reproduzieren)

## Wie stabil ist der Vorsprung?

Der NRMSE-Abstand von regionweight zu regionprobe reicht bei den 94 Auslassungen von **0,000140 bis 0,000168**. In jedem Fold ist die NRMSE von regionprobe kleiner. Ohne STEM bleiben **0,0001385** Unterschied und [dieselbe Richtung bei allen 75 Auslassungen](regionprobe.md). Die Spannweiten sind keine Konfidenzintervalle.

| NRMSE nach Fold | 0 · Standard | 1 | 2 | 3 | 4 |
|---|---:|---:|---:|---:|---:|
| regionprobe | 0,055828 | 0,056468 | 0,053095 | 0,059993 | 0,053365 |
| regionweight | 0,055906 | 0,056728 | 0,053353 | 0,060079 | 0,053484 |
| gmrfpair | 0,056416 | 0,056952 | 0,053732 | 0,060466 | 0,053780 |

| NRMSE / CRPS · `distance` | Ohne STEM · 3.090 | Ohne Cutoff · 3.050 | STEM-Cutoff · 95 |
|---|---:|---:|---:|
| regionprobe | 0,048429 / 0,028382 | 0,043184 / 0,026145 | 0,144023 / 0,093316 |
| regionweight | 0,048568 / 0,028466 | 0,043253 / 0,026187 | 0,145382 / 0,094170 |
| gmrfpair | 0,048975 / 0,028713 | 0,043608 / 0,026394 | 0,145554 / 0,094409 |
| harmonic | 0,052715 / 0,030785 | 0,048329 / 0,029091 | 0,144423 / 0,093308 |

- **Woher kommt der Gewinn?** Gegenüber strongweight erklärt der Wechsel der Mitglieder [rund zwei Drittel](regionweight.md) des NRMSE-Vorteils von regionweight. Die drei Tiefenbereiche liefern den Rest. Bei regionprobe wirken die zusätzlichen Prüfmasken schon mit einem einzigen Gewichtsvektor je Bild. Auf STEM-Cutoff hat harmonic unter den vier gezeigten Verfahren den kleinsten CRPS.
- **Außerhalb der sieben Kandidaten.** [Holeweight](holeweight.md) erreicht eine nochmals kleinere Full-NRMSE (0,055501) und erfüllt die äußere Regel knapp. Bei der freien Wahl auf Train gewann in jedem Fold die einfachere regionale Mischung aus #93. Ohne STEM ist der Zusatznutzen unklar.
- [Nearweight](nearweight.md) bringt keinen stabilen Vorteil gegenüber strongweight. In [#78](nearprobe.md) helfen vier zufällige Prüfmasken. Der Ring am Lochrand verschlechtert das Ergebnis gegenüber der Zufallskontrolle. [Spreadcal](spreadcal.md) verändert nur die Streuung von strongweight. [Finalmix B](finalmix.md) liegt mit 0,057076 NRMSE hinter strongweight.
- **Grenzen.** Fold 0 ist für STEM untypisch. Die 19 Kacheln stammen aus nur zwei Frames. Eine ausgelassene Kachel ersetzt keinen ausgelassenen Frame. Weitere Abhängigkeiten bei AFM und PFM sind möglich. Basisergebnisse auf Fold 0 und 1 waren bekannt. Folds 2–4 enthalten Bilder aus der Parameterwahl und sind beschreibend. Lokal messen wir auf Zusatzlücken H mit der Bildspannweite vor H. Bei echten Lücken M ist die Spannweite des vollständigen Bildes unbekannt.

<details>
<summary>Früherer Vergleich der ersten vier Kandidaten aus #32</summary>

Unter den vier Kandidaten führt strongweight bei [sechs von neun Kennzahlen](finalists_tables.md#neun-kennzahlen-im-vergleich). Beim Kalibrierfehler ist harmonic besser (0,1532 gegenüber 0,1573). Bei der Nähe zur 90-%-Abdeckung und der Korrelation zwischen Streuung und absolutem Fehler liegt fixedweight knapp vorn (88,55 % gegenüber 88,53 % und 0,1412 gegenüber 0,1388).

- **Gegen fixedweight** sind bei strongweight beide Fehler in jedem Fold kleiner. Ohne STEM ist der Vorteil klein. Für die Folds 0+1 ohne STEM (1.200 Fälle) beträgt Δ NRMSE −0,000406, Δ CRPS −0,000244. Über 29 Auslassungen reicht die NRMSE-Differenz von −0,000480 bis −0,000278. Mit STEM (1.440 Fälle) liegt sie bei −0,001836 und reicht über 37 Auslassungen von −0,002017 bis −0,001601. Diese Spannen zeigen die Abhängigkeit von Einzelgruppen. Sie erlauben keine Aussage über statistische Signifikanz.
- **Einfachere Kontrollen** mit `constant` erreichen 0,066813 / 0,043166 bei axes und 0,062635 / 0,040655 bei reiner Glättung. Die [harte Auswahl in #61](strongweight.md) erklärt bereits 78,7 % des NRMSE-Gewinns gegenüber harmonic, Gleichgewichtung 27,8 %.

[Alle Folds und Teilmengen der ersten vier](finalists_tables.md) · [Gepaarte Differenzen](finalists_tables.md#gepaarter-vergleich-mit-fixedweight) · [Streuung und Cutoff](finalists_tables.md#kalibrierung) · [Rückfälle gegen axes](finalists_tables.md#rückfälle-und-sonderpfade)

</details>

## Streuung und Endmodell

[Ursprünglicher Plan](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/32#issuecomment-7788807422) · [Erste 15 Entscheidungen](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/32#issuecomment-7789056289) · [Ergänzung für #61](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/32#issuecomment-7789743406) · [Weitere fünf Entscheidungen vor dem Vergleich](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/32#issuecomment-7789804732)

Für Validation k dient (k + 1) mod 5 als Calibration, die übrigen drei Folds als Train. Ausschließlich innerhalb von Calibration je eine ganze Herkunftsgruppe auslassen und den mittleren CRPS über die gestützten Zellen minimieren. KPFM hat je Fold nur ein Paar, daher innen 24 und außen 30 Zellen. Innerhalb von 0,1 % des Minimums gilt die Reihenfolge `constant`, `mask`, `distance`. Bei den ersten vier Kandidaten fielen alle 20 Entscheidungen auf `distance`. [Regionweight](regionweight.md#kalibrierung-nach-32) und [regionprobe](regionprobe.md#vergleich) wählten ebenfalls in allen Folds `distance`. Bei [gmrfpair](gmrfpair.md#lokaler-vergleich) ist `distance` eine separat ausgewiesene Vergleichsvariante. Alle Mittelwerte blieben bitgleich. Keine Nachwahl.

Der [Kalibrator](../trustfill/calibration.py) schätzt den relativen RMSE je Kanal, optional zusätzlich je Maskenart und Distanz zur nächsten Messung. Bei weniger als zwei Gruppen fällt er auf die gröbere Stufe zurück. Bei strongweight sinkt der Full-CRPS von 0,036240 auf 0,033620. `mask` erzielt den kleinsten Kalibrierfehler. Ab der 33. Abbruchzeile steigt die 90-%-Abdeckung auf denselben 484 Fällen von 67,45 % auf 84,35 %, der CRPS verschlechtert sich dort von 0,079504 auf 0,079999.

**Bildgewichte.** Bei regionweight und regionprobe sind Mitglieder und Bildregel in allen Folds gleich. Die Gewichte entstehen aus vorübergehend verdeckten Messwerten des jeweiligen Bilds. Bei unzureichender Stützung einer Tiefe gilt das Gewicht des ganzen Bilds. Es gibt keine regionalen Tabellen zu mitteln.

[strongweight](../configs/strongweight.json) bestimmt seine Anteile je Bild mit zwei Prüfmasken allein aus sichtbaren Messungen. Es kombiniert harmonic, biharmonic, NLM und auf STEM gegebenenfalls Fourier. Die Annahmen räumlicher Glätte, ähnlicher Umgebungen und wiederkehrender Gitter können bei einseitigen Scanabbrüchen versagen. Das Verfahren braucht wie harmonic und wavelet keine trainierten Gewichte für die Abgabe. Die Mittelwertberechnung bleibt genau die geprüfte.

Die Vorschauen von [gmrfpair](gmrfpair.md#lokale-vorschau-für-die-originale) und [fixedweight](fixedweight.md) verwenden das arithmetische Mittel der fünf eingefrorenen Fold-Gewichte je Zelle. Bei fixedweight zählen fehlende Mitglieder als null. Jedes Bild lag in drei Trainingsmengen. Für dieses Mittel fehlt deshalb eine unabhängige lokale Messung. Die Zahlen oben gelten für die jeweiligen Fold-Modelle.

**Gemeinsame Kalibrierung.** Wenn die Kalibrierart innerhalb von Calibration gewählt wird, zählt die Mehrheit der fünf Entscheidungen. Für die Pakete führen wir die Fehler aller fünf Calibration-Folds zusammen. Jedes Bild liefert genau einen gruppenfremden Vorhersagesatz, insgesamt 3.660 Fälle. σ in Originaleinheiten belassen, keine Division durch √5. Für diese gemeinsame Streuung fehlt eine unabhängige lokale Messung.

**Übertragung auf die Originale.** Bei der Abgabe ist nur M verdeckt, sodass eine größere sichtbare Spannweite bei festem relativem Fehler σ erhöht und die Intervalle tendenziell vorsichtiger macht ([Median je Maskenart 0 bis +1,06 %, Mittel über 610 Cutoffs +9,40 %](finalists_tables.md#sichtbare-spannweite)). Bei KPFM galt lokal wegen nur einer Kalibriergruppe je Fold eine konstante relative Kanalstreuung für alle 300 Fälle, während die Vorschauen für strongweight, regionweight und regionprobe `distance` aus fünf Gruppen ohne eigene unabhängige lokale Messung nutzen.

## Was wird abgegeben?

Alle **122 Originale** haben genau eine der sechs bekannten Maskenarten. [Leser](../trustfill/data.py) und [Client](../challenge/scoring_client.py) verbinden `<dataset>.npz` und `<dataset>_manifest.json` über die Bild-ID. `dataset` und `mask_kind` bestimmen den Schlüssel. Die 1.655.409 fehlenden Pixel entsprechen exakt `mask=True` und den NaNs in `masked`. Der [Export](../trustfill/export.py) setzt H leer. Die fünf vollständigen Beispiele bleiben laut [Vertrag](EVALUATION.md#ein-datensatz-vier-rollen) reserviert.

| Datensatz | Einheit | scan_lines | random_lines | lakes | blobs | dropped_pixels | cutoff | Bilder |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| afm_height | nm | 4 | 4 | 4 | 3 | 3 | 3 | 21 |
| pfm_amplitude | gelieferte Amplitude | 4 | 4 | 4 | 3 | 3 | 3 | 21 |
| topography | nm | 9 | 9 | 9 | 8 | 8 | 8 | 51 |
| kpfm | V | 2 | 2 | 2 | 2 | 1 | 1 | 10 |
| stem | gelieferte Intensität | 4 | 3 | 3 | 3 | 3 | 3 | 19 |

- Für **jedes Bild jedes gewählten Datensatzes** erhält der Client `{image_id: {"mean": μ, "std": σ}}` mit zwei 256 × 256-Arrays in Originaleinheiten. Ziehungen vorher zu Mittelwert und Standardabweichung verdichten. `pack_predictions` packt nur M als eindimensionale Float32-Vektoren `<id>__mean` und `<id>__std` in NumPy-Maskenreihenfolge, ein komprimiertes NPZ je Datensatz. Zum Einlesen dienen die lokalen `*-full.npz`. Die `*-payload.npz` prüfen den Transportinhalt.
- **Unbekannte oder gemischte Masken** treten hier nie auf. Der Leser weist unbekannte Schlüssel zurück. Falls künftig zulässig, für bekannte Kanäle den auf Train geschätzten Kanalvektor und die Kanalstreuung aus Calibration verwenden. Bei lookup die Kanalwahl nutzen, bei fixedweight nötigenfalls vor dem Einfrieren den Kanalfit sichern. Bei unbekanntem Datensatz oder widersprüchlichem Archiv anhalten.
- Die [Aufgabe](../challenge/Introduction.md#what-is-expected) verlangt auch Methodentext, physikalische Annahmen, Fehlerfälle und Unsicherheitsprüfung. Sie erlaubt unbegrenzt viele Prüfungen. Im [Team](DEVELOPMENT.md#entscheidungsstand) gilt höchstens eine Wertung je eingefrorenem Finalisten und gewähltem Datensatz. Keine Nachoptimierung mit Scores oder Fehlerkarten.

## Checkliste bis 19 Uhr

17.12.2026, Wien. [Teamziel 19 Uhr, Frist laut Team am 18.12. um 05:59 Uhr](DEVELOPMENT.md#zeitbudget-und-meilensteine). Die lokalen Challenge-Unterlagen nennen keine eigene Frist.

- **Bis 17:30** Einwände klären, Verfahren und Datensätze festhalten. Abgabekanal ___ · Verantwortliche Person ___ · Gegenprüfung ___ · Urheberangaben ___
- **Bis 18 Uhr** Eingefrorene Paket-ID, Modellstand und Prüfsummen zu zweit abgleichen. Nur das passende Paket lokal prüfen. Bei Abweichung anhalten und den Beleg klären.
- **Bis 19 Uhr** Methodentext, Annahmen, Fehlerfälle und Unsicherheitsprüfung freigeben. Vorgang in #36 abgleichen, keine Wiederholung oder Nachoptimierung. Die verantwortliche Person reicht die vereinbarten Unterlagen über den bestätigten Kanal ein und hält Zeitpunkt und Empfang fest. Eine Wertung allein belegt keine formale Abgabe.

```bash
P='<geprüfter Paketordner>'
D='<lokale Challenge-Daten>'
python -m research.official check "$P" --source "$D" || echo "ABWEICHUNG: Paket"
sha256sum "$P/proposal.json" "$P"/*-payload.npz || echo "ABWEICHUNG: Dateien"  # Ausgabe mit der lokalen Checkliste vergleichen
```

**Notfallweg nur mit harmonic.** Falls das Team umschwenkt, das separat geprüfte Paket mit eigener Streuung und eigenem Beleg verwenden.

## Lokale Paketprobe

Die folgende Tabelle beschreibt den Grundvergleich und #61. Die Prüfungen der weiteren Pakete stehen bei [regionweight](regionweight.md#lokale-probe-als-finalist), [regionprobe](regionprobe.md#laufzeit-und-lokale-prüfung) und [gmrfpair](gmrfpair.md#lokale-vorschau-für-die-originale).

Jeder Export umfasst alle 122 Bilder. Beim Rücklesen wurden Form, Schlüssel, endliche Float32-Werte, unveränderte Messungen, positive σ auf M, null außerhalb, Skalierung und Paketfolge geprüft. Die Paket-IDs bezeichnen Vorschauen mit einer über alle Folds geschätzten Streuung je Verfahren. Die vollständigen Prüfsummen und die Anteile pro echtem STEM-Abbruch stehen nur in der lokalen `CHECKLISTE.md`.

| Verfahren | Export Fold 0 (s) | ms/Bild | Prüfung (s) | Spitzen-RSS (MiB) | Vorschau-ID, Anfang |
|---|---:|---:|---:|---:|---|
| axes | 3,49 | 28,64 | 0,41 | 471,7 | — |
| harmonic | 5,30 | 43,47 | 0,67 | 501,4 | `b6408aa8cca8c0ad` |
| wavelet | 19,59 | 160,58 | 0,68 | 503,0 | — |
| fixedweight | 28,29 | 231,87 | 0,68 | 549,0 | `fce06cd01a07676a` |
| strongweight | 89,33 | 732,20 | 0,43 | 589,9 | `02f275ead1ee299c` |

Der Originalexport für strongweight nutzt den vorhandenen `constant`-Lauf. Das erneute Packen desselben Mittels mit `distance` für Fold 0 und für alle fünf Calibration-Folds dauerte 3,82 und 3,84 s. Gesamtzeit inklusive Prüfungen 97,55 s. Die anderen Kandidaten verwenden direkt `distance` im Standard-Export, axes `constant`. Parallele Rechnernutzung kann alle Zeiten verzerren.

## Lokal reproduzieren

**Tabelle aus vorhandenen Fallwerten.** Alle Quellen verwenden Manifest `a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615`. Die 3.660 sortierten Fall-IDs mit je einem abschließenden Zeilenumbruch haben SHA-256 `2cfd5b3a51930dcbab93ed0fc7c5111ddf8386996f7f9aa517d486805471dc9f`.

1. In den beiden `cases.json` aus #32 die Zeilen mit Endung `_distance` verwenden. `case_id` liefert die Verbindung zu Bild, Maske, Fold und `group_id`.
2. In [#76](regionweight.md#reproduktion) und [#93](regionprobe.md#laufzeit-und-lokale-prüfung) aus `case_scores.json` die Einträge `regionweight_distance` bzw. `regionprobe_distance` lesen. In [#87](gmrfpair.md#reproduktion) aus `scores/full-0.jsonl.gz` bis `full-4.jsonl.gz` pro Fall `scores.gmrfpair.distance` nehmen.
3. Identische Fallmengen prüfen. `nrmse`, `crps` und `coverage_90` wie oben mitteln. Für die Spannweite alle Fälle derselben Herkunftsgruppe gemeinsam aus beiden Verfahren entfernen. Die Bildgewichte in den betroffenen Zellen neu normieren und wieder alle 30 Zellen gleich gewichten. [`paired` aus #76](../research/regionweight_stats.py) berechnet die Spannweite. Für den positiven Tabellenabstand steht der einfachere Kandidat links und regionprobe rechts. [`wins`](../research/regionweight_stats.py) erwartet die umgekehrte Reihenfolge.

Der [ursprüngliche Katalog](../configs/finalists.json) ist durch die Paketprüfsummen gebunden. [Der Zusatzvergleich](../research/finalists_add.py) liest die unveränderte #61-Konfiguration von `d1302d3` und fügt sie separat hinzu. Er enthält nur strongweight und axes. Das gemeinsame `inventory.json` nennt alle Commits, Parameter, Checkpoints, Fälle, Laufzeiten pro Bild und Spitzen-RSS der Quellläufe. [Prüfwerte und Laufzeiten](finalists_tables.md#nachweis) stehen im Anhang.

<details>
<summary>Grundvergleich, Zusatzvergleich und Pakete aus den vorhandenen Läufen reproduzieren</summary>

Die Pfade sind Platzhalter. In einer isolierten Python-Umgebung mit [Offline-Abhängigkeiten](../requirements-eval.txt) und [Zusatzpaketen](../configs/finalists-requirements.txt) arbeiten. `R` ist ein neuer eigener Ordner. `W` enthält die [Checkpoints von #39](fixedweight.md#reproduktion) mit `model.pt` und `training.json`. Caches, Quellen und Modelle der vorhandenen Läufe nur lesen.

```bash
bash -e -o pipefail <<'REPRO'
D='<lokale Challenge-Daten>'
R='<eigener Laufordner>'
W='<Laufordner von #39>'
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
export NUMEXPR_NUM_THREADS=1 CUDA_VISIBLE_DEVICES=""
python -m pytest -q
mkdir -p "$R/fixedweight"
cp -R "$W/fixedweight/quick" "$W/fixedweight/full" "$R/fixedweight/"
LOCAL=(--root "$R" --source "$D")
python -m trustfill prepare "${LOCAL[@]}"
test "$(cat "$R/dataset/manifest.sha256")" = a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615
FULL=("$W/full-089437ade7a93e20" '<#15>/full-4a27ab215751148f' \
      '<harmonic>/full-b39ae599e4d11d88' '<#37>/full-93368b7091a348a9')
python -m research.finalists_calibration "${LOCAL[@]}" --runs "${FULL[@]}" \
  | tee "$R/selection.log"
C=$(tail -n 1 "$R/selection.log")
for MODE in quick standard; do
  python -m research.finalists "${LOCAL[@]}" --config "$MODE"
  python -m trustfill run "${LOCAL[@]}" --mode "$MODE" --workers 1 --no-plots \
    --config "$R/finalists-$MODE.json" | tee "$R/$MODE.log"
  S=$(sed -n 's/ a0640ec1[0-9a-f]*$//p' "$R/$MODE.log")
  python -m research.finalists "${LOCAL[@]}" --record "$S"
done
python -m research.finalists_report "${LOCAL[@]}" --standard "$S" --choice "$C" \
  --runs "${FULL[@]}"
for M in harmonic fixedweight axes wavelet; do
  CHECK=$(python -m research.finalists_export "$S" --method "$M" --choice "$C")
  if [ "$M" = harmonic ] || [ "$M" = fixedweight ]; then
    P=$(python -m research.finalists_preview pack "$CHECK" --method "$M" --choice "$C")
    python -m research.finalists_preview verify "$P"
  fi
done

A='<Laufordner von #61>'
Q61="$A/quick-1a75c1ff27a5e49d"
S61="$A/standard-b17925b40fdc9bf7"
F61="$A/full-58d8efdf085e8c1f"
python -m research.finalists_add strongweight --root "$R" --source "$D" --runs "$Q61" "$S61" "$F61"
python -m research.finalists_package strongweight --root "$R" --standard "$S61"
REPRO
```

`comparison/` enthält den Grundvergleich. `comparison-strongweight/` enthält die Ergänzung. `summary.json` enthält Kennzahlen, Tiefen und Pfade, `cases.json` die Einzelwerte, `paired.json` die gepaarten Differenzen und `rehearsal.json` die Paketordner. Der letzte Befehl bewahrt die 720 gewählten Standard-Vorhersagen auf. Die ursprünglichen 7.920 Vorhersagen bleiben erhalten. Bei einer Unterbrechung kann die gespeicherte Wahl beim Zusatzvergleich mit `--choice` übergeben werden. Vorhandene Ergebnisordner bleiben geschützt.

</details>

[Finalmix B, B4 und die zusätzliche Wavelet-Stufe](finalmix.md#reproduktion) sind in #69 separat dokumentiert. Die [Kalibrierstudie #29](spread.md) vertieft die Frage nach dem Abstand zum nächsten Messwert.
