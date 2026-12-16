# Wie lassen sich Modelle auswählen und kombinieren?

[Start](Start.md) · [Methoden je Kanal und Maske](Methoden.md) · [Evaluation](Versuchsplan.md) · [Unsicherheit](Unsicherheit.md) · [Daten](Trainingsdaten.md)

**30 Gruppen, beliebig viele Kandidaten.** Die fünf Datensätze und sechs Maskenarten beschreiben die Aufgabe. Innerhalb jeder Gruppe lassen sich mehrere Einzelmethoden, Trainingsvarianten und Ensembles vergleichen. Die [Aufgabe](../../challenge/Introduction.md) erlaubt einen oder mehrere Datensätze. Für jeden gewählten Datensatz braucht es Ergebnisse für alle Bilder und alle sechs Maskenarten. Wie viele Modelle sie erzeugen, bleibt offen.

## Wie groß ist der Vergleich?

Bei **n** unterscheidbaren Kandidaten gibt es **n(n−1)/2** ungeordnete Paare für eine parallele Kombination und **n(n−1)** gerichtete Paare für eine Kaskade. Hier zählt jede Kombination einmal, ohne Selbstpaare, mit einer festen Mischregel und höchstens zwei Stufen.

| Kandidaten | Einzeln | Parallel A + B | Seriell A → B | Varianten pro Gruppe | Bei allen 30 Gruppen |
|---:|---:|---:|---:|---:|---:|
| 8 | 8 | 28 | 56 | 92 | 2.760 |
| 12 | 12 | 66 | 132 | 210 | 6.300 |
| 20 | 20 | 190 | 380 | 590 | 17.700 |

Die letzte Spalte zählt mögliche **Auswertungszellen**. Ein gemeinsames U-Net kann mit einem Trainingslauf Vorhersagen für 30 Gruppen liefern. Ein bildweise optimiertes Modell braucht dagegen viele Anpassungen pro Gruppe. Bei acht Kandidaten gibt es allein 255 nichtleere Teilmengen für ein gleich gewichtetes Ensemble, einschließlich der Einzelmodelle. Beliebige Gewichte, Modellparameter und Kettenlängen ergeben keinen endlichen Suchraum.

**Was kann man automatisieren?** Für einen festgelegten Katalog sind alle Einzelmodelle und alle parallel mischbaren Ausgaben systematisch vergleichbar. Dieselben Vorhersagen lassen sich für viele Mischungen wiederverwenden. Eine Kaskade braucht einen neuen Lauf der Folgestufe, eventuell sogar neues Training. Ob jede Reihenfolge etwas bewirkt, hängt von der Schnittstelle der zweiten Methode ab.

## Vier Entscheidungen, die sich unabhängig variieren lassen

| Frage | Mögliche Antworten |
|---|---|
| Was rekonstruiert das Bild? | Jede [Einzelmethode](Methoden.md), von Interpolation über GP oder Fourier bis zu U-Net und Diffusion |
| Woher kommen die Modellparameter? | Feste Annahmen, Anpassung pro Bild, selbstüberwachtes Training, externe vollständige Scans mit künstlichen Masken, Vortraining plus Anpassung |
| Wie entstehen die endgültigen Werte? | Ein Modell, Auswahl per Tabelle, Auswahl am Bild, trainierter Selektor, parallele Mischung, Kaskade oder Kombination daraus |
| Wie entsteht die Unsicherheit? | Empirische Fehler nach Geometrie, Modellvarianz, zweiter Netzausgang, Stichproben oder Modellstreuung mit eigener [Kalibrierung](Unsicherheit.md) |

Ein **trainierter Rekonstruktor** sagt Pixel voraus. Ein **trainierter Selektor** sagt voraus, welches Verfahren für das aktuelle Bild günstig ist. Ein **selbstüberwachtes Ensemble** kann auch ganz ohne trainierte Netze entstehen. Umgekehrt kann es mehrere trainierte Rekonstruktoren mischen.

## Mögliche Abläufe vom Bild zur Ausgabe

### Einzelmodell oder Lookup-Tabelle

Ein gemeinsames Modell verarbeitet alle Bilder. Alternativ speichert eine Tabelle das auf Entwicklungsbildern beste Verfahren je Kanal, je Maskenart oder je Kombination. Eine Regel für dünn besetzte Gruppen kann auf den kanalweiten Kandidaten zurückfallen. Der Client liefert `dataset` und `mask_kind` bereits mit. Eine Klassifikation dieser beiden Angaben ist überflüssig.

