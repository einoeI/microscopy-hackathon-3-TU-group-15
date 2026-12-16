# Wann ist eine Lücke vertrauenswürdig?

[Start](Start.md) · [Pipelines und Ensembles](Pipelines.md) · [Generative Verfahren](Generativ.md) · [Evaluation](Versuchsplan.md)

Eine Domänenwand kann links oder rechts durch ein Loch laufen. Sind beide Wege gleich plausibel, ergibt ihr Mittel womöglich zwei schwache Wände. Der mittlere quadratische Fehler kann dabei klein sein. Die Frage, wo tatsächlich eine Wand liegt, bleibt offen. Deshalb sollten wir neben den geforderten Karten für Mittelwert und Standardabweichung einzelne plausible Verläufe aufbewahren.

## Welche Unsicherheit schätzen wir?

Die Zielgröße ist der fehlende **Messwert** unter Kenntnis der sichtbaren Pixel und der Maske. Auch ein perfektes Strukturmodell kann zufälliges Messrauschen nicht vorhersagen. Mehr Daten können dagegen die Unsicherheit über Modellparameter verringern. Fehlende Information über den individuellen Verlauf einer Wand bleibt auch bei gut gelerntem Modell bestehen.

| Ansatz | Was die Karte liefert | Typischer blinder Fleck |
|---|---|---|
| Fehler aus künstlichen Lücken | Empirische Fehlergröße für vergleichbare Geometrien und Umgebungen | Seltene Strukturen und neue Materialien |
| [Kalman + RTS](Reddy-Kalinin.md) | Streuung des geschätzten Zustands unter dem angenommenen Verlauf von Wert und Steigung | Ein unerwarteter Richtungswechsel hinter dem Scanende kann weit außerhalb des Intervalls liegen |
| Gaußprozess mit festem Kernel | Bedingte Varianz aus Lage der Messpunkte, Kernel und Rauschmodell | Bei identischer Geometrie unabhängig von den gemessenen Intensitäten |
| Netz mit zwei Ausgängen | Ortsabhängiger Mittelwert und positive Varianz, z. B. per Softplus | Eine große Varianz kann systematischen Bias verdecken |
| Ensemble | Variation zwischen Modellen plus deren jeweilige Vorhersagevarianz | Gemeinsamer Trainingsbias bleibt unsichtbar |
| Bedingte Stichproben | Streuung der erzeugten Lösungen | Sampler kann ganze Lösungsfamilien auslassen |

