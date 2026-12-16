# Zwei gleichgewichtete Ensembles · #38

**STEM · alle fünf Folds.** Das 50:50-Mittel aus Fourier und NLM (`equal`) senkt in jedem Fold die NRMSE und den normierten Gauß-CRPS gegenüber `axes` und NLM. Über 19 Kacheln sinken die Fehler gegenüber `axes` um **14,88 %** und **15,89 %**. Gegenüber Fourier allein gewinnt `equal` bei beiden Kennzahlen nur in **Fold 1**. Dort hängt der kleine Vorteil an einer Kachel, auf der Fourier immer auf Glättung zurückfällt. Über alle Folds liegt Fourier bei beiden Fehlermaßen vorn und braucht rund 28 % der Inferenzzeit des Mittels. Gegenüber reiner Glättung gewinnt `equal` bei der NRMSE in den Folds 1–4 und verliert in Fold 0.

**Alle fünf Kanäle · nur Fold 0.** Das Mittel aus `axes` und NLM (`equal_axes`) senkt die NRMSE gegenüber `axes` um **5,05 %** und den CRPS um **4,53 %**. Bei gleicher konstanter Kalibrierung schlägt es auch NLM. Der kleinste CRPS in diesem Vergleich stammt von NLM mit Distanzkalibrierung. Dessen 90-%-Intervall deckt allerdings nur 85,65 % der Prüfwerte ab.

