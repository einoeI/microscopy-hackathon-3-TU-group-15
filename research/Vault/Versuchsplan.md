# Vom Literaturbefund zum Vergleich auf Challenge 1.27

[Start](Start.md) · [Referenzmodell von Reddy & Kalinin](Reddy-Kalinin.md) · [Trainingsdaten](Trainingsdaten.md) · [PFM-Vorversuch](PFM-Probe.md) · [Unsicherheit](Unsicherheit.md) · [GPU](GPU.md)

## Was wir vergleichen

Die [Aufgabe](../../challenge/Introduction.md) umfasst 122 Bilder mit je 256 × 256 Werten. Pro Bild gibt es nur eine Maskenart. Der Server mittelt zunächst innerhalb der Maskenarten und anschließend über die Arten. Eine große Zahl gut rekonstruierter Einzelpixel kann daher eine schwache Scanfortsetzung nur begrenzt ausgleichen. Es gibt mehrere Metriken und im Startertext keine feste Gesamtgewichtung.

| Maskenart | Einfacher Vergleich | Nächster Kandidat | Entscheidender Test |
|---|---|---|---|
| `dropped_pixels` | Mittel beider Achsen | Lokaler Gaußprozess (GP) | Steigt σ bei Ausreißern und an Wänden? |
| `blobs` | Beide Achsen | Biharmonische Interpolation oder GP | Fehler vom Rand bis zur Lochmitte |
| `random_lines` | Beide Achsen | Richtungsabhängige Interpolation | Kreuzungen und schräge Kanten separat |
| `scan_lines` | Vertikal linear | Anisotroper GP oder Kalman-Glättung | Fehler nach Anzahl direkt aufeinanderfolgender fehlender Zeilen |
| `lakes` | Harmonische Fortsetzung | Total Variation (TV), ähnliche Patches oder bedingte Stichproben | Bleiben Korngrenzen und Wandverläufe plausibel? |
| `cutoff` | Median, letzte Zeile und Mischung | Zustandsmodell, bei STEM periodische Fortsetzung | Prognosefehler und Abdeckung je Horizont |

**Ein sinnvoller erster Vergleich** kombiniert dieselbe Mittelwertschätzung mit drei Unsicherheitskarten. Zuerst eine konstante Streuung je Kanal, dann eine nach Maskentyp und Abstand geschätzte Streuung, schließlich eine zusätzliche Abhängigkeit vom lokalen Kontrast. So lässt sich der Gewinn der Unsicherheitsmodellierung isolieren. Danach den Mittelwert austauschen und jede Variante mit gleichem Kalibrierbudget neu bewerten.

## Drei überprüfbare Hypothesen

**1. Ein GP nutzt Korrelationen über mehrere Zeilen.** Für KPFM zunächst Matérn-5/2, für PFM zusätzlich Matérn-3/2 testen. Getrennte Längenskalen in x und y zulassen und gegen einen isotropen Kernel vergleichen. Für sichtbare Positionen O, eine Zielposition t und A = K(O,O) + σ²ₙ I gilt bei zentrierten Daten

$$
\mu_t = K(t,O)A^{-1}y_O,\qquad
v_t= K(t,t)-K(t,O)A^{-1}K(O,t).
$$

