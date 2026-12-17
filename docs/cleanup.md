# Prüfung der Auswertungen und Tests für #98

**Alle 15 Berichtsausgaben blieben bytegleich.** Die gekürzte Testsuite
erkennt alle 82 gezielten Mutationen, vier mehr als zuvor. Die elf Dateien
des Pakets `regionweight` (`9fac3fa0…`) blieben unverändert. Drei frisch berechnete
Originale stimmen bitgenau mit dem Paket überein.

Die [acht reproduzierten Befunde](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/98#issuecomment-7800042605)
bleiben separat zu klären. Bei #78 wurden in 103 von 610 Scanlinienfällen
Teilzeilen ergänzt. Bei #76 weicht die Herkunftskennung des Zwischenspeichers
ab. Alle 36.600 gespeicherten inneren Vorhersagefelder stimmen mit einer
Neuberechnung überein. Das Paket berechnet diese Prüfungen ohne Zwischenspeicher.

Vor den Änderungen wurden Konfigurationen, Quelllisten, gespeicherte
Prüfsummen und Kataloge abgeglichen. Die 239 gesperrten Projektdateien sind
bytegleich. Für alle 25.841 erfassten Konfigurations- und Nachweisdateien
stimmen Umfang, Änderungszeit und SHA-256 mit dem Ausgangsstand überein.

## Was sich geändert hat

[Die fünf Berichte](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/99)
teilen die Prüfung der Laufzuordnung und die Berechnung gepaarter Kennzahlen.
Drei davon verwenden auch denselben Leser für die Kalibrierwahl. Die
Falltabellen, die Vergleichsdateien und die Textausgaben zu #76, #77, #78,
#79 und #93 umfassen zusammen 101.546.356 identische Bytes.

Die Tests verwenden gemeinsame synthetische Fälle und prüfen beispielsweise
den einfachen und den erweiterten Vorhersagespeicher mit denselben gesperrten
Folds. Bei beschädigten Paketen durchlaufen die Tests die lokale Prüfung
einschließlich der Array-Inhalte, auch bei neu berechneten Prüfsummen.

| Messung | Ausgangsstand `1b10a7f` | Nur Berichte `ac40f97` | Nur Tests `cfb9c1c` |
|---|---:|---:|---:|
| Python-Zeilen der betroffenen Berichte | 2.524 | 2.409 | 2.524 |
| Python-Zeilen in `tests/` einschließlich Hilfen | 12.724 | 12.724 | 12.267 |
| Testfunktionen | 508 | 508 | 496 |
| Bestandene Fälle mit allen optionalen Paketen | 760 | 760 | 751 |
| pytest ohne Coverage in Sekunden | 26,55 | 22,70 | 23,40 |
| `trustfill` · erreichte Zeilen von 1.810 | 1.591 | 1.591 | 1.591 |
| `trustfill` · erreichte Zweige von 710 | 563 | 563 | 564 |
| `examples` · erreichte Zeilen von 2.666 | 2.498 | 2.498 | 2.539 |
| `examples` · erreichte Zweige von 746 | 637 | 637 | 642 |

In allen 51 Dateien blieben die bisher erreichten Zeilen und Zweige erhalten.
Das gilt auch für die gemeinsame Prüfung beider Änderungen mit 751 Tests.
Die [82 Mutationen mit Reproduktion](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/98#issuecomment-7801799377)
prüfen alle Verfahren. Die vier zusätzlichen Treffer betreffen Gewichte, die
Trennung von Train und Calibration, einen manipulierten Seed und verdeckte
Werte bei der Torch-Normierung.

**Der Richtwert von 25 bis 40 % weniger Testzeilen wurde verfehlt.** Es
entfielen netto 457 Zeilen (3,6 %). Von 12.724 Zeilen waren 4.968 in 29
Dateien gesperrt. Die Untergrenze hätte 3.181 Zeilen oder 41 % des
bearbeitbaren Bestands erfordert. 227 von 294 bearbeitbaren Testfunktionen
erreichten mindestens eine sonst ungeprüfte Zeile oder Verzweigung in
`trustfill`, `examples` oder `research`. Auch derselbe Ausführungspfad kann
verschiedene Fehler aufdecken, etwa eine falsche Prüfsumme und einen
manipulierten Seed. Vorrang hatte der Erhalt dieser Prüfungen.

## Archivierte Vergleichswerte für #76

Archivierte **NRMSE / CRPS** bei `constant`, auf denselben Fällen. Gemittelt
wird über Wiederholungen, dann über Bilder und zuletzt über die gleich gewichteten Zellen.
Full umfasst 30 Zellen. Die Werte stammen aus dem bytegleichen Bericht.
Für das Abgabepaket gilt die separat gewählte Distanzkalibrierung.

| Auswahl | Fälle | regionweight | axes | harmonic | patch_smooth |
|---|---:|---:|---:|---:|---:|
| Full | 3.660 | 0,055662 / 0,035939 | 0,066813 / 0,043166 | 0,060021 / 0,037980 | 0,062635 / 0,040655 |
| 0 · Standard | 720 | 0,055906 / 0,036656 | 0,071539 / 0,047561 | 0,059568 / 0,038448 | 0,066786 / 0,044577 |
| 1 | 720 | 0,056728 / 0,036055 | 0,066604 / 0,041742 | 0,060851 / 0,038191 | 0,062341 / 0,039236 |
| 2 | 720 | 0,053353 / 0,034937 | 0,062139 / 0,040065 | 0,057926 / 0,036916 | 0,058252 / 0,037716 |
| 3 | 720 | 0,060079 / 0,038008 | 0,072279 / 0,045182 | 0,065361 / 0,040435 | 0,067707 / 0,042462 |
| 4 | 780 | 0,053484 / 0,034736 | 0,062456 / 0,041630 | 0,057751 / 0,036640 | 0,058911 / 0,039587 |
| Ohne STEM | 3.090 | 0,048568 / 0,031734 | 0,056866 / 0,036178 | 0,052715 / 0,033574 | 0,053626 / 0,034253 |
| Ohne Cutoff | 3.050 | 0,043253 / 0,029368 | 0,052334 / 0,034753 | 0,048329 / 0,031696 | 0,048473 / 0,032605 |
| STEM-Cutoff | 95 | 0,145382 / 0,088104 | 0,208532 / 0,143403 | 0,144423 / 0,087244 | 0,200867 / 0,136083 |

Die gespeicherten Inferenzzeiten für Full betragen 2.309,86 s mit
Zwischenspeicher für `regionweight` und 13,41 s für `axes`. Diese Zeiten
messen keinen vollständigen Live-Export. Einzelmessungen können durch
Systemlast und Dateicache schwanken. [Die Auswertung von #76](regionweight.md)
enthält weitere Kontrollen, Häufigkeiten und Rückfälle.

Fold 0 entspricht Rotation 1 und ist für STEM untypisch. Kalibriert wurde
jeweils auf dem folgenden Fold, nach 4 auf 0. Die Basiswerte für 0 und 1
waren bereits bekannt. Die Folds 2 bis 4 enthalten Bilder der ursprünglichen
Parameterwahl und sind nur beschreibend. Die 19 STEM-Kacheln stammen aus
zwei Frames. Aussagen über STEM bleiben explorativ.

## Lokal nachprüfen

1. Beide Änderungen einzeln gegen `1b10a7f` prüfen. Für die Zählung alle
   versionierten Python-Dateien unter `tests/` samt Leerzeilen verwenden.
   Gemessen mit Python 3.14.4, pytest 9.2.0, Coverage.py 7.18.0, Torch
   2.14.1, scikit-learn 1.10.0 und PyWavelets 1.10.0 auf der CPU.
   `python -m pytest -q` und anschließend
   `python -m coverage run --branch --source=trustfill,examples,research -m pytest -q`
   ausführen. Nach `python -m coverage json` pro Datei die Mengen
   `executed_lines` und `executed_branches` vergleichen.
2. Dieselben Quick-, Standard- und Full-Läufe mit dem v3-Manifest
   `a0640ec1…` verwenden. Die jeweiligen `research.*_report combine`-Aufrufe
   und für #79 `python -m research.holeweight_compare` nur mit umgeleiteter
   Ausgabe ausführen. Vor dem Modulimport beide Ziele von
   `trustfill.storage.save_json` auf frische temporäre Ordner umleiten,
   den ursprünglichen Serializer verwenden und stdout als UTF-8 auffangen.
   Je Stand `case_scores.json`, `comparison.json` und stdout mit `cmp`
   vergleichen. Laufverzeichnisse schreibgeschützt lassen.
3. `python -m research.official check "$PACKAGE" --source "$SOURCE"`
   prüft die fünf Kanäle aller 122 Originale lokal. Für die Live-Stichprobe
   aus `data._images` jeweils das erste Bild mit AFM-Höhe und Scanlinien,
   KPFM und Blobs sowie STEM und Cutoff wählen. Wie in
   [der Paketvorschau](../research/regionweight_finalist.py) die
   Standardkonfiguration mit `cached=False`, Fold 0, den Original-Seeds
   und der Kalibrierung aus `proposal.json` verwenden. `pack_channel` in ein
   leeres temporäres Verzeichnis schreiben lassen. Für Vollbild und
   Nutzdaten je Bild Form, Datentyp und Bytes von Mittelwert und
   Standardabweichung sowie die Vorhersagemetadaten vergleichen.

Die Prüfung blieb offline. Keine neue Modellwahl und keine offizielle Bewertung.
