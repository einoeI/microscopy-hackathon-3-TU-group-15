# Ein Selektor pro Bild im Vergleich mit Lookup · #35

[Konfiguration](../configs/selector.json) · [Adapter](../examples/selector.py) · [Verfahren](#wie-fällt-die-wahl-pro-bild) · [Rückfälle und Sonderpfade](selector_paths.md) · [Reproduktion](#reproduktion)

**Mit STEM liegt der Selektor bei NRMSE und normiertem Gauß-CRPS in jedem Fold knapp vor Lookup.** Über alle 3.660 Fälle sinkt die NRMSE um 0,000328 (0,54 %) und der CRPS um 0,000186 (0,48 %). Der Selektor braucht dafür rund 30 s mehr Inferenzzeit (+14,8 %).

**65,3 % des NRMSE-Gewinns gegenüber Lookup stammen aus STEM**, vor allem aus Lakes und Blobs. Die 19 Kacheln aus nur zwei Frames zählen als eigene Gruppen, weil die Zuordnung zu den Frames fehlt. Dadurch können Kacheln desselben Frames in Training und Test liegen.

**Ohne STEM** beträgt die Differenz zum Lookup über 3.090 Fälle −0,000142 NRMSE (−0,27 %) und −0,000111 CRPS (−0,33 %). In Fold 2 steigt die NRMSE um 0,000280. Die Tabelle zeigt die Differenzen Selektor minus Lookup für die 24 verbleibenden Kanal-Masken-Zellen. Negative Werte bedeuten geringere Fehler.

| Fold ohne STEM | Fälle | Δ NRMSE | Δ CRPS |
|---|---:|---:|---:|
| 0 | 600 | −0,000351 | −0,000215 |
| 1 | 600 | −0,000187 | −0,000121 |
| 2 | 630 | +0,000280 | −0,000042 |
| 3 | 600 | −0,000233 | −0,000117 |
| 4 | 660 | −0,000199 | −0,000065 |
| Full | 3.090 | −0,000142 | −0,000111 |

**Full mit allen fünf Kanälen** ist wegen der früheren Parameterwahl der Basismethoden nur beschreibend. Gegenüber `axes` sinken NRMSE und CRPS um 10,16 % und 11,12 %. Beide Kennzahlen verbessern sich in allen 30 Kanal-Masken-Zellen.

| Full | NRMSE | CRPS | SSIM | 90-%-Abdeckung | Inferenz in s |
| --- | ---: | ---: | ---: | ---: | ---: |
| Selektor | 0,060022 | 0,038364 | 0,67977 | 91,64 % | 234,23 |
| Lookup | 0,060350 | 0,038550 | 0,67809 | 91,56 % | 204,05 |
| Fest je Kanal | 0,060389 | 0,038447 | 0,67938 | 91,59 % | 328,05 |
| Fest über alle Kanäle | 0,062294 | 0,039975 | 0,67246 | 91,53 % | 453,07 |
| Glättung | 0,062635 | 0,040655 | 0,67050 | 91,38 % | 132,77 |
| `axes` | 0,066813 | 0,043166 | 0,65516 | 91,18 % | 12,09 |

## Wie belastbar ist der Vorsprung?

In allen folgenden Ergebnistabellen stehen die Fehlerpaare für **NRMSE / CRPS**, kleiner ist besser. Verglichen werden identische Fälle auf den zusätzlichen Zielpixeln H. Zuerst werden die Wiederholungen eines Bildes je Maskenart gemittelt, anschließend die Bilder je Zelle und zuletzt die Zellen gleich gewichtet. Die Zusammenfassung mehrerer Folds gewichtet damit jedes Bild innerhalb seiner Zelle gleich. Alle Verfahren nutzen dieselbe Kalibrierart `constant` mit eigener Streuung je Kanal und Rotation.

- **Lookup** wählt auf Train je Kanal und Maskenart. **Kanal** hält die Wahl für alle Masken des Kanals fest. **Fest** verwendet den auf Train besten Kandidaten mit vollständiger Abdeckung aller Kanäle. In allen fünf Rotationen ist das PatchMatch. **Glättung** ist die alleinige Glättung aus #18 mit 96 Schritten. Die [Kontrollen aus #37](lookup.md) sind eingefroren.
- Das **Orakel** kennt die tatsächliche NRMSE jedes Kandidaten auf H und wählt für jeden Fall das Minimum. Diese unerreichbare Grenze gilt für die harte Wahl eines der Kandidaten. Den zugehörigen CRPS berechnen wir mit einer eigenen Streuung nach derselben Orakelregel auf Calibration. Das ist keine Grenze für den CRPS. Das Orakel bleibt außerhalb der Ranglisten. Der Selektor schließt 19,5 % des Full-Abstands zwischen Lookup und Orakel bei der NRMSE.

| Fold | Fälle | Selektor | Lookup | Kanal | Fest | Glättung | `axes` | Orakel |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 720 | 0,062540 / 0,040602 | 0,062790 / 0,040766 | 0,062674 / 0,040655 | 0,065732 / 0,043145 | 0,066786 / 0,044577 | 0,071539 / 0,047561 | 0,061110 / 0,039746 |
| 1 | 720 | 0,060351 / 0,037810 | 0,061002 / 0,038100 | 0,061151 / 0,038127 | 0,062215 / 0,038848 | 0,062341 / 0,039236 | 0,066604 / 0,041742 | 0,059051 / 0,037180 |
| 2 | 720 | 0,056405 / 0,036148 | 0,056428 / 0,036289 | 0,056813 / 0,036269 | 0,058115 / 0,037338 | 0,058252 / 0,037716 | 0,062139 / 0,040065 | 0,054880 / 0,035481 |
| 3 | 720 | 0,064729 / 0,040191 | 0,065178 / 0,040447 | 0,064970 / 0,040112 | 0,067385 / 0,041834 | 0,067707 / 0,042462 | 0,072279 / 0,045182 | 0,063371 / 0,039482 |
| 4 | 780 | 0,057075 / 0,037532 | 0,057333 / 0,037614 | 0,057360 / 0,037554 | 0,058875 / 0,039066 | 0,058911 / 0,039587 | 0,062456 / 0,041630 | 0,055919 / 0,036923 |
| 0 und 1 | 1.440 | 0,061445 / 0,039206 | 0,061896 / 0,039433 | 0,061912 / 0,039391 | 0,063973 / 0,040996 | 0,064564 / 0,041907 | 0,069071 / 0,044652 | 0,060080 / 0,038463 |
| 2 bis 4 | 2.220 | 0,059186 / 0,037865 | 0,059436 / 0,038025 | 0,059475 / 0,037875 | 0,061259 / 0,039342 | 0,061416 / 0,039854 | 0,065381 / 0,042205 | 0,057846 / 0,037205 |
| Full | 3.660 | 0,060022 / 0,038364 | 0,060350 / 0,038550 | 0,060389 / 0,038447 | 0,062294 / 0,039975 | 0,062635 / 0,040655 | 0,066813 / 0,043166 | 0,058665 / 0,037668 |

**Fold 0** ist der Standard-Vergleich. Seine 24 Bilder und die 24 Bilder von **Fold 1** lagen außerhalb der Parameterwahl für Fourier, NLM und PatchMatch auf Train 0. Die [früheren Standard-Ergebnisse](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/blob/e26337583e80c5d28aceeedaf58c50d4cd3bd4dd/docs/lookup.md#wie-unabhängig-sind-die-prüfgruppen) beeinflussten jedoch die Kandidatenauswahl in #37. Fold 1 diente in Rotation 0 der Kalibrierung. Er ist die aussagekräftigste lokale Kontrolle. Die Lookup-Ergebnisse für alle fünf Folds waren schon vor der Festlegung für #35 bekannt. Es gibt damit auch für Fold 1 keinen unabhängigen Test der Verfahrenswahl. Die fünf vollständigen Beispielbilder blieben reserviert.

**Folds 2 bis 4** umfassen genau die 74 Bilder aus Train 0 der Basismethoden. Dort können die Basisparameter den Vergleich begünstigen. Die Trennung der Gruppen im neuen Selektortraining und in der Kalibrierung beseitigt diese frühere Überschneidung nicht. Für AFM und PFM sind über die bestätigten Gruppen hinaus weitere Abhängigkeiten möglich.

**Grenze des Kandidatenvergleichs.** Für dieselben 720 Standard-Fälle meldet Leonie mit [harmonischer Interpolation aus #16](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/58) eine NRMSE von 0,05957 gegenüber 0,062540 für den Selektor. Das Ergebnis aus PR #58 ist noch nicht unabhängig geprüft. Die harmonische Interpolation gehörte nicht zum eingefrorenen Kandidatensatz. Auch die feste Wahl und das Orakel beziehen sich nur auf diesen Satz.

### Gepaarte Unterschiede

Δ ist jeweils Selektor minus Vergleichsmethode, berechnet vor dem Runden. Negative Werte sprechen für den Selektor. Die beiden rechten Spalten zählen gegenüber Lookup die 30 Zellen in der Reihenfolge **besser / gleich / schlechter**. Die Zahl der Wechsel zählt einzelne Fälle.

| Fold | Andere Wahl als Lookup | Δ zu Lookup | Δ zur Kanalwahl | Zellen NRMSE | Zellen CRPS |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0 | 145 | −0,000250 / −0,000165 | −0,000134 / −0,000054 | 8 / 15 / 7 | 10 / 7 / 13 |
| 1 | 197 | −0,000651 / −0,000290 | −0,000800 / −0,000317 | 10 / 13 / 7 | 15 / 7 / 8 |
| 0 und 1 | 342 | −0,000451 / −0,000228 | −0,000467 / −0,000186 | 12 / 11 / 7 | 14 / 7 / 9 |
| 2 bis 4 | 536 | −0,000250 / −0,000160 | −0,000289 / −0,000010 | 15 / 9 / 6 | 17 / 6 / 7 |
| Full | 878 | −0,000328 / −0,000186 | −0,000367 / −0,000083 | 14 / 9 / 7 | 18 / 6 / 6 |

In 518 der 878 geänderten Fälle sinkt die NRMSE gegenüber Lookup, in 360 steigt sie. Die Fallzahl allein sagt wenig über die Größe des Effekts aus. Beispielsweise schätzt der Selektor bei Topographie, Lakes, `topography_0021`, Replikat 0 in Fold 1 für PatchMatch 0,069829 und für Glättung 0,069852. Er wählt PatchMatch. Auf H liegen die Fehler bei 0,120157 und 0,084630. Gegenüber der Kanalwahl ist in Fold 3 der mittlere CRPS leicht höher (0,040191 gegenüber 0,040112).

**Einfluss einzelner Gruppen.** Mit festen Vorhersagen entfällt jeweils eine vollständige `group_id` aus dem Vergleich. Alle 30 Zellen bleiben besetzt. Die Spannweiten beschreiben die Empfindlichkeit gegenüber einzelnen Gruppen. Sie sind keine Konfidenzintervalle. Die Folds haben überlappende Trainingsmengen, die fünf Maskenrealisierungen desselben Bildes sind abhängig.

| Vergleich | Auslassungen | Δ NRMSE von … bis | Δ CRPS von … bis |
|---|---:|---:|---:|
| Folds 0 und 1 gegen Lookup | 37 | −0,000502 bis −0,000198 | −0,000260 bis −0,000130 |
| Full gegen Lookup | 94 | −0,000368 bis −0,000228 | −0,000196 bis −0,000148 |
| Full gegen Kanal | 94 | −0,000418 bis −0,000260 | −0,000110 bis −0,000040 |

### Woher kommt der Gewinn?

Die Tabelle zeigt **1.000 × Δ NRMSE gegenüber Lookup** in Full. Im separaten Standard-Vergleich entfallen die größten Verbesserungen auf PFM-Amplitude mit Blobs (−0,003445) und fehlenden Pixeln (−0,003330) sowie auf AFM-Höhe mit Lakes (−0,002567). Am meisten verliert der Selektor in Standard bei PFM-Amplitude mit Lakes (+0,001514).

| Kanal | Scanlinien | Zufallslinien | Lakes | Blobs | Fehlende Pixel | Cutoff | Mittel |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| AFM-Höhe | −0,090 | −0,380 | −1,765 | +0,610 | +0,178 | 0,000 | −0,241 |
| PFM-Amplitude | +0,204 | +0,388 | −0,070 | −0,789 | −0,553 | −0,246 | −0,178 |
| Topographie | −0,491 | −0,023 | +0,080 | 0,000 | −0,122 | −0,345 | −0,150 |
| KPFM | 0,000 | 0,000 | 0,000 | 0,000 | 0,000 | 0,000 | 0,000 |
| STEM | +0,235 | +0,144 | −3,212 | −2,930 | −0,661 | 0,000 | −1,071 |

KPFM fällt wegen der nur drei Train-Gruppen durchgehend auf die Kanalwahl zurück. In Full sind das 300 Fälle mit Glättung. Die NRMSE beträgt dort 0,065661 gegenüber 0,068470 mit `axes`, der CRPS 0,038191 gegenüber 0,039870. Die [Pfadtabellen](selector_paths.md) weisen für jede Entscheidung, den Gitterdetektor, fehlende Merkmalsstütze und die Rückfallpixel der Kandidaten Häufigkeit und beide Fehlermaße gegen `axes` aus.

## Sonderfall STEM

**Cutoff.** In allen 95 Fällen wählen Selektor, Lookup und Kanalwahl Fourier. Ihre NRMSE ist identisch. Der CRPS kann durch die Kalibrierung auf allen sechs Masken des Kanals abweichen. Gegenüber dem festen PatchMatch erklärt diese eine Zelle 97,9 % des NRMSE-Gewinns in Standard und 45,6 % in Full. Der NRMSE-Vorsprung gegenüber Lookup entsteht vollständig außerhalb der Cutoff-Zelle von STEM.

**Beitrag von STEM.** Die sechs STEM-Zellen tragen mit einem Gewicht von 6/30 und einer mittleren NRMSE-Differenz von −0,001071 insgesamt 65,3 % zum Full-Vorsprung gegenüber Lookup bei. Ohne sie sinkt die NRMSE von 0,053241 auf 0,053099 (−0,27 %) und der CRPS von 0,033917 auf 0,033806 (−0,33 %). Dafür wurden dieselben Vorhersagen über die verbleibenden 24 Zellen neu gemittelt. Die Auslassungen dienen nur der Diagnose.

| Fold · Umfang | Fälle | Selektor | Lookup | Kanal | Fest | `axes` | Orakel |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 · STEM-Cutoff | 20 | 0,258746 / 0,168228 | 0,258746 / 0,168228 | 0,258746 / 0,168228 | 0,352497 / 0,240425 | 0,407477 / 0,301285 | 0,256470 / 0,166633 |
| 0 · übrige 29 Zellen | 700 | 0,055774 / 0,036201 | 0,056033 / 0,036371 | 0,055912 / 0,036256 | 0,055844 / 0,036342 | 0,059955 / 0,038812 | 0,054373 / 0,035371 |
| 0 · ohne STEM | 600 | 0,059378 / 0,037213 | 0,059729 / 0,037428 | 0,059583 / 0,037289 | 0,059516 / 0,037228 | 0,063318 / 0,039632 | 0,057986 / 0,036506 |
| 1 · STEM-Cutoff | 20 | 0,135520 / 0,080079 | 0,135520 / 0,080079 | 0,135520 / 0,080079 | 0,143471 / 0,084703 | 0,144370 / 0,086008 | 0,128731 / 0,076155 |
| 1 · übrige 29 Zellen | 700 | 0,057759 / 0,036352 | 0,058433 / 0,036652 | 0,058587 / 0,036680 | 0,059413 / 0,037266 | 0,063922 / 0,040216 | 0,056648 / 0,035836 |
| 1 · ohne STEM | 600 | 0,051351 / 0,033100 | 0,051538 / 0,033221 | 0,051724 / 0,033255 | 0,051753 / 0,033288 | 0,055309 / 0,035686 | 0,050282 / 0,032562 |
| Full · STEM-Cutoff | 95 | 0,162044 / 0,101955 | 0,162044 / 0,101905 | 0,162044 / 0,101999 | 0,193097 / 0,125129 | 0,208532 / 0,143403 | 0,158912 / 0,099945 |
| Full · übrige 29 Zellen | 3.565 | 0,056504 / 0,036171 | 0,056843 / 0,036365 | 0,056883 / 0,036255 | 0,057783 / 0,037039 | 0,061926 / 0,039709 | 0,055209 / 0,035520 |
| Full · ohne STEM | 3.090 | 0,053099 / 0,033806 | 0,053241 / 0,033917 | 0,053456 / 0,033889 | 0,053564 / 0,033975 | 0,056866 / 0,036178 | 0,051777 / 0,033168 |

### Wann lohnt sich der Wechsel von Fourier?

Der Detektor der eingefrorenen Fourier-Methode entscheidet pro maskierter Eingabe, ob ein Gitterfit möglich ist. Sonst verwendet Fourier seine eigene Mehrskalen-Glättung. Eine Kachel „ohne jeden Fit“ hat in keinem der 30 Fälle einen Gitterfit. Das ist eine nachträgliche Beschreibung der Detektorergebnisse. Der Selektor erhält nur die Merkmale der aktuellen Eingabe. Über die physische Struktur der Probe lässt sich aus einem fehlenden Fit allein wenig sagen.

- **Fold 0** enthält eine Kachel ohne jeden Fit. Dort bleibt der Selektor bei Fourier. Alle 25 Wechsel entfallen auf PatchMatch auf einer anderen Kachel mit teils erkanntem Gitter. Nur vier davon senken die NRMSE. Insgesamt liegt STEM in diesem Fold mit 0,075186 / 0,054156 knapp hinter Lookup mit 0,075035 / 0,054120.
- **Fold 1** enthält ebenfalls eine Kachel ohne jeden Fit, `stem_0011`. In 22 der 30 Fälle wechselt der Selektor, zwölfmal zu NLM und je fünfmal zu PatchMatch und Glättung. 17 Wechsel senken die NRMSE. Die übrigen drei Kacheln behalten durchgehend Fourier. Diese eine Kachel erklärt somit den gesamten STEM-Gewinn bei der NRMSE in Fold 1 gegenüber Lookup.
- **Full** umfasst fünf Kacheln ohne jeden Fit. In 68 von 150 Fällen auf vier Kacheln wählt der Selektor eine Alternative. 40 dieser 68 Entscheidungen senken die NRMSE gegenüber Fourier. Auf allen 231 Fällen ohne Fit gibt es 93 Wechsel. Nur 44 senken die NRMSE, einige davon deutlich. Bei erkanntem Gitter verschlechtern alle zehn Wechsel die NRMSE. Sie betreffen NLM bei Lakes auf zwei Kacheln in Fold 3.

„Wechsel“ zählt die Wahl eines anderen Kandidaten als Fourier. Die Spalte Fourier entspricht der festen STEM-Kanalwahl. In der Zeile mit 73 Fällen hätte auch Lookup Fourier gewählt. Die auf Wechsel eingeschränkten Zeilen messen das Ergebnis auf genau diesen Fällen. Sie überlappen sich und eignen sich nur zur Diagnose.

| Fold · Gitterdetektor | Kacheln | Fälle | Wechsel | Selektor | Fourier | Lookup | `axes` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 · mit Fit | 3 | 9 | 0 | 0,372602 / 0,276084 | 0,372602 / 0,276084 | 0,372602 / 0,276084 | 0,388095 / 0,289256 |
| 0 · ohne Fit | 4 | 111 | 25 | 0,066448 / 0,047237 | 0,066296 / 0,047202 | 0,066296 / 0,047202 | 0,115271 / 0,090825 |
| 0 · ohne Fit, Wechsel | 1 | 25 | 25 | 0,038405 / 0,031202 | 0,037679 / 0,031030 | 0,037679 / 0,031030 | 0,042911 / 0,034645 |
| 0 · Kacheln ohne jeden Fit | 1 | 30 | 0 | 0,063368 / 0,044393 | 0,063368 / 0,044393 | 0,063368 / 0,044393 | 0,105870 / 0,077906 |
| 1 · mit Fit | 3 | 90 | 0 | 0,106249 / 0,060354 | 0,106249 / 0,060354 | 0,106249 / 0,060354 | 0,123458 / 0,070190 |
| 1 · ohne Fit, zugleich Kachel ohne jeden Fit | 1 | 30 | 22 | 0,066664 / 0,045526 | 0,076694 / 0,049398 | 0,076694 / 0,049398 | 0,076758 / 0,053303 |
| 1 · ohne Fit, Wechsel | 1 | 22 | 22 | 0,042452 / 0,030677 | 0,054344 / 0,035361 | 0,054344 / 0,035361 | 0,049515 / 0,036251 |
| Full · mit Fit | 14 | 339 | 10 | 0,109086 / 0,066802 | 0,108475 / 0,066465 | 0,109865 / 0,067181 | 0,126242 / 0,077751 |
| Full · mit Fit, Wechsel | 2 | 10 | 10 | 0,103128 / 0,057897 | 0,082970 / 0,046603 | 0,102396 / 0,057577 | 0,112202 / 0,063069 |
| Full · ohne Fit | 8 | 231 | 93 | 0,066512 / 0,049467 | 0,068319 / 0,050123 | 0,067983 / 0,050095 | 0,095595 / 0,076276 |
| Full · ohne Fit, Wechsel | 5 | 93 | 93 | 0,040331 / 0,034042 | 0,043998 / 0,035354 | 0,043343 / 0,035326 | 0,045515 / 0,040078 |
| Full · ohne Fit, Wechsel gegenüber Fourier in Lookup | 5 | 73 | 73 | 0,041662 / 0,034564 | 0,046443 / 0,036285 | 0,046443 / 0,036325 | 0,047695 / 0,040732 |
| Full · Kacheln ohne jeden Fit | 5 | 150 | 68 | 0,066126 / 0,050116 | 0,069139 / 0,051192 | 0,068601 / 0,051152 | 0,086075 / 0,068501 |
| Full · davon Wechsel | 4 | 68 | 68 | 0,041061 / 0,035105 | 0,046031 / 0,036838 | 0,045183 / 0,036806 | 0,046506 / 0,042063 |

**STEM bleibt explorativ.** Die 19 Kacheln stammen aus zwei Frames (15 + 4). Die Einzelzuordnung fehlt. Die operative Gruppierung zählt jede Kachel separat. Damit lässt sich weder die Unabhängigkeit der Folds auf Frame-Ebene noch eine Generalisierung auf neue Frames nachweisen. Die Mindestzahl von vier Trainingsgruppen bezieht sich bei STEM auf Kacheln.

## Vergleich mit Selbstgewichtung aus #34

Für [die veröffentlichte Mischung aus #34](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/blob/62de871099084cd5b31c79723f03a674182aaa27/docs/selfweight.md) stimmen Manifest, Seed und SHA-256 der sortierten Fall-IDs exakt überein. Die `axes`-Werte stimmen auf sechs Nachkommastellen überein. Beide Vergleiche nutzen `constant`. Hier stehen die gemeldeten Mittelwerte aus #34. Einzelne Vorhersagen aus #34 gingen weder in die Anpassung noch in den Bericht ein.

| Umfang | Fälle | Selektor | Mischung #34 | Sekunden #35 / #34 | ID-Hash (Anfang) |
| --- | ---: | ---: | ---: | ---: | ---: |
| Alle · Fold 0 | 720 | 0,062540 / 0,040602 | 0,067294 / 0,044870 | 46,02 / 259,05 | `dc6e5098b5c0` |
| STEM · Fold 0 | 120 | 0,075186 / 0,054156 | 0,074601 / 0,053692 | 10,05 / 58,17 | `575930a9eaf1` |
| STEM · Fold 1 | 120 | 0,096352 / 0,056647 | 0,096367 / 0,056999 | 8,40 / 54,31 | `4f338eec8d78` |
| STEM · Full | 570 | 0,087712 / 0,056596 | 0,087536 / 0,056534 | 45,56 / 259,96 | `1fa7ba73dc81` |

Über alle Kanäle mischt #34 `axes` und NLM. Allein bei STEM-Cutoff erreicht diese Mischung in Standard 0,391433 / 0,283258. Für die übrigen 29 Zellen liegen die Ergebnisse näher zusammen, mit 0,056117 / 0,036650 für #34 und 0,055774 / 0,036201 für den Selektor. Einen Full-Vergleich für alle Kanäle enthält #34 nicht.

Der separate STEM-Versuch in #34 mischt Fourier und NLM. Er liegt in Full knapp vor dem Selektor, in Fold 1 knapp dahinter. Die unterschiedlichen Kandidaten und die andere Glättungskontrolle in #34 schränken den Vergleich ein. Daraus lässt sich kein genereller Vorteil einer Mischung oder einer harten Wahl ableiten.

## Wie fällt die Wahl pro Bild?

Die [Idee](../research/Vault/Pipelines.md) ist eine Verfahrenswahl pro Eingabe, wie sie [Xu et al.](https://arxiv.org/abs/1111.2249) für Solver beschreiben. Unser Ziel ist die NRMSE der Rekonstruktion auf H. Eine Regression liefert für jeden Kandidaten einen Fehlerwert. So bleibt der Abstand zwischen einem knappen und einem deutlichen Sieg im Trainingsziel erhalten. Pro Eingabe läuft anschließend genau ein Rekonstruktor. Er erhält den unveränderten Seed des Falls.

- Verfügbar sind in dieser Gleichstandsreihenfolge [Achseninterpolation](../trustfill/reference.py) (`7873e16`), [Glättung](patch.md) (`a744b2b`), [NLM](nlm.md) (`4628cd3`), [PatchMatch](patch.md) (`a744b2b`) und nur für STEM [Fourier](fourier.md) (`df84877`). Die [eingefrorenen Parameter](../configs/lookup_candidates.json) und die [Fourier-Konfiguration](../configs/fourier.json) stammen über #55 aus #50, #51 und #52.
- Der Kanal bestimmt die Regression und die verfügbaren Ausgaben. Die **22 Merkmale** enthalten sechs Maskenindikatoren, den sichtbaren Anteil, den Anteil ganz fehlender Zeilen und Spalten sowie Mittel und Maximum der euklidischen Lückentiefe mit `log1p`. Hinzu kommen sichtbare Standardabweichung und Interquartilsabstand relativ zur sichtbaren Spannweite, der standardisierte Abstand von Mittelwert und Median, je Richtung die quadratischen Mittel der Differenzen bei 1 und 4 Pixeln Abstand sowie ein robustes Rauschmaß aus zweiten Differenzen. Nur vollständig sichtbare Paare und Tripel zählen. Struktur kann auch das Rauschmaß erhöhen.
- Bei STEM liefern die letzten zwei Merkmale die Zahl akzeptierter Gitterfrequenzen und die stärkste normierte Projektion auf die zugehörigen Wellen. Der Detektor aus #9 arbeitet auf den sichtbaren Messungen. Ohne Gitterfit sind beide Werte null. Außerhalb von STEM sind sie ebenfalls null. Für die Maskengeometrie sieht der Selektor nur die Gesamtmaske M ∪ H. IDs von Bildern, Gruppen, Folds und Fällen, Replikatnummern, Seeds und Kalibrierwerte fehlen im Merkmalsvektor.
- **Bei weniger als vier Herkunftsgruppen** für einen Kanal und eine Maskenart verwendet der Selektor den besten festen Kandidaten dieses Kanals aus dem jeweiligen Trainingssatz. Fehlt auch die Kanalstütze, gilt `axes`. Die Regel greift bereits in jedem inneren Split. Die fünf Wiederholungen eines Bildes erhöhen die Zahl der Gruppen nicht.

### Auswahl und Trennung der Daten

[Vorab festgelegtes Protokoll](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/35#issuecomment-7782151017) · [Eingefrorene Checkpoints vor Quick](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/35#issuecomment-7782321634) · [Vertrag](EVALUATION.md)

1. Die [Eingangsprüfung](../research/selector_bank.py) baut den Index aus beiden Full-Läufen von [#37](lookup.md#vorhersagen-für-35) temporär im eigenen Laufordner neu auf. Sie prüft Manifest, Adapter und Parameter, Rollen, Fälle, Gruppen, Seeds, H, sichtbare Werte und Mittelwert-Hashes. Die NRMSE wird aus den gespeicherten Float32-Mittelwerten auf H nachgerechnet. Die zusätzlich vorhandene STEM-Referenz stimmt in allen 570 Fällen mit `axes` überein. Alle **15.210** gültigen Kandidatenvorhersagen stimmen mit dem Index überein. Die Kopie der Indexmetadaten hat SHA-256 `a685fd3b2e78a7cc076cab7355182b44a3f7709119705a918312c34a55b8e74e`.
2. Der [Trainingsleser](../research/lookup_oof.py) gibt je äußerem Fold k nur dessen drei Train-Partitionen frei. Die Basismethoden arbeiten einzeln auf dem maskierten Bild und haben keine trainierten Gewichte. Daher darf derselbe Mittelwert in anderen Rotationen verwendet werden. Die Streuung der ursprünglichen Rotation bleibt vom Fit ausgeschlossen. Für trainierte Basismodelle müsste man neue, je äußerem Fold getrennte OOF-Vorhersagen erzeugen.
3. Innen hält [PredefinedSplit](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.PredefinedSplit.html) je eine der drei gruppierten Partitionen zurück. Jede `group_id` liegt vollständig auf einer Seite. Für Fold 0 sind das 18, 19 und 20 zurückgehaltene Gruppen bei 39, 38 und 37 Fit-Gruppen. Die 2.220 Train-Fälle dieser Rotation erhalten je Variante genau eine innere OOF-Entscheidung. Die [verschachtelte Kreuzvalidierung](https://scikit-learn.org/stable/auto_examples/model_selection/plot_nested_cross_validation_iris.html) reduziert die [Verzerrung durch Auswahl auf denselben Fällen](https://jmlr.org/papers/v11/cawley10a.html).
4. [Ridge](https://scikit-learn.org/stable/modules/generated/sklearn.linear_model.Ridge.html) standardisiert nur am jeweiligen Fit. α ist die Zahl n der Fit-Fälle im Kanal mal 1, 0,1 oder 0,01. [Extra Trees](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.ExtraTreesRegressor.html) nutzt 96 Bäume, Tiefe höchstens 8, alle Merkmale und mindestens 30, 10 oder 3 Fälle pro Blatt. Der Seed ist 152026. Negative Schätzungen werden auf null begrenzt. Es gewinnt die kleinste vorhergesagte NRMSE. Für die **Variantenwahl** entscheidet die kleinste tatsächlich erzielte innere NRMSE der ausgewählten Rekonstruktionen über alle Kanäle gemeinsam. Bei Gleichstand gilt die obige Variantenreihenfolge.
5. Die Siegerkonfiguration wird je Kanal auf allen drei Train-Folds neu angepasst. Das Modell steht vor der Kalibrierung fest. Jede Methode erhält eine eigene konstante relative Kanalstreuung aus Fold (k+1) mod 5. Für KPFM gibt es jeweils nur eine Kalibriergruppe. Ausschließlich Fold k liefert die äußeren Vergleichswerte. Das Quick-Modell und alle fünf regulären Modelle standen vor der ersten Quick-Auswertung fest. Es gab keine weitere Anpassung.

Innere OOF-NRMSE je Variante. Die drei rechten Spalten unterscheiden sich durch die Mindestzahl der Fälle je Blatt. Fettdruck markiert das Minimum je Zeile. Quick verwendet nur die jeweils erste Maskenrealisierung im Training.

| Fold | Train-Fälle | Gruppen | Ridge n | Ridge 0,1 n | Ridge 0,01 n | Bäume 30 | Bäume 10 | Bäume 3 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| Quick | 444 | 57 | **0,059740** | 0,060147 | 0,060443 | 0,060076 | 0,059991 | 0,059862 |
| 0 | 2.220 | 57 | 0,059637 | 0,060179 | 0,060391 | 0,059559 | 0,059155 | **0,059111** |
| 1 | 2.220 | 58 | 0,061425 | 0,061816 | 0,062184 | 0,061104 | 0,061027 | **0,060959** |
| 2 | 2.220 | 57 | 0,062057 | 0,062050 | 0,062007 | 0,061504 | 0,060041 | **0,059924** |
| 3 | 2.160 | 55 | 0,061878 | 0,060717 | 0,060963 | 0,061504 | **0,059783** | 0,060264 |
| 4 | 2.160 | 55 | 0,061315 | 0,061267 | 0,061435 | 0,061207 | **0,060634** | 0,060700 |

## Läufe und Prüfnachweis

Alle drei Läufe verwenden den sauberen Quellstand [`4e1a451`](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/commit/4e1a451f3a071a1ca748dde7c36bb904a179cb0b) auf der vorläufigen Basis [`c232fe1` aus #55](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/55). Der Bericht und seine Tests folgten separat in `b9c3c45`. Der anschließend übernommene Stand `e263375` aus #55 ergänzt ausschließlich die [Hinweise zur früheren Verfahrenswahl](lookup.md#wie-unabhängig-sind-die-prüfgruppen). V3-Manifest `a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615`, Seed 152026. Quick prüft den Aufruf mit einem Bild je Kanal und einer Realisierung pro Maske. Standard entspricht Fold 0 mit fünf Realisierungen. Full führt alle fünf Rotationen aus.

| Lauf | Fälle | Bilder | Herkunftsgruppen | Selektor | `axes` | Inferenz in s · Selektor / `axes` |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Quick | 30 | 5 | 4 | 0,050894 / 0,034675 | 0,053956 / 0,035899 | 2,36 / 0,10 |
| Standard | 720 | 24 | 19 | 0,062540 / 0,040602 | 0,071539 / 0,047561 | 46,02 / 2,51 |
| Full | 3.660 | 122 | 94 | 0,060022 / 0,038364 | 0,066813 / 0,043166 | 234,23 / 12,09 |

| Laufname | SHA-256 der sortierten Fall-IDs mit je einem LF |
| --- | ---: |
| `quick-739643508591035b` | `0ca354ffdd83ba5145fc040dfb8d48bdf216834ea19b6cb6ded49cf6ec602261` |
| `standard-10a0d533cd513bdd` | `dc6e5098b5c0c4c7c49ae03f8f6a31af147a282cbaf52049b0a4679fa46808bf` |
| `full-f3478d0a729b7c4e` | `2cfd5b3a51930dcbab93ed0fc7c5111ddf8386996f7f9aa517d486805471dc9f` |

- In allen Läufen sind alle Paare vorhanden. Die Mittelwerte des Selektors stimmen für jeden Fall mit dem gewählten Kandidaten aus #37 überein. Die Kalibrierungen wurden aus den jeweiligen Calibration-Gruppen nachgerechnet. Für Standard und Full-Fold 0 stimmen alle 1.440 Vorhersagen von Selektor und `axes` in Mittelwert, Streuung, Metadaten, Kalibrierungs-ID und allen neun Metriken überein. Die Standard-Vorhersagen bleiben für Folgeauswertungen lokal erhalten.
- In Quick und Standard liegen die direkt ausgeführten Kontrollen aus #37 vor. Bei den festen Kontrollen in Full übernimmt der Bericht die Einzelvorhersagen der jeweiligen Rotation. Bei identischer Wahl über alle Masken des Kanals ist auch dessen `constant`-Streuung identisch. Der Abgleich in Standard umfasst alle neun Metriken. Die PSNR-Obergrenze beträgt 100 dB. Keine offizielle Serverauswertung.
- Inferenzzeiten summieren `inference_s` auf Validation einschließlich der bei Cache-Treffern gespeicherten Zeiten. Sie enthalten die Merkmale und das jeweils gewählte Verfahren. In Standard braucht Lookup 39,86 s, die Kanalwahl 45,01 s, PatchMatch 85,75 s und Glättung 26,11 s. In Full-Fold 1 sind es für den Selektor 47,93 s, Lookup 35,20 s und `axes` 2,29 s. Die parallele Arbeit an #34 und die verschiedenen Laufzeitpunkte können die Zeiten verzerren.
- Linux, Ryzen 7 5800X, ein CPU-Worker und ein Rechenthread, Python 3.14.4, NumPy 2.5.5, SciPy 1.18.1, scikit-learn 1.10.0. Prüfung des Index 30,26 s, alle Fits zusammen 58,36 s. Die CLI brauchte einschließlich Kalibrierung, `axes` und Standardbericht 9,72 s für Quick, 111,43 s für Standard und 533,82 s für Full. Dazu kamen 4,12 s, 25,76 s und 84,21 s für die gepaarten Vergleiche.
- Höchste gemessene Prozess-RSS 527,8 MiB im Full-Vergleich, 477,5 MiB im Full-Runner. Keine GPU. Die eigene Ablage belegt rund 7,8 GiB. [Tests](../tests/test_selector.py) für sichtbare Merkmale, Trennung der Gruppen, Rückfälle, Export, Runner, Orakel und Pfade. Insgesamt 195 Tests mit Trainingspaketen bestanden, ebenso Ruff und `pip check`.

## Reproduktion

Die [Offline-Umgebung](OFFLINE.md) wird um die [Pakete für das Training](../configs/selector-requirements.txt) ergänzt. [scikit-learn](https://scikit-learn.org/stable/about.html) unter BSD-Lizenz bietet beide Mehrzielregressionen und die vorhandene Fold-Zuordnung. Die Bibliothek wird nur für Fit und zugehörige Tests benötigt. Der Checkpoint enthält die normierten linearen Modelle oder die [Aufteilungen und Blätter](https://scikit-learn.org/stable/auto_examples/tree/plot_unveil_tree_structure.html) als JSON. Dadurch bleibt die Inferenz in der Umgebung von #37 und braucht [keine Pickle-Deserialisierung](https://scikit-learn.org/stable/model_persistence.html). Der Export wird beim Training gegen scikit-learn geprüft.

Bash ab Repository-Stamm. `BANK` zeigt auf die separat erzeugte [Ablage aus #37](lookup.md#reproduktion) mit beiden Full-Läufen der Einzelverfahren, OOF-Index, Lookup-Checkpoints und Lookup-Läufen aller drei Modi. Die Befehle greifen ausschließlich lesend auf diese Ablage zu. Die unten verwendeten Laufnamen gelten für den hier geprüften Stand. Bei einer neuen Erzeugung die drei Lookup-Namen aus den jeweiligen Aufrufen übernehmen. `OUT` ist ein eigener Ordner. Ein vorbereiteter lokaler Wheel-Ordner kann mit `PIP_NO_INDEX=1` und `PIP_FIND_LINKS` verwendet werden.

```bash
set -eo pipefail
export SOURCE="${SOURCE:-challenge/data}" OUT="${OUT:-runs/issue-35}"
export BANK="${BANK:-runs/issue-37}"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 CUDA_VISIBLE_DEVICES=""
python -m pip install -r requirements-eval.txt
python -m pip install --only-binary=:all: --no-deps --target "$OUT/deps" -r configs/selector-requirements.txt
PYTHONPATH="$OUT/deps" python -m pip check
PYTHONPATH="$OUT/deps" python -m pytest -q

python -m trustfill prepare --source "$SOURCE" --root "$OUT"
manifest=a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615
test "$(cat "$OUT/dataset/manifest.sha256")" = "$manifest"
python -m research.selector_bank --source "$SOURCE" --root "$OUT" --bank "$BANK"
PYTHONPATH="$OUT/deps" python -m research.selector_fit --source "$SOURCE" --root "$OUT" --bank "$BANK"

selector_run() {
  local mode="$1" lookup="$2" run
  shift 2
  python -m trustfill run --source "$SOURCE" --root "$OUT" --workers 1 --no-plots \
    --mode "$mode" --config "$OUT/selector/$mode.json" | tee "$OUT/$mode.log"
  run=$(sed -n "s/ $manifest\$//p" "$OUT/$mode.log")
  test -s "$run/results.json"
  python -m research.selector_report "$run" --source "$SOURCE" --lookup "$BANK/$lookup" "$@"
  if [[ "$mode" == standard ]]; then
    standard_run="$run"
  fi
}

selector_run quick quick-d38d2aa8ab295831
selector_run standard standard-8333199a02bf359f
selector_run full full-e644e48c5b747453 --standard "$standard_run"
```

Der [Fit](../research/selector_fit.py) schreibt `model.pt` neben `training.json` und `inner.json` nach `$OUT/selector/{quick,full}/<Fold>/`. Die Trainingsdateien belegen Gruppen, Bilder, Fall-Hashes, innere Splits, OOF-Entscheidungen und Suchergebnisse. Standard verwendet exakt den Checkpoint von Full-Fold 0. Die Inferenz lädt nur das Modell, berechnet ihre eigenen sichtbaren Merkmale und rekonstruiert das Bild neu. Die Vorhersagen bleiben lokal.

Der [Vergleich](../research/selector_report.py) erzeugt unter `<Lauf>/selector/` die Tabellen des zentralen Reporters in `paired/` und zusätzlich `comparison.json` mit Zeit, Fallzahl, gepaarten Differenzen, Teilmengen und Pfaden. Die Zahlenpaare bedeuten jeweils NRMSE und CRPS. `choices.json` dokumentiert je Fall die Entscheidungen einschließlich des Orakels, `oracle_calibration.json` dessen getrennte Streuung. Die Listen der Originaleingaben, Messwerte, Modelle und Vorhersagen gehören nicht ins Repository.
