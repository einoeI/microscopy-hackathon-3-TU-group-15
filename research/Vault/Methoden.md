# Welche Verfahren können die Lücken füllen?

[Start](Start.md) · [Pipelines und Ensembles](Pipelines.md) · [Evaluation](Versuchsplan.md) · [Trainingsdaten](Trainingsdaten.md)

**Eine Methode liefert eine Rekonstruktion.** Die Pipeline entscheidet, ob sie allein verwendet, mit anderen gemischt oder in einer zweiten Stufe korrigiert wird. Die 30 Tabellenfelder beschreiben Datengruppen. In jeder Gruppe können [viele Modellvarianten und Ensembles](Pipelines.md) antreten. Alle Zuordnungen sind Hypothesen.

## Ein Bild, zwei unterschiedliche Probleme

Fehlt bei einem Scan jede zweite Zeile, liegen oft direkt darüber und darunter Messwerte. Fehlt das letzte Drittel, kann die nächste Körnergrenze vollständig unsichtbar sein. Deshalb kann eine Lücke mit 50 % fehlenden Werten leichter sein als eine mit 30 %. Im STEM hängt die Vorhersagbarkeit zusätzlich davon ab, ob dasselbe Gitter auf beiden Seiten der Lücke erkennbar ist.

## Kandidaten je Kanal und Maske

Die Tabelle nennt **Beispiele für zusätzliche Vergleiche**. Als gemeinsame Bezugspunkte kommen einfache Interpolation, Total Variation (TV), die maskierte Kalman-Variante mit zwei Zuständen (S2) aus dem [Leitpaper](Reddy-Kalinin.md) und ein maskenbewusstes Netz infrage. GP steht für Gaußprozess, „Richtung“ für Interpolation entlang lokaler Strukturen und „Dämpfung“ für einen mit Abstand abklingenden Trend. Die Auswahl bleibt in jedem Feld offen.

| Maske | AFM-Höhe | PFM-Amplitude | Topografie | KPFM | HAADF-STEM |
|---|---|---|---|---|---|
| Einzelpixel · `dropped_pixels` | Kubisch, GP | Richtung, GP | Kubisch, Patches | GP | Fourier, Patches |
| Streifen · `random_lines` | Richtung, GP | Richtung, TV | Richtung, Patches | Richtung, GP | Fourier, Richtung |
| Zeilen · `scan_lines` | S2, GP | S2, Richtung | S2, GP | S2, GP | Fourier, periodischer GP |
| Kleine Löcher · `blobs` | Biharmonisch, GP | TV, Richtung | Biharmonisch, Patches | GP, biharmonisch | Patches, Fourier |
| Große Löcher · `lakes` | GP, Patches | TV, U-Net | Patches, U-Net | GP, U-Net | Fourier, bedingte Diffusion |
| Scanabbruch · `cutoff` | Dämpfung, Zustandsmodell | Dämpfung, Patches | Dämpfung, Patches | Dämpfung, GP mit Trend | Fourier, Patches |

**Lesebeispiel.** Bei PFM mit großem Loch ist die Frage, ob eine Domänenwand ihren Verlauf behält. TV und ein U-Net können beim mittleren Fehler ähnlich liegen, aber unterschiedliche Wandlagen liefern. Bei einem STEM-Scanabbruch ist die entsprechende Frage, wie lange Gitterperiode und Phase stabil bleiben. Der Abstand zur letzten Zeile gehört deshalb in die Auswertung.

## Welche Annahme steckt hinter welcher Methode?

