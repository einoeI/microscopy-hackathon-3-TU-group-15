# Generative Inpainting-Modelle und Unsicherheit

[← Vault-Start](Start.md) · [Challenge 1.27: Trust the Fill](../../challenge/Introduction.md) · [Grundlagen und klassische Verfahren](Inpainting.md)

## Warum generativ?

Bei großen Fehlstellen sind meist mehrere Bilder mit den bekannten Pixeln vereinbar. Ein deterministischer Regressor gibt nur eine Schätzung zurück; ein generatives Modell kann eine bedingte Verteilung approximieren:

$$
 p(x_{\mathrm{fehlt}}\mid x_{\mathrm{beobachtet}}, M, \text{Prior}).
$$

Für jedes Bild können mehrere bedingte Samples $x^{(1)},\ldots,x^{(K)}$ Mittelwert und Standardabweichung liefern. Diese Streuung beschreibt zunächst Variation der erzeugten Lösungen, nicht automatisch eine kalibrierte Fehlerwahrscheinlichkeit. Eine Stichprobenstreuung kann an einer systematisch falschen, aber vom Modell bevorzugten Struktur klein sein. Kalibrierung braucht daher Ground-Truth-Holdouts, Coverage-/CRPS-Auswertung und eine Prüfung, ob Unsicherheit mit tatsächlichem Fehler wächst. Für wissenschaftliche Bilder zählt außerdem die Erhaltung des Messsignals: natürliche Bildähnlichkeit oder semantische Plausibilität belegt keine korrekte Oberfläche.

## Von pluralistischen Completion-Modellen zu Diffusion

