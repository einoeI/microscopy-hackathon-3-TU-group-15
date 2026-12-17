# Finalisten vor der Teamentscheidung · #32

> [!IMPORTANT]
> **Bis 17:30 Uhr Wien am 17.12. klären, wie und durch wen die formale Abgabe erfolgt.**
> Abgabekanal ___ · Verantwortliche Person ___ · Gegenprüfung ___
>
> Die zuständige Person klärt auch, wie der Empfang bestätigt wird. Eine erfolgreiche Wertung allein belegt keine formale Abgabe.

## Wer gewinnt nach der vorgeschlagenen Regel?

**strongweight mit `distance` liegt nach der vorgeschlagenen Regel vorn.** Auf 3.660 lokalen Fällen erreicht es die kleinste NRMSE und den kleinsten CRPS. Gegenüber fixedweight sinken die Fehler um 2,15 % und 2,36 %, ohne STEM um 1,08 % und 0,89 %. Die Abstände zu allen drei einfacheren Kandidaten sind größer als die jeweiligen Spannweiten. **#69 steht noch aus.** Es gibt weder eine endgültige Wahl noch eine offizielle Wertung.

| Kandidat | Full NRMSE | CRPS | Abdeckung 90 % | NRMSE-Abstand zur Spitze | NRMSE-Spannweite |
|---|---:|---:|---:|---:|---:|
| **strongweight** | **0,056302** | **0,033620** | 88,53 % | — | — |
| fixedweight | 0,057541 | 0,034431 | 88,55 % | 0,001239 | 0,000224 |
| wavelet | 0,059252 | 0,035382 | 88,47 % | 0,002950 | 0,000198 |
| harmonic | 0,060021 | 0,035791 | 88,41 % | 0,003719 | 0,000236 |

