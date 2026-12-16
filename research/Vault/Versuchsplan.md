# Vom Literaturbefund zum Vergleich auf Challenge 1.27

[Start](Start.md) · [Referenzmodell von Reddy & Kalinin](Reddy-Kalinin.md) · [Trainingsdaten](Trainingsdaten.md) · [PFM-Vorversuch](PFM-Probe.md) · [Unsicherheit](Unsicherheit.md) · [GPU](GPU.md)

## Was wir vergleichen

Die [Aufgabe](../../challenge/Introduction.md) umfasst 122 Bilder mit je 256 × 256 Werten. Pro Bild gibt es nur eine Maskenart. Der Server mittelt zunächst innerhalb der Maskenarten und anschließend über die Arten. Eine große Zahl gut rekonstruierter Einzelpixel kann daher eine schwache Scanfortsetzung nur begrenzt ausgleichen. Es gibt mehrere Metriken und im Startertext keine feste Gesamtgewichtung.

## Gemeinsame Referenzen für alle sechs Masken

**Drei Verfahren auf denselben Lücken auswerten.** Der [Methodenvergleich von Reddy und Kalinin](Reddy-Kalinin.md) zeigt, wie stark die Rangfolge davon abhängt, ob die Defektposition bekannt ist. Wir geben jedem Verfahren dieselbe Maske und nur eine Aufnahme.

| Referenz | Umsetzung für den Vergleich | Welche Frage beantwortet sie? |
|---|---|---|
| Interpolation | Vertikal zwischen gültigen Zeilen, bei lokalen Löchern beide Achsen wie in der [PFM-Probe](PFM-Probe.md). Bei fehlenden Stützstellen die dort dokumentierte Ersatzregel verwenden. | Wie viel leistet die unmittelbare Nachbarschaft? |
| Total Variation (TV) | Summe der lokalen Gradientenbeträge minimieren. Beobachtete Pixel festhalten. Randbedingungen, Abbruchkriterium und Iterationszahl protokollieren. | Wie viel bringt die gemeinsame Betrachtung beider Bildachsen? |
| Kalman + RTS mit bekannter Maske | Pro Spalte Wert und Steigung schätzen (S2). Messupdate an fehlenden Stellen auslassen. Den Vorwärtslauf und das rückwärts geglättete Ergebnis getrennt speichern. | Wie viel gewinnt man durch die Scanreihenfolge und die Messwerte hinter der Lücke? |

Das ist ein Vergleich für die Challenge. Im Original schätzt M07 die Zuverlässigkeit ganzer Zeilen selbst. Für einen separaten Test dieses Detektors vollständige Zeilen künstlich beschädigen und die Maske vor M07 verbergen. Solche Ergebnisse getrennt von der Challenge-Auswertung ausweisen. Die Werte aus Tabelle S5 für M10 dienen nur zur Einordnung.

**Fehlende Werte im Filter.** Der [Originalcode](https://github.com/SergeiVKalinin/spm-reconstruction/blob/b8a45b11b7442a52fb3036d74e484a8150cbaf4f/spm_reconstruct/_base.py) übernimmt die erste Zeile direkt als Startwert. Fehlt diese, pro Spalte mit einer breiten Anfangsverteilung starten. Bei Lücken die Kovarianz weiterpropagieren und fehlende Werte auch aus der Rauschschätzung ausschließen. Sonst können NaNs die ganze Spalte unbrauchbar machen. Alle Methoden erhalten die sichtbaren Messwerte in der Ausgabe unverändert.

## Welche Erweiterung testen wir je Maske?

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

## Datenaufteilung und Fehlerquellen

1. Originalmaske M unverändert behalten. Eine neue Maske H erzeugen. Nur auf H außerhalb von M liegt ein lokales Testziel vor. Das Modell sieht die Vereinigung beider Masken. Vor Normalisierung, Merkmalsextraktion und Patchsuche alle zurückgehaltenen Werte entfernen. NaNs vor Faltungen explizit ersetzen und die Maske separat zuführen. Null mal NaN bleibt NaN.
2. Ganze Bilder, möglichst ganze Proben, aufteilen. Bei fehlender Probenkennung die verbleibende Abhängigkeit offenlegen. Alle Patches, Drehungen und zusätzlichen Masken eines Bildes bleiben zusammen. Bei wenigen Bildern äußere Testgruppen rotieren lassen, innerhalb jeder Runde getrennt auswählen und kalibrieren. Für KPFM mit zehn Bildern Streuung und Einzelresultate zeigen.
3. Masken der Aufgabe nachbilden. Bei Scanabbruch einen früheren Stopp simulieren. Bei Scanlinien die Richtung bewahren. Zufällig verdeckte Einzelpixel beantworten eine andere Frage. [Noise2Self](https://proceedings.mlr.press/v97/batson19a) begründet Selbstüberwachung für Entrauschung unter Unabhängigkeitsannahmen zum Rauschen. Zeilenartefakte können diese verletzen. Der Vergleich mit verdeckten Messwerten bewertet hier die Vorhersage des Messbildes.
4. Je Bild NRMSE, NMAE, PSNR, SSIM, Pearson, CRPS, Kalibrierfehler, 90-%-Abdeckung und Korrelation von σ mit absolutem Fehler auswerten, soweit lokal bestimmbar. Bei unvollständiger Referenz SSIM-Fenster mit fehlender Wahrheit ausschließen und die Zahl gültiger Fenster angeben. Spannweite und mögliche Unterschiede zum Server dokumentieren. Für Vergleiche gepaarte Differenzen pro Bild zeigen. Bei Wiederholungsstichproben Bilder oder Proben ziehen, keine einzelnen Pixel.
5. Unser Vorschlag für einen Erfolg pro Messkanal ist ein niedrigerer mittlerer CRPS als bei TV und Kalman + RTS, ohne dass der NRMSE gegenüber einer der beiden Referenzen steigt. Beide Metriken wie beim Server über Maskenarten mitteln. Strukturfehler und Abdeckung zusätzlich je Maskenart zeigen. Bei Zielkonflikten beide Varianten samt Rechenzeit zeigen. Server erst für vorab ausgewählte Kandidaten einsetzen. Wiederholte Anpassung an dessen Fehlerkarten würde die Aussagekraft des abschließenden Vergleichs verringern.

## Übergabe an den Client

Der [Client](../../challenge/scoring_client.py) erwartet pro Bild-ID zwei Arrays in Originalgröße. Auf `mask == True` müssen beide nach Konvertierung in float32 endlich und die Standardabweichungen nichtnegativ sein. Für probabilistische Auswertungen positive Werte vorsehen. Außerhalb der Maske die Messwerte wieder einsetzen. Vor dem Versand lokal mit `ch.pack_predictions(predictions, data)` prüfen. Erst `ch.check(predictions, dataset)` fordert die Bewertung an. Das [Starter-Notebook](../../challenge/inpainting_scan_prediction.ipynb) demonstriert das Format mit konstantem Mittelwert und konstanter Streuung.