**Pluralistic Image Completion (Zheng et al., CVPR 2019)** ist ein früher expliziter Ansatz für mehrere plausible Füllungen derselben Maske ([CVPR-Primärpaper](https://openaccess.thecvf.com/content_CVPR_2019/papers/Zheng_Pluralistic_Image_Completion_CVPR_2019_paper.pdf)). **Palette (Saharia et al., SIGGRAPH 2022)** formuliert Image-to-Image-Aufgaben als konditionale Diffusion und evaluiert unter anderem Inpainting; eine allgemeine Mehr-Aufgaben-Diffusion konnte im eigenen ImageNet-Vergleich task-spezifische GAN-/Regressionsbaselines erreichen oder übertreffen ([Google Research](https://research.google/pubs/palette-image-to-image-diffusion-models/), [arXiv](https://arxiv.org/abs/2111.05826)). Diffusionssamples sind vielseitig, aber Bild-/Texttraining auf Naturfotos legt keinen atomaren oder ferroelektrischen Prior fest.

### Zero-shot-Prior vs. maskenkonditioniertes Modell

| Ansatz | Kernmechanismus | Stärken | Begrenzung für `Trust the Fill` |
|---|---|---|---|
| RePaint (CVPR 2022) | Vortrainiertes unbedingtes DDPM: während der Rückwärtsdiffusion werden bekannte Pixel wieder an die Messung angeglichen | keine Inpainting-Neutrainierung; beliebige Masken, mehrere Samples, auch extreme Löcher | sehr viele Schritte; Naturbildprior kann Materialdetails erfinden |
| DDNM (ICLR 2023) | Projektions-/Nullraumkorrektur koppelt generativen Prior an lineare Messoperatoren | zero-shot und data-consistency; kann diverse Lösungen erzeugen | Standardannahmen sind lineare Bildoperatoren und pretrained prior; maskenkonsistente Ausgabe ist nicht zwingend mikroskopisch real |
| konditionale Latent-Diffusion / Inpainting-Checkpoint | maskiertes Bild und Maske werden bei Training/Inferenz konditioniert | praktische Detail- und Kontextkontrolle | Vortrainingsdomäne, VAE-Verluste und Samplingkosten; Farbe/Struktur kann an der Naht abweichen |
| angepasste SPM-Diffusion | ein Vortrainingsmodell mit SPM-Daten und Artefaktmasken feinjustieren | kann die Domänenlücke verkleinern; wenig trainierbare Gewichte möglich | kleiner neuer Benchmark, noch kein Nachweis über Challenge-Daten oder Modalitäten |

**RePaint (Lugmayr et al., CVPR 2022)** zeigt, dass ein unbedingtes DDPM durch erneutes Einsetzen der beobachteten Pixel auch ohne trainiertes Inpainting-Netz benutzt werden kann ([CVPR-Paper](https://openaccess.thecvf.com/content/CVPR2022/papers/Lugmayr_RePaint_Inpainting_Using_Denoising_Diffusion_Probabilistic_Models_CVPR_2022_paper.pdf), [arXiv](https://arxiv.org/abs/2201.09865)). Es ist eine wichtige Machbarkeitsdemonstration und Samplingbaseline; die Iterationsschleife ist teuer und der Prior entscheidet, welche ungeprüften Details entstehen.

**DDNM (Wang, Yu & Zhang, ICLR 2023)** nutzt die Nullraum-Komponente eines vortrainierten Diffusionsmodells für verschiedene lineare inverse Probleme, darunter Inpainting ([OpenReview](https://openreview.net/forum?id=mRieQgMtNTQ), [arXiv](https://arxiv.org/abs/2212.00490)). Es ist kein auf SPM trainiertes Modell. Auf einer Maske die beobachteten Pixel zu respektieren löst nur die Datentreue; sie sagt nicht, ob die verborgene Domänenwand oder Atomanordnung stimmt.

## Der Stand 2024–2026: Bildqualität, Geschwindigkeit, Kontrollierbarkeit

Neuere Arbeiten optimieren nicht alle dasselbe Kriterium. Ergebnisse aus FFHQ/Places2/ImageNet oder auf semantisch geführte Bildbearbeitung fokussierte Vergleiche dürfen nicht als Rangliste für Mikroskopie gelesen werden.

| Arbeit | Neuerung und berichtete Evidenz | Relevante Einschränkung / Transfer |
|---|---|---|
| **PowerPaint (ECCV 2024)** | task prompts bündeln Objektentfernung, text-/formgesteuertes Inpainting und Outpainting in einem Modell ([ECCV/arXiv](https://arxiv.org/abs/2312.03594), [Projekt](https://powerpaint.github.io/)) | Semantische Steuerung ist für genaue unbeaufsichtigte Materialrekonstruktion nicht automatisch nützlich; der Prompt kann das Ergebnis zusätzlich biasen. |
| **BrushNet (ECCV 2024)** | Dual-Branch-Diffusion bringt maskierte Pixelmerkmale hierarchisch in ein vortrainiertes Modell ein; Autoren berichten Vorteile gegen mehrere Inpainting-Vergleiche auf Bildqualität, Maskenregion und Text-Kohärenz ([ECCV-Paper](https://www.ecva.net/papers/eccv_2024/papers_ECCV/papers/03014.pdf), [arXiv](https://arxiv.org/abs/2403.06976)) | stammt aus allgemeiner Bildgenerierung; hoher Nutzen für Fotos beweist keinen materialwissenschaftlichen Transfer. |
| **TD-Paint (ICLR 2025)** | zeitabhängige Pixelkonditionierung nutzt bekannte Pixel bereits am Anfang der Diffusion; kein Architekturumbau oder teure RePaint-artige Zusatzschleife nötig; laut Autoren bessere Ergebnisse als Diffusionsbaselines über drei Bilddatensätze bei geringerer Komplexität ([ICLR-Proceedings](https://proceedings.iclr.cc/paper_files/paper/2025/hash/fe489a28a54583ee802b8e2955c024c2-Abstract-Conference.html)) | Ziel ist primär Samplingeffizienz unter nativen Datensätzen, keine Unsicherheitskalibrierung oder Mikroskopievalidierung. |
| **RAD (CVPR 2025)** | räumlich variabler Rauschplan erzeugt Regionen asynchron in einem normalen Reverse-Prozess. Auf FFHQ, LSUN Bedroom und ImageNet berichten Autoren starke FID-/LPIPS-Werte und bis zu etwa 100× schnellere Inferenz als RePaint (256×256, eine NVIDIA TITAN RTX) ([CVF-Primärpaper](https://openaccess.thecvf.com/content/CVPR2025/papers/Kim_RAD_Region-Aware_Diffusion_Models_for_Image_Inpainting_CVPR_2025_paper.pdf)) | Zeitvergleich und SOTA-Aussage gelten für diesen Versuchsaufbau; FID/LPIPS bewerten natural-image-Ähnlichkeit, nicht korrekte AFM-/STEM-Messwerte. |
| **ASUKA (CVPR 2025 Highlight)** | MAE-Rekonstruktionsprior gegen unnötige Objekterfindung und angepasster VAE-Decoder gegen Farbinhomogenität; mit SD 1.5/FLUX auf Places2 und MISATO verglichen ([CVF-Primärpaper](https://openaccess.thecvf.com/content/CVPR2025/papers/Wang_Towards_Enhanced_Image_Inpainting_Mitigating_Unwanted_Object_Insertion_and_Preserving_CVPR_2025_paper.pdf), [Projekt samt Code/Daten](https://yikai-wang.github.io/asuka/)) | behandelt visuelle Halluzination und Farbe in Fotos; überträgt weder MAE-Features noch Fotofarbkontinuität ohne Prüfung auf Höhenwerte oder STEM-Intensität. |
| **Zero-Shot Restoration mit Few-Step Consistency Models (CVPR 2025)** | Guidance mit Konsistenzmodellen demonstriert Inpainting unter nur vier Network Function Evaluations und weitere inverse Probleme ([CVF-Paper](https://openaccess.thecvf.com/content/CVPR2025/papers/Garber_Zero-Shot_Image_Restoration_Using_Few-Step_Guidance_of_Consistency_Models_and_CVPR_2025_paper.pdf)) | weniger Schritte bedeuten niedrigere Laufzeit, aber garantieren weder bessere Unsicherheit noch korrekte wissenschaftliche Details. |
| **SPM BrushNet LoRA (Wei et al., arXiv 2026)** | direkter Transfer auf Scanning-Probe-Mikroskopie: weniger als 0,2 % BrushNet-Parameter mit 7.390 Artefakt-/Clean-Paaren aus 739 experimentellen Scans feinjustiert; Vorabdruck berichtet +6,61 dB PSNR und etwa halbiertes LPIPS gegenüber Zero-shot sowie Leistung ähnlich oder leicht über Volltraining ([arXiv:2603.14850](https://arxiv.org/abs/2603.14850)) | 2026er Preprint, keine begutachtete Abschlussveröffentlichung; das Resultat bezieht sich auf die Autoren-Benchmark und ist keine unabhängige Replikation oder Challenge-Ergebnis. |
| **SPIDER (Nature Communications 2026)** | selbstüberwachte AFM/SPM-Restoration aus Trace-/Retrace-Redundanz rekonstruiert ausgelassene Scanlinien, laut Autoren bis 6× schneller ([Primärpaper](https://www.nature.com/articles/s41467-026-76973-8)) | für HS-AFM-Daten und Trace-/Retrace-Aufnahme entworfen; für Challenge-Einzelbilder/Masks nur Transferhypothese. |

**Einordnung im Dezember 2026.** RAD und TD-Paint zielen auf effiziente Bildgenerierung, ASUKA auf unerwünschte Objekte und Farbfehler. Für unsere Rastersondendaten ist die [BrushNet-Studie von Wei et al.](https://doi.org/10.1016/j.apsusc.2026.168408) besonders relevant. Die Ergebnisse erlauben keine Rangfolge über alle sechs Masken der Challenge.

## Unsicherheit: Was ein `std` wirklich bedeutet

1. **Aleatorisch / bedingt mehrdeutig:** mehrere verborgene Strukturen passen zu denselben Daten, etwa eine lange `cutoff`-Fortsetzung oder eine große Lücke bei `lakes`. Sample-Varianz kann einen Teil zeigen.
2. **Epistemisch / Domänenunsicherheit:** das Modell hat solche Materialien, Kontraste, Scanartefakte oder Masken nicht gelernt. Standarddiffusionssampling zeigt sie oft nicht zuverlässig, vor allem, wenn alle Samples denselben falschen Prior teilen.
3. **Kalibrierung:** über Holdout-Ground-Truth Coverage, CRPS und Fehler-Std-Korrelation berechnen. Ein nominales 90-%-Intervall sollte annähernd 90 % der wahren Werte enthalten; Challenge-Metriken (`coverage_90`, `calib_error`, `unc_err_corr`, CRPS) messen genau verschiedene Aspekte davon.
4. **Strukturierte Fehler:** Pixel-`std` behandelt Nachbarfehler als getrennte Unsicherheiten und bildet räumlich korrelierte Gitter-/Domänenalternativen nicht vollständig ab. Er kann epistemisch nützlich sein, ist aber kein vollständiges Posterior über Topologien.

**Ma et al. (2024), U2AFN** sagen eine Unsicherheitskarte zusammen mit dem Füllbild voraus und verwenden niedrig unsichere ergänzte Pixel in einem adaptiven Feedback-Schritt ([Expert Systems with Applications, DOI 10.1016/j.eswa.2023.121148](https://doi.org/10.1016/j.eswa.2023.121148)). Das ist ein Modellbeispiel für explizite Unsicherheit, aber keine Garantie der Übertragbarkeit oder Kalibrierung an den unbekannten Challenge-Daten. **Zheng et al. (2019)** zeigen mehrfache Lösungen; **RePaint/DDNM** können posteriorartige Samples liefern. In allen Fällen muss Sample-Streuung gegen reale Holdout-Fehler geprüft werden, weil „divers“ nicht dasselbe wie „kalibriert“ bedeutet.

## Empfehlung für den Challenge-Einsatz

- Pro Messkanal und Maskenart dieselben zurückgehaltenen Daten für alle Modelle verwenden. Die [Kalibrierung](Unsicherheit.md) auf getrennten Bildern vornehmen.
- Den Mittelwert der generierten Bilder mit Interpolation, TV und der [Kalman-RTS-Referenz](Reddy-Kalinin.md) vergleichen. Die Streuung separat gegen deren kalibrierte Fehlerkarten prüfen. Für alle Verfahren denselben [Versuchsplan](Versuchsplan.md) verwenden.
- Diffusionssamples mit beobachteten Pixeln hart konditionieren, ihre `std` nicht ungeprüft als Fehlerbalken interpretieren und Mittelwert/Standardabweichung auf den fehlenden Pixeln auf getrennten Kalibrierbildern je Maskenklasse prüfen.
- Zusätzlich die physikalischen Diagnosebilder ansehen: PFM-Wandposition und -schärfe, AFM-Topographiekontinuität, KPFM-Kontrast, STEM-Fourierpeaks/Atomabstände. Solche Prüfungen ergänzen die Challenge-Metriken, ersetzen sie aber nicht.
- Größere `lakes` und `cutoff` als erwartbar unsicher behandeln. Wenn das Modell mehrere plausible Lösungen gibt, ist das eine Information über die Datenlücke, nicht automatisch ein Anlass, den Mittelwert als exakte Messung auszugeben.

## Literatur und direkte Primärquellen

Zentrale Arbeiten sind [Palette](https://arxiv.org/abs/2111.05826), [RePaint](https://arxiv.org/abs/2201.09865), [DDNM](https://arxiv.org/abs/2212.00490), [PowerPaint](https://arxiv.org/abs/2312.03594), [BrushNet](https://arxiv.org/abs/2403.06976), [TD-Paint](https://proceedings.iclr.cc/paper_files/paper/2025/hash/fe489a28a54583ee802b8e2955c024c2-Abstract-Conference.html), [RAD](https://openaccess.thecvf.com/content/CVPR2025/papers/Kim_RAD_Region-Aware_Diffusion_Models_for_Image_Inpainting_CVPR_2025_paper.pdf), [ASUKA](https://openaccess.thecvf.com/content/CVPR2025/papers/Wang_Towards_Enhanced_Image_Inpainting_Mitigating_Unwanted_Object_Insertion_and_Preserving_CVPR_2025_paper.pdf), [U2AFN](https://doi.org/10.1016/j.eswa.2023.121148), [SPM BrushNet LoRA](https://arxiv.org/abs/2603.14850) und [SPIDER](https://www.nature.com/articles/s41467-026-76973-8). Klassische und nichtdiffusive Grundlagen stehen in [Inpainting.md](Inpainting.md).
