# Gemeinsame Evaluierung für Trust the Fill

Planungsstand 16.12.2026 · [Arbeitsauftrag](DEVELOPMENT.md) · [Offizielle Aufgabe](../challenge/Introduction.md) · [Metrikdefinitionen und Quellen](../research/Vault/Versuchsplan.md)

Die [Offline-Implementierung](OFFLINE.md) setzt diesen Vertrag um. Dort stehen Aufrufe, das optionale Gruppenmapping, die Vorlagen und alle Dateiformate. Die [Startgewichte](../configs/ranking.json) sind für lokale Vergleiche bestimmt.

## Ein Datensatz, vier Rollen

Ausgangspunkt sind die fünf lokalen NPZ-Dateien und Manifeste in `challenge/data/`. Mit `challenge/scoring_client.py` nur `load_data` am expliziten Datenpfad verwenden. Fehlende Dateien benennen. Weder Notebook noch automatischen Download oder Serverkontakt auslösen.

| Rolle | Zulässige Nutzung |
|---|---|
| Train | Gewichte, gegebenenfalls internes Early Stopping, Augmentation und internes Lernen aus zusätzlich verdeckten Messungen. Zusätzliche externe Daten nach [Quellenprüfung](../research/Vault/Pretraining.md) als eigene Versuchsvariante. |
| Calibration | Die zu prüfende Konfiguration fixieren. Auf getrennten Bildern deren Fehler in eine Standardabweichung des fehlenden Messwerts übersetzen. |
| Validation | Methoden und Hyperparameter wie linear oder kubisch vergleichen. Jede Konfiguration erhält ihre eigene, ausschließlich auf Calibration angepasste Kalibrierung. Die Ergebnisse dienen der Entwicklung. |
| Offizielle Auswertung | Alle 122 Originaleingaben ohne Zusatzmasken. Die ursprünglichen Lücken haben nur auf dem Server bekannte Zielwerte. Lokale Entwicklung und offizieller Vergleich nutzen dieselben Aufnahmen, aber andere Zielpixel. |

Die **fünf vollständigen Beispiele** sind für separate Referenzmessungen und Abbildungen reserviert. Kein Training, Tuning, Kalibrieren oder Selektortraining damit. Erst mit echten numerischen Referenzen auswerten. `show_datasets()` stellt laut [Client](../challenge/scoring_client.py) eine PNG-Vorschau dar. Daraus keine Höhen, Potentiale oder Intensitäten zurückrechnen. Ohne Arrays den Benchmark als ausstehend melden. Geplant sind bis zu zehn unterschiedliche Masken pro Typ und Bild, maximal 300 Fälle aus fünf Bildern.

**Prüfstand 16.12.** Die fünf lokalen Challenge-Archive enthalten ausschließlich Masken und maskierte Bilder. Die übrigen lokalen NPZ-Dateien betreffen den früheren Selektionsversuch. Im Starter-Notebook, Client und den geprüften Ständen von `main`, `baseline/trustfill`, `dataset_exploration` und `jan` wurden keine quantitativen Beispielarrays gefunden. Der Referenzbenchmark blockiert keinen Entwicklungsmodus.

### Einmal gruppieren, dann maskieren

**Grenze des Entwicklungsbenchmarks** · Laut Philipps Herkunftsanalyse stammen die 19 STEM-Kacheln aus nur zwei Frames (15 + 4). Die Einzelzuordnung fehlt. Eine unabhängige 60/20/20-Trennung ist hier unmöglich. Die operativen Bild-Folds behalten wir für die Vergleichbarkeit. Auch weitere Abhängigkeiten über AFM/PFM-Nummern hinweg sind möglich. Das [Standardmapping](../configs/groups.json) hält fünf KPFM-Paare und zwei AFM-Paare samt PFM-Partnern zusammen. Eine lokale Datei kann weitere Gruppen verbinden und Folds vorgeben. Fehlende Rollen werden ausgewiesen.

Vor jedem Zuschnitt nach Probe, Messsitzung, Sequenz und zusammengehörigen Kanälen gruppieren. Alle Ableitungen bleiben in derselben Gruppe. Bei fehlenden Metadaten Bild als kleinste Einheit verwenden, AFM-Höhe und PFM gleicher Nummer vorsorglich gruppieren und die Annahme ausweisen. Keine Registrierung aus Nummern ableiten. Unbekannte Abhängigkeiten benennen. Fünf möglichst kanalbalancierte Gruppen A–E erstellen und Abdeckung ausgeben. Die sechs Prüfmasken entstehen erst danach je Bild.