Die Tabelle ist nachvollziehbar und billig im Einsatz. Ihr fehlen Unterschiede **innerhalb** einer Gruppe, etwa Gitterordnung, Korngröße oder der Abstand zum nächsten Messwert. Ob diese Unterschiede einen Modellwechsel rechtfertigen, ist eine empirische Frage.

### Selbstüberwachte Auswahl oder Mischung pro Bild

1. Aus den noch sichtbaren Pixeln mehrere kleine Prüfbereiche mit passender Geometrie verdecken. Für `cutoff` den Scan früher abbrechen, für `lakes` zusammenhängende Flächen aussparen.
2. Alle Kandidaten auf exakt diesen Eingaben rechnen. Den Fehler nur auf den zusätzlich verdeckten Messwerten ermitteln. Eine Auswahl nach CRPS setzt vergleichbar kalibrierte Unsicherheiten voraus.
3. Entweder den besten Kandidaten nehmen oder nichtnegative Gewichte mit Summe eins anpassen. Möglich sind Gewichte pro Bild oder je Entfernungsbereich. Bei wenigen Beobachtungen zur gleichmäßigen Mischung oder zur Tabelle hin regularisieren.
4. Die Prüfwerte wieder als Messungen einsetzen und die gewählten Modelle auf der eigentlichen Eingabe neu auswerten. Die äußeren Testwerte bleiben bis zur [Evaluation](Versuchsplan.md) verborgen.

So kann sich die Auswahl an eine neue Probe anpassen. Kleine künstliche Löcher können jedoch eine große fehlende Fläche schlecht abbilden. Bei einem früheren Scanabbruch bleibt unbekannt, ob im späteren Bereich ein Materialwechsel folgt. Der zusätzliche Rechenaufwand gehört zum Vergleich.

### Trainierte Auswahl oder Mischung über Bilder

Auf Trainingsgruppen Vorhersagen für jeweils ausgelassene Bilder erzeugen (*out of fold*). Aus diesen Vorhersagen lernt ein zweites Modell, etwa eine regularisierte Regression, Extra Trees oder ein kleines neuronales Netz. Als Merkmale kommen Kanal, Maske, Lochbreite, sichtbarer Kontrast, Richtungsabhängigkeit, Gitterpeaks oder die Uneinigkeit der Rekonstruktoren infrage.

| Lernziel | Vorteil | Risiko |
|---|---|---|
| Gewinner als Klasse | Nur das gewählte Modell ist bei der Anwendung nötig, falls alle Merkmale vor der Rekonstruktion vorliegen. | Zwei fast gleiche Scores erzeugen instabile Klassen. |
| Erwarteter Fehler je Modell | Modell mit kleinstem geschätztem Verlust wählen. Die Größe des Unterschieds bleibt erhalten. | Wenige unabhängige Bilder und neue Materialien erschweren die Schätzung. |
| Gewichte für mehrere Modelle | Komplementäre Fehler können sich ausgleichen. Gewichte können je Region variieren. | Pixel eines Bildes sind abhängig. Zu viele Freiheitsgrade können einzelne Proben auswendig lernen. |