| Verfahren | Welche Information wird genutzt? | Wann kann es scheitern? |
|---|---|---|
| Mittelwert, Median, letzte Zeile | Einfache Kontrollen für Scanabbrüche. Der Median ignoriert Ausreißer, die letzte Zeile erhält den Randanschluss. | Konstante Flächen verlieren Textur. Eine wiederholte Zeile erzeugt Streifen. |
| Linear, kubisch, richtungsabhängig | Zwischen bekannten Werten interpolieren, bei Kanten bevorzugt entlang ihrer Orientierung. Bei vollständig fehlenden Zeilen vertikal stützen. | Kubische Kurven können überschwingen. Für eine ganz fehlende Spalte fehlt die vertikale Stütze. |
| Harmonisch, biharmonisch, TV | Harmonische Fortsetzung glättet Gradienten, biharmonische Fortsetzung bestraft Krümmung. TV minimiert die Summe der lokalen Gradientenbeträge und lässt Sprünge eher zu. | Feine Texturen verschwinden. TV kann flache Stufen erzeugen. Ohne beidseitige Stützen ist die Randannahme entscheidend. |
| Kalman-Filter und RTS-Glätter | S2 verfolgt pro Spalte Wert und Steigung. In Lücken entfallen Messupdates. Spätere Zeilen können die Vorhersage rückwirkend verbessern. | Lange Extrapolation kann weglaufen. Bei reinem `cutoff` fehlen spätere Messungen. Der Rückwärtslauf liefert dort keine neue Information. |
| Gedämpfter Trend, AR, DMD | Die Schätzung kann mit der Distanz zu einem typischen Niveau zurückkehren. Autoregression oder Dynamic Mode Decomposition lernen die Fortsetzung aus beobachteten Zeilen. | Ein rascher Materialwechsel bricht die angenommene Dynamik. Ein langfristig stabiler Trend kann zu früh gedämpft werden. |
| Lokaler Gaußprozess (GP) | Ein räumlicher Kernel beschreibt Zusammenhänge, etwa Matérn für raue Flächen oder periodische Komponenten für Gitter. Liefert eine modellabhängige Varianz. | Mit falscher Korrelationslänge werden Wände verwischt. Fern von Daten dominiert der angenommene Mittelwert. |
| Fourier, Wavelets, Compressed Sensing | Gitterfrequenzen und Phasen an sichtbare Werte anpassen oder wenige tragende Koeffizienten suchen. | Masken erzeugen eigene Peaks. Ein perfektes Gitter kann Defekte verdecken. Eine FFT des nullgefüllten Bildes allein reicht nicht. |
| Patches, Non-Local Means, PatchMatch | Ähnliche sichtbare Ausschnitte suchen und passende Fortsetzungen gewichten. | Seltene Strukturen haben keine Analoga. Quellpatches mit Testwerten würden Information verraten. |
| U-Net oder Residualnetz | Maske und beobachtete Werte gemeinsam verarbeiten. Direkte Bildschätzung oder Korrektur einer vorhandenen Schätzung. | Wenige unabhängige Bilder, falsche Größenordnung und Materialwechsel können den Transfer begrenzen. |
| Deep Image Prior | Ein zunächst untrainiertes Netz wird pro Bild an den sichtbaren Messungen angepasst. Seine Architektur wirkt als Prior. | Rechenzeit pro Bild und Wahl des Abbruchpunkts. Bei langer Anpassung kann das Netz Messrauschen reproduzieren. |
| Bedingte Diffusion | Mehrere plausible Fortsetzungen unter Beachtung der Messwerte ziehen. Modell und Startschätzung können separat variiert werden. | Hoher Aufwand und erfundene Details. Mehrere ähnliche Bilder können denselben systematischen Fehler haben. |