Unter den vier Kandidaten führt strongweight bei [sechs von neun Kennzahlen](finalists_tables.md#neun-kennzahlen-im-vergleich). Beim Kalibrierfehler ist harmonic besser (0,1532 gegenüber 0,1573). Bei der Nähe zur 90-%-Abdeckung und der Korrelation zwischen Streuung und absolutem Fehler liegt fixedweight knapp vorn (88,55 % gegenüber 88,53 % und 0,1412 gegenüber 0,1388).

**Regel.** Erst Wiederholungen, dann Bilder über alle fünf Folds, dann die 30 Zellen gleich mitteln. Das Verfahren mit der kleinsten NRMSE mit jedem einfacheren Kandidaten vergleichen. Je eine von 94 Herkunftsgruppen weglassen und die gepaarte Differenz neu mitteln. Ist der Full-Abstand höchstens so groß wie die Spannweite (Maximum minus Minimum) oder wechselt das Vorzeichen, gewinnt die einfachere Lösung. Die Reihenfolge nach Aufwand ist harmonic, wavelet, fixedweight, strongweight. Bei gleicher Komplexität entscheiden kleinerer CRPS und anschließend Nähe zu 90 % Abdeckung. Die [Challenge](../challenge/Introduction.md#scoring) gewichtet die sechs Maskenarten je Datensatz gleich und nennt neun Kennzahlen. Ein Gesamtscore fehlt. Die Gleichgewichtung der fünf Datensätze und die Priorität der NRMSE sind Teamvorschläge.

**Risiken.** Bei 95 simulierten STEM-Scanabbrüchen erzielt harmonic eine kleinere NRMSE als strongweight (0,144423 gegenüber 0,145554). Bei einem von drei echten STEM-Abbrüchen dominiert Fourier mit rund 74 %, bei zwei bleibt es inaktiv. Die Zielwerte fehlen. Keine Sonderregel. Ab Zeile 33 erreicht das 90-%-Intervall über alle Kanäle lokal nur 84,35 % Abdeckung. Viele Vergleiche auf denselben Bildern begünstigen den jeweils besten Wert.

**Nächste Schritte.** [Finalmix B aus #69 prüfen](#finalmix-nach-der-übergabe), Einwände und Reviewbefunde klären, Auswahl samt Datensätzen festhalten, lokale Prüfsummen zu zweit abgleichen. Nur ein freigegebener Mensch übernimmt die offizielle Wertung in [#36](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/36). Bei technischen Problemen vor der ersten Wertung bleibt harmonic als einziger Notfallweg.

[Alle Folds und Teilmengen](finalists_tables.md) · [Gepaarte Differenzen](finalists_tables.md#gepaarter-vergleich-mit-fixedweight) · [Streuung und Cutoff](finalists_tables.md#kalibrierung) · [Rückfälle gegen axes](finalists_tables.md#rückfälle-und-sonderpfade) · [Checkliste](#checkliste-bis-19-uhr) · [Reproduktion](#lokal-reproduzieren)

## Wie stabil ist der Vorsprung?

- **Gegen fixedweight** sind beide Fehler in jedem Fold kleiner. Ohne STEM ist der Vorteil klein. Für die Folds 0+1 ohne STEM (1.200 Fälle) beträgt Δ NRMSE −0,000406, Δ CRPS −0,000244. Über 29 Auslassungen reicht die NRMSE-Differenz von −0,000480 bis −0,000278. Mit STEM (1.440 Fälle) liegt sie bei −0,001836 und reicht über 37 Auslassungen von −0,002017 bis −0,001601. Diese Spannen zeigen die Abhängigkeit von Einzelgruppen. Sie erlauben keine Aussage über statistische Signifikanz.
- **Einfachere Kontrollen** mit `constant` erreichen 0,066813 / 0,043166 bei axes und 0,062635 / 0,040655 bei reiner Glättung. Die [harte Auswahl in #61](strongweight.md) erklärt bereits 78,7 % des NRMSE-Gewinns gegenüber harmonic, Gleichgewichtung 27,8 %.
- **Grenzen.** Fold 0 ist Standard und für STEM untypisch. Nur 19 Kacheln aus zwei Frames, daher explorativ. Basisergebnisse auf Fold 0 und 1 waren bekannt. Folds 2–4 enthalten Bilder der Parameterwahl auf Train 0 und sind beschreibend. Weitere Abhängigkeiten bei AFM/PFM sind möglich. Auf den lokalen Zusatzlücken H normieren wir mit der Spannweite vor H. Für die echte Lücke M gilt die unbekannte Spannweite des vollständigen Bildes.

## Streuung und Endmodell

[Ursprünglicher Plan](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/32#issuecomment-7788807422) · [Erste 15 Entscheidungen](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/32#issuecomment-7789056289) · [Ergänzung für #61](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/32#issuecomment-7789743406) · [Weitere fünf Entscheidungen vor dem Vergleich](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/32#issuecomment-7789804732)

Für Validation k dient (k + 1) mod 5 als Calibration, die übrigen drei Folds als Train. Ausschließlich innerhalb von Calibration je eine ganze Herkunftsgruppe auslassen und den mittleren CRPS über die gestützten Zellen minimieren. KPFM hat je Fold nur ein Paar, daher innen 24 und außen 30 Zellen. Innerhalb von 0,1 % des Minimums gilt die Reihenfolge `constant`, `mask`, `distance`. **20 von 20 Entscheidungen fielen auf `distance`.** Alle Mittelwerte blieben bitgleich. Keine Nachwahl.

Der [Kalibrator](../trustfill/calibration.py) schätzt den relativen RMSE je Kanal, optional zusätzlich je Maskenart und Distanz zur nächsten Messung. Bei weniger als zwei Gruppen fällt er auf die gröbere Stufe zurück. Bei strongweight sinkt der Full-CRPS von 0,036240 auf 0,033620. `mask` erzielt den kleinsten Kalibrierfehler. Ab der 33. Abbruchzeile steigt die 90-%-Abdeckung auf denselben 484 Fällen von 67,45 % auf 84,35 %, der CRPS verschlechtert sich dort von 0,079504 auf 0,079999.

**Vorteil für das Endmodell.** [strongweight](../configs/strongweight.json) bestimmt seine Anteile je Bild mit zwei Prüfmasken allein aus sichtbaren Messungen. Es kombiniert harmonic, biharmonic, NLM und auf STEM gegebenenfalls Fourier. Die Annahmen räumlicher Glätte, ähnlicher Umgebungen und wiederkehrender Gitter können bei einseitigen Scanabbrüchen versagen. Das Verfahren braucht wie harmonic und wavelet keine trainierten Gewichte für die Abgabe. Die Mittelwertberechnung bleibt genau die geprüfte.

Für [fixedweight](fixedweight.md) schlagen wir das arithmetische Mittel der fünf eingefrorenen Gewichtsvektoren je Zelle vor. Fehlende Mitglieder zählen als null. Jedes Bild lag in drei Trainingsmengen. Für dieses Mittel fehlt deshalb eine unabhängige lokale Messung. Die Zahlen oben gelten für die jeweiligen Fold-Modelle.

**Gemeinsame Kalibrierung als Vorschlag.** Die Mehrheit der fünf inneren Entscheidungen legt die Art fest. Für jedes Verfahren die Fehler aller fünf Calibration-Folds zusammenführen, pro Bild genau einen gruppenfremden Vorhersagesatz, insgesamt 3.660 Fälle. σ in Originaleinheiten belassen, keine Division durch √5. Auch diese gemeinsame Streuung hat keine eigene unabhängige Wertung.

**Übertragung auf die Originale.** Bei der Abgabe ist nur M verdeckt, sodass eine größere sichtbare Spannweite bei festem relativem Fehler σ erhöht und die Intervalle tendenziell vorsichtiger macht ([Median je Maskenart 0 bis +1,06 %, Mittel über 610 Cutoffs +9,40 %](finalists_tables.md#sichtbare-spannweite)). Bei KPFM galt lokal wegen nur einer Kalibriergruppe je Fold eine konstante relative Kanalstreuung für alle 300 Fälle, während die strongweight-Vorschau `distance` aus fünf Gruppen ohne eigene unabhängige Messung nutzt.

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

17.12.2026, Wien. Zeiten sind Planwerte. Die [Frist laut Team](DEVELOPMENT.md#zeitbudget-und-meilensteine) ist der 18.12. um 05:59 Uhr. Die lokalen Challenge-Unterlagen nennen keine eigene Frist.

| Zeit | Dauer | Wer | Schritt |
|---|---:|---|---|
| Bis 15:00 | 10 min | ___ | Zwischenstand, offene Kandidaten und Einwände in #32 prüfen. |
| 15:00–16:30 | bis 90 min | ___ | Review, #69 B und rechtzeitige Übergaben mit vollständigem Full-Nachweis prüfen. |
| 16:30–17:00 | 30 min | ___ | Team entscheidet über Regel, Strukturfehler, Kandidaten, Kalibrierung und Datensätze. Stand in #32 festhalten. |
| 17:00–17:30 | 30 min | ___ | Abgabekanal und Zuständigkeiten festhalten. Commit, Modelle, Manifest, Kalibrierung und Paket-ID samt Prüfsummen abgleichen. |
| 17:30–18:00 | 30 min | ___ | Zweite Person prüft vollständige Bildlisten, Einheiten, Streuung, Methodentext und Freigabe. |
| 18:00–18:40 | 40 min Puffer | ___ | Nur durch Menschen in #36. Vor jedem Paar Protokoll prüfen, bei unklarem Empfang zuerst Status klären. |
| 18:40–19:00 | 20 min | ___ | Lokale und offizielle Zahlen trennen. Nur unter geprüften Ansätzen wählen. Formale Abgabe samt Empfang und Zeitpunkt dokumentieren. |

```bash
P='<geprüfter Vorschauordner>'
test "$(git rev-parse HEAD)" = '<geprüfter Commit>' || echo "ABWEICHUNG: Commit"
test -z "$(git status --short)" || echo "ABWEICHUNG: Arbeitskopie"
python -m research.finalists_preview verify "$P" || echo "ABWEICHUNG: Paket"
sha256sum "$P/proposal.json" "$P"/*-payload.npz || echo "ABWEICHUNG: Dateien"
```

**Notfallweg nur mit harmonic.** Vor der ersten Wertung auf das separat geprüfte harmonic-Paket mit eigener Streuung zurückgreifen und dessen Hashes abgleichen. Bei Bedarf mit der festgelegten Kalibrierwahl neu erzeugen (rund 13 s). Bei einer Abweichung keine Wertung starten.

```bash
PY='<Python der Prüfumgebung>'
S='<Standard-Lauf im eigenen Laufordner>'
C='<Entscheidungsdatei des Grundvergleichs>'
if CHECK=$("$PY" -m research.finalists_export "$S" --method harmonic --choice "$C") &&
   P=$("$PY" -m research.finalists_preview pack "$CHECK" --method harmonic --choice "$C") &&
   "$PY" -m research.finalists_preview verify "$P"; then
  sha256sum "$P"/*-full.npz "$P"/*-payload.npz
else
  echo "ABWEICHUNG: harmonic"
fi
```

Die Laufzeit im Exportprotokoll kann die Paket-ID ändern. Vor einer Freigabe die zehn Archive mit den hinterlegten Hashes vergleichen und die tatsächlich geprüfte ID festhalten.

## Lokale Paketprobe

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

### Finalmix nach der Übergabe

Nur für den vereinbarten Kandidaten B nach Bestätigung von Commit, drei nativen Laufordnern und [sechs Modellprüfsummen](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/69#issuecomment-7789201585). `R` enthält die beiden abgeschlossenen Vergleiche, `D` die lokalen Challenge-Daten. `Q69`, `S69` und `F69` liegen im selben Quellordner. `COMMIT69` muss lokal vorhanden sein.

```bash
bash research/finalists_finalmix.sh "$R" "$D" "$Q69" "$S69" "$F69" "$COMMIT69"
```

[Der Ablauf](../research/finalists_finalmix.sh) isoliert den Code, prüft Modell- und Trainingsnachweise, schreibt die Wahl aus Calibration vor dem äußeren Vergleich und ergänzt `comparison-finalmix/`. Die Paketprobe gilt nur für Fold 0. Die Endgewichte erfordern einen eigenen Beschluss. Geprüft sind bislang der Generator für B bei `a322ecc` und der Abbruch bei falscher Prüfsumme. Jans #11–13 und Philipps #43 und #49 bleiben vorgemerkt. Die Überschneidung mit #29 ist in #32 dokumentiert.
