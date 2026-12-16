# Bildinpainting: Grundlagen, Methoden und Transfer zur Mikroskopie

[← Vault-Start](Start.md) · [Challenge 1.27: Trust the Fill](../../challenge/Introduction.md)

## Kurzüberblick

Inpainting rekonstruiert unbekannte Pixel aus den beobachteten Pixeln, einer Maske und einem Prior über mögliche Bilder. Formal: Für Bild $x$, Maske $M$ (1 = fehlend, wie im Client) und nullgefüllte Messung $y=(1-M)\odot x$ suche $\hat x$, sodass die bekannten Pixel erhalten bleiben und der fehlende Bereich strukturell plausibel ist. Sobald große Bildteile fehlen, ist die Aufgabe mehrdeutig: mehrere Lösungen können mit denselben Beobachtungen vereinbar sein. „Sieht realistisch aus“ und „entspricht der tatsächlich gemessenen Oberfläche“ sind daher verschiedene Ziele.

Für *Trust the Fill* ist klassische Bildinpainting-Literatur nützlich, aber ihre Foto-Benchmarks sind keine Materialphysik. Das Challenge-Set enthält 256×256-AFM-, PFM-, KPFM- und HAADF-STEM-Bilder sowie sechs unterschiedliche Masken; fehlende Pixel allein werden bewertet. Die Masken und Scanrichtung sind deshalb Teil des Problems, keine zufällige Datenbeschädigung. Besonders wichtig: ein gefüllter Domänenwandknick, eine zusätzliche STEM-Atomebene oder ein erfundener Kornrand können visuell glatt wirken und trotzdem wissenschaftlich falsch sein.

## Entwicklungslinien

| Familie | Idee und passende Fälle | Typische Grenze |
|---|---|---|
| PDE-/Diffusionsverfahren | Farbe oder Intensität entlang lokaler Gradienten in die Fehlstelle fortsetzen; gut für kleine Lücken und glatte Flächen | große Löcher verwischen Kanten; Textur und Periodizität fehlen |
| Patch-/Exemplarverfahren | ähnliche Patches aus dem Bild oder einer Datenbank kopieren; geeignet für wiederholte Texturen | Patch-Auswahl kann Nähte, falsche Wiederholungen und geometrische Fehler erzeugen |
| CNN-/GAN-Verfahren | trainierte bedingte Abbildung von maskiertem Bild und Maske auf eine Ergänzung | trainingsdomänen- und maskenabhängig; Regression glättet Mehrdeutigkeit, adversariales Training kann Details halluzinieren |
| Transformer/Fourier-Verfahren | globale oder weitreichende Abhängigkeiten über Bildbereiche nutzen | hoher Datenbedarf; Photodaten-Prior entspricht nicht automatisch Materialmikroskopie |
| Diffusions-/generative Priors | Verteilung möglicher vollständiger Bilder iterativ sampeln und mit Messungen verbinden | langsam, multimodal und priorabhängig; plausible Probe ist keine Ground-Truth-Schätzung |

### 1. Klassische Verfahren: Kontinuität gegen Textur

