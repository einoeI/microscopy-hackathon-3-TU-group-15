# Wie lassen sich Modelle und Ensembles fair vergleichen?

[Start](Start.md) · [Methoden](Methoden.md) · [Pipelines](Pipelines.md) · [Trainingsdaten](Trainingsdaten.md) · [Unsicherheit](Unsicherheit.md) · [GPU](GPU.md)

## Entscheidung zur Auswertung vor der Abgabe

Der [Entwicklungsplan](../../docs/DEVELOPMENT.md) und der [Evaluierungsvertrag](../../docs/EVALUATION.md) konkretisieren die folgenden Optionen. Die Darstellung eines möglichen Selection Bias ist offen.

**Wir entwickeln lokal und nutzen den offiziellen Scoring-Server für die Schlussbewertung.** Die [Aufgabenbeschreibung](../../challenge/Introduction.md#scoring) sieht die Serverauswertung ausdrücklich vor und erlaubt mehrere Aufrufe.

1. **Lokal vergleichen.** Für Training, Vorauswahl, Ensemblegewichte und Kalibrierung verwenden wir eigene Vergleichsdaten mit bekannten Zielwerten. Für probabilistische Rekonstruktion hat der CRPS Priorität.
2. **Finalisten festhalten.** Vor der Serverauswertung dokumentieren wir für jeden ausgewählten Ansatz den Code-Stand, die Konfiguration und gegebenenfalls den Modellcheckpoint. So ist später nachvollziehbar, welche Vorhersagen bewertet wurden.
3. **Vor der Abgabe einordnen.** Über [`ch.check(predictions, dataset)`](../../challenge/scoring_client.py) bewerten wir jeden eingefrorenen Finalisten einmal pro gewähltem Datensatz auf den echten Lücken und wählen unter diesen Finalisten aus. Wir berichten die Ergebnisse insgesamt und je Maskenart getrennt von den lokalen Werten. Die Fehlerkarten helfen uns, Schwächen und zu enge oder zu breite Unsicherheitsintervalle zu erklären.

Die Serverscores und Fehlerkarten fließen weder ins Training noch in die nachträgliche Anpassung von Kandidaten, Gewichten oder Unsicherheiten ein. Für die offizielle Bewertung genügt der bereitgestellte Client. Die dokumentierten Formeln allein liefern ohne die verborgenen Messwerte keinen offiziellen Score.

## Was der Server bewertet

Die [Aufgabe](../../challenge/Introduction.md#scoring) umfasst 122 Bilder mit je 256 × 256 Werten. Jedes Bild hat genau eine ursprüngliche Maskenart. Die [Scoring-Implementierung vom 11.12.2026](https://huggingface.co/spaces/adityaraghavan98/mic-hackathon-1.27-scoring/blob/fc49f390ab65199c0d0c8f90909cdc878e2318a9/scoring.py) berechnet jede Kennzahl zuerst pro Bild auf fehlenden Pixeln. Innerhalb eines Datensatzes zählt anschließend **jede Maskenart gleich viel**. Es gibt neun Kennzahlen. Eine Gewichtung zu einem einzigen Gesamtscore ist nicht angegeben.

Mit Fehler `e = wahrer Wert − Vorhersage` und Spannweite `R = Maximum − Minimum` des vollständigen Referenzbildes gelten folgende Definitionen.

| Kennzahl | Berechnung pro Bild | Ziel und Bedeutung |
|---|---|---|
| `nrmse` | √Mittel(e²) / R | ↓ Große Fehler wiegen besonders schwer. |
| `nmae` | Mittel des Absolutfehlers / R | ↓ Typische Fehlerhöhe mit geringerem Einfluss großer Ausreißer |
| `psnr` | −20 log₁₀(NRMSE) in dB, maximal 100 dB | ↑ Gleiche Rangfolge wie NRMSE pro Bild bis zur Deckelung. Nach Mittelung kann sie abweichen. |
| `ssim` | SSIM-Karte auf dem Gesamtbild mit wieder eingesetzten Messwerten, gemittelt an den fehlenden Positionen | ↑ Lokale Struktur und Kontrast. Bei kleinen Löchern gehen viele unveränderte Nachbarn ins Fenster ein. |
| `pearson` | Korrelation zwischen Referenz und vorhergesagtem Mittelwert | ↑ Gemeinsamer Verlauf. Ein falscher Offset kann unentdeckt bleiben. |
| `crps` | Mittlerer [Gauß-CRPS](Unsicherheit.md#warum-der-crps-hilft) / R aus Mittelwert und Standardabweichung | ↓ Bewertet Lage und Breite gemeinsam. Auch bei mehreren Samples gehen nur die zwei übergebenen Momente ein. |
| `calib_error` | Mittel der absoluten Abweichungen zwischen empirischer und nomineller Abdeckung bei 50, 80, 90 und 95 % | ↓ Prüft mehrere Breiten zentraler Normalintervalle. |
| `coverage_90` | Anteil mit Absolutfehler ≤ 1,645 σ | Möglichst 0,90. Ein Wert von 1 kann auf zu breite Intervalle hindeuten. |
| `unc_err_corr` | Pearson-Korrelation von σ und Absolutfehler | ↑ Findet die Unsicherheitskarte schwierige Stellen? Die richtige absolute Skala folgt daraus nicht. |

Der Server ersetzt eine Spannweite von null durch eins und begrenzt σ für die Metriken nach unten auf 10⁻⁶ R. Bei einer konstanten und einer variablen Größe liefert seine Korrelation null. Bei zwei konstanten Größen ergibt sie eins für numerisch gleiche Werte, sonst null. Mit weniger als zwei Werten ist sie undefiniert. Das ist bei konstanten Unsicherheitskarten relevant.

**Warum mehrere Kennzahlen?** Eine Methode kann zu 99 % in glatten Regionen und zu 81 % an Wänden abdecken. Bei gleich vielen Pixeln kommt sie exakt auf 90 %. Daher sind Profile über Wandabstand, Lochgröße oder Tiefe hinter dem Scanende informative Ergänzungen. Ein weiteres Beispiel für verdeckte Unterschiede sind zwei verschobene Gitter mit demselben Leistungsspektrum.

## Wie viele Bilder stehen hinter den 30 Gruppen?

Anzahl der **ursprünglich** maskierten Bilder laut den fünf lokal vorliegenden `*_manifest.json` des [Starterpakets](../../README.md#downloaded-data-challengedata). Jede Aufnahme zählt genau einmal.

| Datensatz | `scan_lines` | `random_lines` | `lakes` | `blobs` | `dropped_pixels` | `cutoff` | Bilder |
|---|---:|---:|---:|---:|---:|---:|---:|
| AFM-Höhe | 4 | 4 | 4 | 3 | 3 | 3 | 21 |
| PFM-Amplitude | 4 | 4 | 4 | 3 | 3 | 3 | 21 |
| Topografie | 9 | 9 | 9 | 8 | 8 | 8 | 51 |
| KPFM | 2 | 2 | 2 | 2 | 1 | 1 | 10 |
| HAADF-STEM | 4 | 3 | 3 | 3 | 3 | 3 | 19 |
| **Gesamt** | **23** | **22** | **22** | **19** | **18** | **18** | **122** |

Beim KPFM-Scanabbruch bestimmt eine einzige Aufnahme den gesamten Beitrag dieser Maskenart zum offiziellen KPFM-Ergebnis. Künstliche Scanabbrüche auf anderen KPFM-Bildern können zeigen, wie empfindlich ein Verfahren gegenüber der konkreten Probe ist.

## Gleiche Bilder und Masken für jeden Kandidaten

Der [Evaluierungsvertrag](../../docs/EVALUATION.md) legt gemeinsame Gruppen und Rotationen fest. Die folgenden Abschnitte erläutern Alternativen und ihre Grenzen.

| Rolle | Welche Informationen darf diese Stufe nutzen? |
|---|---|
| Training | Nur Trainingsgruppen und gegebenenfalls unabhängige externe Daten. Zusätzliche Löcher auf sichtbaren Messungen erzeugen Lernziele. |
| Auswahl | Eigene Validierungsgruppen oder Vorhersagen für im jeweiligen Training ausgelassene Gruppen. Hier werden Modelle, Gewichte, Hyperparameter, Abbruchzeitpunkt und Reihenfolgen verglichen. |
| Kalibrierung | Auf separaten Gruppen nach Festlegung der jeweiligen Pipeline die Fehler der **gesamten** Vorhersage in eine σ-Karte übersetzen. |
| Äußerer Test | Bis zum abschließenden Vergleich gesperrte Referenzwerte. Die Regeln für Modellwahl, Gewichtung und Kalibrierung stehen fest. Eine vorab definierte Anpassung an die verbleibenden sichtbaren Werte eines Bildes ist möglich. |

**Feste Aufteilung oder rotierende Gruppen.** Ein einzelner Split ist einfach zu reproduzieren. Bei nur zehn KPFM-Bildern können einzelne Proben das Ergebnis bestimmen. Eine Alternative sind identische äußere Folds für alle Methoden mit innerer Auswahl und Kalibrierung. Proben, Sequenzen, Kanäle derselben Aufnahme und alle Ausschnitte eines Bildes bleiben zusammen. Bei unbekannter Probenzuordnung die verbleibende Abhängigkeit benennen. Eine gleiche Bildnummer allein belegt keine Registrierung.

**Mögliches Manifest.** Je Fall `dataset`, `image_id`, `group_id`, `fold`, `role`, `original_mask_kind`, `holdout_kind`, `mask_id`, `replicate` und Generatorversion erfassen. Masken selbst oder reproduzierbare Erzeugungsparameter mit Seed und Prüfsumme festhalten. Identische Eingaben dürfen weder von der Reihenfolge der Jobs noch vom jeweiligen Agent abhängen. IDs und Split-Rollen dienen der Zuordnung und bleiben außerhalb der Modellmerkmale.

### Welche Pixel sind zu welchem Zeitpunkt sichtbar?

| Bereich | Was passiert damit? |
|---|---|
| M · ursprüngliche Lücke | Bleibt immer verdeckt. Nur der Server kennt die Referenz. |
| H · äußerer Prüfbereich | Aus ursprünglich sichtbaren Messungen entnehmen. Bis zur Auswertung für alle Kandidaten einschließlich Vorverarbeitung verbergen. Nur hier den lokalen Fehler messen. |
| I · innere Selbstprüfung | Aus den nach M und H noch sichtbaren Werten entnehmen. Darauf Auswahl oder Gewichte je Bild bestimmen. I anschließend wieder einsetzen und mit unverändert verdecktem H rekonstruieren. |

**Beispiel für einen Scanabbruch.** Sind nur die Zeilen 1–192 gemessen, kann H die Zeilen 161–192 umfassen. Für die bildweise Selbstprüfung verbirgt man zusätzlich 129–160 als I. Die Auswahl sieht dann 1–128. Die finale Rekonstruktion sieht 1–160. Die Zeilen 193–256 liefern lokal zu keinem Zeitpunkt eine Referenz.

Normalisierung, Patchsuche, Fourier-Analyse und Vorfüllung verwenden jeweils nur die gerade sichtbaren Werte. Bei einem gemischten Bild aus M und H dieselbe Eingabemaske an alle Kandidaten geben. Zur Auswertung unter H dessen Geometrie getrennt von M erfassen. NaNs vor Faltungen ersetzen und die Maske separat mitgeben. Null mal NaN bleibt NaN.

### Welche Art von Referenz ist verfügbar?

| Datenbasis | Stärke | Grenze |
|---|---|---|
| Sichtbare Teile der Challenge-Bilder zusätzlich verdecken | Identische Materialdomäne. Bei sechs Zusatzmasken pro Bild bis zu 122 × 6 = 732 Bild-Masken-Fälle pro Wiederholung. | Weiterhin nur 122 Ausgangsbilder. Originalmaske und Zusatzmaske können sich überdecken oder die Geometrie verändern. Leere Zielbereiche für alle Verfahren einheitlich ausweisen. |
| Vollständige [externe Aufnahmen](Trainingsdaten.md) oder Simulationen | Exakte Spannweite, volle SSIM-Fenster und kontrollierte Defekte möglich. | Anderes Material, andere Messbedingungen oder idealisierte Physik. Separat berichten. |
| Offizielle Serverauswertung | Echte ursprüngliche Lücken und vollständige Referenz für alle Bilder des gewählten Datensatzes. | Wiederholte Auswahl anhand der Rückmeldungen kann die Ergebnisse optimistisch erscheinen lassen. |

Bei doppelt maskierten Bildern eine einheitliche lokale Ersatzspannweite festlegen, etwa die vor H noch bekannte Spannweite ausschließlich im Auswerter. Für SSIM nur Fenster mit vollständiger Referenz verwenden und ihre Anzahl berichten. Wenn keine gültigen Fenster bleiben, die Kennzahl als fehlend ausweisen. Solche lokalen Werte sind Näherungen. Die [PFM-Probe](PFM-Probe.md) verwendet die nach dem Abdecken sichtbare Spannweite und ist daher separat zu lesen.

Bei `cutoff` einen früheren Stopp und bei `scan_lines` die Scanrichtung nachbilden. Zufällige Einzelpixel prüfen eine andere Vorhersageaufgabe. [Noise2Self](https://proceedings.mlr.press/v97/batson19a.html) erklärt Selbstüberwachung zur Entrauschung unter Unabhängigkeitsannahmen. Korreliertes Zeilenrauschen kann sie verletzen. Hier wird der fehlende Messwert vorhergesagt, einschließlich seiner nicht vorhersagbaren Rauschkomponente.

## Wie könnte man entscheiden?

- **Eine Hauptmetrik und Nebenbedingungen.** Etwa CRPS minimieren, mit einer vorab festgelegten Toleranz beim NRMSE und einer Kontrolle der Struktur. Umgekehrt lässt sich Genauigkeit priorisieren und eine Mindestqualität der Kalibrierung verlangen.
- **Mehrere Ziele nebeneinander.** Alle Varianten zeigen, für die keine andere Variante in allen gewählten Kriterien mindestens gleich gut und in einem besser ist. Bei dieser Pareto-Auswahl können Laufzeit, Speicher oder die schwächste Maskenart mitgezählt werden.
- **Streuung sichtbar machen.** Wiederholte Masken zuerst je Bild und Typ mitteln. Danach wie beim Server die Maskenarten gleich gewichten. Pro Kanal gepaarte Unterschiede pro Bild und nach Möglichkeit Bootstrap-Intervalle über ganze Proben zeigen. Ein gemeinsamer Mittelwert über fünf Kanäle wäre eine eigene Auswertung. Für die Entscheidung über hunderte Varianten nur innere Ergebnisse nutzen.

## Mögliche Referenzen aus der Literatur

Der [Methodenvergleich von Reddy und Kalinin](Reddy-Kalinin.md) zeigt, wie stark die Rangfolge davon abhängt, ob die Defektposition bekannt ist. Für einen Vergleich mit einer Aufnahme und bekannter Maske bieten sich unter anderem folgende Verfahren an.

| Referenz | Umsetzung für den Vergleich | Welche Frage beantwortet sie? |
|---|---|---|
| Interpolation | Vertikal zwischen gültigen Zeilen, bei lokalen Löchern beide Achsen wie in der [PFM-Probe](PFM-Probe.md). Bei fehlenden Stützstellen die dort dokumentierte Ersatzregel verwenden. | Wie viel leistet die unmittelbare Nachbarschaft? |
| Total Variation (TV) | Summe der lokalen Gradientenbeträge minimieren. Beobachtete Pixel festhalten. Randbedingungen, Abbruchkriterium und Iterationszahl protokollieren. | Wie viel bringt die gemeinsame Betrachtung beider Bildachsen? |
| Kalman + RTS mit bekannter Maske | Pro Spalte Wert und Steigung schätzen (S2). Messupdate an fehlenden Stellen auslassen. Den Vorwärtslauf und das rückwärts geglättete Ergebnis getrennt speichern. | Wie viel gewinnt man durch die Scanreihenfolge und die Messwerte hinter der Lücke? |

Das ist ein Vergleich für die Challenge. Im Original schätzt M07 die Zuverlässigkeit ganzer Zeilen selbst. Für einen separaten Test dieses Detektors vollständige Zeilen künstlich beschädigen und die Maske vor M07 verbergen. Solche Ergebnisse getrennt von der Challenge-Auswertung ausweisen. Die Werte aus Tabelle S5 für M10 dienen nur zur Einordnung.

**Fehlende Werte im Filter.** Der [Originalcode](https://github.com/SergeiVKalinin/spm-reconstruction/blob/b8a45b11b7442a52fb3036d74e484a8150cbaf4f/spm_reconstruct/_base.py) übernimmt die erste Zeile direkt als Startwert. Fehlt diese, pro Spalte mit einer breiten Anfangsverteilung starten. Bei Lücken die Kovarianz weiterpropagieren und fehlende Werte auch aus der Rauschschätzung ausschließen. Sonst können NaNs die ganze Spalte unbrauchbar machen. Alle Methoden erhalten die sichtbaren Messwerte in der Ausgabe unverändert.

## Welche Unterschiede wären je Maske aufschlussreich?

| Maskenart | Einfacher Vergleich | Nächster Kandidat | Entscheidender Test |
|---|---|---|---|
| `dropped_pixels` | Mittel beider Achsen | Lokaler Gaußprozess (GP) | Steigt σ bei Ausreißern und an Wänden? |
| `blobs` | Beide Achsen | Biharmonische Interpolation oder GP | Fehler vom Rand bis zur Lochmitte |
| `random_lines` | Beide Achsen | Richtungsabhängige Interpolation | Kreuzungen und schräge Kanten separat |
| `scan_lines` | Vertikal linear | Anisotroper GP gegen S2 mit RTS | Gewinn des Rückwärtslaufs nach Lückenbreite |
| `lakes` | Harmonische Fortsetzung | Total Variation (TV), ähnliche Patches oder bedingte Stichproben | Bleiben Korngrenzen und Wandverläufe plausibel? |
| `cutoff` | Median und letzte Zeile | S2 mit gedämpfter Steigung, bei STEM periodische Fortsetzung | Fehler und Abdeckung nach 4, 8, 16 und 32 Zeilen, soweit verfügbar |

**Plausibilitätsprüfung für den Scanabbruch.** Ohne spätere Messupdates und ohne zusätzliche Randannahmen müssen Vorwärtsfilter und RTS im fehlenden Endstück denselben Mittelwert liefern. Eine Abweichung kann auf versehentlich als Messung eingesetzte Füllwerte hinweisen. Das [Lehrbeispiel](Reddy-Kalinin.md) zeigt den kleinen Resteinfluss des Qualitätsminimums im Originalcode.

**Rekonstruktion und Kalibrierung getrennt prüfen.** Für jede Referenz zunächst konstante Streuung je Kanal, dann eine Schätzung nach Maskentyp und Abstand, schließlich zusätzlich lokalen Kontrast testen. Für S2 auch die rohe und die [nachkalibrierte Zustandsunsicherheit](Unsicherheit.md) auswerten. Dabei den Mittelwert unverändert lassen.

## Drei überprüfbare Hypothesen

**1. Ein GP nutzt Korrelationen über mehrere Zeilen.** Für KPFM zunächst Matérn-5/2, für PFM zusätzlich Matérn-3/2 testen. Getrennte Längenskalen in x und y zulassen und gegen einen isotropen Kernel vergleichen. Für sichtbare Positionen O, eine Zielposition t und A = K(O,O) + σ²ₙ I gilt bei zentrierten Daten

$$
\mu_t = K(t,O)A^{-1}y_O,\qquad
v_t= K(t,t)-K(t,O)A^{-1}K(O,t).
$$

Lineare Systeme lösen, keine explizite Inverse bilden. Dies ist die latente Varianz. Bei großer Entfernung von allen Beobachtungen fällt der Mittelwert für diese abklingenden Kernel auf den zuvor abgezogenen Trend zurück. Darum beim Scanabbruch den Trend explizit gegen einen konstanten Median testen. Lokale Nachbarschaften begrenzen den Aufwand, können aber künstliche Übergänge erzeugen. [Grundlagen](https://gaussianprocess.org/gpml/chapters/RW2.pdf) · [KPFM-Experiment](https://pmc.ncbi.nlm.nih.gov/articles/PMC10632481/)

**2. Wiederkehrende Struktur hilft nur bei passender Geometrie.** Für kristallines STEM zunächst aus gut beobachteten Bereichen Gittervektoren bestimmen. Ein Modell aus Sinus- und Kosinustermen auf sichtbaren Koordinaten anpassen, anschließend lokale Residuen interpolieren. Gegen dieselbe Variante ohne periodische Terme testen. Linienmasken erzeugen eigene Frequenzspitzen. Deshalb das Spektrum der Maske mitprüfen. Ein Verfahren verwerfen, wenn es bei gutem Bildfehler systematisch Defekte schließt. [STEM](STEM.md)

**3. Domänenanpassung ist wichtiger als die Größe des Bildmodells.** [Wei et al., 2026](https://doi.org/10.1016/j.apsusc.2026.168408) berichten in der [Vorabfassung](https://arxiv.org/abs/2603.14850) für BrushNet mit LoRA 6,61 dB PSNR-Gewinn gegenüber dem unangepassten Modell. Für 7.390 Paare wurden 739 Scans verwendet. Weniger als 0,2 % der Gewichte wurden angepasst. Das motiviert einen Vergleich mit einem kleinen maskenbewussten Netz, belegt aber keinen Vorsprung gegenüber unserem GP und keine Kalibrierung. Die 122 Challenge-Bilder sind unvollständig und verteilen sich auf fünf Kanäle. Für einen fairen Test externe Daten, Lizenzen und mögliche Probenüberschneidungen dokumentieren.

## Gemeinsame Schnittstelle und Übergabe an den Client

Eine mögliche interne Schnittstelle übergibt das maskierte Bild, die aktuelle Maske, Kanal und Maskenart. Der Rekonstruktor liefert einen Mittelwert und, falls vorhanden, Rohstreuung oder Stichproben. Bei Kaskaden kommen die Vorhersagen der Vorstufe als gesonderte Eingabe hinzu. Eine [Auswahl- oder Mischregel](Pipelines.md) und die [Kalibrierung](Unsicherheit.md) führen zum selben Ausgabeformat. Ein deterministischer Kandidat kann eine empirische Streuung aus separat verdeckten Messwerten erhalten.

Zur späteren Reproduktion wären je Ergebnis Fall-ID, Methode, Trainingsdatenversion, Gewichte oder Checkpoint, Parameter, Zufallsstart, Softwarestand, Hardware, Trainings- und Inferenzzeit sowie die neun Metriken hilfreich. Auch abgebrochene oder ungeeignete Fälle ausweisen, damit eine Methode durch Auslassen schwieriger Bilder keinen Vorteil erhält.

Der [Client](../../challenge/scoring_client.py) erwartet pro Bild-ID zwei Arrays in Originalgröße. Auf `mask == True` müssen beide nach Konvertierung in float32 endlich und die Standardabweichungen nichtnegativ sein. Für probabilistische Auswertungen positive Werte vorsehen. Außerhalb der Maske die Messwerte wieder einsetzen. Vor dem Versand lokal mit `ch.pack_predictions(predictions, data)` prüfen. Erst `ch.check(predictions, dataset)` fordert die Bewertung an. Das [Starter-Notebook](../../challenge/inpainting_scan_prediction.ipynb) demonstriert das Format mit konstantem Mittelwert und konstanter Streuung.
