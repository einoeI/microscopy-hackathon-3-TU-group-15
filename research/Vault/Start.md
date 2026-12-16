# Trust the Fill · Forschungsstand und Einstieg

**TU Gruppe 15 · Challenge 1.27 · Stand 16. Dezember 2026**

Wie gut lässt sich ein fehlender Messwert aus seiner Umgebung vorhersagen? Die wichtigste Unterscheidung ist, ob auf beiden Seiten der Lücke Messwerte liegen. Eine übersprungene Zeile lässt sich häufig interpolieren. Nach einem Scanabbruch muss man vorhersagen, wie lange beobachtete Strukturen weiterlaufen. Auch ein sehr plausibles Bild kann dabei neue Defekte verbergen.

**Unser Ausgangspunkt ist [Reddy & Kalinin](Reddy-Kalinin.md).** Die Autoren schätzen für jede Spalte den Messwert und seine Änderung von Zeile zu Zeile. Ein Kalman-Filter sagt den Verlauf voraus. Die anschließende Rückwärtsglättung (RTS) nutzt später gemessene Zeilen, um die Schätzung in einer Lücke zu korrigieren. Im [Lehrversuch](RTS.png) sieht man, warum dieser Vorteil beim Scanabbruch wegfällt.

**Was wollen wir übertreffen?** Bei uns sind die Lücken markiert. Im entsprechenden Vergleich des Papers erzielt Total Variation (TV) den kleinsten Fehler. Daher vergleichen wir eigene Verfahren mit einer an bekannte Masken angepassten Kalman-RTS-Variante und mit TV. Die [PFM-Probe](PFM-Probe.md) liefert die einfache Interpolationsreferenz. Der [Versuchsplan](Versuchsplan.md) legt fest, wie wir alle drei auf dieselben Daten anwenden und die Unsicherheit bewerten. Dieser Vergleich steht noch aus.

## Lesepfade

| Frage | Notiz |
|---|---|
| Wie funktioniert die Referenz und was zeigen die Autoren? | [Reddy & Kalinin mit Grafik, Rechenbeispiel und Vergleichsplan](Reddy-Kalinin.md) |
| Welche externen Daten können wir zum Training nutzen? | [Datensätze, Lizenzen und geprüfte Beispieldateien](Trainingsdaten.md) |
| Was passiert auf unseren Daten? | [PFM-Vorversuch mit sechs Maskenarten](PFM-Probe.md) |
| Welche Methoden gibt es für gewöhnliche Bilder? | [Inpainting von Grund auf](Inpainting.md) |
| Wo helfen generative Modelle und wann erfinden sie Details? | [Generative Verfahren und aktuelle Forschung](Generativ.md) |
| Wie bleiben Höhen, Domänenwände und Potentiale messbar? | [AFM, PFM und KPFM](Mikroskopie.md) |
| Wie erkennt man ein zu perfektes Kristallgitter? | [HAADF-STEM](STEM.md) |
| Was muss eine verlässliche Standardabweichung leisten? | [Unsicherheit und Kalibrierung](Unsicherheit.md) |
| Wann lohnt sich der Wechsel von der CPU zur GPU? | [Laufzeiten, CUDA und Apple Silicon](GPU.md) |
| Wie setzen wir den Vergleich auf? | [Versuchsplan und Schnittstelle](Versuchsplan.md) |

## Was die Studien für unsere Entscheidung leisten

- **Verteilte Messpunkte.** [Kelley et al.](https://doi.org/10.1002/smll.202002878) für PFM und [Samaniego et al.](https://pmc.ncbi.nlm.nih.gov/articles/PMC10632481/) für KPFM zeigen, dass sich aus sparsamen Spiralbahnen Strukturen rekonstruieren lassen. Beim Scanabbruch fehlt die räumliche Abdeckung eines ganzen Bildteils. Hier ist die Evidenz schwächer.
- **Strukturtreue.** [Ede und Beanland](https://doi.org/10.1038/s41598-020-65261-0) zeigen für STEM, wie ein realistischerer Bildeindruck mit größerem numerischem Fehler einhergehen kann. Für unsere Auswertung gehören deshalb Gitterabstände, Peaklagen oder Wandprofile neben die Bildmetriken.
- **Aktuelle Bildmodelle.** [Wei et al.](https://arxiv.org/abs/2603.14850) zeigen den Nutzen einer Anpassung an Rastersondendaten. Offen bleibt, wie gut sich die Streuung generierter Bilder auf unbekannten Proben als Fehlermaß eignet. [Forschung zur Verteilungstreue von Diffusionsverfahren](https://arxiv.org/abs/2602.04189) liefert dafür eigene Prüfkriterien.
- **Rechenzeit.** Viele parallele Rekonstruktionen können die Schätzung der Streuung verbessern. Wenn alle Stichproben denselben systematischen Fehler teilen, bleibt dieser auch bei höherem Durchsatz bestehen.

## Abgrenzung und Quellen

Gezielte Literaturübersicht mit Schwerpunkt auf Primärarbeiten, relevanten Grundlagen und neueren Arbeiten bis 2026. Gesucht wurde unter anderem nach *image inpainting*, *sparse scanning probe microscopy*, *compressed STEM*, *scan dropout*, *posterior uncertainty*, *image regression calibration* und *GPU inpainting solver*. Ausgewählt wurden Arbeiten mit Bezug zu Maskengeometrie, Messgröße, Unsicherheit oder Rechenaufwand. Es handelt sich um eine narrative Auswahl ohne Anspruch auf Vollständigkeit. Vorabfassungen und Simulationen sind bei der Übertragung gesondert zu gewichten. Zahlen aus unterschiedlichen Datensätzen bilden keine gemeinsame Rangliste.

Die Quellen stehen direkt bei den Aussagen. Eigene Ergebnisse umfassen den PFM-Vorversuch und ein synthetisches Lehrbeispiel zum RTS-Glätter. Für externe Trainingsdaten sind die geprüften Beispieldateien separat ausgewiesen. Für die Spielregeln gelten [Aufgabenbeschreibung](../../challenge/Introduction.md) und [Scoring-Client](../../challenge/scoring_client.py). Diese Links und der Python-Code liegen außerhalb des Vaults und lassen sich im Repository öffnen.