| Rotation | Train | Calibration | Validation |
|---|---|---|---|
| 1 | C, D, E | B | A |
| 2 | D, E, A | C | B |
| 3 | E, A, B | D | C |
| 4 | A, B, C | E | D |
| 5 | B, C, D | A | E |

Dies ergibt näherungsweise 60/20/20 nach Gruppen. Kleine Kanäle wie KPFM bleiben empfindlich gegenüber einzelnen Aufnahmen. Gruppenzuordnung und tatsächliche Fallzahlen je Rolle vor dem Vergleich prüfen. Keine Gruppe aufbrechen, um Prozentziele zu treffen.

| Modus | Umfang | Aussage |
|---|---|---|
| `quick` | Rotation 1, je Kanal ein festes Validierungsbild mit sechs Zusatzmasken, je eine Realisierung. Bis zu zwei getrennte Kalibrierbilder je Kanal für die Unsicherheit. | 30 Gruppen als Funktionsprüfung. Keine Rangentscheidung. |
| `standard` | Rotation 1, alle Validierungsbilder, bis zu fünf feste Realisierungen je Typ. | Gemeinsames Entwicklungsranking. |
| `full` | Alle fünf Rotationen für Finalisten, identische Masken wie in Standard bei überlappenden Fällen. | Jedes Bild einmal außerhalb seines Trainings und seiner Kalibrierung vorhersagen. Maximal 122 × 6 × 5 = 3.660 Validierungsfälle. |

Trainingsfreie Verfahren können für die explorative Entwicklung auf allen 122 Bildern laufen. Ihre Vorhersagen sind bei identischen Eingaben und Parametern wiederverwendbar. Für das Ranking immer dieselben Validierungsfälle wie bei trainierten Verfahren verwenden. Kalibrierung je Rotation getrennt. Falls schon auf allen Bildern optimiert wurde, Ergebnisse als explorativ kennzeichnen. Full liefert nach Tuning auf denselben Bildern keine unabhängige Testschätzung.

## Zusatzmasken und reproduzierbare Fälle

Für eine Originalmaske M und einen geometrischen Vorschlag G ist **H = G ∩ sichtbar** die lokale Wahrheit mit bekannten Werten. Als Eingabe alle Pixel in M ∪ H verbergen und auf NaN setzen. Nur der Auswerter besitzt die Zielwerte auf H. Alle Vorfüllungen, Normalisierung, Patches und Fouriermerkmale dürfen nur die noch sichtbaren Werte nutzen. Für eine spätere innere Selbstprüfung I aus dem verbleibenden Bereich ziehen, anschließend I wieder einsetzen. H bleibt verborgen.

| Zusatzmaske | Startregel |
|---|---|
| `dropped_pixels` | Zufällig rund 30 % der sichtbaren Pixel. Kein Mindestabstand. |
| `blobs` | Kleine Kreise, Radius ungefähr 1–6 Pixel. Möglichst in intakten Regionen. |
| `lakes` | Wenige größere unregelmäßige Regionen. Möglichst zusammenhängend erhalten. |
| `random_lines` | Dünne Streifen in verschiedenen Richtungen. Überlappungen minimieren, Linienform wahren. |
| `scan_lines` | Rund die Hälfte der noch gemessenen Zeilen ziehen. Nur deren bekannte Pixel bewerten. |
| `cutoff` | Früherer Stopp entlang der Scanachse. Ab der Schnittlinie sämtliche Messungen zurückhalten. Bei ursprünglichem Abbruch darf H an M anschließen. |

Geometrie an den gelieferten Masken orientieren. Bei Blobs und Lakes aus einer begrenzten Zahl deterministischer Vorschläge möglichst wenig Kontakt zu M wählen. Keine garantierte Trennung bei dichter Originalmaske. Überlappung, zusätzliche Fläche, verbleibende Messungen und Kontakt zu M protokollieren. Leere Zielbereiche für alle Methoden einheitlich markieren. Bei Cutoff etwa 30 % des gemessenen Präfixes als Hauptfall, weitere eindeutig verschiedene Horizonte als Sensitivitätsanalyse. Identische Masken nicht als neue Replikate zählen. Fehler und Abdeckung nach Tiefe hinter dem Scanende zeigen.

