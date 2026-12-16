# Trust the Fill · Entwicklungsplan und Übergabe

TU Gruppe 15 · Planungsstand 16.12.2026 · Alle Uhrzeiten in Wien

**Nächster Auftrag nach Freigabe zur Entwicklung** ist eine gemeinsame Offline-Evaluierung mit reproduzierbar erzeugten lokalen Fällen für alle 30 Gruppen. Die vier Teammitglieder können danach unabhängig Methoden ergänzen. Stand dieser Übergabe ist die Spezifikation. Implementierung, Trainingsläufe und Messergebnisse stehen aus.

[Evaluierungsvertrag](EVALUATION.md) · [Challenge](../challenge/Introduction.md) · [Forschungsübersicht](../research/Vault/Start.md) · [Philipps Datenauswahl](../research/Vault/Pretraining.md)

## Entscheidungsstand

- Alle fünf Datensätze mit allen sechs Maskentypen vergleichen. 30 Gruppen sind Auswertungseinheiten. Beliebig viele Kandidaten dürfen je Gruppe antreten. Bestehende Experiment-Branches liefern Anregungen und mögliche wiederverwendbare Teile. Die gemeinsame Architektur folgt dem Evaluierungsvertrag.
- Variante C mit `quick`, `standard` und `full`. Ein fester Entwicklungssplit und fünf rotierende Gruppen für Finalisten. **60 % Training, 20 % Kalibrierung, 20 % Validierung.** Standard nutzt eine Rotation, Full alle fünf. Die 122 maskierten Bilder erhalten eigene Zusatzmasken. Trainingsfreie Verfahren dürfen alle Bilder explorativ nutzen. Die Rankings vergleichen identische Fälle.
- Neun Servermetriken, getrennte Rankings für Rekonstruktion und probabilistische Rekonstruktion. Die [Startgewichte](EVALUATION.md#auswertung-und-rankings) zentral veränderbar halten. CRPS ist die wichtigste probabilistische Kennzahl. Struktur und räumliche Kalibrierung gesondert beurteilen.
- Die fünf vollständigen Beispiele für einen unabhängigen Referenzbenchmark und Demonstrationen reservieren, sofern numerische Arrays vorliegen. Auch der spätere Selektor lernt auf eigenen Entwicklungsfällen.
- Die erste Phase umfasst Einzelverfahren. Eine sinnvolle Kaskade wie Fourier → lokaler GP oder Interpolation → Residual-U-Net ist nach außen ein einzelner Kandidat. Für später interessieren vor allem selbstüberwachte Gewichtung und trainierte Auswahl **pro Bild**. Alle Ensembles einschließlich pixelweiser Selektion sind zurückgestellt.
- Lokal entwickeln, optimieren und eine kleine Zahl an Finalisten samt Code, Parametern, Checkpoints, Vorhersagen und Entscheidungsregel einfrieren. Erst am Ende **jeden Finalisten einmal pro gewähltem Datensatz offiziell bewerten und unter diesen fertigen Ansätzen auswählen**. Keine Anpassung an Scores oder Fehlerkarten, keine nachträgliche Kombination der besten Gruppenergebnisse. Offizielle Ergebnisse klar getrennt ausweisen.

## Übergabe an den nächsten Entwicklungsagenten

Tobias startet dafür eine eigene Sitzung mit Subagenten. Der Hauptagent koordiniert Schnittstellen, integriert und prüft das Ergebnis. Die folgenden Aufgaben gelten der gemeinsamen Pipeline. Die personelle Aufteilung und das Methodenportfolio entscheidet das Team anschließend.

1. [Vertrag](EVALUATION.md) und [Metrikdefinitionen](../research/Vault/Versuchsplan.md) lesen. Prüfen, ob seit dieser Übergabe bereits Implementierungen vorliegen. Die lokale [PFM-Probe](../research/pfm_probe.py) zeigt Achseninterpolation. Im Branch [baseline/trustfill bei 881ab3b](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/tree/881ab3ba428ca60969cfbc8d6305a4e48563f9b3/trustfill) sind `masks.py`, `metrics.py`, `data.py` und `calibrate.py` mögliche Ausgangspunkte. Die dortige Metrikfassung lässt SSIM aus und weicht bei σ-Untergrenze, PSNR und konstanten Korrelationen ab. Der Cutoff-Generator variiert bei fester Eingabe nicht. Keine ungeprüfte Übernahme einer Branch-Pipeline.
2. Der Hauptagent legt allein Fall-, Vorhersage- und Ergebnisformat sowie den minimalen Offline-Aufruf fest. Die drei folgenden Aufgaben können danach parallel laufen. Geteilte Datentypen, Abhängigkeiten, Kommandozeile und Integration bleiben beim Hauptagenten.

| Paket | Eigener Bereich | Erwartetes Ergebnis für die Abnahme |
|---|---|---|
| A · Daten | Loader, Gruppierung, Maskengeneratoren, Manifest und zugehörige Prüfungen | Ein reproduzierbarer Befehl erzeugt aus den lokalen Dateien dieselben Fälle für alle. Gewertete Prüfbereiche sind nicht leer, disjunkt zur Originalmaske und nicht im Modellinput sichtbar. Replikate, Überlappungen und Ausnahmen sind nachvollziehbar. |
| B · Auswertung | Neun Metriken, Aggregation, Ranking, Tabellen und deren Prüfungen | Kleine Beispiele einschließlich konstanter Werte, fehlender SSIM-Fenster und unterschiedlicher Fallzahlen korrekt auswerten. Keine Gewichtung nach Lochgröße. Gewichte ohne erneute Inferenz ändern können. |
| C · Referenz | Interpolation, Median, Kalibrator und zugehörige Prüfungen | Trainingsfreier Adapter als durchgängiges Beispiel. Konstante Referenzstreuung und distanzabhängige Variante auf separaten Fällen bestimmen. Messwerte bleiben erhalten. |
| Integration · Hauptagent | Verträge, Runner, lokale Speicherung, Wiederaufnahme und Anleitung | Quick und Standard vom tatsächlichen lokalen Datenpfad bis zum Bericht laufen lassen. Ein weiterer Adapter lässt sich ohne Änderung am Auswerter anbinden. Full verwendet dieselben Rollen in Rotation. |

3. Vor der Übergabe an die Modellentwicklung den Weg von einem frischen lokalen Datenbestand bis zum Bericht dokumentieren. Startbefehle, Paketversionen, Speicherorte, Seed, Manifest-Prüfsumme, Abdeckung, Laufzeiten und offene Grenzen nennen. Die Abnahme erfordert echte lokale Eingaben. Ein synthetischer Test allein deckt den Integrationspfad nicht ab.

**Fertig für die Methodenentwicklung**, sobald jeder mit einem dokumentierten Aufruf denselben Quick-Satz aus 30 Gruppen erhält, der Referenzlauf alle neun Metrikfelder einschließlich begründeter Ausnahmen liefert und beide Rankings sowie Vorhersagen gespeichert sind. Standard danach mit allen festgelegten Validierungsfällen prüfen. Bei Zeitdruck zuerst Zusatzmethoden und Komfortfunktionen streichen. Datentrennung, einheitliche Fälle und Fehlerberichte beibehalten.

## Zeitbudget und Meilensteine

Bis zum Zwischenstand am **Donnerstag, 17.12., 15:00** bleiben höchstens acht aktive Arbeitsstunden. So viele vergleichbare Läufe wie möglich abschließen. Die folgenden Blöcke sind ein Vorschlag für verstrichene Teamarbeitszeit ab Entwicklungsstart. Keine Annahme über durchgehende Nachtarbeit oder verfügbare Hub-GPUs.

| Arbeitszeit | Meilenstein und Kürzungsregel |
|---|---|
| 0–0,5 h | Gemeinsames Datenformat, Split, Referenz und Gewichte festhalten. |
| 0,5–2 h | A, B und C parallel. Hauptagent integriert Quick. Falls die Integration stockt, gemeinsam den ersten vollständigen Lauf herstellen. |
| 2–4 h | Standard für die Referenz. Team verteilt Methoden und übergreifende Aufgaben. Nach stabiler Schnittstelle parallel erste Spezialisten anbinden. Vergleichstabelle früh sichern. |
| 4–6 h | Kandidaten auf exakt denselben Fällen vergleichen. Bei identischem Mittelwert konstante gegen räumliche Streuung testen. Wenn möglich Full bereits starten. |
| 6–7 h | Zwischenstand einfrieren. Zwei anschauliche Fälle, 5×6-Tabelle, Abdeckung nach Abstand und einen Fehlschlag auswählen. Weitere Läufe dürfen im Hintergrund fortfahren. |
| 7–8 h | Präsentation zusammenstellen, Zahlen gegen Berichte prüfen, Ablauf proben. Puffer für Integrationsprobleme. |
| 15:00–17:00 | Nach dem Zwischenstand lokale Finalisten prüfen. Full soweit belastbar ausführbar. Bei fehlender Zeit den tatsächlich erreichten Umfang nennen. |
| 17:00–19:00 | Finalisten einfrieren, Ausgabe lokal packen, vereinbarten offiziellen Schlussvergleich durchführen, kurze Methodenerklärung und Grenzen abgeben. Teamziel ca. 19:00. |
| Fr, 18.12., 05:59 | Offizielle Deadline laut Team. Zeitreserve für Abgabeprobleme. |

**Rechenbudget.** CPU für Manifest, einfache Baselines und Metriken. Tobias’ RTX 3090 als planbare GPU. T4, V100 oder A40 abhängig von Verfügbarkeit und zulässiger Datennutzung. Keine automatische Übertragung lokaler Artefakte. Nach kurzem Pilot pro Methode Laufzeit und Speicher auf die geplanten Fälle hochrechnen. Falls Läufe den Präsentationsstand gefährden, mit der letzten vollständig vergleichbaren Konfiguration weiterarbeiten. Vortraining setzt geklärte Datenherkunft und einen Vergleich ohne Vortraining voraus.

## Wissenschaftliche Story

**Wie weit tragen sichtbare Messungen, und zeigt unsere Unsicherheit, wo diese Information endet?** Eine innere Zeilenlücke einer abgebrochenen Messung gegenüberstellen. Bei bekannter Maske lag TV im synthetischen Zeilenvergleich von [Reddy und Kalinin](../research/Vault/Reddy-Kalinin.md) vor M10. Im [PFM-Vorversuch](../research/Vault/PFM-Probe.md) schlug der Median beim Scanabbruch das Kopieren der letzten Zeile. Beides motiviert die Referenzen. Neue Resultate erst aus den gemeinsamen Läufen ableiten.

Für den Zwischenstand dieselbe Rekonstruktion mit zwei Unsicherheitskarten zeigen. Bleibt der Mittelwert gleich, lässt sich eine Änderung des CRPS der Unsicherheit zuordnen. Abdeckung nahe und fern vom Messrand sowie ein PFM-Wandprofil oder eine STEM-Peaklage ergänzen. Zeigen, wo doppelte Maskierung oder wenige unabhängige Bilder die Aussage begrenzen.

## Noch im Team zu entscheiden

- Welche [Methoden und Trainingsvarianten](../research/Vault/Methoden.md) haben nach der Pipeline Vorrang? Welche davon rechtfertigen GPU-Zeit oder Vortraining? Die Referenz im Framework legt keine Reihenfolge der Forschungsprojekte fest.
- Wer übernimmt welche Methoden und jeweils eine übergreifende Verantwortung? Bei der Verteilung Tobias’ Erfahrung mit Bildverarbeitung, Deep Learning und HPC, Philipps Physik- und Segmentierungshintergrund, Jans Systemidentifikation und numerische Modellierung sowie Leonies Optimierungs- und Softwareerfahrung berücksichtigen. Keine personellen Zusagen vorwegnehmen.
- Wie sollen Finalisten bei Zielkonflikten ausgewählt werden? Vor Serverkontakt Rangregel und Umgang mit Strukturfehlern festhalten. **Offene Frage** bleibt, ob und wie ein möglicher Selection Bias der finalen Auswahl in Präsentation und Bericht angesprochen wird.