Die [ursprünglichen Paare](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/38#issuecomment-7779866417) und die [Erweiterung auf vier weitere STEM-Folds](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/38#issuecomment-7780460494) standen vor der jeweiligen Ensemble-Auswertung fest. Einzelresultate auf Validation waren vorher bekannt, beim Nachtrag auch die fünf Fourier-Ergebnisse. Beide Vergleiche sind explorativ. Die 120 STEM-Fälle von Fold 0 zählen auch zu den 720 Fällen des zweiten Vergleichs.

## STEM im Standard-Vergleich · alle Folds

Jede Kachel liegt genau einmal in Validation, mit sechs Masken und je fünf Realisierungen. Alle Methoden sehen dieselbe maskierte Eingabe in Originaleinheiten und denselben Seed. Bewertet werden dieselben Prüfwerte H. Pro Maske zählen die Kacheln gleich, anschließend die sechs Masken. Die Gesamtzeile fasst alle 19 Kacheln zusammen. Fold 2 trägt drei Kacheln bei, die anderen Folds je vier.

**NRMSE ↓** · Fourier umfasst den Gitterfit und alle Rückfälle. Für die letzte Spalte läuft die reine Mehrskalen-Gaußglättung des Adapters auf jeder Eingabe, auch bei erkanntem Gitter. Sie stimmt in allen 231 Rückfällen exakt mit Fourier überein.

| Fold | Gitter / Fälle | equal | axes | Fourier | NLM | Glättung |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | 9 / 120 | 0,084420 | 0,104425 | 0,075035 | 0,097656 | 0,071675 |
| 1 | 90 / 120 | 0,097109 | 0,111783 | 0,098860 | 0,098490 | 0,103174 |
| 2 | 60 / 90 | 0,095146 | 0,109702 | 0,094658 | 0,098855 | 0,099689 |
| 3 | 90 / 120 | 0,094680 | 0,110948 | 0,090972 | 0,102103 | 0,096852 |
| 4 | 90 / 120 | 0,083465 | 0,096924 | 0,082707 | 0,087699 | 0,089299 |
| Alle | 339 / 570 | 0,090744 | 0,106601 | 0,088119 | 0,096861 | 0,091740 |

**CRPS ↓ und Inferenzzeit** · Jede Methode erhält pro Fold eine eigene konstante relative Streuung (`constant`) auf den Calibration-Kacheln des nächsten Folds. Für Fold 4 ist das Fold 0. NLM bezeichnet hier `nlm_constant`. Für die Glättung wird nur die NRMSE ausgewertet. Die Zeiten summieren die gespeicherten Inferenzzeiten der Validation-Fälle, auch bei Cache-Treffern.

| Fold | equal | axes | Fourier | NLM | Inferenz in s · equal / axes / Fourier / NLM |
|---:|---:|---:|---:|---:|---:|
| 0 | 0,062347 | 0,079280 | 0,054120 | 0,073267 | 19,146 / 0,396 / 5,212 / 13,716 |
| 1 | 0,057190 | 0,065968 | 0,057615 | 0,058486 | 17,536 / 0,420 / 4,429 / 13,315 |
| 2 | 0,058073 | 0,067284 | 0,056873 | 0,061439 | 14,399 / 0,307 / 4,364 / 9,890 |
| 3 | 0,059210 | 0,070390 | 0,055828 | 0,064721 | 19,056 / 0,390 / 5,629 / 12,146 |
| 4 | 0,061828 | 0,071700 | 0,059000 | 0,067620 | 17,989 / 0,452 / 5,462 / 12,578 |
| Alle | 0,059817 | 0,071116 | 0,056677 | 0,065300 | 88,125 / 1,966 / 25,096 / 61,645 |

`equal` hat in 548 von 570 Paaren eine niedrigere NRMSE als `axes`, in 504 als NLM, in 506 als reine Glättung und in 237 als Fourier. **Scanabbrüche erklären den Rückstand gegenüber Fourier.** Auf diesen 95 Fällen beträgt die NRMSE 0,179128 gegenüber 0,162044. Bei den übrigen 475 Fällen liegt das Mittel knapp vorn (0,073067 gegenüber 0,073335). Der CRPS bleibt auch ohne Scanabbruch bei Fourier niedriger (0,047613 gegenüber 0,048294).

### Fold 1 als wichtigste zusätzliche Kontrolle

Keine seiner vier Kacheln war an der dokumentierten Parameterwahl beteiligt. Anders als in Fold 0 erkennt der Adapter häufig ein Gitter. Bei 90 Gitterfällen schlägt Fourier die reine Glättung 84-mal, `equal` 85-mal. Die Tabelle zeigt die NRMSE pro Kachel. Als Sieg zählt eine strikt niedrigere NRMSE im gepaarten Fall.

| Kachel | Gitter | equal | axes | Fourier | NLM | Glättung | Siege von equal über Fourier |
|---|---:|---:|---:|---:|---:|---:|---:|
| 0000 | 30 | 0,081820 | 0,093750 | 0,081920 | 0,084567 | 0,084998 | 16/30 |
| 0003 | 30 | 0,114850 | 0,133346 | 0,114211 | 0,117261 | 0,120541 | 9/30 |
| 0010 | 30 | 0,123341 | 0,143278 | 0,122616 | 0,125936 | 0,130462 | 2/30 |
| 0011 | 0 | 0,068425 | 0,076758 | 0,076694 | 0,066196 | 0,076694 | 26/30 |

Auf den drei Gitterkacheln zusammen ist Fourier bei NRMSE und CRPS knapp besser als `equal` (0,106249 und 0,060354 gegenüber 0,106671 und 0,060649). Auf `0011` glättet Fourier immer. Hier sinkt die NRMSE durch das Mittel von 0,076694 auf 0,068425, der CRPS von 0,049398 auf 0,046812. NLM allein erreicht hier sogar 0,066196 NRMSE. Der Beitrag dieser einen Kachel dreht beide Fold-Mittel zugunsten von `equal`, obwohl es Fourier nur in 53 von 120 Fällen bei der NRMSE und in 51 beim CRPS schlägt. Das belegt keinen allgemeinen Vorteil der Mischung bei erkanntem Gitter.

### Welche Kacheln gingen in die Parameterwahl ein?

Die Auswahlspalten beziehen sich auf die ursprünglichen Train-Versuche für die eingefrorenen Einzelmethoden. Die vierstelligen Nummern ergänzen jeweils `stem_`. Die Fold-Nummern beginnen bei null.

| Fold | Validation-Kacheln | Davon für Fourier | Davon für NLM | Calibration-Fold |
|---:|---|---|---|---:|
| 0 | 0004, 0008, 0012, 0017 | keine | keine | 1 |
| **1** | **0000, 0003, 0010, 0011** | **keine** | **keine** | 2 |
| 2 | 0001, 0015, 0018 | alle drei | alle drei | 3 |
| 3 | 0006, 0009, 0013, 0014 | alle vier | alle vier | 4 |
| 4 | 0002, 0005, 0007, 0016 | alle vier | alle vier | 0 |

- Die erhaltenen Auswahlskripte für [Fourier](fourier.md) verwenden den Standard-Train-Split von Fold 0. Dort liegen die elf Kacheln der Folds 2–4.
- Für [NLM](nlm.md) wurden die Auswahlskripte und sechs lokale Train-Tabellen mit den Rollen abgeglichen. Die ersten Vergleiche nutzten `0001, 0002, 0005, 0006`, ein weiterer zusätzlich `0007, 0009`. In beiden abschließenden Tabellen stehen alle elf Kacheln mit je sechs Masken in Replikat 0 (66 STEM-Fälle je Tabelle, bis zu 512 Zielpixel je Fall).
- **Folds 2–4 sind beschreibend.** Auch andere Replikate derselben Kacheln sind keine unabhängigen Tests. Beim Nachtrag für Fold 1 dienten die drei Kacheln von Fold 2 ausschließlich zur Streuungskalibrierung. Die vier Validation-Kacheln von Fold 1 waren schon Calibration für Fold 0. Eine frühere Sichtung lässt sich nicht ausschließen. Die 19 Kacheln stammen aus nur zwei Frames mit unbekannter Zuordnung.

## Standard im Detail · Fold 0 (Rotation 1)

Jede Zeile enthält die vollständige Fallzahl des jeweiligen Vergleichs. Pro Kanal und Maske werden erst die Wiederholungen je Bild und dann die Bilder gemittelt. Die Gruppen zählen gleich viel. `nlm_constant` verwendet dieselbe Kalibrierart wie die beiden Ensembles und `axes`. Die Zeile `nlm` zeigt denselben Mittelwert mit der Distanzkalibrierung aus #14. Die Zeit summiert die in den Validierungsvorhersagen gespeicherten Inferenzzeiten einschließlich Cache-Treffern.

| Vergleich | Methode | NRMSE ↓ | CRPS ↓ | SSIM ↑ | Abdeckung 90 % | Inferenz |
|---|---|---:|---:|---:|---:|---:|
| STEM · 120 | `axes` | 0,104425 | 0,079280 | 0,6523 | 88,78 % | 0,396 s |
| STEM · 120 | `fourier` | 0,075035 | 0,054120 | 0,6899 | 92,81 % | 5,212 s |
| STEM · 120 | `nlm_constant` | 0,097656 | 0,073267 | 0,6802 | 89,55 % | 13,716 s |
| STEM · 120 | `nlm` | 0,097656 | 0,068785 | 0,6802 | 90,22 % | 13,716 s |
| STEM · 120 | **`equal`** | 0,084420 | 0,062347 | 0,6896 | 89,99 % | 19,146 s |
| Alle · 720 | `axes` | 0,071539 | 0,047561 | 0,6519 | 89,62 % | 2,457 s |
| Alle · 720 | `nlm_constant` | 0,069539 | 0,045852 | 0,6613 | 89,96 % | 81,289 s |
| Alle · 720 | `nlm` | 0,069539 | 0,042413 | 0,6613 | 85,65 % | 81,289 s |
| Alle · 720 | **`equal_axes`** | 0,067928 | 0,045408 | 0,6682 | 89,86 % | 84,478 s |

### Woher kommt der STEM-Vorteil in Fold 0?

Die Zellen zeigen **NRMSE / CRPS** bei konstanter Kalibrierung. Je Maske wurden vier Kacheln mit fünf Realisierungen geprüft. Die letzte Zeile fasst die 100 Fälle der ersten fünf Zeilen zusammen.

| STEM · Maske | equal | axes | fourier | nlm_constant |
|---|---:|---:|---:|---:|
| scan_lines | 0,037279 / 0,030252 | 0,043206 / 0,034549 | 0,037443 / 0,030739 | 0,039126 / 0,031065 |
| random_lines | 0,036747 / 0,030413 | 0,053061 / 0,036421 | 0,036452 / 0,030838 | 0,038941 / 0,031131 |
| lakes | 0,043711 / 0,032547 | 0,045977 / 0,035979 | 0,045252 / 0,033405 | 0,044792 / 0,033200 |
| blobs | 0,036482 / 0,030427 | 0,039454 / 0,034027 | 0,037359 / 0,031101 | 0,036659 / 0,030827 |
| dropped_pixels | 0,034700 / 0,029886 | 0,037373 / 0,033420 | 0,034957 / 0,030412 | 0,035121 / 0,030344 |
| cutoff | 0,317598 / 0,220556 | 0,407477 / 0,301285 | 0,258746 / 0,168228 | 0,391296 / 0,283037 |
| ohne cutoff | 0,037784 / 0,030705 | 0,043814 / 0,034879 | 0,038293 / 0,031299 | 0,038928 / 0,031313 |

Der Scanabbruch macht 74,88 % der summierten NRMSE-Verbesserung und 79,46 % der CRPS-Verbesserung gegenüber `axes` aus. Dort setzt `axes` den Median der sichtbaren Messungen ein. Im Vergleich mit Fourier allein fällt das Mittel gerade bei dieser Maske zurück. Ohne Scanabbruch liegt `equal` im Mittel leicht vor beiden konstant kalibrierten Einzelverfahren. Die Regel blieb für alle Masken gleich.

`equal` senkt die NRMSE gegenüber `axes` in 117 von 120 Fällen. Den größten Rückschritt zeigt `stem/stem_0004/lakes/2` mit 0,051756 gegenüber 0,050556. Für SSIM haben 89 der 120 Fälle gültige Referenzfenster. Der STEM-Vergleich umfasst sechs der 30 Gruppen.

### Zweite Kontrolle auf allen Kanälen

`equal_axes` verbessert gegenüber `axes` die NRMSE in 28 von 30 Gruppen und den CRPS in allen 30. Bei fehlenden Scanlinien in AFM-Höhe und Topografie steigt die NRMSE. Bei `afm_height/afm_height_0011/scan_lines/1` steigt sie von 0,024841 auf 0,035036. Ohne Scanabbruch bleibt der mittlere NRMSE-Vorteil erhalten (0,046446 gegenüber 0,049659).

Gegenüber `nlm_constant` gewinnt `equal_axes` in 22 Gruppen bei der NRMSE und in 20 beim CRPS. Auf den 120 STEM-Fällen ist die NRMSE von NLM allein niedriger als bei `equal_axes` (0,097656 gegenüber 0,098777). Beide Kontrollen dienen als feste Vergleichswerte für #34.

## Welche Pfade tragen das Ergebnis?

Die [Pfadauswertung](../research/equal_report.py) prüft Manifest, Rollen, gespeicherte Fallpaare und Kalibrierungs-IDs. Sie rekonstruiert das Mittel aus den Einzelergebnissen und prüft auf exakte Gleichheit nach Float32-Konvertierung. Die [NLM-Pfadmaske](../research/nlm_paths.py) wird mit H geschnitten. Gleiche Zahlen allein belegen keinen Rückfall.

Die beiden Metrikspalten vergleichen **Ensemble / axes** auf denselben Fällen und denselben ausgewählten Pixeln. Je Pfad werden nur die vorhandenen Wiederholungen, Bilder und Gruppen gemittelt. Die Zeilen überlappen sich. Die Pixelzahlen beschreiben die Häufigkeit und sind keine Gewichte für das Gesamtergebnis.

### STEM · Fourier + NLM in Fold 0

In 111 von 120 Fällen greift die Mehrskalen-Gaußglättung, immer wegen schwacher Peaks. Alle neun Gitterfits betreffen Scanabbrüche. Auf 27,75 % der Prüfwerte fällt NLM auf `axes` zurück. Dann geht der Fourier-Wert weiterhin zur Hälfte ein. Die vier Kombinationen aus Fourier- und NLM-Pfad zerlegen alle 1.178.333 Prüfwerte.

| Pfad | Fälle | Pixel auf H | NRMSE | CRPS |
|---|---:|---:|---:|---:|
| Gitterfit | 9 | 168.653 | 0,377869 / 0,388095 | 0,281271 / 0,289256 |
| Gaußglättung | 111 | 1.009.680 | 0,083849 / 0,115271 | 0,062974 / 0,090825 |
| Gitterfit + Patch | 9 | 10.077 | 0,055164 / 0,199397 | 0,031527 / 0,126886 |
| Gitterfit + Rückfall | 9 | 158.576 | 0,387834 / 0,394030 | 0,293070 / 0,296057 |
| Glättung + Patch | 110 | 841.282 | 0,040167 / 0,107965 | 0,031245 / 0,083228 |
| Glättung + Rückfall | 65 | 168.398 | 0,093054 / 0,124562 | 0,068817 / 0,094439 |
| Nur Patches im Fall | 46 | 316.851 | 0,035497 / 0,042255 | 0,030136 / 0,034414 |
| Gemischter Fall | 73 | 854.826 | 0,085115 / 0,106290 | 0,062623 / 0,079428 |
| Nur Rückfall im Fall | 1 | 6.656 | 0,376013 / 0,511762 | 0,299754 / 0,431390 |
| Patchpixel | 119 | 851.359 | 0,039748 / 0,086739 | 0,030809 / 0,064405 |
| ↳ Scanabbruch | 19 | 21.708 | 0,053240 / 0,304748 | 0,032443 / 0,213073 |
| ↳ übrige Masken | 100 | 829.651 | 0,037050 / 0,043138 | 0,030482 / 0,034671 |
| Rückfallpixel | 74 | 326.974 | 0,093189 / 0,113912 | 0,067460 / 0,083050 |
| ↳ beide Achsen | 30 | 14.509 | 0,042168 / 0,044660 | 0,032930 / 0,036378 |
| ↳ eine Achse | 24 | 48.828 | 0,040332 / 0,044782 | 0,031355 / 0,035314 |
| ↳ ohne Achse, Median | 4 | 57 | 0,197786 / 0,381672 | 0,142643 / 0,309874 |
| ↳ Scanabbruch, Median | 20 | 263.580 | 0,333102 / 0,412770 | 0,238325 / 0,307010 |

### STEM · Fourier + NLM in Fold 1–4

In den vier zusätzlichen Folds findet Fourier 330 Gitter in 450 Fällen. Über alle fünf Folds glättet Fourier bei 195 Fällen wegen schwacher Peaks und bei 36 wegen kollinearer Frequenzen. NLM fällt auf 1.538.439 von 6.089.937 Prüfwerten (25,26 %) auf `axes` zurück. In 244 Fällen tragen nur Patches, in 324 Fällen beide NLM-Pfade und in zwei Fällen nur die Achsenreferenz. Die Gewichte bleiben immer gleich.

<details>
<summary>Gepaarte Pfadergebnisse je zusätzlichem Fold für equal und axes</summary>

Die erste Zahl jedes Metrikpaars gehört zu `equal`, die zweite zu `axes`. In Fold 3 und 4 gehen alle Glättungen auf schwache Peaks zurück. Pfade ohne Prüfwerte entfallen. Ein einzelner Prüfwert wie beim Median ohne Achse in Fold 3 erlaubt keine belastbare Aussage.

| Fold | Pfad | Fälle | Pixel auf H | NRMSE | CRPS |
|---:|---|---:|---:|---:|---:|
| 1 | Gitterfit | 90 | 898.151 | 0,106671 / 0,123458 | 0,060649 / 0,070190 |
| 1 | Gaußglättung | 30 | 291.361 | 0,068425 / 0,076758 | 0,046812 / 0,053303 |
| 1 | ↳ Schwache Peaks | 9 | 88.944 | 0,089105 / 0,092262 | 0,059754 / 0,061314 |
| 1 | ↳ Kollinear | 21 | 202.417 | 0,054364 / 0,071512 | 0,037222 / 0,049987 |
| 1 | Gitterfit + Patch | 89 | 668.814 | 0,103582 / 0,121656 | 0,058953 / 0,069266 |
| 1 | Gitterfit + Rückfall | 50 | 229.337 | 0,075683 / 0,088490 | 0,047497 / 0,054924 |
| 1 | Glättung + Patch | 30 | 219.718 | 0,039941 / 0,073016 | 0,029988 / 0,051428 |
| 1 | Glättung + Rückfall | 15 | 71.643 | 0,111577 / 0,115016 | 0,073020 / 0,076375 |
| 1 | Nur Patches im Fall | 55 | 399.321 | 0,093773 / 0,111472 | 0,054720 / 0,065057 |
| 1 | Gemischter Fall | 64 | 786.095 | 0,091329 / 0,104548 | 0,053244 / 0,061162 |
| 1 | Nur Rückfall im Fall | 1 | 4.096 | 0,127675 / 0,130755 | 0,071730 / 0,072793 |
| 1 | Patchpixel | 119 | 888.532 | 0,087672 / 0,109496 | 0,051712 / 0,064807 |
| 1 | ↳ Scanabbruch | 19 | 19.553 | 0,087277 / 0,133526 | 0,051901 / 0,080642 |
| 1 | ↳ Übrige Masken | 100 | 868.979 | 0,087751 / 0,104690 | 0,051674 / 0,061640 |
| 1 | Rückfallpixel | 65 | 300.980 | 0,075833 / 0,087334 | 0,048694 / 0,055544 |
| 1 | ↳ Beide Achsen | 25 | 17.132 | 0,050096 / 0,058714 | 0,036739 / 0,042472 |
| 1 | ↳ Eine Achse | 20 | 16.256 | 0,080607 / 0,098609 | 0,048107 / 0,058941 |
| 1 | ↳ Scanabbruch, Median | 20 | 267.592 | 0,139347 / 0,144747 | 0,083165 / 0,086213 |
| 2 | Gitterfit | 60 | 606.031 | 0,108288 / 0,126076 | 0,062254 / 0,072639 |
| 2 | Gaußglättung | 30 | 379.488 | 0,068863 / 0,076953 | 0,049711 / 0,056575 |
| 2 | ↳ Schwache Peaks | 15 | 217.864 | 0,069824 / 0,077312 | 0,050068 / 0,056808 |
| 2 | ↳ Kollinear | 15 | 161.624 | 0,042155 / 0,046870 | 0,037909 / 0,043843 |
| 2 | Gitterfit + Patch | 60 | 456.310 | 0,107549 / 0,125892 | 0,061891 / 0,072548 |
| 2 | Gitterfit + Rückfall | 41 | 149.721 | 0,107957 / 0,128143 | 0,064809 / 0,076192 |
| 2 | Glättung + Patch | 30 | 283.156 | 0,045432 / 0,074899 | 0,038854 / 0,056611 |
| 2 | Glättung + Rückfall | 15 | 96.332 | 0,106281 / 0,114651 | 0,066976 / 0,072571 |
| 2 | Nur Patches im Fall | 34 | 294.441 | 0,084109 / 0,099311 | 0,053218 / 0,062957 |
| 2 | Gemischter Fall | 56 | 691.078 | 0,106567 / 0,123467 | 0,062247 / 0,072301 |
| 2 | Patchpixel | 90 | 739.466 | 0,086844 / 0,108894 | 0,054212 / 0,067235 |
| 2 | ↳ Scanabbruch | 15 | 16.268 | 0,092636 / 0,148117 | 0,056342 / 0,085148 |
| 2 | ↳ Übrige Masken | 75 | 723.198 | 0,085685 / 0,101050 | 0,053786 / 0,063653 |
| 2 | Rückfallpixel | 56 | 246.053 | 0,106618 / 0,125485 | 0,065075 / 0,075768 |
| 2 | ↳ Beide Achsen | 27 | 10.293 | 0,101614 / 0,122926 | 0,063402 / 0,075265 |
| 2 | ↳ Eine Achse | 14 | 14.243 | 0,094187 / 0,112008 | 0,057947 / 0,069178 |
| 2 | ↳ Scanabbruch, Median | 15 | 221.517 | 0,139063 / 0,149198 | 0,078894 / 0,084371 |
| 3 | Gitterfit | 90 | 986.050 | 0,095747 / 0,110835 | 0,054476 / 0,062981 |
| 3 | Gaußglättung | 30 | 402.685 | 0,091478 / 0,111290 | 0,073412 / 0,092619 |
| 3 | Gitterfit + Patch | 90 | 739.548 | 0,092019 / 0,110173 | 0,052302 / 0,062658 |
| 3 | Gitterfit + Rückfall | 58 | 246.502 | 0,088792 / 0,100409 | 0,054666 / 0,061442 |
| 3 | Glättung + Patch | 30 | 302.120 | 0,028467 / 0,071657 | 0,024029 / 0,058751 |
| 3 | Glättung + Rückfall | 15 | 100.565 | 0,168853 / 0,197389 | 0,135028 / 0,163668 |
| 3 | Nur Patches im Fall | 47 | 394.875 | 0,072830 / 0,085181 | 0,043844 / 0,050897 |
| 3 | Gemischter Fall | 73 | 993.860 | 0,096991 / 0,113559 | 0,059196 / 0,070541 |
| 3 | Patchpixel | 120 | 1.041.668 | 0,076131 / 0,100544 | 0,045234 / 0,061681 |
| 3 | ↳ Scanabbruch | 20 | 23.525 | 0,085605 / 0,161415 | 0,049288 / 0,106348 |
| 3 | ↳ Übrige Masken | 100 | 1.018.143 | 0,074236 / 0,088370 | 0,044423 / 0,052748 |
| 3 | Rückfallpixel | 73 | 347.067 | 0,096678 / 0,109944 | 0,063940 / 0,073226 |
| 3 | ↳ Beide Achsen | 29 | 14.394 | 0,067152 / 0,074798 | 0,042362 / 0,047952 |
| 3 | ↳ Eine Achse | 24 | 20.555 | 0,089980 / 0,106292 | 0,058705 / 0,067680 |
| 3 | ↳ Ohne Achse, Median | 1 | 1 | 0,117350 / 0,167845 | 0,075227 / 0,114485 |
| 3 | ↳ Scanabbruch, Median | 20 | 312.117 | 0,198460 / 0,222072 | 0,139000 / 0,159791 |
| 4 | Gitterfit | 90 | 973.962 | 0,093265 / 0,109398 | 0,064338 / 0,074900 |
| 4 | Gaußglättung | 30 | 373.876 | 0,054066 / 0,059502 | 0,054299 / 0,062100 |
| 4 | Gitterfit + Patch | 90 | 748.880 | 0,090393 / 0,108591 | 0,063363 / 0,074628 |
| 4 | Gitterfit + Rückfall | 43 | 225.082 | 0,126957 / 0,154301 | 0,083049 / 0,100333 |
| 4 | Glättung + Patch | 30 | 281.593 | 0,050807 / 0,061238 | 0,053443 / 0,062676 |
| 4 | Glättung + Rückfall | 15 | 92.283 | 0,060490 / 0,064001 | 0,055803 / 0,063100 |
| 4 | Nur Patches im Fall | 62 | 566.792 | 0,085405 / 0,101164 | 0,062290 / 0,073024 |
| 4 | Gemischter Fall | 58 | 781.046 | 0,090168 / 0,105598 | 0,063611 / 0,074048 |
| 4 | Patchpixel | 120 | 1.030.473 | 0,080496 / 0,096752 | 0,060883 / 0,071640 |
| 4 | ↳ Scanabbruch | 20 | 26.841 | 0,086953 / 0,110136 | 0,062883 / 0,075468 |
| 4 | ↳ Übrige Masken | 100 | 1.003.632 | 0,079205 / 0,094076 | 0,060483 / 0,070874 |
| 4 | Rückfallpixel | 58 | 317.365 | 0,119136 / 0,143824 | 0,080879 / 0,097412 |
| 4 | ↳ Beide Achsen | 22 | 10.628 | 0,146895 / 0,184939 | 0,097519 / 0,121316 |
| 4 | ↳ Eine Achse | 16 | 6.616 | 0,079750 / 0,097787 | 0,060367 / 0,072305 |
| 4 | ↳ Scanabbruch, Median | 20 | 300.121 | 0,103006 / 0,107631 | 0,068112 / 0,074712 |

</details>

### Alle Kanäle · axes + NLM in Fold 0

Die ersten vier Zeilen gruppieren die Prüfwerte danach, wie `axes` sie rekonstruiert. Auf 25,09 % der Prüfwerte nutzt auch NLM die Achsenreferenz. Dort bleibt die NRMSE identisch. Unterschiede im CRPS stammen auf diesen Pixeln ausschließlich aus der Kalibrierung der Gesamtregel. Beim Scanabbruch erreichen Patches nur 153.057 von 1.902.384 Prüfwerten (8,05 %). Bei den übrigen Masken schrumpft der NRMSE-Vorteil auf den Patchpixeln gegenüber der Achsenreferenz von 0,062077 auf 0,003846.

| Pfad | Fälle | Pixel auf H | NRMSE | CRPS |
|---|---:|---:|---:|---:|
| Beide Achsen | 479 | 2.376.595 | 0,045535 / 0,049155 | 0,031748 / 0,033730 |
| Eine Achse | 240 | 3.623.652 | 0,039488 / 0,040793 | 0,028292 / 0,029474 |
| Keine Achse, Median | 120 | 8.612 | 0,088877 / 0,146895 | 0,052782 / 0,089539 |
| Scanabbruch, Median | 120 | 1.902.384 | 0,175342 / 0,180939 | 0,113973 / 0,118212 |
| Nur Patches im Fall | 322 | 2.428.852 | 0,036453 / 0,040346 | 0,027310 / 0,029011 |
| Gemischter Fall | 396 | 5.472.919 | 0,077707 / 0,081736 | 0,050610 / 0,053164 |
| Nur Rückfall im Fall | 2 | 9.472 | 0,343660 / 0,343660 | 0,274478 / 0,271712 |
| Patchpixel | 718 | 5.926.655 | 0,052715 / 0,066266 | 0,034968 / 0,043892 |
| ↳ Scanabbruch | 118 | 153.057 | 0,100100 / 0,162177 | 0,059483 / 0,103119 |
| ↳ übrige Masken | 600 | 5.773.598 | 0,043238 / 0,047084 | 0,030065 / 0,032046 |
| Rückfallpixel | 398 | 1.984.588 | 0,102625 / 0,102625 | 0,069561 / 0,069736 |
| ↳ beide Achsen | 151 | 99.823 | 0,094180 / 0,094180 | 0,067621 / 0,067939 |
| ↳ eine Achse | 127 | 135.378 | 0,053961 / 0,053961 | 0,035300 / 0,035967 |
| ↳ ohne Achse, Median | 5 | 60 | 0,253260 / 0,253260 | 0,198248 / 0,196072 |
| ↳ Scanabbruch, Median | 120 | 1.749.327 | 0,181587 / 0,181587 | 0,119816 / 0,119012 |

## PFM-Amplitudenprofile · Fold 0

Die [Profildiagnose](../research/equal_profiles.py) verwendet waagrechte und senkrechte Fenster von 17 Pixeln ohne ursprüngliche Messlücke. Im Referenzprofil muss das tiefste Minimum mittig auf H liegen und das einzige ausgeprägte Minimum sein. [SciPy find_peaks](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.find_peaks.html) prüft das negierte Profil mit einer Mindestprominenz von 10 % der vor Zusatzmaskierung bekannten Bildspannweite. Dieselbe Schwelle gilt für alle Rekonstruktionen. Ein einzelnes Minimum gilt als verbreitert, wenn seine Breite bei halber Prominenz das 1,5-Fache der Referenzbreite übersteigt.

| Methode | Kein ausgeprägtes Minimum | Ein Minimum, nicht verbreitert | Ein verbreitertes Minimum | Mehrere Minima |
|---|---:|---:|---:|---:|
| axes | 13.537 | 11.661 | 1.359 | 1.161 |
| NLM | 15.610 | 10.325 | 941 | 842 |
| equal_axes | 15.165 | 10.995 | 1.162 | 396 |

Auf **27.718 Profilen** erzeugt das Mittel weniger Mehrfachminima als die beiden Einzelverfahren. Gegenüber `axes` bleiben aber häufiger keine ausgeprägten Minima übrig. Von 9.939 Profilen mit je einem Minimum in beiden Einzelverfahren verlieren 42 beim Mitteln das Minimum und zwei zeigen mehrere. Von 8.896 Profilen, bei denen beide Einzelminima innerhalb der Breitentoleranz liegen, werden 19 erst durch das Mittel zu breit. Ein Beispiel für eine zusätzliche Aufspaltung ist `pfm_amplitude/pfm_amplitude_0011/scan_lines/0`.

Ein fehlendes Minimum kann unter die Schwelle gefallen oder aus dem Fenster gewandert sein. Mehrere Minima sind ein Hinweis auf mögliche Doppelkonturen. Die Profile überlappen sich, dieselben Stellen können in mehreren Masken vorkommen. Die Auswertung erfasst die Form des gemessenen Amplitudensignals. Auch die [instrumentelle Auflösung beeinflusst das PFM-Profil](https://arxiv.org/abs/0801.4086). Aus diesen Zahlen lassen sich weder einzelne Domänenwände sicher identifizieren noch intrinsische Wandbreiten bestimmen.

## Feste Regel und Schnittstelle

[STEM-Konfiguration](../configs/equal.json) · [Alle Kanäle](../configs/equal_all.json) · [Adapter](../examples/equal.py)

`equal` mittelt auf STEM den [Fourier-Adapter](fourier.md) aus #50 (`22051c4`) und [NLM](nlm.md) aus #51 (`eff598f`). `equal_axes` mittelt auf allen Kanälen `axes` aus `7873e16` und denselben NLM-Adapter. Es gibt keine Auswahl nach Bild, Maske oder Pfad. Die zweite Regel halbiert die Abweichung von NLM gegenüber `axes` genau dort, wo NLM Patches nutzt. Bei NLM-Rückfall bleibt der Mittelwert von `axes` erhalten. Die kalibrierte Streuung kann sich trotzdem unterscheiden.

Beide Regeln laden trainingsfreie Adapter aus lokalen Experimentdateien. Ein Fall liefert allen Kandidaten dieselbe Maske, sichtbare Werte in Originaleinheiten und denselben Seed. Die API prüft und rundet jeden Mittelwert wie im Einzellauf auf Float32. [NumPy mean](https://numpy.org/doc/stable/reference/generated/numpy.mean.html) mittelt entlang der Kandidatenachse in Float64. Der Runner speichert das Ergebnis in Float32. Das braucht weder einen zusätzlichen Fit wie bei einem [VotingRegressor](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.VotingRegressor.html) noch neue Pakete. Fehlende oder ungültige Kandidaten lassen den Fall scheitern.

Für den direkten Vergleich erhält jede Methode auf **Calibration** einen eigenen relativen RMSE je Kanal (`constant`). Er skaliert auf dem Zielbild mit der sichtbaren Spannweite. Die Ensemble-Kalibrierung verwendet die Fehler des Mittels. Die Streuungen der Kandidaten und ihre Uneinigkeit gehen nicht ein. `nlm_constant` isoliert den Vergleich der Mittelwerte bei gleichem Kalibrierverfahren. `nlm` zeigt zusätzlich die Distanzkalibrierung aus #14 mit identischen Mittelwerten.

### Übergabe für #34

```python
from examples.equal import load_candidates, run_candidates

members = load_candidates(params["candidates"])  # einmal bei der Initialisierung
predictions = run_candidates(members, x)  # neu für jede Eingabemaske
```

Die Schnittstelle in `examples/equal.py` ist seit `2703e02` unverändert. Der Schlüssel ist der Methodenname aus der jeweiligen Experimentdatei. `predictions[name]` enthält die geprüfte `Prediction` samt Pfadmetadaten. Für weitere trainingsfreie `predict`-Adapter wie einen künftigen PatchMatch-Eintrag die Zuordnung in `params.candidates` ergänzen, den gemeinsamen Kanal- und Maskenumfang einhalten und alle dynamischen Module, Konfigurationen und Ressourcen in `sources` eintragen. Dazu die separaten Methoden für den Vergleich ergänzen. Die hier ausgewerteten Listen bleiben eingefroren. Training, Factories als Mitglieder und Checkpoints sind ausgeschlossen, weil deren Fold-Prüfung beim Runner liegt. Die Pfadauswertung unterstützt die beiden hier festgelegten Paare.

## Komplementarität nur auf Train von Fold 0

Der [Train-Vergleich](../research/equal_train.py) bildet je Fall die [Pearson-Korrelation](https://numpy.org/doc/stable/reference/generated/numpy.corrcoef.html) der vorzeichenbehafteten Fehler auf H und mittelt wie bei den übrigen Metriken. Für alle Fälle war die Korrelation definiert. Die Diagnose beeinflusst weder die Liste noch die Gewichte.

| Paar | Train-Fälle | Mittel | Kleinster Maskenwert | Größter Maskenwert |
|---|---:|---:|---|---|
| Fourier + NLM | 330 | 0,9195 | lakes 0,8409 | dropped_pixels 0,9645 |
| axes + NLM | 2.220 | 0,7497 | random_lines 0,6401 | cutoff 0,9481 |

Damit haben die beiden STEM-Verfahren häufig ähnliche Fehler. Die Korrelation allein erfasst deren Größe und systematische Verschiebungen nur unvollständig.

## Reproduktion und Nachweise

[Offline-Anleitung](OFFLINE.md) · [Vertrag](EVALUATION.md) · Seed 152026, v3-Manifest-SHA-256 `a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615`.

Die Fold-0-Läufe mit `equal` und `equal_axes` stammen aus `3f7e377`, die Folds 1–4 mit `equal` aus `dfd40af`. Adapter, Kandidaten, Parameter und Gewichte blieben gleich. Für jeden STEM-Vergleich gelten `7873e16` für `axes`, `22051c4` aus #50 für Fourier einschließlich Glättung und `eff598f` aus #51 für NLM. Die [Fourier-Dokumentation](fourier.md) entspricht `df84877`. Beide Abhängigkeiten sind vorläufig eingebunden.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -m pytest -q
python -m trustfill prepare --source challenge/data --root runs/issue-38
for cfg in equal equal_all
do
  python -m research.equal_train --config "configs/$cfg.json" \
    --source challenge/data --root runs/issue-38
done
for mode in quick standard
do
  for cfg in equal equal_all
  do
    python -m trustfill run --config "configs/$cfg.json" --mode "$mode" \
      --source challenge/data --root runs/issue-38 --workers 1 --no-plots
  done
done
for fold in 1 2 3 4
do
  python -m research.equal_folds --fold "$fold" \
    --source challenge/data --root runs/issue-38
done
for run in runs/issue-38/quick-* runs/issue-38/standard-* runs/issue-38/equal-standard-fold*
do
  python -m research.equal_report "$run"
done
```

Der [Aufruf für einzelne Folds](../research/equal_folds.py) verwendet `runner.split` und `runner.run_method` im Standard-Modus. Er lässt nur die zusätzliche Einzelzeile mit Distanzkalibrierung weg. Bereits abgeschlossene Folds werden nicht überschrieben. Der letzte Schritt setzt einen eigenen Laufordner mit genau diesen Experimenten voraus. Die Zeilen je Methode stehen in `reports/*/overall.csv`. Die Diagnose gibt unter `smooth` den Fehler der reinen Glättung und den Fourier-Rückfallgrund je Fall aus. Bei fünf Replikaten jeder Maske je Kachel ergibt das arithmetische Mittel dieser NRMSE-Werte den Tabellenwert.

Jede lokale `splits.json` enthält die exakten Falllisten je Rolle. Die folgenden SHA-256-Prüfsummen beziehen sich auf die alphabetisch sortierten Validation-IDs mit einem LF nach jeder ID. Die [Diagnose](../research/equal_report.py) gibt die Prüfsummen für alle drei Rollen und jede Pfadteilmenge aus.

| Vergleich | Train / Calibration / Validation | SHA-256 der Validation-IDs |
|---|---:|---|
| STEM · Quick | 66 / 12 / 6 | `c3e6b44c88fa5eb417c06374a7f5426986f24d4b15e138b6530a4f52cb9046ff` |
| STEM · Standard · Fold 0 | 330 / 120 / 120 | `575930a9eaf1a40081ad9b00d4408dd088f3732703d6b0c0d10a48d1c2e1dea3` |
| STEM · Standard · Fold 1 | 360 / 90 / 120 | `4f338eec8d78a294186d0c1cb404c161caf786672050080e82a0fbc1b388e962` |
| STEM · Standard · Fold 2 | 360 / 120 / 90 | `7f59438e7fa6de1ef24bf027b83aa09dbf1fa055be844fd2255f3a3d92e3e7c3` |
| STEM · Standard · Fold 3 | 330 / 120 / 120 | `c7f40984f38c37f89593739e0e9e5d27bceabc5761e051b93570d47687480188` |
| STEM · Standard · Fold 4 | 330 / 120 / 120 | `ba088e8d5de97384c07deade5d7e056140e3cce8f92ac44e8423a436ec7788fc` |
| Alle · Quick | 444 / 60 / 30 | `0ca354ffdd83ba5145fc040dfb8d48bdf216834ea19b6cb6ded49cf6ec602261` |
| Alle · Standard | 2220 / 720 / 720 | `dc6e5098b5c0c4c7c49ae03f8f6a31af147a282cbaf52049b0a4679fa46808bf` |

### Quick · Funktionsprüfung

| Vergleich | Methode | NRMSE ↓ | CRPS ↓ | SSIM ↑ | Abdeckung 90 % | Inferenz |
|---|---|---:|---:|---:|---:|---:|
| STEM · 6 | `axes` | 0,076194 | 0,047244 | 0,6485 | 95,84 % | 0,018 s |
| STEM · 6 | `fourier` | 0,070674 | 0,046883 | 0,6871 | 96,04 % | 0,273 s |
| STEM · 6 | `nlm_constant` | 0,071217 | 0,044379 | 0,6824 | 95,83 % | 0,620 s |
| STEM · 6 | `nlm` | 0,071217 | 0,041698 | 0,6824 | 96,42 % | 0,620 s |
| STEM · 6 | **`equal`** | 0,070500 | 0,045178 | 0,6884 | 95,93 % | 0,913 s |
| Alle · 30 | `axes` | 0,053956 | 0,035899 | 0,6752 | 94,36 % | 0,092 s |
| Alle · 30 | `nlm_constant` | 0,052644 | 0,035118 | 0,6823 | 94,42 % | 3,302 s |
| Alle · 30 | `nlm` | 0,052644 | 0,031392 | 0,6823 | 89,77 % | 3,302 s |
| Alle · 30 | **`equal_axes`** | 0,051514 | 0,034687 | 0,6889 | 94,41 % | 3,511 s |

### Laufzeiten und Prüfungen

Ein CPU-Worker mit Python 3.14.4, keine GPU. Die CLI-Zeiten einschließlich Kalibrierung, aller Vergleichsmethoden und Bericht betrugen in Fold 0 auf STEM 7,27 s (Quick) und 75,49 s (Standard), auf allen Kanälen 21,55 s und 314,20 s. Die Ensemble-Regeln übernahmen 18 bzw. 90 Rohvorhersagen aus Quick. `axes` und NLM teilten außerdem die identischen STEM-Fälle zwischen beiden Konfigurationen.

Die zusätzlichen Standard-Läufe dauerten mit Bericht 34,75 / 42,21 / 42,13 / 5,96 s für Fold 1–4. Die separate Pfad- und Glättungsauswertung ist darin nicht enthalten. Die trainingsfreien Methoden verwenden den eigenen Rohcache für identische Eingaben. Pro Methode lagen für die jeweilige Validation bereits 120 / 90 / 120 / 120 unkalibrierte Vorhersagen aus der vorigen Calibration vor. In Fold 4 standen auch die 120 Rohwerte für Calibration aus Fold 0 bereit. Der Runner bestimmte die Streuung für jede Rotation neu. Die Laufzeiten sind daher keine Kaltstartmessungen. Die parallele Arbeit an #18 und beim Nachtrag auch an #34 kann die Zeiten verzerren. Höchste Prozess-RSS im Nachtrag 437,2 MiB, zuvor 432,9 MiB im Train-Vergleich.

155 Tests bestanden. Beide Quick- und alle sechs Standard-Vergleiche waren vollständig. In jeder STEM-Rotation stimmen die Falllisten aller drei Rollen mit der entsprechenden `full`-Rotation überein. Alle 570 Validation-IDs sind verschieden. Ihre gemeinsame SHA-256 lautet `1fa7ba73dc816439a502e5e5ed4c39c03ac96bf0256ffce551e8d2d465240216`.

Für alle vier konstant kalibrierten Methoden wurde der relative RMSE je Fold aus den gespeicherten Calibration-Mittelwerten nachgerechnet. Auf Calibration und Validation entsprechen die gespeicherten Ensemble-Mittel exakt dem arithmetischen Mittel der Kandidaten nach Float32-Rundung. Auf jeder Validation-Maske stimmt auch das nachgerechnete σ exakt mit dem gespeicherten Float32-Wert überein. Der Vergleich nutzt ausschließlich eigene Vorhersagen. Erst nach Abgleich von Manifest, Rollen, Seeds, Software, Modellprüfsummen und Einheiten wurden die Ergebnisse mit den Einzelläufen verglichen. Über alle fünf Folds stimmen Mittelwerte, σ und Pfadmetadaten von Fourier und `axes` bitgenau mit #9 (`22051c4`) überein. Der Abgleich mit #14 (`8bf25dc`, derselbe NLM-Adapter wie in `eff598f`) bezieht sich auf Fold 0 mit der dortigen Distanzkalibrierung. Alle Standard-Vorhersagen bleiben lokal.

**Grenzen.** Dieselben STEM-Ursprungsframes können mehrere Rollen enthalten. Auch bei AFM/PFM sind weitere Abhängigkeiten möglich. KPFM hat zwei Kalibrierbilder aus nur einer Gruppe. Dort fällt die Distanzkalibrierung auf den Kanalwert zurück. Die lokalen Ziele sind ursprünglich sichtbare Messungen mit Zusatzmaske. Es gab keinen offiziellen Serveraufruf.