**Manifest und lokaler Datensatz.** Einmal erzeugen und unveränderlich wiederverwenden. Pro Eingabe Dataset, Bild-ID, Gruppenschlüssel, Originalmaskenart, Zusatzmaskenart, Replikat, Geometrie, Generatorversion, Seed und Prüfsummen von Eingabe und Masken festhalten. Rotation und Rolle separat zuordnen. Stabile Seeds aus Fallidentität ableiten, unabhängig von Jobfolge, Methode, Modus und Prozess. Masken und Zielwerte bleiben lokal. Im Repo nur Generator, Parameter und Anleitung. Über Geräte hinweg per Manifest-Prüfsumme vergleichen.

## Vertrag für Methoden

| Komponente | Verantwortungsbereich |
|---|---|
| Training, optional | Train-Gruppen und Konfiguration ergeben einen lokalen Checkpoint. Ein vortrainierter Stand ist mit Quelle und Version zu erfassen. Für Interpolation entfällt dieser Schritt. |
| Eingabe an die Inferenz | Zweidimensionales maskiertes Messbild, boolesche Gesamtmaske mit True für fehlend, Kanal, aktuelle Aufgabenart, Konfiguration und Seed. Lokal bezeichnet die Aufgabenart H, offiziell die Originalmaske. Keine Zielwerte, Split-Rollen oder Bild-IDs als Merkmale. |
| Ausgabe der Methode | `mean` in Bildgröße und Originaleinheiten, Metadaten, optional `std_raw` oder Samples. CNN- und Tensorumwandlungen bleiben im Adapter. Eine Kaskade ist später eine einzige Methode. Die Vorstufe bleibt als Schätzung markiert. |
| Kalibrator | Erzeugt `std` in Originaleinheiten, auch für deterministische Methoden. Konstante bzw. distanzabhängige Unsicherheit und kalibrierte Modellstreuung vergleichbar machen. |
| Auswerter | Messwerte außerhalb der Maske unverändert einsetzen. Form prüfen, auf fehlenden Pixeln nach Float32-Konvertierung endliche Werte und positive Standardabweichungen verlangen. Auf H auswerten. Fehler mit Fall-ID ausweisen. |

**Erste Kalibrierung.** Pro Methode auf Calibration den RMSE in Einheiten einer aus der jeweiligen Eingabe sichtbaren Skala ermitteln. Je Kanal zunächst konstante relative Streuung. Die Varianten `mask` und `distance` ergänzen stufenweise die Maskenart und den Abstand zum nächsten Messwert. Die Distanzwirkung allein durch Vergleich dieser beiden Varianten messen. Bei wenigen Bildern auf breitere Gruppen zurückfallen. Im Zielbild in Messwerteinheiten zurückskalieren. Für native Streuung zunächst einen positiven globalen Faktor aus den standardisierten Kalibrierfehlern bestimmen. Rohwerte behalten. Die [Herleitung und Diagnosen](../research/Vault/Unsicherheit.md) beschreiben auch die Grenzen bei gemeinsamem Modellfehler.

## Auswertung und Rankings

