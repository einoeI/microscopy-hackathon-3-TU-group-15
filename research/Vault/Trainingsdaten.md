# Externe Trainingsdaten für Trust the Fill

**Aktuelle Priorisierung vom 16.12.** [Philipps Bericht](Pretraining.md) grenzt den Katalog für das Team ein. Die Vorschläge zu afMLevel und Adaptive Filtering weiter unten sind zurückgestellt. DTMicroscope und Austin Houstons Graphendaten wegen Überschneidungen ausschließen.

[Start](Start.md) · [Methoden](Methoden.md) · [Pipelines](Pipelines.md) · [Rastersonden](Mikroskopie.md) · [STEM](STEM.md) · [Evaluation](Versuchsplan.md) · Stand 16.12.2026

**24 Quellen, unterschiedliche Verwendungszwecke.** Vollständige Messkarten eignen sich zum Training mit künstlichen Lücken. Spektren und Roharchive erfordern zuerst die Extraktion des passenden Kanals. Simulationen mit bekannten Defekten helfen zu prüfen, ob eine Rekonstruktion Fehler im Gitter verdeckt. Für einen reinen Selbstvergleich auf sichtbaren Challenge-Pixeln sind externe Daten optional.

| Gesuchte Information | Beispiele aus dem Katalog |
|---|---|
| Quantitative AFM-Höhen | afMLevel für viele Höhenbilder, PZT und PMN35PT für verwandte Materialien |
| PFM-Wandprofile | Amplitudenexporte der Queen’s University Belfast und IBW-Rohdaten. Band-Excitation-PFM erfordert zusätzliche Signalverarbeitung. |
| Topografie und KPFM | Adaptive Filtering für viele Potentialbilder, Lichtwechsel und WS₂-Mikrobänder für spezifische Kontraste |
| Atomare Gitter und Defekte | Warwick und STEM-Bank-26 für experimentelle Texturen, ORNL für Graphen, Atomagined und Aalto für Simulationen |

Die neun bisherigen Quellen stehen in den ersten beiden Datentabellen. Die 15 Ergänzungen sind nach Messkanal gruppiert. Die Lizenzangaben geben den Stand der verlinkten Kataloge wieder. Eignung, Unabhängigkeit und tatsächliche Zahl verwendbarer Karten sind davon getrennte Fragen.

## Auswahl nach Messkanal