Für den Gaußprozess unterscheidet [GPML, Kapitel 2](https://gaussianprocess.org/gpml/chapters/RW2.pdf) zwischen latenter Funktion und verrauschter Beobachtung. Bei der Vorhersage eines Messwerts gehört unabhängiges Beobachtungsrauschen einmal in die Varianz. Eine schon aus Messfehlern geschätzte Varianz enthält es in der Regel bereits.

Für K gleich gewichtete Modelle mit Mittelwerten μₖ und Varianzen vₖ gilt nach dem Gesetz der totalen Varianz

$$
\bar\mu=K^{-1}\sum_k\mu_k,\qquad
v=K^{-1}\sum_k\left[v_k+(\mu_k-\bar\mu)^2\right].
$$

Das ist die Varianz der endlichen Mischung. Bei unabhängigen Ziehungen aus einer unbekannten Verteilung stattdessen deren Stichprobenvarianz mit Nenner K−1 schätzen. Für beide Varianten gilt beim Rückweg aus einer Normierung y = a·x + b, dass die Standardabweichung mit |a| multipliziert wird. Der Offset beeinflusst nur den Mittelwert. [Lakshminarayanan et al., NeurIPS 2017](https://proceedings.neurips.cc/paper_files/paper/2017/hash/9ef2ed4b7fd2c810847ffa5fa85bce38-Abstract.html) liefern die Grundlage für den Ensemble-Vergleich.

## Welche Streuung passt zu einem gewichteten Ensemble?

Bei nichtnegativen Gewichten mit Summe eins gibt es zwei verschiedene Fragen.

**Wie breit ist eine Mischung möglicher Vorhersageverteilungen?** Wird mit Wahrscheinlichkeit $w_k$ die Verteilung von Modell $k$ gewählt, ergibt sich

$$
\mu=\sum_k w_k\mu_k,\qquad
v_{\rm Mischung}=\sum_k w_k\left[v_k+(\mu_k-\mu)^2\right].
$$

**Wie groß ist der Fehler eines gewichteten Mittelwerts?** Werden alle Schätzungen gemittelt, ist der Fehler $e=\sum_k w_k e_k$. Bei festen Gewichten und Fehlerkovarianz $\Sigma$ beträgt seine Varianz $w^\top\Sigma w$. Für den mittleren quadratischen Fehler kommt noch der quadrierte Bias hinzu. Zwei Modelle können dieselbe Wand falsch platzieren. Die Streuung ihrer Mittelwerte bleibt dann klein, während der tatsächliche Fehler groß ist.

Bei gelernten Gewichten, einer harten Auswahl oder einer [Kaskade](Pipelines.md) kann die vollständige Regel auf separaten Bildern ausgewertet werden. Ihre Restfehler liefern eine Basis für die Kalibrierung, auch wenn einzelne Methoden gar keine eigene Varianz liefern. Bei einer Kette lassen sich die Standardabweichungen der Stufen wegen ihrer Abhängigkeit nicht einfach addieren.

## Übertragbare Ideen aus der Kalibrierung von Reddy und Kalinin

Die Autoren lernen eine monotone Zuordnung von der rohen Unsicherheit zu einer empirisch angepassten Streuung. Bei den beschädigten Pixeln steigt die Abdeckung eines 95-%-Intervalls von 72,23 % auf 90,87 %. Sie bleibt damit 4,13 Prozentpunkte unter dem Ziel. [Tabelle S6 im Supplement, S. 31](https://arxiv.org/pdf/2609.10638v1#page=31) betrifft M08 mit zwei Aufnahmen. Die Zahl 90,87 % ist weder die Challenge-Metrik `coverage_90` noch ein Kalibrierungsnachweis für das Hauptmodell M07.

Für unsere einzelne Aufnahme drei Varianten bei identischem Mittelwert vergleichen. Zuerst die Wurzel der geglätteten Wertvarianz verwenden, dann den globalen Faktor aus Schritt 3 unten, schließlich eine monotone Zuordnung auf separaten Kalibrierbildern. Dazu Pixel nach roher Streuung gruppieren und den beobachteten RMSE je Gruppe monoton anpassen. Bei wenigen unabhängigen Bildern prüfen, ob der einfache Faktor auf neuen Aufnahmen stabiler ist. Abdeckung und CRPS für innere Lücken und Scanenden getrennt berichten. Die empirische Anpassung an Messwerte enthält deren Rauschen bereits.

## Kalibrierung ohne geheime Referenzbilder

1. **Bilder trennen.** Auf Trainingsbildern zusätzliche Masken ziehen. Pro verdecktem Pixel nur Merkmale aus dem verbleibenden Bild berechnen. Geeignet sind Abstand zum Messrand, Zahl gestützter Achsen, lokale Streuung am Rand und Differenz zweier Interpolatoren.
2. **Fehler lernen.** Pro Gruppe den quadratischen Fehler mitteln und die Wurzel ziehen. Kleine Gruppen mit dem übergeordneten Maskentyp zusammenlegen. Bei systematisch positivem oder negativem Fehler zuerst den Mittelwert prüfen. Der RMSE enthält auch diesen Bias.
3. **Auf getrennten Kalibrierbildern skalieren.** Sei s eine strikt positive Rohschätzung. Für gaußsche negative Log-Likelihood bei festem Mittelwert folgt durch Ableiten der optimale globale Faktor a = √Mittelwert[(Fehler/s)²]. Dann σ = a·s. Das Gewicht pro Bild und Maskenart vorher festlegen. Diese Anpassung optimiert weder direkt den CRPS noch alle Abdeckungsniveaus.
4. **Auf unberührten Bildern testen.** In Gruppen ähnlicher σ den beobachteten RMSE gegen √Mittelwert(σ²) auftragen. Zusätzlich die Anteile innerhalb ±0,6745σ, ±1,2816σ, ±1,6449σ und ±1,9600σ prüfen. Sie sollten bei normalverteilten Fehlern ungefähr 50, 80, 90 und 95 Prozent betragen.

Ein mögliches Warnsignal sind 99 % Abdeckung in glatten Regionen und 81 % an Wänden. Bei gleich vielen Pixeln stimmt der Gesamtwert von 90 % perfekt. [Kuleshov et al., ICML 2018](https://proceedings.mlr.press/v80/kuleshov18a.html) behandeln die Nachkalibrierung von Regressionsprognosen. [Levi et al., 2022](https://www.mdpi.com/1424-8220/22/15/5540) zeigen die Grenzen einer rein globalen Prüfung. Eine konstante σ kann die richtige Gesamtabdeckung erreichen und zur Lokalisierung schwieriger Stellen völlig unbrauchbar sein. Bei konstanter Karte ist die Pearson-Korrelation mit dem absoluten Fehler undefiniert.

## Warum der CRPS hilft

Der CRPS vergleicht die gesamte vorhergesagte Verteilungsfunktion mit der Sprungfunktion am beobachteten Wert. Für eine Normalverteilung mit z = (y−μ)/σ, Standardnormaldichte φ und Verteilungsfunktion Φ ergibt sich

$$
\mathrm{CRPS}=\sigma\left[z(2\Phi(z)-1)+2\phi(z)-1/\sqrt{\pi}\right].
$$

Bei perfektem Mittelwert kostet eine zu breite Verteilung noch etwa 0,234·σ. Für σ gegen null geht der Score in den absoluten Fehler über. Grundlage ist [Gneiting & Raftery, 2007](https://sites.stat.washington.edu/raftery/Research/PDF/Gneiting2007jasa.pdf). Der [Server](https://huggingface.co/spaces/adityaraghavan98/mic-hackathon-1.27-scoring/blob/fc49f390ab65199c0d0c8f90909cdc878e2318a9/scoring.py) mittelt genau diese Gauß-Formel über fehlende Pixel und dividiert durch die Spannweite des Referenzbildes. Zwei verschiedene Stichprobenverteilungen mit gleichem übergebenem Mittelwert und gleicher Standardabweichung ergeben denselben Score. Für die wissenschaftliche Interpretation kann es trotzdem relevant sein, ob sich die möglichen Wandlagen auf zwei getrennte Bereiche konzentrieren.

## Wo die Forschung weitergeht

- [Angelopoulos et al., ICML 2022](https://proceedings.mlr.press/v162/angelopoulos22a.html) untersuchen bildweise kalibrierte Intervalle unter anderem für quantitative Phasenmikroskopie und TEM-Superauflösung. Relevant ist die Kontrolle des Anteils verfehlter Pixel unter den jeweiligen Annahmen an Kalibrier- und Testbilder. Das liefert keine simultane Garantie für jedes Atom. Bei Materialwechsel ist Austauschbarkeit fraglich. Ein einzelnes 90-%-Intervall bestimmt zudem keine Standardabweichung ohne Verteilungsannahme.
- [Neural Posterior Principal Components, NeurIPS 2023](https://proceedings.neurips.cc/paper_files/paper/2023/hash/74fc5575632191d96881d8015f79dde3-Abstract-Conference.html) beschreiben zusammenhängende Richtungen der Bildvariation. Für uns wäre eine verschobene Wand als gemeinsame Veränderung interpretierbarer als viele unabhängige Fehlerbalken.
- [Benchmarking Uncertainty Quantification of Plug-and-Play Diffusion Priors, Preprint 2026](https://arxiv.org/abs/2602.04189) vergleicht Sampler unter anderem mit analytisch bekannten Posteriorverteilungen. Höhere Rekonstruktionsgüte ging nicht zwingend mit besserer Verteilungstreue einher. Auch ein exakt gesampelter, aber für PFM ungeeigneter Prior bliebe problematisch.
- [Task-Driven Uncertainty Quantification](https://pmc.ncbi.nlm.nih.gov/articles/PMC12109201/) verlagert die Auswertung auf abgeleitete Größen. Für die Gruppe bietet sich an, aus jeder Stichprobe Wandposition oder Gitterabstand zu extrahieren und die Streuung dieser Größen neben der Pixelkarte zu berichten. Das ist ein Transfer-Vorschlag, kein validiertes Ergebnis für unsere Proben.
