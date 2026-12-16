# Trust the Fill · Entwicklungsplan und Übergabe

TU Gruppe 15 · Planungsstand 16.12.2026 · Alle Uhrzeiten in Wien

**Stand der Implementierung am 16.12.2026** · Die [Offline-Evaluierung](OFFLINE.md) läuft mit 122 Eingaben und 3.660 Fällen. Quick, Standard und alle fünf Full-Rotationen sind mit den Referenzen geprüft. Alle vier Methodenpakete können parallel starten.

[Evaluierungsvertrag](EVALUATION.md) · [Challenge](../challenge/Introduction.md) · [Forschungsübersicht](../research/Vault/Start.md) · [Philipps Datenauswahl](../research/Vault/Pretraining.md)

## Arbeitspakete für das Team und seine Agents

Die Zuständigkeiten sind vereinbart. Die konkreten Varianten sind Vorschläge innerhalb des jeweiligen Pakets. Zuerst eine Methode durch Quick und Standard bringen, dann nach Zeitbudget weitere Varianten ergänzen.

| Person | Eigenes Paket | Erster Vergleich | Weitere Kandidaten |
|---|---|---|---|
| Philipp | Deep Learning | Kleines maskenbewusstes U-Net gegen `axes` | CNN-Varianten, externes Vortraining mit anschließendem Fine-Tuning gegen dasselbe Netz ohne Vortraining |
| Tobias | Fourier und Patchverfahren | Periodische Rekonstruktion mit Phasenanpassung auf sichtbaren STEM-Pixeln gegen `axes` | Non-Local Means oder PatchMatch als eigenständige Kandidaten |
| Leonie | Numerische Rekonstruktion | Total Variation gegen `axes` | Harmonische und biharmonische Fortsetzung, Compressed Sensing |
| Jan | Bereits begonnene trainingsfreie Verfahren, Gaußprozesse und Kalman | Bestehende Ansätze an die gemeinsame API anbinden | Kalman mit und ohne RTS bei inneren Zeilenlücken, gedämpfte Fortsetzung bei Scanabbruch |

