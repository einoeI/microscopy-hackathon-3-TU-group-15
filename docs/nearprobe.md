# Lochnähe 2 · Vier Zufallsmasken helfen, der Ring mit Rasterergänzung nicht

**Vier statt zwei zufällige Prüfmasken senken die NRMSE.** Das zeigt sich ohne Tiefengewichtung auf allen fünf überlappenden Trainingsmengen. In den beiden Außenfolds mit diesem direkten Vergleich sinkt die NRMSE um 0,000160 (Fold 1) und 0,000259 (Fold 2). In den übrigen drei Folds ändert sich gegenüber strongweight auch die Tiefengewichtung r. Der Full-Gewinn lässt sich daher nur zum Teil der Maskenzahl allein zuordnen.

**Gegenüber der gleich großen Zufallskontrolle erhöht der Ring die NRMSE** auf 3.660 Fällen um 0,000053, ohne STEM um 0,000051. Die Richtung ist in allen fünf Folds gleich. Für die Folds 0, 1, 2 und 4 einzeln gilt nach der Auslassungsregel dennoch **kein belastbarer Unterschied**. Die Kontrolle schlägt strongweight um 0,000145 bei einer Auslassungsspannweite von 0,000021. Ohne STEM bleiben 0,000119 Vorteil über 3.090 Fälle, auch bei jeder der 75 Gruppenauslassungen. Damit erfüllt nur die Kontrolle die [vorab festgelegte Einsatzregel](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/78#issuecomment-7793899442). Sie bleibt ein lokaler Vorschlag.

[Ergebnisse](#ergebnisse-auf-denselben-fällen) · [Geometrie](#wo-hilft-die-formtreue) · [Lokale Vorschau](#lokale-vorschau-für-32) · [Reproduktion](#reproduktion) · [Einzeltabellen](nearprobe_tables.md)

## Ergebnisse auf denselben Fällen

Je Feld NRMSE / CRPS bei constant. „Zufall“ ist die zugehörige Kontrolle nearprobe_random. Die Wahl 4+r enthält den Tiefenabgleich, 4 verzichtet darauf.

| Vergleich | Fälle | Wahl | Ring | Zufall | strongweight | axes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Full | 3.660 | je Fold | 0,056210 / 0,036164 | 0,056157 / 0,036134 | 0,056302 / 0,036240 | 0,066813 / 0,043166 |
| Ohne STEM | 3.090 | je Fold | 0,049264 / 0,032034 | 0,049213 / 0,032010 | 0,049331 / 0,032091 | 0,056866 / 0,036178 |
| Ohne Cutoff | 3.050 | je Fold | 0,043953 / 0,029667 | 0,043890 / 0,029631 | 0,043950 / 0,029684 | 0,052334 / 0,034753 |
| STEM-Cutoff | 95 | je Fold | 0,144047 / 0,087309 | 0,144047 / 0,087318 | 0,145554 / 0,088277 | 0,208532 / 0,143403 |
| Fold 0 | 720 | 4+r | 0,056637 / 0,036947 | 0,056542 / 0,036892 | 0,056679 / 0,037009 | 0,071539 / 0,047561 |
| Fold 1 | 720 | 4 | 0,057027 / 0,036205 | 0,056976 / 0,036178 | 0,057136 / 0,036305 | 0,066604 / 0,041742 |
| Fold 2 | 720 | 4 | 0,053917 / 0,035136 | 0,053900 / 0,035119 | 0,054160 / 0,035272 | 0,062139 / 0,040065 |
| Fold 3 | 720 | 4+r | 0,060670 / 0,038247 | 0,060590 / 0,038225 | 0,060712 / 0,038317 | 0,072279 / 0,045182 |
| Fold 4 | 780 | 4+r | 0,054031 / 0,034976 | 0,054006 / 0,034951 | 0,054072 / 0,035007 | 0,062456 / 0,041630 |

Gepaarte Full-Differenzen in Millionsteln. Negative Werte sprechen für die zuerst genannte Methode. Die Klammern zeigen die Spanne über 94 Gruppenauslassungen, ohne STEM über 75. S ist deren Breite. † bedeutet **kein belastbarer Unterschied** bei einem Betrag höchstens so groß wie S oder einem Vorzeichenwechsel. Das sind keine Konfidenzintervalle.

| Vergleich | Δ NRMSE [min … max] | S | Δ CRPS constant | Δ CRPS distance | Δ NRMSE ohne STEM |
| --- | ---: | ---: | ---: | ---: | ---: |
| Ring − Zufall | +52,8 [+40,5 … +61,0] | 20,5 | +29,7 | +33,6 | +51,3 [+35,9 … +61,4] |
| Zufall − strongweight | −144,8 [−151,3 … −129,9] | 21,3 | −105,9 | −87,0 | −118,7 [−126,8 … −100,1] |
| Ring − strongweight | −92,0 [−105,6 … −75,2] | 30,4 | −76,2 | −53,4 | −67,5 [−84,5 … −48,3] |
| Ring − nearweight | −77,7 [−90,5 … −58,5] | 32,0 | −68,0 | −48,6 | −64,4 [−79,9 … −46,2] |
| Zufall − nearweight | −130,6 [−135,4 … −113,8] | 21,6 | −97,7 | −82,2 | −115,7 [−121,7 … −98,0] |

[Vergleiche je Fold, Maskenart und Teilmenge](nearprobe_tables.md#gepaarte-vergleiche) · [Einzelverfahren und bisherige Mischungen](nearprobe_tables.md#einzelverfahren-und-bisherige-mischungen) · [Alle Pfade gegen axes](nearprobe_tables.md#rückfälle-und-sonderpfade)

## Woher kommt der Gewinn?

- **Maskenzahl.** In Fold 1 und 2 ist die einzige Änderung gegenüber strongweight die Zahl der Zufallsmasken. Die NRMSE-Differenz bleibt bei allen zulässigen Gruppenauslassungen negativ. Die Spannweiten betragen 0,000106 bzw. 0,000157. Für die weniger vorbelasteten Folds 0 und 1 zusammen, ohne STEM, liegt die Kontrolle um 0,000108 vorn. Hier ist r in Fold 0 aktiv.
- **Maskenart.** Cutoff erklärt 65,5 % des Full-Vorteils der Kontrolle gegen strongweight, davon entfallen 34,7 Prozentpunkte auf STEM-Cutoff. Der Beitrag einer Maskenart ist ihre Differenz geteilt durch sechs, der einer Zelle ihre Differenz geteilt durch 30. Ohne Cutoff bleiben −0,000060 NRMSE für Zufall. Beim Ring bleiben +0,000003 mit Spannweite 0,000028, also **kein belastbarer Unterschied** zu strongweight. Die Zufallskontrolle verschlechtert Einzelpixel leicht (+0,000004). Bei zufälligen Linien gibt es für sie keinen belastbaren Unterschied zu strongweight.
- **Platzierung.** Bei gleicher Zahl und Gewichtung erhöht der Ring die NRMSE auf Lakes um 0,000165, bei Blobs um 0,000137 und bei zufälligen Linien um 0,000015. In 714 der 1.830 Fälle mit aktiver Suche fällt jede Prüfmaske auf Zufall zurück, in 1.101 Fällen kommen Kopien und Zufall zum Einsatz. Nur 15 Fälle nutzen ausschließlich Kopien. Der Vergleich gilt daher für Kopien samt Rasterergänzung, [nicht für reine Formkopien](#grenzen). Für die drei übrigen Maskenarten sind die NRMSE-Werte identisch. Der CRPS kann auch dort leicht abweichen, weil die Streuung je Verfahren über mehrere Maskenarten geschätzt wird.
- **Einfachere Kontrollen.** Bei gleicher konstanter Kalibrierung erreichen harmonic 0,060021, Glättung allein 0,062635, gleiche Gewichte 0,058987 und harte Kandidatenwahl 0,057093 NRMSE. Die Messung spricht für die Mischung mit mehr Prüfstellen. Die direkte Berechnung kostet bei vier Masken auf der Pilotstichprobe fast doppelt so viel Zeit wie strongweight.

## Kalibrierung und Rückfälle

Die [eingefrorene Regel aus #32](finalists.md) vergleicht constant, mask und distance nur innerhalb des jeweiligen Calibration-Folds. Eine ganze Herkunftsgruppe bleibt pro Schritt draußen. Innerhalb von 0,1 % des kleinsten CRPS gewinnt die einfachere Stufe. Die innere Wahl hat 24 gestützte Zellen, da KPFM je Fold nur ein Paar besitzt. Alle zehn Entscheidungen fallen auf distance. Die Mittelwerte bleiben bitgleich.

| Verfahren | Full CRPS constant | Full CRPS distance | Ohne STEM mit distance | Abdeckung 90 % mit distance |
|---|---:|---:|---:|---:|
| Zufall | 0,036134 | 0,033533 | 0,028822 | 88,52 % |
| Ring | 0,036164 | 0,033566 | 0,028851 | 88,52 % |
| nearweight | 0,036232 | 0,033615 | 0,028893 | 88,53 % |
| strongweight | 0,036240 | 0,033620 | 0,028894 | 88,53 % |

Je Maskenart und Verfahren liegt n_eff in **0 von 610 Fällen** unter 64. Das Minimum beträgt 1.092,7. Die Streuung fällt bei allen 300 KPFM-Fällen auf den Kanal zurück, bei 25.767 Pixeln in 79 Fällen auf die Maskenart. [Häufigkeiten und gepaarte Fehler gegen axes](nearprobe_tables.md#rückfälle-und-sonderpfade) umfassen auch Lücken am Rand, Platzmangel und die Sonderpfade der aktiven Einzelverfahren.

## Wo hilft die Formtreue?

Auf Train 0 schlug keine der vier Ringvarianten ihre Zufallskontrolle und strongweight. Deshalb gingen nur die je Fold gewählte Ringvariante und die passende Kontrolle neu in den [Außenvergleich](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/78#issuecomment-7793653497). Fold 1 bevorzugte nach der 0,1-%-Regel strongweight vor dem Ring.

Der [Adapter](../examples/nearprobe_adapter.py) sieht nur B = M ∪ H und die noch sichtbaren Werte. Er sucht für jede Lücke eine Verschiebung von höchstens 48 px mit mindestens drei Messpixeln zwischen Kopie und Lücke. Ganze Kopien gehen vor Ausschnitten mit mindestens 80 % Deckung. Die übrige Fläche darf er aus dem gleich großen Zufallsvorschlag ergänzen. Wie bei strongweight bestimmen die Fehler auf diesen zusätzlichen Prüfstellen die Simplexgewichte für harmonic, biharmonic, NLM und bei STEM auch Fourier. Ridge bleibt 0,02. r gleicht allein die Verteilung der Tiefe zur nächsten Messung nach dem Verdecken ab.

Auf Train 0 lagen die medianen 90. Perzentile der Distanz zur nächsten Lücke bei Zufall je nach Maske zwischen 1,41 und 14,31 px. Alle fünf Aufteilungen aktivierten Kopien nur für Blobs, Lakes und zufällige Linien. Die Prüftiefen und einzelne Formmerkmale passen hier besser zu B, ohne die Rekonstruktion zu verbessern. Bei Scanlinien verbessert sich kein Merkmal belastbar. Einzelpixel und der einseitige Cutoff behalten ihre Zufallsplatzierung.

[Train-Auswahl und früher Stopp](nearprobe_tables.md#helfen-vier-prüfmasken) · [Platzierung und Ersatz](nearprobe_tables.md#was-wurde-verändert) · [Geometrie je Maskenart](nearprobe_tables.md#geometrie-auf-train-0)

## Lokale Vorschau für #32

Für #78 folgen auf die vier Verfahren [aus #32](finalists.md) (harmonic, wavelet, fixedweight, strongweight) die gleich große Zufallskontrolle und zuletzt der Ring mit zusätzlicher Platzierungssuche. Gegenüber jedem einfacheren Kandidaten muss der NRMSE-Vorsprung auf Full die Auslassungsspannweite übertreffen und auch nach jeder Auslassung bestehen bleiben. Gegen strongweight muss außerdem der Vorteil ohne STEM bei allen Auslassungen erhalten bleiben. Ein innerer Sieg von strongweight schließt das betreffende Verfahren aus.

Nur **nearprobe_random** erfüllt diese Bedingungen. Der [separate Eintrag](../configs/nearprobe-finalist.json) bindet das Verfahren und die sechs vor dem ersten Vergleich festgelegten Modelle. Die [lokale Vorschau](../research/nearprobe_finalist.py) nutzt die Prüfungen aus #32 und den [Paketaufbau aus #76](../research/regionweight_finalist.py). Für alle Originale gilt wie vorab festgelegt die Standard-Regel mit vier Zufallsmasken und r. Die Streuung nutzt alle fünf Calibration-Folds gemeinsam. Diese Kombination hat keine eigene unabhängige Messung. Die Full-Werte beziehen sich auf die je Fold getroffenen Entscheidungen.

Auf den 122 Originalen ist H leer. Der direkte Adapter nutzt in jedem Bild vier Prüfmasken. Kein Rückfall, kleinstes n_eff 4.213,6. Der lokale Export benötigte 153,35 s, davon 150,79 s reine Inferenz (1,236 s je Bild). Alle 1.655.409 fehlenden Pixel sind in der ursprünglichen Reihenfolge enthalten. Alle sichtbaren Werte blieben unverändert und die Streuung ist an jeder Lücke positiv. Die Archive wurden nach dem Packen erneut eingelesen und geprüft.

- Paket-ID `07a428b1c4121780491c3d43b387228ab6c571a2630061de20b55fc8158adec4`
- SHA-256 von `proposal.json` ist `d7f02305b9accb26ac05c56aa9c30a16f1ab584c23dbd278a11438d07594497d`

## Aufwand und Prüfungen

| Lauf | Fälle | Ring | Zufall | axes | Inferenz in s, Ring / Zufall / axes | Gesamt in s | Fallliste SHA-256, Präfix |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Quick | 30 | 0,046516 / 0,032198 | 0,046507 / 0,032253 | 0,053956 / 0,035899 | 1,66 / 1,25 / 0,11 | 12,66 | `0ca354ffdd83ba51` |
| Standard | 720 | 0,056637 / 0,036947 | 0,056542 / 0,036892 | 0,071539 / 0,047561 | 48,65 / 40,46 / 3,03 | 110,96 | `dc6e5098b5c0c4c7` |
| Full | 3.660 | 0,056210 / 0,036164 | 0,056157 / 0,036134 | 0,066813 / 0,043166 | 208,20 / 166,19 / 14,11 | 462,32 | `2cfd5b3a51930dcb` |

NRMSE / CRPS mit constant. Der Runner summiert die gespeicherten Inferenzzeiten auf Validation. Ring und Zufall lesen Einzelvorhersagen aus der Ablage, axes rechnet direkt. Auf Full entspricht das je Fall 56,89 / 45,41 / 3,85 ms. Die Gesamtzeit schließt die drei Verfahren, Calibration und Bericht ein. Parallele Sitzungen können die Zeiten verzerren.

**Direkte Berechnung** auf denselben 30 Train-Fällen, je einer pro Zelle. Ring 1,904 s, Zufall 1,888 s, [strongweight](strongweight.md) 0,967 s, [nearweight](nearweight.md) 1,205 s und axes 0,0034 s je Bild. Für #77 wurden dessen Pilotzeiten, für #61 und axes die gespeicherten Einzelzeiten zu diesen Fall-IDs verwendet. Das sind getrennte Messungen. Die beiden neuen Methoden stimmen in allen 60 Vergleichen direkt und mit Ablage in Float32-Mittel, Gewichten und Pfaden exakt überein.

**Vorbereitung.** Der Kostenpilot brauchte 33,87 s und maximal 592 MiB für 88 neue Prüfungen. Die 11.783 zusätzlichen Prüfungen einschließlich Pilot wurden je eindeutiger Eingabe einmal gespeichert. In die jeweiligen Full-Ergebnisse gehen aufsummiert rund 965 s äußere Einzelvorhersagen ein, dazu 7.312 s für innere Vorhersagen beim Ring bzw. 7.156 s bei Zufall. Beide Verfahren teilen sich einen Teil der Vorhersagen.

- Die unabhängige Nachrechnung bestätigt alle 40 Train-Mittelwerte und 1.076 gepaarten Differenzen samt Auslassungsbereichen. Für 14.640 vorbereitete Masken wurden Sichtbarkeit, Flächenlimit und der Puffer für Kopien geprüft. Sämtliche 720 Fälle je Verfahren auf Standard stimmen in Mittelwert, Streuung und Metriken mit Full-Fold 0 überein. Die PSNR-Obergrenze bleibt 100 dB.
- 626 Tests in der separaten CPU-Umgebung bestanden, davon 30 für #78. Die Auswertung lief mit Python 3.14.4, NumPy 2.5.5, Seed 152026 und dem Stand `6d3d5d1` auf #76 `10638fe` und #77 `8fc2363`. Der Paketaufbau verwendet zusätzlich #76 `a609c4b`. Weder die ergänzten Prüfungen noch der Paketaufbau verändern den Mittelwert.
- Höchstens vier Prozesse mit je einem Rechenthread. Die alle zwei Sekunden erfasste Summe des residenten Speichers erreichte 2,08 GiB, die Summe der vier Einzelspitzen höchstens 2,47 GiB. Keine GPU. Die lokalen Dateien belegen einschließlich Testumgebung und Vorschau rund 14,5 GiB.

## Grenzen

**Ring heißt hier Kopie mit Rasterergänzung.** Passende Kopien decken bei Lakes 55 %, bei Blobs 67 % und bei zufälligen Linien 5 % der Prüffläche ab. Den Rest füllt ein zeilenweise abgeschnittenes Stück des Zufallsvorschlags. Ob der Nachteil von den Kopien oder von dieser Ergänzung kommt, lässt sich nicht trennen. Reine Formkopien hatten in fast allen Bildern zu wenig Platz.

**Teilzeilen bei Scanlinien.** In 103 von 610 Fällen ergänzte der Ring nach dem pixelweisen Abstandsfilter nur Teile vorgeschlagener Zeilen. Alle fünf Rezepte schalteten den Ring für Scanlinien aus. Ob die Vorentscheidung zur Aktivierung bei ausschließlich ganzen Zeilen anders ausgefallen wäre, wurde nicht erneut geprüft.

**Explorativ.** Zu Beginn waren acht vollständige Ensemblevergleiche auf denselben Fällen bekannt, je einer aus [#35](selector.md), [#37](lookup.md), [#39](fixedweight.md), [#40](pixel.md), [#61](strongweight.md), [#62](cascade.md), [#69](finalmix.md) und [#77](nearweight.md). #76 lief parallel. [#34](selfweight.md) und [#38](equal.md) nutzten überlappende Teilmengen. Die vielen Varianten erhöhen das Risiko eines Zufallsgewinns.

Die Basisergebnisse in Fold 0 und 1 waren bekannt. Folds 2–4 enthalten Bilder der Parameterwahl der Basismethoden und sind nur beschreibend. Fold 0 ist untypisch für STEM. Die 19 Kacheln stammen aus nur zwei Frames ohne Einzelzuordnung. Eine Auslassung pro Herkunftsgruppe prüft daher keine Übertragung auf neue Frames. Weitere Abhängigkeiten bei AFM und PFM sind möglich. Auf den Zusatzlücken H sind Zielwerte bekannt, auf den ursprünglichen Lücken M fehlen sie. Alle Vergleiche sind lokal, ohne Aufruf des Bewertungsservers.

## Reproduktion

Vorausgesetzt sind Python 3.12+, [Offline-Umgebung](OFFLINE.md), die fertige Ablage aus [#77](nearweight.md#reproduktion) mit den dort referenzierten Lesequellen aus [#76](regionweight.md) und [#61](strongweight_oof.md). Für den Adapter genügen die Pakete aus `requirements-eval.txt`. Bei unbekannten Eingaben oder ohne den optionalen Parameter `memo` rechnet der [Adapter](../examples/nearprobe_adapter.py) direkt auf den sichtbaren Bildwerten. Beschädigte Einträge für bekannte Fälle führen zu einem Fehler. Zu jedem Modell gehört die benachbarte `training.json`. Ein Beispiel für einen neuen lokalen Lauf mit maximal vier Einzelthread-Prozessen folgt unten. Die Schleifen führen die vier Teile nacheinander aus. Im gemessenen Lauf liefen die Teile parallel, der Zusammenbau folgte jeweils erst nach Abschluss aller vier.

| Variable | Erwarteter Inhalt |
|---|---|
| `R`, `S` | Leeres eigenes Ausgabeverzeichnis und lokale Challenge-Daten |
| `N` | Laufordner von #77 mit `nearweight/memo.json`, dessen Quellen und den eingefrorenen Train-Verlusten |
| `F61`, `F77`, `F69` | Geprüfte Full-Verzeichnisse mit den bisherigen Ergebnissen und zugehörigen lokalen Vergleichstabellen |
| `C` | Eingefrorene Kalibrierwahl von #32 für genau dieses strongweight-Full |

```bash
set -eu
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export NUMEXPR_NUM_THREADS=1 BLIS_NUM_THREADS=1 CUDA_VISIBLE_DEVICES=""
args=(--root "$R" --source "$S")
python -m trustfill prepare "${args[@]}"
grep -Fx a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615 "$R/dataset/manifest.sha256"
geometry=(python -m research.nearprobe_geometry "${args[@]}")
checks=(python -m research.nearprobe_probes "${args[@]}" --parent "$N/nearweight/memo.json")
fit=(python -m research.nearprobe_fit "${args[@]}")

partition() {
  local i
  for i in 0 1 2 3; do
    "$@" --shard "$i" --shards 4
  done
  "$@" --merge --shards 4
}
"${geometry[@]}" pilot
partition "${geometry[@]}" train
"${checks[@]}" pilot
partition "${checks[@]}" train
partition "${fit[@]}" train
# Entscheidungen aus nearprobe/full/0 prüfen. Keine zusätzliche Full-Variante.
partition "${geometry[@]}" rest
partition "${checks[@]}" rest
partition "${fit[@]}" rest
python -m research.nearprobe_check "${args[@]}"
for mode in quick standard full; do
  workers=2
  if [[ "$mode" == quick ]]; then
    workers=1
  fi
  python -m trustfill run "${args[@]}" --mode "$mode" \
    --config "$R/nearprobe/$mode.json" --workers "$workers" --no-plots
done
```

`Q`, `T` und `F` sind die gemeldeten Laufverzeichnisse für Quick, Standard und Full. Der zweite Schritt nutzt die gespeicherten Mittelwerte. Für die Streuung werden nur die jeweiligen Calibration-Vorhersagen gelesen. Die Prüfung gleicht unter anderem alle 720 Standard-Mittel, Streuungen und Metriken mit Fold 0 ab.

```bash
report=(python -m research.nearprobe_report "${args[@]}" --full "$F")
"${report[@]}" calibrate
"${report[@]}" check --standard "$T"
"${report[@]}" combine --quick "$Q" --standard "$T" \
  --strong "$F61" --stage1 "$F77" --strong-choice "$C" --finalmix "$F69"
python -m pytest -q
```

Die lokalen Dateien `geometry.json`, `training.json` und `contrasts.json` unter `nearprobe/full/<Fold>` belegen Geometrie, Auswahl und beide Train-Fragen. Die zwei Spalten der Train-Kontraste sind NRMSE ohne und mit r. Im Full-Verzeichnis enthält `nearprobe_report/comparison.json` die Zusammenfassung samt Pfaden und Auslassungen, `case_scores.json` die gepaarten Fallwerte. Dort stehen die beiden Spalten für NRMSE und CRPS. Zusätzlich zu den Standard-Vorhersagen bleibt unter `nearprobe_report/standard` der Mittelwert mit beiden Streuungen für alle 720 Fälle je Verfahren lokal erhalten.

Für die zusätzlichen Tests von #76 und #40 in einer separaten CPU-Umgebung die [optionalen Testabhängigkeiten](../configs/nearprobe-requirements.txt) installieren. Ring und Zufall benötigen weder PyTorch noch eine GPU.

Die lokale Vorschau setzt das bestandene Einsatzkriterium voraus. Das Ziel `nearprobe/finalist` muss neu sein.

```bash
python -m research.nearprobe_finalist "${args[@]}" --quick "$Q" --standard "$T" --full "$F"
```

Dort enthalten `entry.json`, `native.json` und `calibration-*.json` den separaten Katalog, die Prüfungen der kleineren Läufe und die Kalibrierungswahl. Das Feld `preview` in `receipt.json` nennt den lokalen Unterordner mit `proposal.json` und je einem vollständigen sowie einem gepackten Archiv pro Datensatz. Alle Daten bleiben lokal.
