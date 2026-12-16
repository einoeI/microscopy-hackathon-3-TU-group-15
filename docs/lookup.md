# Lookup nach Kanal und Zusatzmaske · #37

[Vorab festgelegte Regeln](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/37#issuecomment-7780870751) · [Konfiguration](../configs/lookup.json) · [Adapter](../examples/lookup.py) · [Tabellenbildung](../research/lookup_fit.py) · [Gepaarter Bericht](../research/lookup_report.py) · [Vorhersagen für #35](#vorhersagen-für-35) · [Reproduktion](#reproduktion)

## Was bringt die Maskenart zusätzlich zum Kanal?

Auf 720 Standard-Fällen senkt Lookup die NRMSE gegenüber `axes` um **12,23 %** und den normierten Gauß-CRPS um **14,29 %**. Gegen das feste PatchMatch betragen die Verbesserungen **4,48 %** und **5,51 %**. Die Auswahl nur nach Kanal ist jedoch bei beiden Fehlermaßen knapp besser als Lookup. Alle Vergleiche nutzen dieselben Fälle und jeweils eine eigene konstante relative Kanalstreuung.

| Standard · Fold 0 | NRMSE ↓ | CRPS ↓ | SSIM ↑ | Abdeckung 90 % | Inferenz in s |
|---|---:|---:|---:|---:|---:|
| Lookup | 0,062790 | 0,040766 | 0,66925 | 90,47 % | 39,86 |
| Fest je Kanal | 0,062674 | 0,040655 | 0,66920 | 90,55 % | 45,01 |
| Fest über alle Kanäle · PatchMatch | 0,065732 | 0,043145 | 0,66845 | 90,30 % | 85,75 |
| Glättung allein | 0,066786 | 0,044577 | 0,66748 | 89,96 % | 26,11 |
| `axes` | 0,071539 | 0,047561 | 0,65189 | 89,62 % | 2,51 |

**Eine Zelle entscheidet den Vergleich mit PatchMatch.** Auf den 20 STEM-Cutoff-Fällen erreicht Lookup mit Fourier 0,258746 NRMSE, PatchMatch 0,352497 und `axes` 0,407477. Diese Zelle erklärt 106,2 % des mittleren Gewinns gegenüber PatchMatch. Auf den übrigen 29 Zellen liegt Lookup bei 0,056033 NRMSE und 0,036371 CRPS, PatchMatch bei 0,055844 und 0,036342. Das Weglassen ist eine nachträgliche Diagnose. Alle 30 Zellen bleiben in der Hauptwertung.

**Gegen die Kanalwahl** gewinnt Lookup bei der NRMSE in sieben der neun geänderten Zellen. Die zwei Nachteile bei PFM-Amplitude sind größer als diese sieben Gewinne zusammen. Bei Blobs erreicht das gewählte NLM 0,086660 statt 0,082484 mit PatchMatch, bei fehlenden Pixeln 0,059291 statt 0,056132. Über alle 30 Zellen sind die gepaarten Differenzen Lookup minus Kanalwahl +0,000116 NRMSE und +0,000111 CRPS. Bei gleicher Rekonstruktion kann der CRPS durch die neue Kalibrierung des gesamten Kanals abweichen.

**Gegen `axes`** gewinnt Lookup in 25 Zellen bei der NRMSE und in 28 beim CRPS. Ein Fehlerfall ist AFM-Höhe mit Lakes. Die Tabelle wählt PatchMatch und erreicht 0,052464 NRMSE gegenüber 0,049820 mit `axes`. Auf `afm_height_0011`, Replikat 3, liegen die Werte bei 0,133968 und 0,094968.

Quick prüft den Aufruf auf 30 Fällen, einem Bild je Kanal und einer Realisierung je Maske. Lookup erreicht 0,050942 NRMSE und 0,034451 CRPS in 1,62 s Inferenz, `axes` 0,053956 und 0,035899 in 0,10 s. In Quick ist die feste Wahl die Glättung allein (0,050900 und 0,034354). Die verkleinerte Stichprobe dient nur dem Funktionstest.

## Fünf äußere Folds

Über alle 3.660 Fälle senkt Lookup die NRMSE gegenüber `axes` um **9,67 %** und den CRPS um **10,69 %**. Gegenüber dem festen PatchMatch sind es 3,12 % und 3,57 %. Die NRMSE sinkt im Vergleich zu PatchMatch in 20 der 30 Zellen, bleibt in drei gleich und steigt in sieben. Der Anteil von STEM-Cutoff am mittleren NRMSE-Gewinn gegenüber PatchMatch sinkt von 106,2 % in Standard auf 53,2 % in Full. Ohne alle STEM-Zellen liegen die Werte bei 0,053241 für Lookup und 0,053564 für PatchMatch.

| Full · 122 Bilder | NRMSE ↓ | CRPS ↓ | SSIM ↑ | Abdeckung 90 % | Inferenz in s |
|---|---:|---:|---:|---:|---:|
| Lookup | 0,060350 | 0,038550 | 0,67809 | 91,56 % | 204,05 |
| Fest je Kanal | 0,060389 | 0,038447 | 0,67938 | 91,59 % | 328,05 |
| Fest über alle Kanäle · PatchMatch | 0,062294 | 0,039975 | 0,67246 | 91,53 % | 453,07 |
| Glättung allein | 0,062635 | 0,040655 | 0,67050 | 91,38 % | 132,77 |
| `axes` | 0,066813 | 0,043166 | 0,65516 | 91,18 % | 12,23 |

**Die Maskenart liefert keinen stabilen Zusatzgewinn gegenüber der Kanalwahl.** Der kleine Unterschied bei der NRMSE wechselt zwischen Fold 0 und Fold 1 das Vorzeichen. In Full beträgt die gepaarte Differenz Lookup minus Kanalwahl −0,000039 NRMSE und +0,000103 CRPS. Lassen wir jeweils eine der 94 Herkunftsgruppen aus dem Vergleich weg, reicht die NRMSE-Differenz von −0,000087 bis +0,000007, die CRPS-Differenz von +0,000077 bis +0,000112. Die Entscheidungen bleiben dabei eingefroren. Diese Spannweite beschreibt die Empfindlichkeit gegenüber einzelnen Gruppen und ist kein Konfidenzintervall.

Je Wertepaar stehen NRMSE und CRPS auf denselben Fällen. Die letzten zwei Zeilen fassen Bilder über Folds hinweg zusammen. Sie trennen Prüfbilder außerhalb und innerhalb der früheren Parameterwahl.

| Fold | Fälle | Lookup | Fest | Kanal | Glättung | `axes` |
|---|---:|---:|---:|---:|---:|---:|
| 0 | 720 | 0,062790 / 0,040766 | 0,065732 / 0,043145 | 0,062674 / 0,040655 | 0,066786 / 0,044577 | 0,071539 / 0,047561 |
| 1 | 720 | 0,061002 / 0,038100 | 0,062215 / 0,038848 | 0,061151 / 0,038127 | 0,062341 / 0,039236 | 0,066604 / 0,041742 |
| 2 | 720 | 0,056428 / 0,036289 | 0,058115 / 0,037338 | 0,056813 / 0,036269 | 0,058252 / 0,037716 | 0,062139 / 0,040065 |
| 3 | 720 | 0,065178 / 0,040447 | 0,067385 / 0,041834 | 0,064970 / 0,040112 | 0,067707 / 0,042462 | 0,072279 / 0,045182 |
| 4 | 780 | 0,057333 / 0,037614 | 0,058875 / 0,039066 | 0,057360 / 0,037554 | 0,058911 / 0,039587 | 0,062456 / 0,041630 |
| 0 und 1 | 1.440 | 0,061896 / 0,039433 | 0,063973 / 0,040996 | 0,061912 / 0,039391 | 0,064564 / 0,041907 | 0,069071 / 0,044652 |
| 2 bis 4 | 2.220 | 0,059436 / 0,038025 | 0,061259 / 0,039342 | 0,059475 / 0,037875 | 0,061416 / 0,039854 | 0,065381 / 0,042205 |

### Wie unabhängig sind die Prüfgruppen?

Die Parameter von Fourier, NLM und PatchMatch wurden auf Train von Fold 0 gewählt. Die ersten beiden Zahlenspalten zeigen, wie viele Prüfbilder zu diesem Train-Bestand gehörten. Nur die Prüfbilder der Folds 0 und 1 waren von dieser Parameterwahl ausgenommen. Die Ergebnisse für Folds 2 bis 4 und das Full-Mittel sind wegen der Überschneidung rein beschreibend.

**Fold 0 hat die Auswahl mitbestimmt.** Die Standard-Ergebnisse für [Fourier](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/9#issuecomment-7779171064), [NLM](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/14#issuecomment-7779705413) und [PatchMatch samt Glättung](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/18#issuecomment-7780766112) waren bereits bekannt und flossen in die Wahl der Kandidaten und Regeln ein. Die einzelnen Tabelleneinträge wurden je Rotation ausschließlich aus den drei inneren Folds bestimmt.

**Fold 1 ist die vergleichsweise sauberste Kontrolle**, diente aber in der ursprünglichen Rotation zur Kalibrierung. Auch seine STEM-Ergebnisse waren bereits bekannt. Am 16.12.2026 erschienen die Vergleiche in [#9 um 18:49:38 Uhr](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/9#issuecomment-7780303203) und [#38 um 19:07:51 Uhr](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/38#issuecomment-7780807210). Beide lagen vor der [Festlegung der Kandidaten und Regeln in #37 um 19:10:04 Uhr](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/37#issuecomment-7780870751) (Wiener Zeit). Damit fehlt auch für Fold 1 ein unabhängiger Test der Verfahrenswahl.

| Fold | Bilder aus Train 0 / alle | STEM aus Train 0 / alle | Gitterfit bei Fourier / STEM-Fälle | STEM Lookup · NRMSE / CRPS | STEM axes · NRMSE / CRPS |
|---|---:|---:|---:|---:|---:|
| 0 | 0 / 24 | 0 / 4 | 9 / 120 | 0,075035 / 0,054120 | 0,104425 / 0,079280 |
| 1 | 0 / 24 | 0 / 4 | 90 / 120 | 0,098860 / 0,057615 | 0,111783 / 0,065968 |
| 2 | 24 / 24 | 3 / 3 | 60 / 90 | 0,094769 / 0,056984 | 0,109702 / 0,067284 |
| 3 | 24 / 24 | 4 / 4 | 90 / 120 | 0,093422 / 0,057463 | 0,110948 / 0,070390 |
| 4 | 26 / 26 | 4 / 4 | 90 / 120 | 0,083325 / 0,059194 | 0,096924 / 0,071700 |

**STEM ist explorativ.** Der Fourier-Kandidat erkennt in Fold 0 in nur 9 von 120 Fällen ein Gitter, in den übrigen vier Folds in 330 von 450 Fällen. Lookup ruft Fourier in 475 der 570 STEM-Fälle auf. Davon nutzen 269 den Gitterfit. Die 19 Kacheln stammen aus nur zwei Frames (15 + 4). Ihre Einzelzuordnung fehlt. Es gibt keinen Beleg für eine unabhängige Generalisierung auf neue Frames. Auch bei AFM und PFM sind über die gruppierten Paare hinaus weitere Abhängigkeiten möglich.

## Eingefrorene Tabelle für Standard

Im inneren Vergleich auf 2.220 Train-Fällen liegt PatchMatch bei **0,061259 NRMSE**, die reine Glättung bei 0,061416, NLM bei 0,062463 und `axes` bei 0,065381. PatchMatch gewinnt damit den festen Vergleich. Auch in den vier weiteren Rotationen ist es die beste feste Wahl auf Train. Der Abstand zur Glättung auf Train ist jeweils kleiner als 0,0005.

In der Tabelle bezeichnet **A** die Achsenreferenz, **G** die Glättung allein, **N** NLM, **P** PatchMatch und **F** Fourier. Die Spalte „Kanal“ gibt die feste Wahl für alle Masken des jeweiligen Kanals an. Fettdruck markiert die neun Zellen, in denen der Lookup davon abweicht.

| Datensatz | Innere Gruppen | Kanal | Scanlinien | Zufallslinien | Lakes | Blobs | Fehlende Pixel | Cutoff |
|---|---:|---|---|---|---|---|---|---|
| AFM-Höhe | 12 | P | **A** | **N** | P | **N** | **N** | P |
| PFM-Amplitude | 12 | P | **G** | **G** | P | **N** | **N** | P |
| Topographie | 31 | G | G | G | G | G | G | **P** |
| KPFM | 3 | G | G | G | G | G | G | G |
| STEM | 11 | F | F | F | F | F | F | F |

**STEM erfüllt die Mindeststützung von vier Gruppen nur formal.** Die 11 inneren Gruppen sind einzelne Kacheln aus einem Bestand mit nur zwei Ursprungsframes. Weil die Zuordnung zu den Frames fehlt, zählt die [Tabellenbildung](../research/lookup_fit.py) jede Kachel als eigene Gruppe.

KPFM fällt in allen sechs Zellen auf G zurück. Ohne die Mindeststützung hätten bei Blobs P und bei fehlenden Pixeln N den ersten inneren Rang. Bei Topographie mit fehlenden Pixeln trennen G und P auf Train nur 0,000008 NRMSE. Solche Rangwechsel können bereits von einzelnen Bildern abhängen.

## Rangwechsel auf den äußeren Standard-Fällen

Je Zeile 120 identische Fälle, NRMSE über fünf gleich gewichtete Kanäle. Die Reihenfolge links umfasst die vier Einzelmethoden mit vollständiger Abdeckung, vom kleinsten Fehler zum größten. Lookup darf zusätzlich Fourier für STEM wählen. Die äußeren Ränge wurden erst nach dem Einfrieren der Tabelle bestimmt.

| Maske | Reihenfolge | A | G | N | P | Lookup |
|---|---|---:|---:|---:|---:|---:|
| Scanlinien | G, P, A, N | 0,044689 | 0,042178 | 0,048579 | 0,042514 | 0,041700 |
| Zufallslinien | G, P, N, A | 0,042941 | 0,035768 | 0,037344 | 0,036410 | 0,035840 |
| Lakes | P, G, N, A | 0,081087 | 0,075224 | 0,080950 | 0,074628 | 0,076002 |
| Blobs | G, P, N, A | 0,048384 | 0,045474 | 0,046477 | 0,045509 | 0,046268 |
| Fehlende Pixel | N, P, G, A | 0,031194 | 0,029907 | 0,029467 | 0,029902 | 0,030206 |
| Cutoff | P, G, N, A | 0,180939 | 0,172167 | 0,174419 | 0,165430 | 0,146724 |

Die innere Tabellenentscheidung trifft in 16 von 30 Zellen den späteren äußeren Sieger. Auf STEM liegt Fourier bei Zufallslinien, fehlenden Pixeln und Cutoff vorn. Bei Scanlinien gewinnt die Glättung, bei Lakes PatchMatch, bei Blobs NLM. Diese Unterschiede innerhalb von STEM gehen im Mittel über alle Kanäle unter.

### Halten die Rangwechsel über die Folds?

Die ersten Plätze je Fold beziehen sich auf die vier überall verfügbaren Verfahren. Für die Full-Reihenfolge zählen alle Bilder innerhalb ihres Kanals gleich. Jede Maske umfasst 610 Fälle.

| Maske | Sieger in Fold 0 bis 4 | Full-Reihenfolge | A | G | N | P | Lookup |
|---|---|---|---:|---:|---:|---:|---:|
| Scanlinien | G, G, G, G, G | G, P, A, N | 0,048283 | 0,045817 | 0,050858 | 0,046185 | 0,044488 |
| Zufallslinien | G, N, N, G, G | G, N, P, A | 0,047315 | 0,040158 | 0,040697 | 0,040766 | 0,039409 |
| Lakes | P, P, G, G, P | P, G, N, A | 0,080029 | 0,074492 | 0,077958 | 0,074184 | 0,074019 |
| Blobs | G, N, N, N, N | N, P, G, A | 0,051249 | 0,048577 | 0,047690 | 0,048530 | 0,047735 |
| Fehlende Pixel | N, N, N, N, N | N, P, G, A | 0,034793 | 0,033323 | 0,031887 | 0,033308 | 0,032345 |
| Cutoff | P, P, P, P, P | P, G, N, A | 0,139209 | 0,133441 | 0,135033 | 0,130789 | 0,124101 |

Bei Scanlinien, fehlenden Pixeln und Cutoff gewinnt jeweils dasselbe Einzelverfahren in allen fünf Folds. Bei Blobs ist Fold 0 die Ausnahme. In den übrigen vier Folds gewinnt NLM. Von 150 inneren Entscheidungen weichen 62 von der jeweiligen Kanalwahl ab. In 85 Zellen stimmt die Entscheidung mit dem äußeren Sieger unter allen für den Kanal verfügbaren Kandidaten überein.

## Welche Pfade nimmt Lookup?

Jede Zeile vergleicht Lookup und `axes` auf denselben Fällen. Nur KPFM nutzt den Kanalrückfall, immer Glättung. Eine Wahl ohne jede Kanalstütze kommt nie vor. Die Zeilen „Zellwahl“ teilen die direkte Wahl nach Verfahren auf. Bei NLM und PatchMatch bezeichnet „gemischt“ Fälle mit gestützten und ungestützten Zielpixeln. Die Werte in dieser ersten Tabelle gelten jeweils für den gesamten Fall.

| Pfad | Lauf | Fälle | NRMSE Lookup / axes | CRPS Lookup / axes |
|---|---|---:|---:|---:|
| Direkte Zellwahl | Standard | 660 | 0,060357 / 0,070355 | 0,040351 / 0,048258 |
| Direkte Zellwahl | Full | 3.360 | 0,059022 / 0,066399 | 0,038639 / 0,043990 |
| Kanalrückfall · KPFM | Standard | 60 | 0,072520 / 0,076274 | 0,042429 / 0,044773 |
| Kanalrückfall · KPFM | Full | 300 | 0,065661 / 0,068470 | 0,038191 / 0,039870 |
| Zellwahl A | Standard | 20 | 0,013029 / 0,013029 | 0,015097 / 0,016704 |
| Zellwahl A | Full | 230 | 0,025159 / 0,025159 | 0,021697 / 0,022638 |
| Zellwahl F | Standard | 120 | 0,075035 / 0,104425 | 0,054120 / 0,079280 |
| Zellwahl F | Full | 475 | 0,086719 / 0,104217 | 0,056089 / 0,069980 |
| Zellwahl G | Standard | 290 | 0,043701 / 0,047622 | 0,029690 / 0,031783 |
| Zellwahl G | Full | 1.445 | 0,038743 / 0,042271 | 0,027013 / 0,028870 |
| Zellwahl N | Standard | 100 | 0,036768 / 0,038554 | 0,026685 / 0,027794 |
| Zellwahl N | Full | 435 | 0,045913 / 0,049687 | 0,031222 / 0,033602 |
| Zellwahl P | Standard | 130 | 0,099119 / 0,104566 | 0,057469 / 0,060873 |
| Zellwahl P | Full | 775 | 0,083348 / 0,089226 | 0,048895 / 0,052825 |
| N · durchgehend gestützt | Standard | 95 | 0,036754 / 0,038461 | 0,026697 / 0,027763 |
| N · durchgehend gestützt | Full | 335 | 0,047155 / 0,051322 | 0,032448 / 0,034998 |
| N · gemischt | Standard | 5 | 0,042033 / 0,046245 | 0,029560 / 0,031991 |
| N · gemischt | Full | 100 | 0,043290 / 0,049337 | 0,029724 / 0,032746 |
| P · durchgehend gestützt | Standard | 25 | 0,084175 / 0,087646 | 0,049318 / 0,051770 |
| P · durchgehend gestützt | Full | 176 | 0,087063 / 0,091973 | 0,050935 / 0,054036 |
| P · gemischt | Standard | 105 | 0,093429 / 0,098782 | 0,054169 / 0,057349 |
| P · gemischt | Full | 599 | 0,076564 / 0,082010 | 0,045304 / 0,049037 |

**Interne Pfade auf den Zielpixeln H.** Jeder Pixel zählt genau einmal. Die Fallzahlen der einzelnen Pixelpfade können sich überschneiden. Pro Pfad mitteln wir über die vorhandenen Replikate eines Bildes und Maskentyps, dann über Bilder und schließlich über vertretene Zellen. Diese Gewichtung unterscheidet sich bei ungleichen Wiederholungszahlen vom einfachen Fallmittel in [#9](fourier.md). Der CRPS verwendet jeweils die Streuung des vollständigen Verfahrens.

| Pfad | Lauf | Fälle | Zielpixel | NRMSE Lookup / axes | CRPS Lookup / axes |
|---|---|---:|---:|---:|---:|
| A · eine Achse | Standard | 20 | 539.261 | 0,013029 / 0,013029 | 0,015097 / 0,016704 |
| A · eine Achse | Full | 230 | 5.913.577 | 0,025159 / 0,025159 | 0,021697 / 0,022638 |
| F · Gaußglättung bei kollinearen Peaks | Full | 32 | 359.063 | 0,051728 / 0,071221 | 0,036293 / 0,052878 |
| F · Gitterfit | Standard | 9 | 168.653 | 0,372602 / 0,388095 | 0,276084 / 0,289256 |
| F · Gitterfit | Full | 269 | 3.321.256 | 0,110623 / 0,128109 | 0,067525 / 0,078642 |
| F · Gaußglättung bei schwachen Peaks | Standard | 111 | 1.009.680 | 0,066296 / 0,115271 | 0,047202 / 0,090825 |
| F · Gaußglättung bei schwachen Peaks | Full | 174 | 1.967.682 | 0,071910 / 0,097457 | 0,052213 / 0,076939 |
| G · alle Glättungen | Standard | 350 | 3.853.585 | 0,057002 / 0,060846 | 0,035569 / 0,037778 |
| G · alle Glättungen | Full | 1.745 | 17.349.857 | 0,047716 / 0,051004 | 0,030739 / 0,032537 |
| N · mit Quelle | Standard | 100 | 789.936 | 0,036766 / 0,038552 | 0,026684 / 0,027792 |
| N · mit Quelle | Full | 435 | 2.863.044 | 0,044704 / 0,048724 | 0,030759 / 0,033203 |
| N · Rückfall auf beide Achsen | Standard | 5 | 11 | 0,057556 / 0,057556 | 0,042748 / 0,043480 |
| N · Rückfall auf beide Achsen | Full | 97 | 34.989 | 0,065691 / 0,065691 | 0,045486 / 0,045380 |
| N · Rückfall auf Median ohne Achse | Full | 2 | 6 | 0,156125 / 0,156125 | 0,122993 / 0,121290 |
| N · Rückfall auf eine Achse | Full | 6 | 29 | 0,006314 / 0,006314 | 0,013627 / 0,014672 |
| P · mit Patch-Stimme | Standard | 130 | 449.927 | 0,092868 / 0,106934 | 0,054019 / 0,062934 |
| P · mit Patch-Stimme | Full | 775 | 2.405.064 | 0,074467 / 0,088851 | 0,043764 / 0,052959 |
| P · Rückfall auf beide Achsen | Standard | 15 | 2.120 | 0,052442 / 0,052442 | 0,036235 / 0,036407 |
| P · Rückfall auf beide Achsen | Full | 128 | 8.054 | 0,061642 / 0,061642 | 0,042409 / 0,042702 |
| P · Rückfall auf Cutoff-Median | Standard | 90 | 1.098.070 | 0,116725 / 0,116725 | 0,068459 / 0,067793 |
| P · Rückfall auf Cutoff-Median | Full | 462 | 5.611.058 | 0,120741 / 0,120741 | 0,071976 / 0,071370 |
| P · Rückfall auf Median ohne Achse | Full | 5 | 24 | 0,085825 / 0,085825 | 0,058658 / 0,058130 |
| P · Rückfall auf eine Achse | Full | 10 | 284 | 0,016022 / 0,016022 | 0,016345 / 0,016833 |

Die Pfade decken alle 7.911.243 Zielpixel von Standard und 39.833.987 von Full ab. Bei NLM und PatchMatch stimmen die Mittelwerte auf Rückfallpixeln exakt mit `axes` überein. Daher ist die NRMSE dort gleich. Die Kalibrierung pro Kanal kann den CRPS trotzdem verändern.

## Welche Information bestimmt die Wahl?

Bei der Rekonstruktion entscheidet die Kombination aus `dataset` und `mask_kind` über das Verfahren. Der Adapter berechnet genau eine Vorhersage auf dem aktuellen maskierten Bild. Er übernimmt den Zufallsseed des Falls unverändert, auch bei PatchMatch. Das Modell enthält die 30 Entscheidungen, die festen Vergleichsentscheidungen und die Parameter der Einzelverfahren. Es enthält keine Bild-IDs oder Vorhersagen.

Die Kandidaten stehen in der Reihenfolge für exakte Gleichstände. Die drei Methoden-PRs sind vorläufige Abhängigkeiten. Die optionale Mischung aus #53 blieb außerhalb der vorab festgelegten Kandidaten und Kontrollen.

| Name | Unterstützung | Verfahren und Stand |
|---|---|---|
| `axes` | alle 30 Zellen | [Achseninterpolation](../trustfill/reference.py), bei Scanabbruch Median, `7873e16` |
| `patch_smooth` | alle 30 | [Glättung allein](patch.md), 96 Schritte ab `axes`, [#52](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/52) · `a744b2b` |
| `nlm` | alle 30 | [Maskierte Non-Local Means](nlm.md), [#51](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/51) · `4628cd3` |
| `patch` | alle 30 | [PatchMatch mit Glättung](patch.md), [#52](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/52) · `a744b2b` |
| `fourier` | 6 STEM-Zellen | [Gitterfit mit eigener Gaußglättung als Rückfall](fourier.md), [#50](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/50) · `df84877` |

Für jede der fünf Rotationen gilt der [v3-Vertrag](EVALUATION.md). Im äußeren Fold k liegen alle Prüfbilder. Fold (k+1) mod 5 ist ausschließlich für die Streuung reserviert. Die übrigen drei Folds liefern die inneren Vergleiche. Alle Masken und Replikate einer Herkunftsgruppe bleiben zusammen. Die [Trennung von Auswahl und Prüfung](https://scikit-learn.org/stable/auto_examples/model_selection/plot_nested_cross_validation_iris.html) begrenzt die [Verzerrung durch Auswahl](https://jmlr.org/papers/v11/cawley10a.html). Die frühere Parameterwahl der Basismethoden schränkt die Aussage dennoch ein.

1. Pro innerem Fall die NRMSE auf H mit der Spannweite vor der Zusatzmaske berechnen. Replikate je Bild und Zusatzmaskentyp mitteln, dann die Bilder. Die kleinste mittlere NRMSE gewinnt. Ein unerwartet fehlender, doppelter oder ungültiger Kandidat bricht den Vergleich ab. Außerhalb von STEM fehlt Fourier planmäßig.
2. **Lookup** wählt ab vier gepaarten Fällen aus vier oder mehr Herkunftsgruppen den Zellensieger. Darunter gilt der Kanalsieger. Diese Schwelle verhindert, dass die fünf Wiederholungen eines Bildes als fünf unabhängige Belege zählen. Die sechs KPFM-Train-Bilder bilden nur drei Paare. Ohne jede Kanalstütze wäre `axes` die Rückfallregel.
3. **Kanal** hält den inneren Gewinner über sechs gleich gewichtete Masken je Datensatz fest. **Fest** verwendet eine einzige Methode mit dem besten Mittel über alle 30 Zellen. Für diese Rolle kommen nur die vier überall verfügbaren Verfahren infrage. Beide Entscheidungen entstehen pro Rotation neu auf Train.
4. Der Runner passt für jedes Verfahren und jede Rotation die relative Kanalstreuung `constant` auf Calibration an. Für Lookup gilt die gewählte Tabelle bereits während der Kalibrierung. Die Auswertung benutzt die neun unveränderten Metriken des Frameworks. Bei Full werden die Replikate je Bild und Maske, dann die Bilder über alle Rotationen und zuletzt die 30 Zellen gleich gewichtet.

## Vorhersagen für #35

Die zwei Full-Läufe der Basismethoden bilden den gemeinsamen lokalen Bestand. **15.210 Mittelwerte** decken die 3.660 unterschiedlichen Fälle ab. Jeder Fall hat vier Kandidaten, 570 STEM-Fälle zusätzlich Fourier. Die zweite Achsenreferenz im Fourier-Lauf stimmt für alle 570 Fälle bitgenau mit der ersten überein und zählt nur einmal. Die Zuordnung wurde für alle fünf Rotationen über den Trainingsleser geprüft.

| Äußerer Fold | Innere Folds | Train-Fälle | Train-Herkunftsgruppen | Calibration | Prüf-Fälle | Geprüfte Mittelwerte auf diesen Fällen |
|---:|---|---:|---:|---:|---:|---:|
| 0 | 2, 3, 4 | 2.220 | 57 | 1 | 720 | 3.000 |
| 1 | 0, 3, 4 | 2.220 | 58 | 2 | 720 | 3.000 |
| 2 | 0, 1, 4 | 2.220 | 57 | 3 | 720 | 2.970 |
| 3 | 0, 1, 2 | 2.160 | 55 | 4 | 720 | 3.000 |
| 4 | 1, 2, 3 | 2.160 | 55 | 0 | 780 | 3.240 |

Der [Index](../research/lookup_oof.py) übernimmt die Aufteilung von [`runner.split`](../trustfill/runner.py). Dadurch bleiben die geprüften Bildpaare und die ursprünglichen fünf Folds exakt erhalten. Eine neue Aufteilung mit [GroupKFold](https://scikit-learn.org/stable/modules/generated/sklearn.model_selection.GroupKFold.html) würde diese feste Rotation nicht garantieren. Die Bibliotheken der Offline-Umgebung reichen aus.

- `$OUT/lookup/oof/index.json` enthält Manifest, Seed, Kandidaten, Parameter, Commit- und Dateihashes, die beiden Laufnamen und Prüfsummen für `0.json` bis `4.json`. Jede dieser fünf Dateien enthält genau die Fälle des jeweiligen zurückgehaltenen Folds. Die Schlüssel sind vollständige Fall-IDs. Zu jedem Fall gehören Gruppe, Bild, Kanal, Maske, Replikat, Fold, abgeleiteter Seed, Prüfsumme von H und `members`.
- Pro Mitglied stehen der Pfad relativ zu `$OUT`, der SHA-256 des Mittelwerts samt Form und die auf H nachgerechnete NRMSE bereit. Die NPZ-Dateien bleiben in den Full-Läufen. Dort ist auch die kalibrierte Streuung der jeweiligen **anderen** Rotation gespeichert. Diese Streuung und der zugehörige CRPS dürfen nicht in das Training einer neuen Rotation gelangen. Der Leser öffnet mit [NumPy](https://numpy.org/doc/stable/reference/generated/numpy.load.html) nur `mean` ohne Pickle.
- Für den äußeren Fold k liest `inner_rows` nur die drei inneren Dateien. Jeder eingefrorene Adapter berechnet sein Mittel ausschließlich aus dem maskierten Einzelbild. Dadurch ist seine Vorhersage unabhängig von der Wahl der übrigen Bilder für eine Rotation. Der Index akzeptiert keine trainierten Basismodelle oder Checkpoints. Bei solchen Modellen müssten zusätzlich je äußerem Fold neue innere Vorhersagen ohne dessen Prüf- und Kalibriergruppen erzeugt werden.

Beispiel für einen lesenden Zugriff aus dem Repository-Stamm. Die lokale Ablage ist über die Umgebungsvariablen `OUT` und `SOURCE` wählbar.

```python
import os
from pathlib import Path
from research.lookup_oof import dataset, inner_rows, load_mean, settings
from trustfill.adapters import make_input

root = Path(os.environ["OUT"])
cases = dataset(Path(os.environ["SOURCE"]), root)
seed = settings()["seed"]
for case, members in inner_rows(root, cases, mode="full", fold=0):
    x = make_input(case, {}, seed)
    means = {name: load_mean(root, m) for name, m in members.items()}
    losses = {name: m["nrmse"] for name, m in members.items()}
    # Nur sichtbare Eingabedaten und zulässige Vorhersagen für Merkmale.
    # losses sind Zielwerte. Fall-, Bild- und Gruppen-IDs dienen nur der Zuordnung.
```

Der [Trainingsschritt](../research/lookup_fit.py) erzeugt unter `$OUT/lookup/<Modus>/<Fold>/` das JSON-Modell `model.pt` neben `training.json` mit Trainingsbildern, Gruppen, Fallzahl und Prüfsummen. `selection.json` enthält die inneren Werte und Ränge aller Mitglieder samt Stützung jeder Zelle. Die drei generierten Runner-Konfigurationen referenzieren direkt das Modell des jeweiligen Folds. Alle lokalen Daten, Vorhersagen und Checkpoints bleiben außerhalb von Git.

## Prüfungen und Aufwand

Der Lauf mit den vier allgemeinen Kandidaten beruht auf `3e68612`, der STEM-Lauf und die Lookup-Läufe auf `d1f23d4`. Basis ist `7873e16` mit den drei oben genannten Ergänzungen. Alle fünf Aufrufe liefen auf sauberem Quellstand. Die Vorhersagen wurden in der eigenen Ablage erzeugt. Die Full-Läufe der Kandidaten heißen `full-93368b7091a348a9` und `full-fc8c684e685625f9`. V3-Manifest `a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615`, Seed 152026.

| Modus | Lookup-Lauf | SHA-256 der sortierten Prüf-IDs, jeweils mit abschließendem LF |
|---|---|---|
| Quick | `quick-d38d2aa8ab295831` | `0ca354ffdd83ba5145fc040dfb8d48bdf216834ea19b6cb6ded49cf6ec602261` |
| Standard | `standard-8333199a02bf359f` | `dc6e5098b5c0c4c7c49ae03f8f6a31af147a282cbaf52049b0a4679fa46808bf` |
| Full | `full-e644e48c5b747453` | `2cfd5b3a51930dcbab93ed0fc7c5111ddf8386996f7f9aa517d486805471dc9f` |

- 176 Tests bestanden, darunter [elf Lookup-Tests](../tests/test_lookup.py) zu Rollentrennung, Mindeststützung, Integrität, Kalibrierung und Rückfällen. Ruff und `pip check` bestanden. Keine fehlenden oder fehlerhaften Paare. PSNR bleibt auf 100 dB begrenzt.
- Für Standard stimmen alle 3.600 Mittelwerte und alle 2.880 Streuungen der Kontrollen bytegenau mit dem jeweils passenden Kandidaten überein. Alle neun Metriken der Kontrollen stimmen ebenfalls überein. Zwischen Standard und Full Fold 0 sind die 1.440 Vorhersagen für Lookup und `axes` samt Metadaten, Splits, Kalibrierungen und Metriken identisch. Für jede Rotation wurden die Lookup-Entscheidungen nur aus Train nachgerechnet, die Streuungen separat nur aus Calibration.
- Die Inferenzzeiten summieren die gespeicherten `inference_s` der Prüffälle. Bei Treffern im Rohcache zählt die ursprüngliche Rechenzeit. Bei den aus Einzelvorhersagen zusammengesetzten Full-Kontrollen ist es die Summe der jeweiligen Kandidatenzeiten. Die parallelen Arbeiten an #34 und #38 können die Zeiten verzerren.
- Einschließlich Kalibrierung und Runner-Bericht dauerten Quick 18,00 s, Standard 385,45 s und Full 470,97 s. Die beiden Kandidatenläufe davor dauerten 1118,61 s und 34,49 s, Indexaufbau 21,45 s und Tabellenbildung 3,64 s. Linux, Ryzen 7 5800X, ein Worker und ein Rechenthread, Python 3.14.4, NumPy 2.5.5, SciPy 1.18.1.
- Höchste gemessene Prozess-RSS 493,3 MiB, keine GPU. Die lokale Ablage belegt rund 18,8 GiB. Um im Budget zu bleiben, wurden 7.320 redundante Rohcache-Kopien von NLM und PatchMatch nach Bytevergleich der Mittelwerte, Metadaten und Inferenzzeiten entfernt. Sämtliche Standard- und Full-Vorhersagen blieben erhalten. Ein neuer Lauf mit allen Rohkopien braucht etwa 2,1 GiB zusätzlich.

## Reproduktion

Voraussetzungen gemäß [Offline-Anleitung](OFFLINE.md). Die Bash-Befehle laufen vom Repository-Stamm aus. `SOURCE` und `OUT` können vorab gesetzt werden. Der Runner bildet die Laufnamen aus der jeweiligen Umgebung und Konfiguration. Die Funktion liest den aktuellen Pfad aus seiner Ausgabe. Für eine reine Weiternutzung in #35 genügen die vorhandene Datenablage, der Index und die beiden Full-Läufe der Basismethoden.

```bash
set -eo pipefail
export SOURCE="${SOURCE:-challenge/data}" OUT="${OUT:-runs/issue-37}"
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1 CUDA_VISIBLE_DEVICES=""
python -m pytest -q
python -m trustfill prepare --source "$SOURCE" --root "$OUT"
manifest=a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615
test "$(cat "$OUT/dataset/manifest.sha256")" = "$manifest"

lookup_run() {
  local mode="$1" config="$2"
  python -m trustfill run --source "$SOURCE" --root "$OUT" --workers 1 --no-plots \
    --mode "$mode" --config "$config" | tee "$OUT/lookup-run.log"
  lookup_dir=$(sed -n "s/ $manifest\$//p" "$OUT/lookup-run.log")
  test -f "$lookup_dir/run.json"
}

lookup_run full configs/lookup_candidates.json
common="$lookup_dir"
lookup_run full configs/fourier.json
python -m research.lookup_oof --source "$SOURCE" --root "$OUT" --common "$common" --fourier "$lookup_dir"
python -m research.lookup_fit --source "$SOURCE" --root "$OUT"
for mode in quick standard full; do
  lookup_run "$mode" "$OUT/lookup/$mode.json"
  python -m research.lookup_report "$lookup_dir" --source "$SOURCE"
done
```

Der Runner berechnet in Quick und Standard alle fünf Vergleichsverfahren direkt. In Full führt er Lookup und `axes` aus. Die Auswertung übernimmt zusätzlich die Glättung und die beiden festen Kontrollen aus den jeweils passenden Full-Einzelvorhersagen. Das ist bei `constant` exakt, weil für einen festen Kandidaten je Kanal alle sechs Masken dieselbe Methode und dieselben Kalibrierbilder verwenden. Quick hat eine kleinere Kalibrierstichprobe und verwendet durchgehend die eigenen Werte.

Unter `<Lauf>/lookup/paired/` stehen die gemeinsamen Tabellen des zentralen Reporters mit allen neun Metriken. `lookup/comparison.json` ergänzt Laufzeiten, Fall-Hashes, Ränge, Pfade und gepaarte Differenzen. Zahlenpaare darin haben die Reihenfolge NRMSE, CRPS. `rotations` enthält die inneren und die rein beschreibenden äußeren Ränge je Zelle. `paths` trennt Wahl, gewählte Methode, Falltyp und Pixelpfad. `leave_one_group_out` zeigt die Spannweite der Full-Differenz beim Auslassen jeweils einer Herkunftsgruppe aus dem Vergleich. Die Vorhersagen und Entscheidungen bleiben dabei fest.
