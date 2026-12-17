# Lückengruppen ändern die Mischung kaum · #79

**Bei der freien Wahl auf Train gewinnt in allen fünf Folds das einfachere Regionenverfahren [#93](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/93). Wir empfehlen keinen Wechsel.** Eigene Gewichte je Lückengruppe senken die Full-NRMSE von 0,05550327 auf 0,05550140, relativ um 0,0034 %. Der CRPS mit `distance` sinkt von 0,03316228 auf 0,03316039. Die äußere Regel aus [#32](finalists.md) ist knapp erfüllt. Ohne STEM ergibt sich für die NRMSE **kein belastbarer Unterschied**.

**Woher kommt der Gewinn?** Gegenüber [#76](regionweight.md) sinkt die NRMSE um 0,00016105. Schon der Wechsel von zwei auf vier Prüfmasken bei unveränderter Tiefenaufteilung erklärt in dieser Reihenfolge 98,8 % des Gewinns, ohne STEM ebenfalls 98,8 %. Der Rest entfällt auf die Ortsgewichtung. Die Hypothese entstand aus früheren Vergleichen auf denselben Daten. Das Ergebnis ist explorativ.

[Issue #79](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/79) · [Plan vor Validation](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/79#issuecomment-7794612808) · [Eingefrorene Train-Wahl am 17.12.2026 um 05:18 Uhr Wien](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/79#issuecomment-7794919239) · [Alle Masken und Kontrollen](holeweight_tables.md#folds-und-masken) · [Rückfälle gegen axes](holeweight_tables.md#pfade-gegen-axes) · [Reproduktion](#reproduktion)

## Gleiche Fälle, getrennte Kalibrierung

Die Paare stehen für **NRMSE / CRPS mit constant**. Die letzte Spalte zeigt den CRPS von holeweight mit distance. Eine Gruppe je Bild entspricht Selbst L3 mit vier Prüfmasken aus #93. Bei der zweiten Kontrolle tauschen Gruppen desselben Bildes ihre Gewichte. Über die fünf Rotationen mitteln wir zuerst Wiederholungen je Bild, dann Bilder je Zelle und zuletzt alle belegten Zellen gleich. Full umfasst 30 Kombinationen aus Datensatz und Maskenart. Standard ist Fold 0.

| Auswahl | Fälle | holeweight | eine Gruppe (#93) | vertauscht | axes | CRPS distance #79 |
|---|---:|---:|---:|---:|---:|---:|
| Full | 3.660 | 0,055501 / 0,035822 | 0,055503 / 0,035824 | 0,055504 / 0,035824 | 0,066813 / 0,043166 | 0,033160 |
| Fold 0 | 720 | 0,055826 / 0,036568 | 0,055828 / 0,036569 | 0,055832 / 0,036571 | 0,071539 / 0,047561 | 0,033292 |
| Fold 1 | 720 | 0,056466 / 0,035862 | 0,056468 / 0,035864 | 0,056470 / 0,035865 | 0,066604 / 0,041742 | 0,032513 |
| Fold 2 | 720 | 0,053095 / 0,034797 | 0,053095 / 0,034798 | 0,053095 / 0,034797 | 0,062139 / 0,040065 | 0,032099 |
| Fold 3 | 720 | 0,059992 / 0,037933 | 0,059993 / 0,037935 | 0,059991 / 0,037932 | 0,072279 / 0,045182 | 0,035768 |
| Fold 4 | 780 | 0,053361 / 0,034646 | 0,053365 / 0,034649 | 0,053366 / 0,034649 | 0,062456 / 0,041630 | 0,032703 |
| ohne STEM | 3.090 | 0,048427 / 0,031635 | 0,048429 / 0,031637 | 0,048431 / 0,031637 | 0,056866 / 0,036178 | 0,028380 |
| ohne Cutoff | 3.050 | 0,043182 / 0,029304 | 0,043184 / 0,029306 | 0,043185 / 0,029306 | 0,052334 / 0,034753 | 0,026143 |
| STEM-Cutoff | 95 | 0,144023 / 0,087265 | 0,144023 / 0,087265 | 0,144023 / 0,087265 | 0,208532 / 0,143403 | 0,093316 |
| ≥2 Gruppen | 1.013 | 0,046020 / 0,030132 | 0,046026 / 0,030136 | 0,046024 / 0,030135 | 0,055520 / 0,035712 | 0,027567 |

## Was bringt der Ort?

**Full.** Die NRMSE-Differenz zu #93 reicht beim Weglassen je einer der 94 Herkunftsgruppen von −2,631 bis −1,116 Millionstel. Der Vorteil von 1,871 Millionsteln übersteigt die Spannweite von 1,515 knapp. In jedem einzelnen Fold liegt der Betrag innerhalb der jeweiligen Spannweite. In Fold 2 liegt #93 vorn. [Gepaarte Differenzen zu allen Referenzen](holeweight_tables.md#gruppenauslassungen)

**Ohne STEM.** Alle 75 Auslassungen bleiben günstig (−2,669 bis −0,776 Millionstel). Der Vorteil von 1,719 Millionsteln ist kleiner als die Spannweite von 1,893. In Fold 0 und 1 zusammen ohne STEM wechselt das Vorzeichen bei Gruppenauslassungen.

**Mehrere Lückengruppen.** Nur in 1.013 Fällen aus 20 Zellen können die Mittelwerte abweichen. Hier beträgt Δ NRMSE gegenüber #93 −5,168 Millionstel bei 3,297 Spannweite. Gegenüber vertauschten Gewichten beträgt der Vorteil in Full 3,015 Millionstel bei 1,776 Spannweite. Auf den Mehrgruppenfällen sind es 3,358 bei 4,634 Spannweite, also **kein belastbarer Unterschied**. Die beiden Mittelungen gewichten Zellen und Bilder unterschiedlich. Blobs erklären 53,8 % des Full-Vorteils gegenüber #93.

## Wann übernimmt das Bildgewicht?

[Train 0 mit bekannten Zielwerten](holeweight_tables.md#vorprüfung-mit-zwei-prüfmasken) zeigte nur 0,296 % zusätzlichen Spielraum. Daher geht je Fold nur die beste lokale Wahl mit Kontrollen nach außen. Von sechs Kombinationen je Aufteilung (Ort allein oder Ort und Tiefe) gewinnt jedes Mal **Ort und Tiefe mit ℓ = 48 px und λ₀ = 0,5**. Der [Adapter](../examples/holeweight.py) fasst fehlende Pixel mit einem Abstand unter acht Pixeln zusammen und begrenzt die Zahl räumlicher Gruppen auf acht. Aus vier zusätzlichen Prüfmasken auf sichtbaren Messungen berechnet er die Gewichte je Gruppe und Tiefe und zieht sie zur Bildmischung derselben Tiefe. [Verfahren und Auswahl](holeweight_tables.md#was-wird-lokal-geschätzt)

Bei mehreren Gruppen streut ein Kandidatenanteil zwischen Lücken derselben Tiefe im Mittel um **0,300 Prozentpunkte**. 3.614 von 17.299 belegten Kombinationen aus Gruppe und Tiefe (20,9 %) übernehmen den Bildanker, weil die Prüfmasken diese Tiefe nach #76 nicht stützen. Darin enthalten sind alle 762 Kombinationen mit weniger als 64 wirksamen Pixeln. [Häufigkeiten je Maskenart](holeweight_tables.md#streuung-der-gewichte-und-rückfälle)

| Pfad mit constant | Fälle | holeweight NRMSE / CRPS | axes auf denselben Fällen |
|---|---:|---:|---:|
| Eine Gruppe, nur Bildanker | 2.647 | 0,055719 / 0,035958 | 0,067184 / 0,043325 |
| Mehrere Gruppen, teils Bildanker | 644 | 0,037918 / 0,026459 | 0,046252 / 0,031211 |
| Mehrere Gruppen, alle Zeilen lokal | 369 | 0,050014 / 0,031795 | 0,059394 / 0,037511 |

Die Ein-Gruppen-Kontrolle reproduziert die Mittelwerte von #93 auf allen 3.660 Fällen bitgenau. Die lokale Wahl bleibt in allen 2.647 Fällen mit einer Gruppe identisch zum Anker, darunter alle 610 Scanabbrüche und 610 Einzelpixelmasken. Die separate Kalibrierung kann dabei den CRPS ändern.

## Technische Übergabe

Die äußeren Kriterien für die lokale Vorbereitung sind erfüllt. Schon der [Versuchsplan](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/79#issuecomment-7794612808) sah eine lokale Vorschau nur bei innerem Vorrang vor. Train wählte in allen Folds #93. **Die Paketprobe ist damit eine nachträgliche Abweichung vom Plan**, [entschieden nach dem Vergleich](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/79#issuecomment-7795289208). Die Entscheidung bleibt `eligible=false`. Der [separate Eintrag](../configs/holeweight-finalist.json) und die lokale Probe tragen `technical-preview-only`. Der gemeinsame Katalog bleibt unverändert.

**Lokale Probe `c145077200b702e4…`.** Alle 122 Originale wurden direkt mit vier Prüfmasken und dem gemeinsamen Fold-Modell berechnet. Die fünf vollständigen und fünf gepackten Archive sind für 1.655.409 fehlende Pixel rückgelesen und geprüft (262,25 s einschließlich Export, davon 259,83 s Inferenz). Von 58 Bildern mit mehreren Gruppen haben 57 geänderte Mittelwerte gegenüber #93. Bei einem Bild ergeben die lokalen Gewichte exakt den Bildanker. Alle 64 Bilder mit einer Gruppe bleiben bitgleich. Für die Streuung wurden die Calibration-Fehler der fünf Rotationen zusammengeführt, je Eingabe einmal. Diese gemeinsame Streuung hat keine eigene unabhängige Wertung. Die Zielwerte der ursprünglichen Lücken fehlen. Kein Aufruf des Bewertungsservers.

## Grenzen

**Suchraum.** Das Issue nannte höchstens sechs Varianten. Vor der Validation festgelegt waren zwölf, je sechs für Ort allein und für Ort mit Tiefe. In Fold 0 bis 3 sinkt der Train-Fehler mit stärkerer Bindung bis zum Rasterrand λ₀ = 0,5. Da n_eff weit über N₀ = 256 liegt, bleibt λ bei 0,50 bis 0,69 und hängt kaum von der Zahl der Prüfpixel ab.

**Explorativ.** Mindestens elf frühere Full-Vergleiche mit Ensembles nutzen dieselben Bilder (#35, #37, #39, #40, #61, #62, #69, #76, #77, #78, #87). Dazu kommen #34 und #38 auf Teilmengen sowie #93 parallel. Fold 0 ist die erste Rotation und bei STEM untypisch. Für die Basismethoden waren Fold 0 und 1 bekannt. Fold 2 bis 4 enthalten Bilder der Parameterwahl und bleiben beschreibend. Die 19 STEM-Kacheln stammen aus nur zwei Frames ohne belegte Einzelzuordnung. Weitere AFM/PFM-Abhängigkeiten sind möglich. Gruppenauslassungen zeigen Empfindlichkeit gegenüber einzelnen Herkunftsgruppen. Sie ersetzen keine unabhängige Stichprobe.

## Reproduktion

[Quick, Standard, Full und Zeiten](holeweight_tables.md#laufnachweis) · [Prüfung und Kalibrierung](holeweight_tables.md#prüfung-und-laufzeit). Alle 15 Kalibrierungsentscheidungen wählten `distance`. Die 720 Vorhersagen des Standards stimmen in jedem Verfahren mit Fold 0 überein. Full dauerte mit vorberechneten Eingaben 483,66 s. Andere Sitzungen liefen parallel.

Bash im Repository, Python 3.12+ in eigener Umgebung mit [Offline-Paketen](../requirements-eval.txt) und [Zusätzen](../configs/holeweight-requirements.txt). Torch ist nur für fremde CPU-Tests der Gesamtsuite nötig. `R` ist ein neues Ausgabeverzeichnis, `S` enthält die Challenge-Archive. Alle Eingaben bleiben lokal.

| Variable | Geprüfte Eingabe |
|---|---|
| `B` | Laufwurzel #69 mit #61 und den unkalibrierten Mittelwerten |
| `R76`, `R77`, `R78` | Laufwurzeln für [Regionen](regionweight.md), [Nähe](nearweight.md) und [Prüfstellen](nearprobe.md) einschließlich Train-Nachweisen und Prüfmasken |
| `R93` | Laufwurzel von #93 bei `438509b` mit `regionprobe/extra/index.json` und `regionprobe/train.json` |
| `F61`, `F76`, `F77`, `F78`, `F93` | Bisherige Full-Verzeichnisse mit den eingefrorenen Ergebnissen und Vergleichstabellen |
| `C32` | Vergleichsordner aus [#32](finalists.md) mit `cases.json` |

```bash
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export NUMEXPR_NUM_THREADS=1 BLIS_NUM_THREADS=1 CUDA_VISIBLE_DEVICES=""
args=(--root "$R" --source "$S")
python -m trustfill prepare "${args[@]}"
grep -Fx a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615 "$R/dataset/manifest.sha256"
oracle=(python -m research.holeweight_oracle "${args[@]}" --bank "$B" --parent "$R76/regionweight/probes")
"${oracle[@]}" --pilot
"${oracle[@]}"
fit=(python -m research.holeweight_fit "${args[@]}" --bank "$B" --region "$R76" --stage1 "$R77")
"${fit[@]}" --trial
"${fit[@]}" --stage2 "$R78" --extra "$R93/regionprobe/extra/index.json"
for action in holeweight holeweight_shuffled verify; do
  python -m research.holeweight_check "$action" "${args[@]}"
done
for mode in quick standard full; do
  python -m trustfill run "${args[@]}" --config "$R/holeweight/$mode.json" \
    --mode "$mode" --workers 3 --no-plots
done
```

`Q`, `T` und `F` sind die gemeldeten Verzeichnisse für Quick, Standard und Full. Der zweite Teil verwendet deren gespeicherte Vorhersagen. Die beiden Schritte in `holeweight_report` lassen sich auch mit `--shards 3` und je einem Aufruf für `--shard 0` bis `--shard 2` ausführen. Erst alle Kalibrierungen abschließen.

```bash
report=(python -m research.holeweight_report "${args[@]}" --full "$F")
"${report[@]}" calibrate
"${report[@]}" check --standard "$T" --bank "$B"
python -m research.holeweight_compare "${args[@]}" --quick "$Q" --standard "$T" --full "$F" \
  --region "$F76" --strong "$F61" --stage1 "$F77" --stage2 "$F78" --four "$F93" --finalists "$C32"
python -m pytest -q
```

`holeweight/full/<Fold>/training.json` liegt neben `model.pt`. Standard verwendet Fold 0. Die sechs separat gewählten Modelle einschließlich Quick haben dieselbe SHA-256 `7afc1666e4bd4d73a3db1307d44afe15e8c8a9b5e2e4b73a8a6ac15496ef6b6d`. Im Full-Verzeichnis enthält `holeweight_report/comparison.json` die Zusammenfassung, `case_scores.json` die gepaarten Einzelwerte. Die Standard-Vorhersagen bleiben in `T`, die zusätzlich kalibrierten Streuungen in `F/holeweight_report/standard`.

Für die technische Probe muss `$R/holeweight/finalist` ein neues Ziel sein. Sie schreibt einen lokalen Eintrag, die Kalibrierung, den Prüfnachweis und je Datensatz ein vollständiges sowie ein gepacktes Archiv. `receipt.json` nennt den Unterordner für die Prüfung.

```bash
python -m research.holeweight_finalist "${args[@]}" --quick "$Q" --standard "$T" --full "$F"
D="$R/holeweight/finalist"
P=$(python -c 'import json, sys; print(json.load(open(sys.argv[1]))["preview"])' "$D/receipt.json")
python -m research.finalists_preview verify "$D/$P"
```
