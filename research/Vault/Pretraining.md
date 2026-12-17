# Philipps Auswahl fürs Vortraining

[Einstieg](Start.md) · [Katalog der 24 recherchierten Quellen](Trainingsdaten.md) · [Entwicklungsplan](../../docs/DEVELOPMENT.md)

**Stand 16.12.2026.** Quelle ist Philipps Teambericht `pretraining-datasets.md`. Er priorisiert nach Ähnlichkeit und Duplikatprüfung. Aussagen zu Messungen, Filtern und Lizenzen stammen aus dem Bericht. Ein Gewinn durch Vortraining ist offen. Der breitere Katalog bleibt Literaturrecherche. Für die Evaluation sind keine externen Dateien erforderlich.

## Ausschlüsse vor jedem Download

- Laut Philipp enthalten DTMicroscope und die Graphen-Sammlungen von Austin Houston (Zenodo 19965490 und 20040988) zusammen Originale zu **49 der 122 Challenge-Bilder**. Diese Quellen und abgeleitete Ausschnitte aus Training, Kalibrierung, Modellwahl und Referenzbenchmark ausschließen. Keine Suche nach den fehlenden Originalwerten. Die Zahl wurde hier nicht unabhängig nachgeprüft.
- afMLevel und Adaptive Filtering stuft Philipp wegen der gemessenen Unterschiede als ungeeignet für diesen Versuch ein. Die früheren Vorschläge im Katalog sind damit für den Hackathon zurückgestellt.
- Für PFM und KPFM fand Philipp unter den geprüften Quellen keinen passenden Kandidaten. Zunächst nur die eigenen Trainingsgruppen verwenden. Transfer eines AFM-Checkpoints wäre ein separater Versuch.

## Kandidaten aus dem Bericht

| Quelle | Umfang und Bezug | Verwendung und Grenzen |
|---|---|---|
| [MoS₂, Moses und Reinhart (2023)](https://zenodo.org/records/8432222) | 262 AFM-Bilder, 224 × 224, drei Wachstumstemperaturen. `MoS2_analysis_processed_data.pkl`, 105 MB. CC BY 4.0 laut Bericht. | AFM-Höhe und Topografie. Rauheit ähnlich, Flocken unterscheiden sich von Domänen und Körnern. Pro Bild auf 0–255 skaliert, keine absoluten nm. Bevorzugt geprüften numerischen Export beziehen. Fremde Pickles können Code ausführen. Keine unkontrollierte Deserialisierung im Trainingsprozess. |
| [La-dotiertes BaSnO₃, Parker, Lee et al.](https://doi.org/10.5281/zenodo.23348710) | 11 Scans von sechs Proben, `AFM.zip`, 53 MB. CC BY 4.0 laut Bericht. | Kleine Ergänzung zu MoS₂ für AFM-Höhe. Proben geschlossen halten und nicht übergewichten. |
| Simuliertes Graphen | 300 selbst erzeugte Gitter, erweiterbar, 256 × 256 | STEM einschließlich großer `lakes` und `cutoff`. Orientierung, Gitterabstand, Defekte und Rauschen variieren. Transfer auf die zweite geordnete Struktur getrennt beurteilen. |
| [Warwick, Ede (2020)](https://doi.org/10.5281/zenodo.3689490) | `96x96_stem_crops.npy`, ca. 729 MB, erwartete Form (19769, 96, 96, 1). CC BY 4.0 laut Bericht. | Originalausschnitte ohne Verkleinerung. Nach Ausschluss von Wiederholungen, leeren, gitterlosen und Hellfeldbildern blieben laut Philipp 4.663. In einer Stichprobe fehlte bei rund einem Fünftel weiterhin ein klares Gitter. Nur Einzelpixel, Blobs und beide Linienarten. Bei 77 fehlenden Zeilen eines 256er-Scans reicht der Kontext nicht. |

## Geplanter Vergleich bei freier Rechenzeit

1. Vor dem Zuschneiden nach Herkunft, Probe und Sitzung trennen. Quelle, Version, Lizenz, Prüfsummen, Zitation und Veränderungen dokumentieren. Daten und Checkpoints ausschließlich lokal unter ignorierten Pfaden halten. Bei unklarer Herkunft aussetzen.
2. Philipp schlägt für externe AFM-Rohbilder Ebene und Zeilenmedian, zweifache Vergrößerung und 256er-Ausschnitte vor. Vorher Bearbeitungsstand prüfen. Challenge-Bilder sind bereits nivelliert. STEM ohne diese Nivellierung in Originalskala belassen.
3. AFM und STEM getrennt vortrainieren. Zulässige Masken gleich häufig ziehen. Eingabestatistiken nur aus sichtbaren Pixeln, Verlust nur auf zusätzlich verborgenen Messungen. Keine Referenz- oder Validierungsbilder für die Anpassung verwenden.
4. A trainiert nur auf den Challenge-Trainingsgruppen. B startet mit externem Checkpoint und wird auf denselben Gruppen mit kleinerer Lernrate angepasst. Optional den externen Checkpoint auch direkt vergleichen. Gleiche Architektur, Zielmasken, Kalibrierungs- und Validierungsfälle. Zeitaufwand separat nennen.
5. Bei fehlendem Vorteil auf der lokalen Validierung oder schlechterer Strukturtreue A behalten. Auswirkung auf CRPS, NRMSE, Überdeckung und Gitterdefekte bzw. Kanten berichten. Vor einer Einreichung Bedingungen für externe Daten und Gewichte klären.

## Verfügbarkeit und Gruppierung

Philipps Paket vom 16.12. enthält nun auch den Detailbericht, die Aufbereitungslogik und vier vorbereitete NPZ-Dateien. Die [Anleitung zum Import und Nachbau](../../pretraining/README.md) beschreibt beide Wege. Die Bilddaten bleiben lokal. Die Quellenangaben und Filterentscheidungen beruhen auf dem Bericht, ein Trainingseffekt wurde noch nicht gemessen.

Laut Philipps `report.md` stammen die 19 Challenge-STEM-Bilder aus nur zwei Frames mit 15 bzw. vier Kacheln. Eine unabhängige Dreiteilung nach Frame ist somit unmöglich. Ein Vergleich auf einzelnen Kacheln bleibt explorativ. Für eine Prüfung auf dem jeweils anderen Frame sind die konkreten Zuordnungen nötig. Sie fehlen im Paket. Auch die 24 von 42 AFM- und PFM-Aufnahmen in einer verketteten Ähnlichkeitsgruppe sind ein Hinweis auf Abhängigkeit, kein Beweis identischer Proben. Die externen `sample_ids` lösen diese Frage nicht.