**Gemeinsame Übergabe.** Alle verwenden eigene Adapter, Konfigurationen und Tests nach der [Offline-Anleitung](OFFLINE.md#eigene-methode). Pro Kandidat den reproduzierbaren Aufruf, unterstützte Gruppen, Manifest-Prüfsumme, Vergleich zu `axes`, Laufzeit und einen typischen Fehlerfall festhalten. Vorhersagen für die spätere Auswahl lokal aufbewahren. Spezialisten auf den passenden Gruppen vergleichen.

**Tobias übernimmt danach die Ensembles.** Sobald für dieselben Fälle mehrere nutzbare Kandidaten vorliegen, zuerst selbstüberwachte Gewichtung mit inneren Prüfmasken untersuchen. Für einen trainierten bildweisen Selektor werden zusätzlich Vorhersagen auf zurückgehaltenen Gruppen benötigt. Den Selektor selbst auf getrennten Gruppen beurteilen. [Vergleichsregeln](EVALUATION.md) beachten. Serielle Kombinationen und pixelweise Ensembles erst in einer späteren Phase behandeln.

### Freie Zusatzaufgaben bei Restzeit

Keine feste Zuweisung. Erst nach Übergabe des eigenen Ergebnisses eine noch freie Aufgabe im Team abstimmen. Agents können ihrer Person die passende Aufgabe vorschlagen.

- Datenherkunft und Gruppierung prüfen, insbesondere die fehlenden Zuordnungen der STEM-Kacheln.
- Bei identischem Mittelwert konstante, distanzabhängige und gegebenenfalls native kalibrierte Streuung vergleichen.
- Strukturtreue und Fehlerfälle anhand von PFM-Wandprofilen, STEM-Peaks oder der Entfernung zum Scanende aufbereiten.
- Gemeinsame Finalistenkonfiguration zusammenstellen, GPU-Zeit koordinieren und Reproduzierbarkeit prüfen.

## Entscheidungsstand

- Alle fünf Datensätze mit allen sechs Maskentypen vergleichen. 30 Gruppen sind Auswertungseinheiten. Beliebig viele Kandidaten dürfen je Gruppe antreten. Bestehende Experiment-Branches liefern Anregungen und mögliche wiederverwendbare Teile. Die gemeinsame Architektur folgt dem Evaluierungsvertrag.
- Variante C mit `quick`, `standard` und `full`. Ein fester Entwicklungssplit und fünf rotierende Gruppen für Finalisten. **60 % Training, 20 % Kalibrierung, 20 % Validierung.** Standard nutzt eine Rotation, Full alle fünf. Die 122 maskierten Bilder erhalten eigene Zusatzmasken. Trainingsfreie Verfahren dürfen alle Bilder explorativ nutzen. Die Rankings vergleichen identische Fälle.
- Neun Servermetriken, getrennte Rankings für Rekonstruktion und probabilistische Rekonstruktion. Die [Startgewichte](EVALUATION.md#auswertung-und-rankings) zentral veränderbar halten. CRPS ist die wichtigste probabilistische Kennzahl. Struktur und räumliche Kalibrierung gesondert beurteilen.
- Die fünf vollständigen Beispiele für einen unabhängigen Referenzbenchmark und Demonstrationen reservieren, sofern numerische Arrays vorliegen. Auch der spätere Selektor lernt auf eigenen Entwicklungsfällen.
- Die erste Phase umfasst Einzelverfahren. Eine sinnvolle Kaskade wie Fourier → lokaler GP oder Interpolation → Residual-U-Net ist nach außen ein einzelner Kandidat. Für später interessieren vor allem selbstüberwachte Gewichtung und trainierte Auswahl **pro Bild**. Alle Ensembles einschließlich pixelweiser Selektion sind zurückgestellt.
- Lokal entwickeln, optimieren und eine kleine Zahl an Finalisten samt Code, Parametern, Checkpoints, Vorhersagen und Entscheidungsregel einfrieren. Erst am Ende **jeden Finalisten einmal pro gewähltem Datensatz offiziell bewerten und unter diesen fertigen Ansätzen auswählen**. Keine Anpassung an Scores oder Fehlerkarten, keine nachträgliche Kombination der besten Gruppenergebnisse. Offizielle Ergebnisse klar getrennt ausweisen.

## Übergabe an die Methodenentwicklung

Die [Anleitung](OFFLINE.md) zeigt den Weg vom Checkout über einen eigenen Adapter bis zu den Ranglisten. Das Team vergleicht dieselben Fall-IDs und Manifest-Prüfsummen. [Gruppierung und Grenzen](OFFLINE.md#gemeinsame-fälle-und-gruppierung) berücksichtigen, besonders die beiden STEM-Ursprungsframes. Die bisherigen Zeitblöcke sind der ursprüngliche Plan. Die gemeinsame Implementierungsphase und die technische Abnahme sind abgeschlossen.

## Zeitbudget und Meilensteine

Bis zum Zwischenstand am **Donnerstag, 17.12., 15:00** bleiben höchstens acht aktive Arbeitsstunden. So viele vergleichbare Läufe wie möglich abschließen. Die folgenden Blöcke sind ein Vorschlag für verstrichene Teamarbeitszeit ab Entwicklungsstart. Keine Annahme über durchgehende Nachtarbeit oder verfügbare Hub-GPUs.

| Arbeitszeit | Meilenstein und Kürzungsregel |
|---|---|
| 0–2 h | Gemeinsames Framework und Referenzläufe. Dieser Schritt ist abgeschlossen. |
| 2–4 h | Alle vier Methodenpakete parallel anbinden, Quick und anschließend Standard ausführen. Vergleichstabelle früh sichern. |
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

- Welche weiteren [Methoden und Trainingsvarianten](../research/Vault/Methoden.md) rechtfertigen nach dem ersten Vergleich die verbleibende Zeit und GPU-Kapazität?
- Wie sollen Finalisten bei Zielkonflikten ausgewählt werden? Vor Serverkontakt Rangregel und Umgang mit Strukturfehlern festhalten. **Offene Frage** bleibt, ob und wie ein möglicher Selection Bias der finalen Auswahl in Präsentation und Bericht angesprochen wird.
