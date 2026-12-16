# Trust the Fill · Forschungsstand und Einstieg

**TU Gruppe 15 · Challenge 1.27 · Stand 16. Dezember 2026**

**Die [Aufgabe](../../challenge/Introduction.md) verlangt zwei Karten pro Bild.** Wo ein Messwert fehlt, brauchen wir eine Vorhersage (`mean`) und eine Standardabweichung (`std`). Für einen oder mehrere gewählte Datensätze sind alle sechs Maskenarten abzudecken. Hinzu kommen die Serverbewertung, eine Überprüfung der Unsicherheit und eine kurze Erklärung der Methode und ihrer Grenzen.

**Was steht schon fest?** Das Starterpaket umfasst 122 Bilder. Datensatz und Maskenart sind bekannt. Fünf Datensätze × sechs Maskenarten ergeben 30 Gruppen. Pro Gruppe können viele Modelle, Trainingsvarianten und Ensembles verglichen werden. Eine gemeinsame Pipeline kann je nach Eingabe unterschiedliche Verfahren wählen. Auch einzelne Spezialisten sind zulässig.

**Aktueller Teamplan.** Der [Entwicklungsplan](../../docs/DEVELOPMENT.md) trennt Entscheidungen von Vorschlägen. Zuerst kommt die [gemeinsame Evaluierung](../../docs/EVALUATION.md) für alle 30 Gruppen. Die Forschungsnotizen beschreiben auch zurückgestellte Alternativen. Für externe Daten zuerst [Philipps Auswahl und Ausschlüsse](Pretraining.md) lesen.

## Die vier Einstiege

| Frage | Inhalt |
|---|---|
| [Welche Methode passt zu welcher Lücke?](Methoden.md) | Matrix für alle 30 Gruppen, Modellannahmen und typische Fehler. Bei einer fehlenden Zeile gibt es oft Messwerte auf beiden Seiten. Bei einem Scanabbruch fehlt diese Stütze. |
| [Wie kommen die Verfahren zusammen?](Pipelines.md) | Einzelmodell, Tabelle, Selbstprüfung im Scan, gelernte Auswahl, parallele Mischung, Kaskaden wie Fourier → Diffusion und Größe des Vergleichs |
| [Wie lässt sich fair vergleichen?](Versuchsplan.md) | Neun Servermetriken, Vorschläge für gleiche Bilder und Masken, Trennung von Auswahl, Kalibrierung und abschließender Bewertung |
| [Welche zusätzlichen Daten gibt es?](Trainingsdaten.md) | 24 Quellen für Messkarten, Rohdaten und Simulationen mit Lizenzangaben und Grenzen der Übertragbarkeit |

## Termine des Teams · Wiener Zeit

| Zeitpunkt | Bedeutung |
|---|---|
| Donnerstag, 17.12.2026, 15:00 | Präsentation. Ein Zwischenstand genügt. |
| Donnerstag, 17.12.2026, gegen 19:00 | Voraussichtliche Abgabe des Teams |
| Freitag, 18.12.2026, 05:59 | Abgabefrist laut Team |

## Vertiefung

| Frage | Notiz |
|---|---|
| Was zeigt das Leitpaper bei bekannter Maske? | [Reddy & Kalinin mit Grafik und Rechenbeispiel](Reddy-Kalinin.md) |
| Was passiert auf unseren Daten? | [PFM-Vorversuch mit sechs Maskenarten](PFM-Probe.md) |
| Welche Methoden gibt es für gewöhnliche Bilder? | [Inpainting von Grund auf](Inpainting.md) |
| Wo helfen generative Modelle und wann erfinden sie Details? | [Generative Verfahren und aktuelle Forschung](Generativ.md) |
| Wie bleiben Höhen, Domänenwände und Potentiale messbar? | [AFM, PFM und KPFM](Mikroskopie.md) |
| Wie erkennt man ein zu perfektes Kristallgitter? | [HAADF-STEM](STEM.md) |
| Was muss eine verlässliche Standardabweichung leisten? | [Unsicherheit und Kalibrierung](Unsicherheit.md) |
| Wann lohnt sich der Wechsel von der CPU zur GPU? | [Laufzeiten, CUDA und Apple Silicon](GPU.md) |

## Was die Studien für unsere Entscheidung leisten

- **Bekannte Masken.** Im synthetischen Zeilenvergleich von [Reddy & Kalinin](Reddy-Kalinin.md) liegt bei bekannter Defektposition Total Variation vor der untersuchten Kalman-RTS-Variante. Bei unbekannter Position kehrt sich die Rangfolge um. Der [Lehrversuch](RTS.png) zeigt, wieso spätere Messungen bei einer inneren Lücke helfen und weshalb dieser Vorteil nach einem Scanabbruch wegfällt.
- **Verteilte Messpunkte.** [Kelley et al.](https://doi.org/10.1002/smll.202002878) für PFM und [Samaniego et al.](https://pmc.ncbi.nlm.nih.gov/articles/PMC10632481/) für KPFM zeigen, dass sich aus sparsamen Spiralbahnen Strukturen rekonstruieren lassen. Beim Scanabbruch fehlt die räumliche Abdeckung eines ganzen Bildteils. Hier ist die Evidenz schwächer.
- **Strukturtreue.** [Ede und Beanland](https://doi.org/10.1038/s41598-020-65261-0) zeigen für STEM, wie ein realistischerer Bildeindruck mit größerem numerischem Fehler einhergehen kann. Für unsere Auswertung gehören deshalb Gitterabstände, Peaklagen oder Wandprofile neben die Bildmetriken.
- **Aktuelle Bildmodelle.** [Wei et al.](https://arxiv.org/abs/2603.14850) zeigen den Nutzen einer Anpassung an Rastersondendaten. Offen bleibt, wie gut sich die Streuung generierter Bilder auf unbekannten Proben als Fehlermaß eignet. [Forschung zur Verteilungstreue von Diffusionsverfahren](https://arxiv.org/abs/2602.04189) liefert dafür eigene Prüfkriterien.
- **Rechenzeit.** Viele parallele Rekonstruktionen können die Schätzung der Streuung verbessern. Wenn alle Stichproben denselben systematischen Fehler teilen, bleibt dieser auch bei höherem Durchsatz bestehen.

## Abgrenzung und Quellen

Gezielte Literaturübersicht mit Schwerpunkt auf Primärarbeiten, relevanten Grundlagen und neueren Arbeiten bis 2026. Gesucht wurde unter anderem nach *image inpainting*, *sparse scanning probe microscopy*, *compressed STEM*, *scan dropout*, *posterior uncertainty*, *image regression calibration* und *GPU inpainting solver*. Ausgewählt wurden Arbeiten mit Bezug zu Maskengeometrie, Messgröße, Unsicherheit oder Rechenaufwand. Es handelt sich um eine narrative Auswahl ohne Anspruch auf Vollständigkeit. Vorabfassungen und Simulationen sind bei der Übertragung gesondert zu gewichten. Zahlen aus unterschiedlichen Datensätzen bilden keine gemeinsame Rangliste.

Die Quellen stehen direkt bei den Aussagen. Frühere eigene Arbeiten umfassen den PFM-Vorversuch, einen explorativen Vergleich zur Modellwahl und ein synthetisches Lehrbeispiel zum RTS-Glätter. Für externe Trainingsdaten sind die geprüften Beispieldateien separat ausgewiesen. Für die Spielregeln gelten [Aufgabenbeschreibung](../../challenge/Introduction.md) und [Scoring-Client](../../challenge/scoring_client.py). Diese Links und der Python-Code liegen außerhalb des Vaults und lassen sich im Repository öffnen.