Alle neun Kennzahlen gemäß [Versuchsplan](../research/Vault/Versuchsplan.md#was-der-server-bewertet) ausgeben. Lokale Ersatzspannweite ist die Spannweite vor Zusatzmaskierung, ausschließlich im Auswerter. Bei null auf eins setzen. Für die Metriken σ mindestens 10⁻⁶ dieser Spannweite, PSNR höchstens 100 dB. Bei SSIM nur Zentren auf H mit vollständig bekannten 7×7-Referenzfenstern ohne M verwenden. Am Bildrand wie in scikit-image spiegeln. Gültige Fenster zählen. Fehlende Werte mit Grund als NA ausweisen. Keine Ersetzung durch null oder durch die Vorhersage.

1. Pro Fall nur auf H rechnen. Wiederholungen erst je Bild und Zusatzmaskentyp mitteln, dann Bilder pro Gruppe. Bei Full Vorhersagen aller Rotationen auf Bildebene zusammenführen. Je Kanal sechs Masken gleich gewichten. Der interne Gesamtvergleich gewichtet alle 30 Gruppen gleich. Fehlende Gruppen sichtbar machen und kein vollständiges Gesamtergebnis vortäuschen.
2. Beide Rankings auf denselben Fällen. Primär NRMSE für den Mittelwert und normierter Gauß-CRPS für die probabilistische Rekonstruktion. Alle Rohmetriken und gepaarte Differenzen zur Referenz zeigen. Vergleichbare Kandidaten zusätzlich nach Strukturtreue und Kalibrierung beurteilen.
3. Interne gewichtete Übersicht als Entscheidungshilfe. Startwerte für die Rekonstruktion 70 % NRMSE und 30 % SSIM. Für die probabilistische Variante 40 % CRPS, 20 % NRMSE, 15 % SSIM, 15 % `calib_error`, 10 % `unc_err_corr`. NMAE, PSNR, Pearson und `coverage_90` ergänzend zeigen. Abdeckung gegen 0,90 prüfen. Dies sind Teamgewichte, keine offizielle Wertung.
4. Skalierung pro Gruppe. Fehlermaße unverändert als Verlust verwenden, SSIM und Korrelation in (1 − Wert)/2 umrechnen. Für jeden Verlust L und dieselbe feste Baseline B den Beitrag (B − L)/(B + L) bilden, bei zwei Nullen null. Höher ist besser, Gleichstand mit der Baseline ergibt null. Baseline ist Achseninterpolation mit Median bei fehlender Stütze, bei Cutoff Median, dazu je Kanal konstante kalibrierte relative Streuung. Keine Normalisierung am Kandidatenfeld. Gewichte und Referenz vor dem Vergleich versionieren.
5. Ist etwa SSIM für eine Gruppe geometrisch unmöglich, gemeinsamen verfügbaren Metriksatz und effektive Gewichte dokumentieren und für alle identisch normieren. Bei methodenspezifischen Ausfällen kein besseres Ranking durch Auslassen. Unvollständige Läufe separat ausweisen. Überdeckung und Fehler zusätzlich nach Randabstand, PFM-Wandprofilen oder STEM-Peaks prüfen, wo Referenzen vorliegen.

**Rankingkonfiguration.** Eine einzige versionierte, menschenlesbare Konfigurationsdatei für beide Gewichtssätze, Referenz, Metrikrichtungen und Skalierung vorsehen. Keine Gewichte im Modellcode. Unbekannte Kennzahlen, negative oder nicht endliche Gewichte und Summen ungleich eins mit klarer Meldung zurückweisen. Ein Agent muss eine neue Variante allein durch Änderung dieser Datei aus gespeicherten Rohmetriken berechnen können. Effektive Konfiguration, Versionskennung und Prüfsumme je Bericht speichern. Frühere Ranglisten erhalten. Vor dem Serververgleich die verwendete Version fixieren.

## Ergebnisse für spätere Vergleiche

Je Fall lokal unter `runs/` vollständiges `mean`, gegebenenfalls `std_raw`, kalibriertes `std`, Verweis auf Masken und Referenz, neun Metriken, Laufstatus und Zeit speichern. Laufmetadaten enthalten Codeversion, Software, Hardware, Parameter, Seeds, Trainings- und Kalibriergruppen, Checkpoint-ID und Ressourcenverbrauch. Cache-Schlüssel müssen Eingaben, Konfiguration und Trainingsstand unterscheiden. Veränderte Masken benötigen neue Vorhersagen. Pro Lauf eine maschinenlesbare Ergebnistabelle und kompakte 5×6-Übersicht vorsehen.

Später können dieselben Daten für selbstüberwachte Gewichtung und einen bildweisen Selektor dienen. Für das Selektortraining Basismodelle auf ausgelassenen Gruppen vorhersagen lassen. Für eine faire Bewertung des Selektors äußere Gruppen auch aus den Trainingsläufen seiner Basismodelle heraushalten. Eine einzige OOF-Tabelle allein garantiert diese Trennung nicht. Die vollständige Kombination separat kalibrieren. Keine Ensembleimplementierung im ersten Auftrag.