Zu den Grundlagen siehe [Inpainting](Inpainting.md), [Rastersonden](Mikroskopie.md), [STEM](STEM.md), [generative Modelle](Generativ.md) und die Originalarbeit zu [Deep Image Prior](https://arxiv.org/abs/1711.10925).

## Welche Modelle könnte man trainieren?

| Kandidat | Idee und mögliche Anwendung | Vergleich, der den Beitrag sichtbar macht |
|---|---|---|
| Kleines U-Net | Informationen über mehrere Auflösungen verbinden. Messbild und Gültigkeitsmaske als getrennte Kanäle. Für alle sechs Masken denkbar. | Direkt den Messwert oder nur die Korrektur einer Interpolation vorhersagen. |
| [Partial Convolutions](https://arxiv.org/abs/1804.07723) oder [Gated Convolutions](https://arxiv.org/abs/1806.03589) | Nur gültige Nachbarn normiert verrechnen oder deren Relevanz lernen. Interessant für unregelmäßige Löcher. | Bei gleicher Netztiefe mit einer gewöhnlichen Faltung samt Maskenkanal vergleichen. |
| [LaMa und Fourier-Faltungen](https://arxiv.org/abs/2109.07161) | Globale Zusammenhänge in gelernten Merkmalen erfassen. Potenzial für große Löcher und wiederkehrende Muster. | Gegen lokale Faltungen und eine explizit angepasste Fourier-Basis vergleichen. Letztere benötigt kein Bildkorpus. |
| [Masked Autoencoder](https://arxiv.org/abs/2111.06377) | Aus sichtbaren Patches fehlende Bildteile rekonstruieren. Mögliches Vortraining für größere räumliche Zusammenhänge. | Zufällige Trainingspatches mit echten Maskengeometrien vergleichen. Einzelne fehlende Zeilen können innerhalb eines Patches liegen. |
| [Bedingte Diffusion](Generativ.md) oder angepasste [SPM-BrushNet-Variante](https://doi.org/10.1016/j.apsusc.2026.168408) | Mehrere mögliche Wandverläufe oder Gitterfortsetzungen erzeugen. | Bei ähnlichem Zeitbudget den Mittelwert gegen ein direktes Netz und die Streuung gegen empirische Fehlerkarten stellen. |

**Wie viel Spezialisierung?** Möglich sind ein gemeinsames Netz für alle Kanäle mit Kanalangabe, ein gemeinsamer Encoder mit getrennten Ausgängen, Spezialisten je Kanal oder je Maskenfamilie und im Extremfall ein Netz je Tabellenfeld. Ein gemeinsames Modell sieht mehr verschiedene Beispiele. Ein Spezialist kann eine passende Skala und Geometrie lernen, hat aber etwa bei KPFM sehr wenige unabhängige Aufnahmen. Auch ein kanalspezifisches Netz kann künstlich mit allen sechs Masken trainiert werden.

**Woher kommen die Ziele?** Bei vollständigen [externen Bildern](Trainingsdaten.md) lassen sich beliebige Bereiche verdecken. Auf Challenge-Bildern stehen nur zusätzlich verdeckte, ursprünglich gemessene Werte als Ziele zur Verfügung. Selbstüberwachtes Training erzeugt viele Masken, aber keine neuen unabhängigen Proben. [Ambient Diffusion](https://arxiv.org/abs/2305.19256) untersucht das Lernen aus zusätzlich beschädigten Daten unter eigenen Annahmen an den Messprozess. Ob diese bei strukturierten Scanabbrüchen gelten, bleibt offen.

**Welche Verlustfunktion?** Quadratischer Fehler begünstigt den bedingten Mittelwert, absoluter Fehler den Median. Ein Netz mit zwei Ausgängen kann Mittelwert und positive Streuung gemeinsam über gaußsche negative Log-Likelihood oder CRPS lernen. Ein zusätzlicher Gradienten- oder Spektralterm könnte Kanten bzw. Gitter erhalten. Dafür müssen auch die beteiligten Referenzwerte bekannt sein. Die Wirkung auf Fehler, Struktur und [Kalibrierung](Unsicherheit.md) lässt sich getrennt beurteilen.

## Welches wissenschaftliche Detail darf nicht verloren gehen?

| Kanal | Was die Annahmen plausibel macht | Aussagekräftige Zusatzdiagnose |
|---|---|---|
| AFM-Höhe | Lokal glatte Höhenfelder mit möglichen Stufen | Stufenhöhe, Rauheit, Richtungsprofil |
| PFM-Amplitude | Schmale Minima und gerichtete Wände zwischen Domänen | Lage, Tiefe und Breite des Minimums. Amplitude allein verrät die Polarisation nicht eindeutig. |
| Topografie | Körner verschiedener Größen, wiederkehrende Formen und scharfe Ränder | Korngrenzen und räumliche Autokorrelation |
| KPFM | Räumlich korrelierte Potentiale mit Übergängen an Grenzflächen | Potentialkontrast und Übergangsbreite, ggf. getrennt nach Beleuchtung |
| HAADF-STEM | Lokale Gitterordnung, falls im jeweiligen Scan nachweisbar | Peaklage, Gitterabstand und bekannte Defekte getrennt. Auch ein falsches Gitter kann ein passendes Leistungsspektrum haben. |

Diese Diagnosen brauchen bekannte Referenzbereiche oder kontrollierte synthetische Beispiele. In einer tatsächlich unbeobachteten Region lässt sich die Existenz eines einzelnen Defekts aus der Rekonstruktion allein nicht bestätigen.