| Challenge | Quelle | Bestand und Zugang | Sinnvoller Einsatz |
|---|---|---|---|
| `afm_height`, `topography` | [Heath AFM Lab · afMLevel](https://huggingface.co/datasets/Heath-AFM-Lab/afMLevel-data) | 2.001 Trainings- und 164 Testbilder, Rohbild und nivellierte Version als Float32-TIFF in nm, 128 bis 1.024 Pixel pro Achse, dazu CSV-Masken. CC BY 4.0. | Vortraining mit selbst erzeugten Löchern. Die CSV-Dateien markieren Vordergrund für die Nivellierung. Sie sind keine Ausfallmasken. Auch biologische Proben enthalten, daher auf dünnen Schichten separat prüfen. |
| `kpfm` | [Adaptive Filtering · Daten](https://doi.org/10.5281/zenodo.19588748) · [Projektbeschreibung](https://github.com/yang-1004/Adaptive_Filter) | Laut Projekt 13.218 vorselektierte TIFFs in [data.zip](https://zenodo.org/records/19588748/files/data.zip), 2,07 GB komprimiert. [Datenlizenz CC BY 4.0](https://api.datacite.org/dois/10.5281/zenodo.19588748). | Größter gefundener KPFM-Kandidat. An sichtbaren Messwerten trainieren. Vorher Einheiten, Skalierung, Wiederholungen und etwaige Bildausschnitte prüfen. Die Aufnahmen enthalten Rauschen. |
| `pfm_amplitude`, `afm_height` | [PZT und PMN35PT · Keramikpulver](https://zenodo.org/records/17377466) | Zwei IBW-Rohdateien und explizite Höhen-, Amplituden- und Phasen-TIFFs für 4 × 4 µm. [CC BY 4.0](https://api.datacite.org/dois/10.5281/zenodo.17377466). | Kleine, materialnahe Kontrolle von Wandprofilen. Rohkanäle bevorzugen. TIFFs vor Nutzung auf Farbskala, Beschriftungen und Quantisierung prüfen. |
| `stem` | [Warwick · 96×96 Electron Microscopy Images](https://zenodo.org/records/3689490) · [Begleitprojekt](https://github.com/Jeffrey-Ede/datasets) | 19.769 experimentelle STEM-Bilder im Ausgangskorpus. Ausschnitte und verkleinerte Bilder als separate NPY-Dateien mit je 728,8 MB. CC BY 4.0 für diese Zenodo-Version. | `96x96_stem_crops.npy` für lokale Muster. Verkleinerte Ansichten verändern die Gitterfrequenz. 96er-Ausschnitte reichen für lange 256er-Scanabbrüche kaum aus. Die separate TEM-Datei weglassen. |

### Frühere Stichproben vom 15.12.

- **AFM** · [Ein nivelliertes Trainingsbild aus einem festen Versionsstand](https://huggingface.co/datasets/Heath-AFM-Lab/afMLevel-data/resolve/fb789267281579edd6f228566ee782aed8fe4172/train/Levelled/train_levelled_0000.tiff) heruntergeladen und mit Pillow und NumPy gelesen. Ergebnis 512 × 512, Float32, alle Werte endlich, Bereich −5,390 bis +5,044 nm laut Einheit der Datenkarte. Die Karte nennt auch die zu zitierenden Ursprungsdatensätze.
- **PFM** · [Image0019.ibw](https://zenodo.org/records/17377466/files/Image0019.ibw) heruntergeladen. Die Kanalnamen enthalten `HeightRetrace`, `Amplitude1Retrace`, `Amplitude2Retrace`, `Phase1Retrace` und `Phase2Retrace`. Die Zuordnung der beiden Amplituden zum Challenge-Signal ist noch offen. Vor einem Training die Messkonfiguration prüfen und die Profile mit den veröffentlichten Amplitudenkarten vergleichen. Die Kanalnamen allein belegen keine quantitative Übereinstimmung.
- **KPFM und Warwick** · Archivnamen, Größen und Lizenzangaben anhand der Repositorien geprüft. Die Anzahl der KPFM-Dateien stammt aus der Projektanleitung. Die großen Archive wurden nicht entpackt oder auf Duplikate geprüft.

## Weitere Datensätze für gezielte Tests

| Quelle | Warum interessant | Einschränkung |
|---|---|---|
| [PRX Energy · KPFM unter Beleuchtungswechsel](https://doi.org/10.5281/zenodo.15235592) · [Dateibeschreibung und Lizenz](https://api.datacite.org/dois/10.5281/zenodo.15235592) | `raw_data_fig02b` enthält aufeinanderfolgende KPFM-Messungen im Dunkel–Licht–Dunkel-Zyklus. `raw_data_fig01ab` enthält AFM-Topografie. CC BY 4.0. | Test auf geänderten Potentialkontrast. Zeitreihe geschlossen zurückhalten. Die ROI-Kurven aus 02c und 03d sind keine Bilder. |
| [Dryad · NaNbO₃-Dünnschichten](https://datadryad.org/dataset/doi%3A10.5061/dryad.5dv41nsjf) | Vertikale und laterale PFM- sowie AFM-IBW-Dateien für 25, 80, 125 und 185 nm Schichtdicke. Interessant für einen Materialwechsel. [CC0](https://api.datacite.org/dois/10.5061/dryad.5dv41nsjf). | Gleiche Schichtdicke beweist keine räumliche Registrierung. Kanalbezeichnungen und Scanorte vor Einsatz prüfen. |
| [Agar et al. · ferroelastische Wände](https://zenodo.org/records/3471554) | Rohdaten der Band-Excitation-PFM, `Data_Zipped.zip` mit 1,68 GB. Geeignet für einen späteren Vergleich verschiedener Amplitudenextraktionen. | Frequenzabhängige Antwort zuerst fachlich auf eine Karte reduzieren. [Zenodo](https://zenodo.org/api/records/3471554) nennt `other-open`. Konkrete Bedingungen vor Nutzung klären. |
| [Dyck · Graphene STEM Standard Datasets](https://doi.org/10.13139/ORNLNCCS/1773705) · [ORNL-Katalog](https://impact.ornl.gov/en/datasets/graphene-stem-standard-datasets/) | Hochauflösende Graphenbilder und Video der Schädigung bei 100 kV. [AtomAI](https://atomai.readthedocs.io/en/latest/_modules/atomai/utils/datasets.html) dokumentiert einen Graphen-Loader mit Metadaten. | Materialnah. Detektor, Nutzungsrechte und Herkunft abgleichen. Der alternative Zenodo-Abruf ließ sich nicht bestätigen. Ganze Videos trennen. Der Loader verwendet Pickle, daher nur mit überprüfter Herkunft einsetzen. |
| [Guo et al. · atomare Defekte](https://zenodo.org/records/5520169) | 116,6 MB mit Al- und ZrO₂-TIFFs sowie Nion-Dateien, darunter MoWTe₂. CC BY 4.0. | Stresstest für lokale Defekte außerhalb von Graphen. Prüfen, ob ein periodisches Modell Fehlstellen systematisch schließt. |

## Ergänzungen vom 16.12. · AFM, Topografie und KPFM

Für alle folgenden Ergänzungen wurden Publikationen, Dateiverzeichnisse oder Metadaten herangezogen. Die Messdateien wurden in dieser Recherche weder heruntergeladen noch in ein Training übernommen.

| Quelle | Was vorliegt | Mögliche Verwendung und Grenzen |
|---|---|---|
| [Dryad · Hybridperowskite](https://datadryad.org/dataset/doi:10.5061/dryad.zs7h44jkd) · [CC0](https://api.datacite.org/dois/10.5061/dryad.zs7h44jkd) | Rund 891 MB. Laut README enthalten AXZ-Dateien unter anderem AFM-Bilder. Unkomprimierte XML-Versionen liegen bei. | Materialnahe Korngrenzen. Höhenkanal aus den Daten extrahieren. Auf den PNG-Ansichten liegen teils Markierungen der Spektroskopie. Anzahl der Höhenkarten offen. |
| [WS₂-Mikrobänder](https://zenodo.org/records/17733854) · [Archivverzeichnis](https://zenodo.org/records/17733854/preview/2D%20WS2%20microribbons%20dataset.zip?include_deleted=0) | 3,8 GB, CC BY 4.0. TIFFs für Topografie, Oberflächenpotential und Austrittsarbeit sowie MATLAB- und TDMS-Dateien. | Kanten und räumlich korrelierte Kontraste auf einem anderen Material. Skalierung der TIFFs prüfen. Austrittsarbeit in eV und Oberflächenpotential in V auseinanderhalten. |
| [FAPbI₃-Solarzellen](https://zenodo.org/records/17513355) · [Publikation](https://pmc.ncbi.nlm.nih.gov/articles/PMC13080765/) · [DataCite](https://api.datacite.org/dois/10.5281/zenodo.17513355) | Die Arbeit erwähnt AFM und KPFM. Zenodo führt ein kleines Archiv von rund 518 kB. DataCite nennt CC BY 4.0. | Materialnaher Hinweis. Ob quantitative zweidimensionale Karten vorliegen, bleibt offen. Dateiinhalte und Lizenz der konkreten Dateien vor Nutzung klären. |
| [Oxford · Blei-Halogenid-Perowskite](https://ora.ox.ac.uk/objects/uuid:a39027fd-6ec6-47d0-9b64-c486cac36c9e) | `AFM.zip`, 68,2 MB. Als AFM-Rohbilder beschrieben, mit Gwyddion lesbar. Das Repositorium nennt „Other“. | Interessant für die Morphologie dünner Filme. Nutzungsbedingungen, Pixelmaß und Einheiten offen. |
| [La-Co-Ni-Oxidschichten](https://zenodo.org/records/15754300) · [DataCite](https://api.datacite.org/dois/10.5281/zenodo.15754300) | `AFM Data.zip`, 4,1 MB mit ausgewählten Topografien einer Materialbibliothek. DataCite nennt CC BY 4.0. | Vergleich verschiedener Zusammensetzungen. Format, Rohwertskalierung und Bedingungen der Einzeldateien noch prüfen. |
| [SimuScan · reale und synthetische AFM-Bilder](https://zenodo.org/records/17037230) · [CC BY 4.0](https://api.datacite.org/dois/10.5281/zenodo.17037230) | Graustufen-PNGs von Bakterien und geometrischen Objekten, teils mit Annotationen. | Kontrollierte Form- und Kantenfehler, Domänenwechsel. Die 8-Bit-Ansichten liefern keine gesicherten Höhen in nm. Objektmasken von Ausfallmasken trennen. |
| [SPIDER · HS-AFM](https://zenodo.org/records/21744776) · [Studie](https://www.nature.com/articles/s41467-026-76973-8) · [CC BY 4.0](https://api.datacite.org/dois/10.5281/zenodo.21744776) | Hochgeschwindigkeits-AFM-Rohdaten. Die Studie verwendet Redundanz zwischen Hin- und Rückscan. | Selbstüberwachung bei ausgelassenen Zeilen. Beide Richtungen und benachbarte Zeitpunkte zusammenhalten. Eine zweite Messrichtung steht der Challenge-Pipeline nicht automatisch zur Verfügung. |

## Ergänzungen · PFM

| Quelle | Was vorliegt | Mögliche Verwendung und Grenzen |
|---|---|---|
| [Queen’s University Belfast · LiNbO₃](https://doi.org/10.17034/87e753f4-810e-45d6-9a8b-a43815aed2cd) · [CC BY 4.0](https://api.datacite.org/dois/10.17034/87e753f4-810e-45d6-9a8b-a43815aed2cd) | Benannte Amplitudenexporte `PFM_Amp_Fig1e.txt`, `PFM_Amp_fig3e.txt` und `Fig_S3a_PFM_Amp.txt` sowie Phaseninformationen. | Kandidat für Wandprofile ohne vorherigen Spektrenfit. Abmessungen, physikalische Einheit und mehrfach abgebildete Regionen prüfen. |
| [Band-Excitation-PFM · PZT 20/80](https://zenodo.org/records/7774788) · [CC BY 4.0](https://api.datacite.org/dois/10.5281/zenodo.7774788) | `PZT_2080_raw_data.h5`, rund 1,7 GB. Ferroelektrische Dünnschicht mit Domänenstruktur. | Erst definieren, wie aus jeder Frequenzantwort eine vergleichbare Amplitude entsteht. Unterschiedliche Auswerteverfahren können selbst den Wandkontrast verändern. |
| [Mask or Enhance · SSRPFM](https://zenodo.org/records/7468009) · [CC BY 4.0](https://api.datacite.org/dois/10.5281/zenodo.7468009) | HDF5 für On-Field und Off-Field mit je etwa 52 MB sowie `SSRPFM_SurfaceScans.h5` mit 4,2 MB. | Spannung und Messmodus getrennt betrachten. Mehrere Spannungszustände derselben Probe sind abhängige Messungen. |
| [Cambridge · HfO₂](https://doi.org/10.17863/CAM.127881) · [Metadaten](https://api.datacite.org/dois/10.17863/CAM.127881) | Der Katalog nennt CC BY 4.0. PFM, TEM und elektrische Messungen mit README je Ordner. | Materialwechsel. Aus den Beschreibungen zuerst zweidimensionale Amplitudenkarten identifizieren und mögliche Ausnahmen für Einzeldateien beachten. |

## Ergänzungen · STEM

| Quelle | Was vorliegt | Mögliche Verwendung und Grenzen |
|---|---|---|
| [STEM-Bank-26](https://huggingface.co/buckets/ghollyer/STEM-Bank-26) · [Publikation, Abschnitt 5](https://arxiv.org/html/2610.36086v1) · [Metadatenwerkzeuge](https://github.com/ghollyer/STEM-Bank-26) | 37.921 experimentelle STEM-Bilder, 1.095 Proben und 1.499 Sitzungen, insgesamt 929 GB inklusive weiterer Messdaten. Laut Autoren CC BY 4.0. | Anhand der Metadaten HAADF, Vergrößerung und passende Materialien auswählen. Nicht jede Aufnahme ist ein atomares HAADF-Bild. Nach Probe gruppieren. |
| [ORNL · SMC 2021](https://smc-datachallenge.ornl.gov/2021-challenge-6/) · [Datensatzbeschreibung](https://api.datacite.org/dois/10.13139/ORNLNCCS/1771934) | `Graphene_CrSi.npy` enthält einen experimentellen Graphenfilm, `topo_defects.npy` Koordinaten ausgewählter Defekte. | Prüfen, ob ein Gittermodell Defekte verdeckt. Film als eine Gruppe behandeln. Detektortyp, Nutzungsrechte und Überschneidungen mit anderen ORNL-Daten offen. |
| [Atomagined](https://doi.org/10.18126/szeq-yde5) · [Autorenprojekt](https://github.com/MaterialEyes/atomagined) | 203.607 simulierte HAADF-Bilder mit 256 × 256 Pixeln aus 6.670 Strukturprototypen. PRISM-Simulationen mit nachgebildeten Störungen. | Periodische Strukturen und Vortraining. Randartefakte und Intensitätsskala beachten. Die Lizenz des [kleinen HF-Ausschnitts](https://huggingface.co/datasets/Stemson-AI/atomagined) belegt keine Freigabe des Gesamtkorpus. |
| [Aalto · Defekte in Silizium](https://zenodo.org/records/22708545) · [CC BY 4.0](https://api.datacite.org/dois/10.5281/zenodo.22708545) | Simulierte HAADF-Fokusserien mit Defektmasken und Atompositionen. Die Beschreibung nennt 201 × 201 Trainingsausschnitte und 19 Fokusebenen. | Kontrollierter Defekterhalt. Silizium hat eine andere Struktur als Graphen. Alle Ebenen desselben Volumens in derselben Gruppe halten. |

## So lässt sich der Zusatznutzen messen

1. **Herkunft sichern.** Pro Aufnahme DOI, Version, Lizenz, Originaldatei, Probe, Sitzung, Kanal, Pixelmaß, Einheit und Verarbeitung erfassen. Bei [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/) Urheber, Quelle, Lizenz und Änderungen dokumentieren. Daten getrennt vom Git-Repository halten.
2. **Überschneidungen ausschließen.** Die [Challenge](../../challenge/Introduction.md#references) verwendet unter anderem DTMicroscope-Beispiele und Daten aus dem Umfeld des CAMM Hackathon #10. Diese Quellen nicht als unabhängige Trainingsdaten zählen. Bei unklarer Herkunft Kandidaten auf den sichtbaren Bereichen nach Registrierung und linearer Intensitätsanpassung auf nahezu identische Ausschnitte prüfen. Verdächtige Serien ausschließen. Keine Referenzwerte in die echten Lücken kopieren.
3. **Zuerst aufteilen, dann zuschneiden.** Proben, Filme und Aufnahmesitzungen zusammenhalten. Rohbild und nivelliertes Bild sowie verschiedene Kanäle derselben Aufnahme gehören in dieselbe Gruppe. Für Warwick nur eine Ansicht pro Original nutzen, wenn keine gemeinsame ID vorliegt. Vorhandene Testsplits respektieren.
4. **Trainingspaare erzeugen.** Bei afMLevel mit den nivellierten Trainingsbildern beginnen. Aus großen Bildern 256 × 256 ausschneiden, kleine Bilder für lokale Aufgaben separat nutzen. Scanachse erhalten. Die sechs Maskengeometrien aus dem [Versuchsplan](Versuchsplan.md) auf vollständige Bereiche legen. Normalisierung nur aus sichtbaren Pixeln berechnen. Bei Änderungen des Pixelmaßes Wandbreiten und Gitterabstände kontrollieren.
5. **Drei Varianten vergleichen.** A trainiert nur mit zusätzlich maskierten Challenge-Messwerten. B verwendet nur externe Daten. C startet mit B und passt das Modell an dieselben internen Trainingsbilder wie A an. Architektur, Zielmasken, Testbilder und Bewertungsregeln konstant halten. Trainingszeit separat berichten. Unsicherheit für jede Variante auf denselben reservierten Zielbildern [kalibrieren](Unsicherheit.md). Bei wenigen Zielbildern die Testgruppen rotieren lassen.
6. **Entscheidung pro Kanal.** NRMSE, CRPS, 90-%-Abdeckung und Strukturfehler je Maskentyp gegenüber A ausweisen. Besonders prüfen, ob C bei seltenen Defekten oder langen Scanabbrüchen zu sicher wird. Erst dann über ein größeres Training entscheiden.

Die Prüfung bezieht sich auf öffentlich dokumentierte Datenquellen. Die lokale Aufgabenbeschreibung enthält keine ausdrückliche Regel zu externem Training. Für eine Wettbewerbseinreichung die geltenden Teilnahmebedingungen abgleichen und alle verwendeten Quellen offenlegen.