- **Bertalmio et al. (2000), „Image Inpainting“** formulieren das Problem als Fortsetzung von Bildstrukturen in beschädigte Bereiche. Die Methode transportiert lokale Information entlang von Isophoten (Linien gleicher Intensität) und ist der grundlegende PDE-Zweig der Literatur ([SIGGRAPH-Publikationsseite](https://dl.acm.org/doi/10.1145/344779.344972), [Princeton-Eintrag](https://collaborate.princeton.edu/en/publications/image-inpainting/)). Sie bewahrt dünne Kanten über kurze Distanzen, nicht aber große komplexe Muster.
- **Telea (2004), Fast Marching Method** füllt Pixel von der Lochgrenze schrittweise nach innen und ist eine praktische schnelle klassische Baseline ([DOI](https://doi.org/10.1080/10867651.2004.10487596)). Geeignet als Referenz für kleine Blobs und vereinzelte Ausfälle; liefert keine probabilistische Unsicherheit.
- **Criminisi, Pérez & Toyama (2004), exemplar-based inpainting** wählen Patches entlang einer Prioritätsfront, die Strukturfortsetzung und Texturähnlichkeit kombiniert ([Primär-PDF, Microsoft Research](https://www.microsoft.com/en-us/research/wp-content/uploads/2016/02/criminisi_tip2004.pdf)). Gut bei Textur mit Wiederholungen innerhalb desselben Bildes; weniger gut, wenn die fehlende Mikrostruktur nicht anderswo vorkommt.
- **Efros & Leung (1999), non-parametric texture synthesis** zeigen, wie Textur pixel- bzw. nachbarschaftsweise aus dem beobachteten Bild synthetisiert wird ([ICCV-Paper/DOI](https://doi.org/10.1109/ICCV.1999.790383)). Das ist ein Vorläufer texturbasierter Ergänzung, kein allgemeines geometrisches Modell.
- **Barnes et al. (2009), PatchMatch** beschleunigen Suche nach ähnlichen Patch-Korrespondenzen durch randomisierte Suche und Verfeinerung ([ACM DOI](https://doi.org/10.1145/1531326.1531330)). Eine nützliche klassische Referenz für wiederkehrende Körner- oder Gitterbereiche, sofern das gesuchte Muster im selben Bild tatsächlich vorkommt.

### 2. Mikroskopie ist kein Foto-Spezialfall

Der Transfer sollte an physikalischen Messbedingungen geprüft werden: Rasterbilder haben eine Scanachse, richtungsabhängige Artefakte, modalitätsspezifische Kontraste und oft nur wenige Bilder pro Materialsystem. Eine Überblicksarbeit zu AFM-Rekonstruktion unterscheidet Interpolation (lokale Mittelung) von Inpainting (Fortsetzung erkannter Merkmale) und behandelt ausdrücklich ausgedünnte Scanlinien ([Chen et al., *Enhancement and Recovery in Atomic Force Microscopy Images*, PDF](https://www.math.ucla.edu/~bertozzi/papers/AFM11.pdf)). In einer Vergleichsstudie zu sieben AFM-Zellbildern schnitt eine einfache dünne Rasterabtastung mit konventioneller Interpolation für die getesteten Daten überraschend gut ab; das ist ein wichtiger Baseline-Befund, aber kein universelles Ergebnis für ferroelektrische Domänen, KPFM oder STEM ([Arildsen et al., AFM-Unterabtastung und Rekonstruktion, PDF](https://vbn.aau.dk/ws/files/226752344/double.pdf)).

Für STEM ist die Wiederholung im Fourierraum ein starker Prior, kann aber Materialgrenzen und Defekte verfehlen. **He et al. (ICCV 2021)** kombinieren lokale Faltungsmerkmale mit einem Frequenzraum-Prior zur Rekonstruktion extrem dünn abgetasteter STEM-Bilder; sie berichten robuste Resultate bei unterschiedlichen Abtastraten und Poissonrauschen, gegenüber den damaligen Vergleichsmethoden ungefähr 50 % bessere Leistung im eigenen Versuchsaufbau ([ICCV-Paper](https://openaccess.thecvf.com/content/ICCV2021/papers/He_A_Hybrid_Frequency-Spatial_Domain_Model_for_Sparse_Image_Reconstruction_in_ICCV_2021_paper.pdf)). Sparse Sampling ist eng verwandt, aber nicht identisch mit sechs nachträglich erzeugten Maskenarten.

**SPIDER (Pan & Scheuring, Nature Communications 2026)** ist ein besonders passender aktueller Transferbeleg: Es lernt selbstüberwacht aus redundant aufgenommenen Trace-/Retrace-Daten und rekonstruiert in HS-AFM auch ausgelassene Scanlinien. Die Autoren berichten bis zu 6-fache Beschleunigung und eine Rekonstruktion, die bei 6-fach unterabgetasteten Linien mit überwachten Methoden vergleichbar ist ([Primärartikel](https://www.nature.com/articles/s41467-026-76973-8)). Die Methode setzt aber die Trace-/Retrace-Redundanz und ihre Voraussetzungen voraus; sie ist nicht direkt auf beliebige einzelne Challenge-Bilder, KPFM, PFM oder große Lakes übertragbar.

Ein allgemeiner Mikroskopie-Roadmap-Artikel hebt die Kernrisiken hervor: hochwertige gepaarte Daten sind schwierig zu erfassen; selbstüberwachte Methoden haben andere Rauschannahmen und können strukturierte Störungen übersehen; die inverse Aufgabe ist ill-posed; Bildmetriken allein belegen keine zuverlässige wissenschaftliche Quantifizierung ([*Roadmap on deep learning for microscopy*, Journal of Physics: Photonics](https://doi.org/10.1088/2515-7647/ae0fd1)). Für die Domänenfrage bedeutet das: ein Modell auf natürlichen RGB-Fotos kann Kanten und lokale Textur lernen, aber weder AFM-Höhenstatistik, scharfe PFM-Domänenwände, KPFM-Potentialkontraste noch STEM-Gitter als korrektes Messsignal garantieren.

### 3. CNNs, GANs und weitreichender Kontext

- **Pathak et al. (2016), Context Encoders** trainieren einen Encoder-Decoder, fehlende Bildregionen aus Kontext zu ergänzen ([arXiv](https://arxiv.org/abs/1604.07379)). Das führte zu modernen lernbasierten Completion-Modellen; Rekonstruktionsverluste tendieren zu Durchschnittslösungen.
- **Iizuka et al. (2017), Globally and Locally Consistent Image Completion** ergänzen lokale Synthese durch einen globalen Diskriminator, damit lokale Füllung zum ganzen Bild passt ([ACM SIGGRAPH-Paper](https://dl.acm.org/doi/10.1145/3072959.3073659)). Semantische Kohärenz hilft Fotos, ist aber keine physikalische Nebenbedingung.
- **Yu et al. (2018), Generative Image Inpainting with Contextual Attention** führen eine nichtlokale Attention ein, die passende sichtbare Bildmerkmale in die Fehlstelle überträgt ([arXiv](https://arxiv.org/abs/1801.07892)). Sie kann interne Wiederholungen nutzen, aber findet keine Belege, wenn die Struktur außerhalb der Maske nicht vorkommt.
- **Liu et al. (2018), Partial Convolutions** maskieren ungültige Pixel in jeder Faltung und aktualisieren die gültige Region dynamisch ([ECCV-Paper](https://openaccess.thecvf.com/content_ECCV_2018/papers/Guilin_Liu_Image_Inpainting_for_ECCV_2018_paper.pdf), [arXiv](https://arxiv.org/abs/1804.07723)). Eine einflussreiche Behandlung beliebig geformter Masken; das Modell bleibt von Trainingsbildern und Maskenverteilung abhängig.
- **Nazeri et al. (2019), EdgeConnect** sagen zuerst Kanten voraus und füllen danach Textur, um Struktur und Erscheinung zu entkoppeln ([arXiv](https://arxiv.org/abs/1901.00212)). Eine hilfreiche Analogie bei PFM-Domänenwänden und STEM-Kristallkanten: die Kanten müssen aus Messdaten/Physik stammen, nicht aus Foto-Labels.
- **Zheng et al. (2019), Pluralistic Image Completion** modellieren mehrere mögliche Ergänzungen statt einer einzelnen Regression ([CVPR-Paper](https://openaccess.thecvf.com/content_CVPR_2019/papers/Zheng_Pluralistic_Image_Completion_CVPR_2019_paper.pdf)). Das ist konzeptionell näher an Unsicherheit, aber Vielfalt allein ist keine Kalibrierung.
- **Suvorov et al. (LaMa, WACV 2022)** verbinden Fast Fourier Convolutions mit großem effektiven rezeptiven Feld, großflächigen Trainingsmasken und perceptual loss. Das Paper berichtet gute Leistung bei großen Masken, periodischen Mustern und höherer Testauflösung als im Training ([WACV/arXiv](https://arxiv.org/abs/2109.07161), [Projektseite](https://advimman.github.io/lama-project/)). Deshalb ist LaMa eine sinnvolle nicht-diffusive Vergleichsbasis; Material-Transfer muss eigens validiert werden.
- **Li et al. (MAT, CVPR 2022)** kombinieren Convolutions und mask-aware Transformer-Attention, um große Masken und lange Abhängigkeiten in hochauflösenden Bildern zu behandeln ([CVPR-Paper](https://openaccess.thecvf.com/content/CVPR2022/papers/Li_MAT_Mask-Aware_Transformer_for_Large_Hole_Image_Inpainting_CVPR_2022_paper.pdf)). MAT ist auf mehrere plausible Foto-Ergänzungen ausgelegt, nicht auf quantitative Messgenauigkeit.

## Zuordnung zur Challenge

| Challenge-Maske / Signal | Plausible Prioren für eine Baseline | Hauptrisiko, das getrennt zu messen ist |
|---|---|---|
| `dropped_pixels`, kleine `blobs` | lokale/interpolative Schätzung; robuste Residuenstreuung | Kantenpixel nicht über Nachbarn quer über die Domänenwand glätten |
| `scan_lines` | Scanachsen-aware Interpolation, Frequenz-/Periodizitäts- oder Zeilenmodell; AFM-SPM-Vergleich mit Interpolation und SPIDER | Linienkorrelation und Anisotropie; glatte Füllung verliert hohe Raumfrequenzen |
| `random_lines` | lokale Richtung/Struktur und exemplarischer Kontext | dünne Linien können echte Korngrenzen oder Domänen schneiden |
| `lakes` | nichtlokale CNN-/Transformer-/Diffusionsprioren, plus physikalische/Gitterbedingungen | mit wachsender Maske wächst Mehrdeutigkeit; große Bereiche können keine eindeutige Rekonstruktion tragen |
| `cutoff` | Fortsetzung entlang Scanreihenfolge; explizite Extrapolationsunsicherheit | keine Beobachtung jenseits der Schnittlinie; Priorfehler nehmen mit Vorhersagehorizont zu |
| PFM / STEM | Kanten, Gitterfrequenz, Domänen- und Symmetrieprioren | glatte Pixelmetriken verschleiern Topologiefehler, zusätzliche Wände oder Atome |

Die Challenge-Normalisierung erfolgt pro Bild an der wahren Datenrange. Darum sollten Methoden mit identischem Train/Test-Protokoll verglichen werden; eine natürliche Foto-Benchmark wie FFHQ oder ImageNet beantwortet die Challenge-Metrik nicht. Die beobachteten Pixel nach der Rekonstruktion wieder exakt einzusetzen verhindert, dass ein Verfahren auch gültige Messungen überschreibt.

## Auswahlregel

Für die Challenge zuerst Interpolation, Total Variation und den [sequenziellen Schätzer von Reddy und Kalinin](Reddy-Kalinin.md) auf denselben Lücken vergleichen. TV bevorzugt kleine räumliche Änderungen und kann einzelne scharfe Übergänge erhalten. Der sequenzielle Schätzer schreibt dagegen die lokale Steigung entlang der Scanrichtung fort. An einer verdeckten Stufe können beide Verfahren scheitern, wenn auch auf unterschiedliche Weise. Deshalb Lage und Höhe der Stufe zusätzlich zum mittleren Fehler prüfen. LaMa und Diffusionsverfahren anschließend mit demselben [Versuchsplan](Versuchsplan.md) bewerten.

## Literaturauswahl (Primärquellen)

Die verlinkten Arbeiten in den Abschnitten oben umfassen klassische PDE- und Patch-Verfahren, AFM/STEM-Rekonstruktion sowie CNN-, Transformer- und Mikroskopie-Transferarbeiten. Zur generativen Inpainting-Literatur siehe [Generativ.md](Generativ.md).