Lineare Systeme lösen, keine explizite Inverse bilden. Dies ist die latente Varianz. Bei großer Entfernung von allen Beobachtungen fällt der Mittelwert für diese abklingenden Kernel auf den zuvor abgezogenen Trend zurück. Darum beim Scanabbruch den Trend explizit gegen einen konstanten Median testen. Lokale Nachbarschaften begrenzen den Aufwand, können aber künstliche Übergänge erzeugen. [Grundlagen](https://gaussianprocess.org/gpml/chapters/RW2.pdf) · [KPFM-Experiment](https://pmc.ncbi.nlm.nih.gov/articles/PMC10632481/)

**2. Wiederkehrende Struktur hilft nur bei passender Geometrie.** Für kristallines STEM zunächst aus gut beobachteten Bereichen Gittervektoren bestimmen. Ein Modell aus Sinus- und Kosinustermen auf sichtbaren Koordinaten anpassen, anschließend lokale Residuen interpolieren. Gegen dieselbe Variante ohne periodische Terme testen. Linienmasken erzeugen eigene Frequenzspitzen. Deshalb das Spektrum der Maske mitprüfen. Ein Verfahren verwerfen, wenn es bei gutem Bildfehler systematisch Defekte schließt. [STEM](STEM.md)

**3. Domänenanpassung ist wichtiger als die Größe des Bildmodells.** [Wei et al., 2026](https://doi.org/10.1016/j.apsusc.2026.168408) berichten in der [Vorabfassung](https://arxiv.org/abs/2603.14850) für BrushNet mit LoRA 6,61 dB PSNR-Gewinn gegenüber dem unangepassten Modell. Für 7.390 Paare wurden 739 Scans verwendet. Weniger als 0,2 % der Gewichte wurden angepasst. Das motiviert einen Vergleich mit einem kleinen maskenbewussten Netz, belegt aber keinen Vorsprung gegenüber unserem GP und keine Kalibrierung. Die 122 Challenge-Bilder sind unvollständig und verteilen sich auf fünf Kanäle. Für einen fairen Test externe Daten, Lizenzen und mögliche Probenüberschneidungen dokumentieren.

## Datenaufteilung und Fehlerquellen

1. Originalmaske M unverändert behalten. Eine neue Maske H erzeugen. Nur auf H außerhalb von M liegt ein lokales Testziel vor. Das Modell sieht die Vereinigung beider Masken. Vor Normalisierung, Merkmalsextraktion und Patchsuche alle zurückgehaltenen Werte entfernen. NaNs vor Faltungen explizit ersetzen und die Maske separat zuführen. Null mal NaN bleibt NaN.
2. Ganze Bilder, möglichst ganze Proben, aufteilen. Bei fehlender Probenkennung die verbleibende Abhängigkeit offenlegen. Alle Patches, Drehungen und zusätzlichen Masken eines Bildes bleiben zusammen. Bei wenigen Bildern äußere Testgruppen rotieren lassen, innerhalb jeder Runde getrennt auswählen und kalibrieren. Für KPFM mit zehn Bildern Streuung und Einzelresultate zeigen.
3. Masken der Aufgabe nachbilden. Bei Scanabbruch einen früheren Stopp simulieren. Bei Scanlinien die Richtung bewahren. Zufällig verdeckte Einzelpixel beantworten eine andere Frage. [Noise2Self](https://proceedings.mlr.press/v97/batson19a) begründet Selbstüberwachung für Entrauschung unter Unabhängigkeitsannahmen zum Rauschen. Zeilenartefakte können diese verletzen. Der Vergleich mit verdeckten Messwerten bewertet hier die Vorhersage des Messbildes.
4. Je Bild NRMSE, NMAE, PSNR, SSIM, Pearson, CRPS, Kalibrierfehler, 90-%-Abdeckung und Korrelation von σ mit absolutem Fehler auswerten, soweit lokal bestimmbar. Bei unvollständiger Referenz SSIM-Fenster mit fehlender Wahrheit ausschließen und die Zahl gültiger Fenster angeben. Spannweite und mögliche Unterschiede zum Server dokumentieren. Für Vergleiche gepaarte Differenzen pro Bild zeigen. Bei Wiederholungsstichproben Bilder oder Proben ziehen, keine einzelnen Pixel.
5. Als Teamentscheidung zunächst niedrigeren CRPS bei vergleichbarem NRMSE und erhaltener Struktur bevorzugen. Bei Zielkonflikten beide Varianten samt Rechenzeit zeigen. Server erst für vorab ausgewählte Kandidaten einsetzen. Wiederholte Anpassung an dessen Fehlerkarten würde die Aussagekraft des abschließenden Vergleichs verringern.

## Übergabe an den Client

Der [Client](../../challenge/scoring_client.py) erwartet pro Bild-ID zwei Arrays in Originalgröße. Auf `mask == True` müssen beide nach Konvertierung in float32 endlich und die Standardabweichungen nichtnegativ sein. Für probabilistische Auswertungen positive Werte vorsehen. Außerhalb der Maske die Messwerte wieder einsetzen. Vor dem Versand lokal mit `ch.pack_predictions(predictions, data)` prüfen. Erst `ch.check(predictions, dataset)` fordert die Bewertung an. Das [Starter-Notebook](../../challenge/inpainting_scan_prediction.ipynb) demonstriert das Format mit konstantem Mittelwert und konstanter Streuung.