Für einen fairen Vergleich dieselben Basismodelle und äußeren Bilder wie für die Tabelle und die bildweise Selbstprüfung verwenden. Ein Hybrid könnte bei unsicherer Entscheidung zusätzlich am Bild nachprüfen. Bei bekannten Merkmalen, die sich nur auf die 30 Gruppen beziehen, hat ein Netz kaum zusätzliche Information. Grundlage für das Lernen aus zurückgehaltenen Prognosen ist [Breimans Stacked Regressions](https://doi.org/10.1023/A:1018046112532).

### Paralleles Ensemble

Alle Modelle erhalten dasselbe maskierte Bild. Beim **einfachen Mittel** trägt jedes Modell gleich viel bei. Eine **gewichtete Mischung** könnte in einem STEM-Bild nahe am Lochrand der lokalen Interpolation und im Inneren der periodischen Fortsetzung mehr Gewicht geben. Die Gewichte können fest sein, aus einer Tabelle stammen, durch die innere Selbstprüfung entstehen oder auf anderen Bildern gelernt werden.

Bei 70 % Fourier und 30 % GP lautet die Vorhersage `0,7 × μ_Fourier + 0,3 × μ_GP`. Für die Unsicherheit ist entscheidend, ob man die [Streuung einer Mischung oder den Fehler des Mittelwerts](Unsicherheit.md) schätzt. Wenn zwei Modelle dieselbe Wand an zwei verschiedenen Stellen vermuten, kann ihr Mittel eine Doppelwand erzeugen. Ein Vergleich mit einer harten Auswahl zeigt, ob die Mischung tatsächlich hilft.

### Serielles Ensemble oder Kaskade

Stufe B bekommt die **ursprünglichen Messwerte mit Maske** und zusätzlich die Schätzung von A. Diese kann als Initialisierung, als eigener Eingangskanal, als Trend oder als Ausgangspunkt für eine Residualkorrektur dienen. Ein synthetisch ergänzter Wert bleibt als Schätzung markiert.

| Kette | Welchen Beitrag könnte B leisten? | Woran erkennt man einen Fehlschlag? |
|---|---|---|
| Fourier → lokaler GP | Periodischen Anteil als Trend verwenden und Abweichungen an bekannten Messpunkten modellieren. | Ein falsch geschätzter Gittervektor verschiebt die Phase im Loch. |
| Interpolation oder TV → Residual-U-Net | Eine glatte Lösung um gelernte Kanten und lokale Details ergänzen. | Die Wand wird schärfer, liegt aber an der falschen Position. |
| Kalman + RTS → 2D-Netz | Schätzung und Rohstreuung je Spalte um seitlichen Kontext ergänzen. | Das Netz übernimmt systematisch abdriftende Trends am Scanende. |
| Fourier → bedingte Diffusion | Grobe Gitterordnung übernehmen, plausible lokale Fortsetzungen ziehen. | Sämtliche Stichproben verdecken denselben Defekt. |
| Parallele Mischung → Residualmodell | Fehler korrigieren, die bei allen Kandidaten gemeinsam auftreten. | Das Residualmodell kennt seine Trainingsbilder schon aus der ersten Stufe. |

**Wann ist die Reihenfolge wirkungslos?** Wenn B nur die ursprünglichen Messungen verwendet und die Füllung von A verwirft. Auch ein vollständig konvergierter Löser mit eindeutigem Optimum kann bei verschiedenen Startwerten dieselbe Lösung liefern. Dann ist nur ein Laufzeitgewinn möglich. Ein zusätzlicher Strafterm, der die Lösung an A bindet, verändert dagegen das Modell.

**Verwandte Evidenz für STEM.** [FSHNet von He et al.](https://openaccess.thecvf.com/content/ICCV2021/papers/He_A_Hybrid_Frequency-Spatial_Domain_Model_for_Sparse_Image_Reconstruction_in_ICCV_2021_paper.pdf#page=3) verbindet einen Fourier-Zweig für die grobe Struktur mit einem räumlichen Zweig und einer gelernten Korrektur. Das ist ein Beispiel dafür, wie sich parallele und serielle Verarbeitung ergänzen. Die [Studie](STEM.md) verwendet ein anderes Abtastschema. Eine Variante mit nur einem maskierten Scan wäre eine eigene Anpassung.

## Beispiel für STEM · Fourier → Diffusion

1. **Startbild.** Gitterfrequenzen und Phase aus sichtbaren Messungen schätzen, das Loch ergänzen und die beobachteten Werte unverändert behalten.
2. **Einstieg in die Diffusion.** Das Startbild mit dem zum gewählten Zeitschritt passenden Vorwärtsrauschen versehen. Wenig Rauschen erhält viel von Fourier, auch dessen Fehler. Viel Rauschen gibt dem Modell mehr Spielraum.
3. **Messungen berücksichtigen.** Während der Rückwärtsdiffusion die sichtbaren Bereiche passend zum jeweiligen Rauschniveau konditionieren. Am Ende die gemessenen Werte wieder einsetzen. Mehrere Ziehungen ergeben eine mittlere Rekonstruktion und eine vorläufige Streuung.
4. **Beitrag isolieren.** Fourier allein, Diffusion aus Rauschen, parallele Mischung und Fourier-Start vergleichen. Ein zusätzlicher Interpolationsstart beim selben Zeitschritt trennt den Effekt der Gitterinformation vom Effekt eines kürzeren Samplings. Modellaufrufe und Stichprobenzahl ausweisen. Defekte, Phase, CRPS und Abdeckung separat betrachten.

Das ist eine Transferhypothese für Bilder mit erkennbarer Periodizität. [CCDF](https://arxiv.org/abs/2112.05146) und [SDEdit](https://arxiv.org/abs/2108.01073) motivieren den verrauschten Start, [RePaint](https://arxiv.org/abs/2201.09865) die Einbindung gemessener Bereiche. Keine dieser Quellen belegt einen Vorteil der konkreten Kette auf den Challenge-Bildern.

## Wie lässt sich ein breiter Vergleich fair halten?

- **Gemeinsame Ergebnisse wiederverwenden.** Pro Bild, Aufteilung, Maske, Trainingsstand, Konfiguration und Zufallsstart dieselben Einzelvorhersagen speichern. Parallele Gewichte lassen sich daraus berechnen. Für jede neue Eingabemaske müssen die betroffenen Vorhersagen neu entstehen.
- **Kombinationen nachvollziehbar zählen.** Als Vergleichsgruppe eignen sich A, B, A + B, A → B und, falls fachlich definiert, B → A. Eine trainierte Folgestufe lernt aus Vorhersagen auf zurückgehaltenen Trainingsgruppen. Fehler und Streuung der gesamten Kette auf anderen Bildern bestimmen.
- **Vollständig oder gestuft suchen.** Entweder alle vorab festgelegten gültigen Varianten vergleichen oder anhand innerer Ergebnisse gezielt Kandidaten mit unterschiedlichen Fehlern kombinieren. Die zweitbeste Einzelmethode kann wertvoll sein, wenn sie gerade dort hilft, wo die beste scheitert. Ein nachträglich je Testbild gewähltes Optimum ist nur eine theoretische Vergleichsgrenze.
- **Kosten sichtbar machen.** Parallel arbeitende Agents können getrennte Kandidaten mit demselben [Auswertungsprotokoll](Versuchsplan.md) bearbeiten. Die lokale RTX 3090 und die [geteilten JupyterHub-GPUs](GPU.md) begrenzen gleichzeitig laufende Trainings. Die Zahl der Agents allein sagt wenig über die mögliche Anzahl der Trainings aus.

## Einordnung des früheren Auswahlversuchs vom 15.12.

Ein lokaler, explorativer Vergleich verwendete sechs einfache Verfahren aus Interpolation, Glättung, gedämpfter Fortsetzung und Median. Die folgende Auswahl aus dem damaligen Bericht zeigt, wie dicht verschiedene Regeln bei diesen Kandidaten beieinanderlagen.

| Auswahlregel | NRMSE ↓ | Gauß-CRPS ↓ | Abdeckung 90 % |
|---|---:|---:|---:|
| Tabelle je Datensatz und Maske | 0,063300 | 0,035367 | 91,79 % |
| Selbstprüfung im Scan | 0,063136 | 0,035208 | 91,22 % |
| Kleines Netz für direkte Auswahl | 0,063176 | 0,035288 | 91,83 % |
| Extra Trees für geschätzten Mehrfehler | 0,062555 | 0,034951 | 91,78 % |
| Gewichtete Tabelle | 0,062648 | 0,035029 | 91,73 % |
| Explorative Kombination aus Selbstprüfung und Extra Trees | 0,062504 | 0,034879 | 91,67 % |

**Was lässt sich daraus ableiten?** Die Unterschiede zwischen Tabelle, direktem Netz und Selbstprüfung waren klein. Bei `lakes` und `cutoff` war die geschätzte Fehlerhöhe informativer als bei Einzelpixeln. Ob sich das mit stärkeren und verschiedenartigeren Rekonstruktoren wiederholt, ist offen.

**Grenzen des Befunds.** Grundlage ist die lokale Notiz `challenge/data/selection/learned/Vergleich.md` vom 15.12. Die Dateien dieses Vorversuchs liegen außerhalb der Versionsverwaltung. Die 122 Bilder wurden mit zusätzlichen Masken in fünf Folds und fünf Einteilungen betrachtet, AFM und PFM nach Index zusammengehalten. Für die Normierung diente die sichtbare Spannweite. Jede der 30 Gruppen zählte gleich viel. Die Streuung war pro Bild und Maske konstant. Die kombinierte Regel entstand nach Sichtung erster Ergebnisse. Es waren weder U-Net, Fourier, GP und TV noch externe Trainingsbilder beteiligt. Die Zahlen sind lokale Anhaltspunkte ohne offiziellen Serverscore.
