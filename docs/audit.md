# Wo sich weitere Arbeit lohnt · Bestandsaufnahme #81

**Für die Unsicherheit von `strongweight` lohnt sich zuerst ein Test der Uneinigkeit seiner Mitglieder. Beim Bildfehler verspricht ein zusätzlicher GMRF-Anteil am meisten.** Bei Scanabbrüchen außerhalb von STEM erklärt eine harmonische Beimischung bereits **72,4 %** des beobachteten NRMSE-Gewinns.

| Rang und Entscheidung | Gewinn auf Train 0, bezogen auf 30 Zellen | Aufwand und Risiko |
| --- | --- | --- |
| 1 · [#86 Uneinigkeit und Distanz](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/86) | CRPS −0,000458 gegenüber reiner Neuskalierung, −0,000873 gegenüber `distance`. Bild unverändert. | Die 90-%-Abdeckung fällt gegenüber `distance` von 90,32 % auf 87,06 %. Fehlende Mitgliedsprognosen kosten Rechenzeit. |
| 2 · [#87 GMRF ergänzen](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/87) | NRMSE −0,000304 gegenüber `strongweight`, davon −0,000143 über 50:50 hinaus. | Ein Anteil je Zelle außerhalb von STEM und Cutoff. Nur drei KPFM-Gruppen auf Train. |
| 3 · [Cutoff außerhalb STEM](#scanabbruch) **bewusst zurückgestellt** | NRMSE −0,000093 gegenüber `strongweight`. Eine harmonische Beimischung erklärt **72,4 %** davon. | Die freie Wahl pro Kanal spart gegenüber der harmonischen Beimischung nur noch 0,000026 NRMSE. Der Großteil des Gewinns liegt in AFM-Höhe. |

Die [Rangfolge](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/81#issuecomment-7792845986) stand vor der beschreibenden Auswertung fest. Die Zahlen sind explorative Hinweise aus **2.220 Train-Fällen**, keine Prognosen für neue Bilder. Bei Rang 2 und 3 bleiben die übrigen Zellen unverändert. NRMSE und CRPS bewerten unterschiedliche Ziele.

[Stand der Verfahren](#stand-der-verfahren) · [30 Zellen nach Restfehler](audit_tables.md#wo-der-restfehler-liegt) · [Folds](#vergleich-der-archivierten-läufe) · [Train-Vergleich](#spielraum-auf-train-0) · [Literatur](#literaturabgleich) · [Reproduktion](#reproduktion)

## Stand der Verfahren

**SW** bezeichnet den eingefrorenen Mittelwert von [`strongweight` aus #61](strongweight.md). Die Einschätzungen gelten für die geprüften Varianten und den verbleibenden Zeitrahmen. Die Methodenlinks führen zu Parametern und Suchräumen. Im Anhang stehen die [größten Fehler je Verfahren](audit_tables.md#größte-fehler), [Sonderpfade gegen axes](audit_tables.md#pfade) und die Werte für [AFM](audit_tables.md#afm-höhe), [PFM](audit_tables.md#pfm-amplitude), [Topografie](audit_tables.md#topografie), [KPFM](audit_tables.md#kpfm) und [STEM](audit_tables.md#stem).

### Einzelverfahren

| Verfahren | Einschätzung und offene Frage |
| --- | --- |
| [Median, linear und axes](../trustfill/reference.py) | Als Referenzen ausgereizt. Ohne Stütze greifen Spalten- und Achseninterpolation auf den Median zurück, `axes` bei Cutoff direkt. Für Richtungswahl ist GMRF aussichtsreicher. |
| [Harmonisch #16](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/58) | Als Basis ausgereizt. Der Laplace-Löser bewältigt alle Fälle, verliert am stärksten bei STEM-Lakes. Lokale Leitfähigkeit bleibt offen. |
| [Biharmonisch #17](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/54) | Eine weitere Anpassung lohnt kaum. Die harte Tiefengrenze kann Nähte erzeugen. Ein weicher Übergang wäre denkbar, doch GMRF gewinnt den direkten Train-Vergleich in allen 30 Zellen. |
| [TV #10](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/57) | Richtungsabhängige TV bleibt offen. Die isotrope Variante erreicht in 876 Fällen das Iterationslimit und liegt dort mit 0,065603 NRMSE hinter `axes` mit 0,065051. |
| [GMRF #59](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/67) | Der anisotrope Mittelwert ist als Zusatz aussichtsreich. Die native Streuung ist vor allem auf PFM zu breit. Beim isotropen Modell erreicht `scale` in Standard 0,05929 CRPS gegenüber 0,04179 mit `distance` am gleichen Bild. |
| [NLM #14](nlm.md) | Als Mitglied sinnvoll. Bei Cutoff finden sich in Standard nur für 8,05 % der Zielpixel passende Nachbarschaften. Eine größere Suche mit Drehung und Skalierung hat dort wenig Aussicht. |
| [PatchMatch #18](patch.md) | Vorerst ausgereizt. Glättung allein erklärt 81,8 % des Standard-Gewinns gegen `axes`. Ohne Cutoff ist sie in Full sogar besser. `patch_smooth` bleibt Kontrolle, `harmonic` ist der bevorzugte Baustein. Rangreduktion ähnlicher Patches bleibt offen. |
| [Wavelet #15](wavelet.md) | Als Einzelverfahren vorerst ausgereizt. 93,7 % des Standard-Gewinns gegen `axes` stammen vom harmonischen Start. Gerichtete Filter wären neu. Eine zweite Schrumpfung nach einer starken Mischung schadete in #69. |
| [DCT und CS #19](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/64) | Außerhalb STEM lohnt die globale DCT kaum, besonders bei Scanlinien. Selbst auf STEM liegt CS mit 0,102577 NRMSE hinter Wavelet mit 0,088437. Ein bildinternes Wörterbuch wäre ein anderer Ansatz. |
| [Fourier #9](fourier.md) | Auf STEM offen. In Fold 0 gelangen 9 Gitterfits in 120 Fällen, in Full 339 von 570. Sonst greift Gaußglättung. Eine lokale Verzerrungskarte müsste sich auch an [Defekten und Strukturtreue](structure.md) messen lassen. |

### Auswahl und Mischungen

| Verfahren | Einschätzung und offene Frage |
| --- | --- |
| [Gleichgewichtung #38](equal.md) | Als Kontrolle ausgereizt. Fourier und NLM zu gleichen Teilen verlieren auf STEM gegen Fourier allein, besonders bei Abbruch. #34 prüft variable Anteile. |
| [Lookup #37](lookup.md) | Weitere feste Tabellen lohnen kaum. Der Standardvorteil der Zellwahl gegen Patch verschwindet ohne STEM-Cutoff. Für KPFM reicht die Stütze nur zur Kanalwahl. #39 prüft weichere Gewichte. |
| [Selektor #35](selector.md) | Vorerst ausgereizt. Die bildweise Fehlerprognose gewinnt ohne STEM nur 0,000142 NRMSE gegen Lookup. Insgesamt liegt `harmonic` gleichauf. Gewichte aus der Unsicherheit der Rangfolge bleiben offen. |
| [Selbstprüfung #34](selfweight.md) | Für die beiden Paare ausgereizt. Große STEM-Abbrüche bleiben schwach gestützt. Regionen und Nähe der Prüfstellen gehören zu #76–#79. |
| [Kaskaden #62](cascade.md) | Die serielle Ergänzung lohnt derzeit nicht. Patch mit harmonischem Rückfall verliert gegen `harmonic` in allen Folds, der Gittertrend mit Restkorrektur gegen das Halbmittel in allen STEM-Zellen. |
| [strongweight #61](strongweight.md) | Offen. Die harte Wahl anhand zweier Prüfmasken erklärt 78,7 % des NRMSE-Vorteils gegenüber `harmonic`. Bei AFM- und STEM-Cutoff bleibt harmonisch besser. #86 und #87 trennen Streuung und Bildfehler. |
| [Feste Gewichte #39](fixedweight.md) | Für diesen Kandidatensatz ausgereizt. Trotz Schrumpfung der Zellgewichte zum Kanalgewicht bleibt STEM-Cutoff schwach. [#69](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/75) erweitert den Satz um GMRF und Wavelet. |
| [Pixelgewichte #40](pixel.md) | Ein größeres Netz lohnt derzeit kaum. 61,2 % des Gewinns gegenüber bildgemittelten Gewichten stammen aus STEM-Cutoff. Ohne STEM bleiben 0,000229 NRMSE. Ein eigenes Unsicherheitsziel fehlt. |
| [Finalmix #69](finalmix.md) | Weitere Vergrößerung lohnt kaum. Ohne STEM liegen die erweiterte feste Mischung und SW bei 0,049310 und 0,049331 praktisch gleichauf. Vier Mitglieder kosten nur 0,000052 NRMSE zusätzlich. #87 prüft stattdessen einen Zusatz zu SW. |
| [Unsicherheit #32](finalists.md) | Offen. Alle 20 Kalibrierentscheidungen ergaben `distance`. Der Full-CRPS von SW sinkt gegenüber `constant` von 0,036240 auf 0,033620, die Abdeckung von 91,77 % auf 88,53 %. #86 prüft die Uneinigkeit zusätzlich. |

### Weitere Teamverfahren

Stand 17.12.2026. Die verlinkten Revisionen belegen den sichtbaren Code. Für diese Aufgaben lagen im gemeinsamen Vergleich keine gepaarten Falltabellen vor.

| Person und Aufgabe | Sichtbarer Stand | Einordnung in #81 |
| --- | --- | --- |
| Jan · [#11 Trainingsfreie Rekonstruktion](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/11) | Auf [`jan`](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/blob/76acb636e82efe2924f661ced7c4b866ccd62e47/challenge/gp_kalman_fusion_v3.py) liegt ein Skript für die Fusion von Gaußprozess und Kalman-Filter. | nicht bewertet, keine gemeinsamen v3-Fallmetriken |
| Jan · [#12 Lokale Gaußprozesse](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/12) | [`gp_inpaint.py`](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/blob/76acb636e82efe2924f661ced7c4b866ccd62e47/challenge/gp_inpaint.py) enthält eine kachelweise Vorhersage mit lokalem Kontext. | nicht bewertet, keine gemeinsamen v3-Fallmetriken |
| Jan · [#13 Kalman-Filter](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/13) | [`notrain/gp_kalman_fusion`](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/blob/83409e9bf1f30c016da2e5040f48921d27b5570e/challenge/gp_kalman_fusion_v3_1.py) enthält einen zeilenweisen Filter mit Messmaske. | nicht bewertet, keine gemeinsamen v3-Fallmetriken |
| Jan · [#24 RTS](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/24) | Im [Fusionsskript](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/blob/83409e9bf1f30c016da2e5040f48921d27b5570e/challenge/gp_kalman_fusion_v3_1.py) lässt sich die Rückwärtsglättung abschalten. Der getrennte Vergleich ist im Issue als blockiert markiert. | nicht bewertet, keine gemeinsamen v3-Fallmetriken |
| Philipp · [#22 Vortraining](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/22) | [`issue/22-pretraining`](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/blob/42b0feaef44c59208539689c4074d0b277932b69/examples/pretrain_common.py) enthält Datenaufbereitung und gemeinsame Trainingsschleife. | nicht bewertet, keine gemeinsamen v3-Fallmetriken |
| Philipp · [#23 Diffusion](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/23) | [`issue/23-diffusion`](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/blob/52f57f172065213b621de6dd6f173f7762bad6d5/examples/diffusion.py) enthält einen Adapter für bedingte Diffusion. | nicht bewertet, keine gemeinsamen v3-Fallmetriken |
| Philipp · [#26 Lernbare Varianz](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/26) | Der zweite U-Net-Ausgang für die Pixelvarianz ist im Issue als blockiert markiert. | nicht bewertet, keine gemeinsamen v3-Fallmetriken |
| Philipp · [#43 Residual-U-Net](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/43) | [`issue/43-residual-unet`](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/blob/4dc90270afaf5308d4ef21d8e736a0d64601763c/examples/resunet.py) ergänzt `axes` um eine gelernte Korrektur. | nicht bewertet, keine gemeinsamen v3-Fallmetriken |
| Philipp · [#49 LaMa](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/49) | [`issue/49-lama`](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/blob/b636fdbfcd34c49c187e6e4a806b5bee2c8fe25a/examples/lama.py) enthält einen Adapter mit Fourier-Faltungen. | nicht bewertet, keine gemeinsamen v3-Fallmetriken |

## Wo der Restfehler liegt

**Cutoff trägt 34,95 % zur NRMSE von SW bei, Lakes weitere 20,34 %.** STEM-Cutoff ist mit 8,62 % die größte Zelle. Der Abstand zum besten Einzelverfahren macht dort aber nur 0,000039 im Gesamtmittel aus. SW schlägt den jeweiligen Einzelsieger in 18 von 30 Zellen. Unter den Einzelverfahren gewinnt GMRF 17 Zellen, Wavelet acht, Fourier vier und NLM eine. [Alle 30 Anteile, Sieger und Abstände](audit_tables.md#wo-der-restfehler-liegt).

## Vergleich der archivierten Läufe

**NRMSE / normalisierter Gauß-CRPS** mit `constant`, kleiner ist besser. Die Mittelung erfolgt über Wiederholungen, dann Bilder, dann gleich gewichtete Zellen. Full führt alle Bilder vor dem Zellmittel zusammen. [Alle Varianten](audit_tables.md#folds) · [Teilmengen](audit_tables.md#teilmengen) · [Laufzeiten](audit_tables.md#laufzeiten)

| Auswahl | Fälle | strongweight | axes | harmonic | patch_smooth | wavelet |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Full | 3.660 | 0,056302 / 0,036240 | 0,066813 / 0,043166 | 0,060021 / 0,037980 | 0,062635 / 0,040655 | 0,059252 / 0,037683 |
| 0 · Standard | 720 | 0,056679 / 0,037009 | 0,071539 / 0,047561 | 0,059568 / 0,038448 | 0,066786 / 0,044577 | 0,058764 / 0,038163 |
| 1 | 720 | 0,057136 / 0,036305 | 0,066604 / 0,041742 | 0,060851 / 0,038191 | 0,062341 / 0,039236 | 0,060136 / 0,037885 |
| 2 | 720 | 0,054160 / 0,035272 | 0,062139 / 0,040065 | 0,057926 / 0,036916 | 0,058252 / 0,037716 | 0,057135 / 0,036618 |
| 3 | 720 | 0,060712 / 0,038317 | 0,072279 / 0,045182 | 0,065361 / 0,040435 | 0,067707 / 0,042462 | 0,064425 / 0,040076 |
| 4 | 780 | 0,054072 / 0,035007 | 0,062456 / 0,041630 | 0,057751 / 0,036640 | 0,058911 / 0,039587 | 0,057113 / 0,036392 |
| Ohne STEM | 3.090 | 0,049331 / 0,032091 | 0,056866 / 0,036178 | 0,052715 / 0,033574 | 0,053626 / 0,034253 | 0,051956 / 0,033306 |
| Ohne Cutoff | 3.050 | 0,043950 / 0,029684 | 0,052334 / 0,034753 | 0,048329 / 0,031696 | 0,048473 / 0,032605 | 0,047413 / 0,031339 |
| STEM-Cutoff | 95 | 0,145554 / 0,088277 | 0,208532 / 0,143403 | 0,144423 / 0,087244 | 0,200867 / 0,136083 | 0,144393 / 0,087260 |

## Spielraum auf Train 0

Für die 74 Bilder in 57 Herkunftsgruppen wurden die Folds 2–4 abwechselnd zurückgehalten. Jeweils zwei dienten der Anpassung, der dritte der Prüfung. Die Eingrenzung der Teilmengen auf denselben Train-Bildern macht die Befunde explorativ.

### Streuung bei gleichem Bild

Als Maß der Uneinigkeit dient die Standardabweichung aller Mitgliedsprognosen je Pixel, auch derjenigen mit Gewicht null. Bei unverändertem Bild sinkt der CRPS von 0,032509 mit `distance` über 0,032094 nach Neuskalierung auf **0,031636 mit zusätzlicher Streuung**. Ohne STEM beträgt der Vorteil gegenüber der Neuskalierung 0,000444. Vertauschen der Streuung innerhalb derselben Abstandsklasse verschlechtert den CRPS in allen 30 Zellen. Bei Cutoff enthalten die nominellen 90-%-Intervalle nur 82,92 % der Zielwerte. [#86](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/86) prüft deshalb auch die Abdeckung und eine Variante nur mit aktiven Mitgliedern. [Raster und Kontrollen](audit_tables.md#streuung-bei-gleichem-bild) · [Rückfall](audit_tables.md#rückfall-bei-geringer-stütze)

### Ein zusätzlicher Anteil

`gmrf_aniso` schlägt `biharmonic` auf Train in allen 30 Zellen. In den 20 Zellen ohne STEM und Cutoff sinkt die NRMSE von 0,035841 bei SW auf 0,035600 bei gleichen Anteilen und **0,035385 bei einem auf Train geschätzten Anteil**. Der Vorteil gegenüber 50:50 bleibt bei allen 46 Gruppenauslassungen erhalten. [#87](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/87) prüft die Übertragung auf die äußeren Folds. [Kontrollen und Obergrenzen](audit_tables.md#ein-weiteres-mitglied-für-strongweight)

### Scanabbruch

In den vier Cutoff-Zellen außerhalb von STEM erreicht SW 0,108334, SW mit harmonischer Ergänzung 0,107830 und die freie Paarwahl 0,107638. Auf STEM-Cutoff verschlechtert die innere Paarwahl die NRMSE von 0,137416 auf 0,139900. **Rang 3 bleibt zurückgestellt.** [Rechenweg und Vergleich nach Kanal](audit_tables.md#scanabbruch)

## Literaturabgleich

Die [Forschungsnotizen](../research/Vault/Start.md) und die Originalarbeiten liefern Hinweise für ein einzelnes 256×256-Bild mit bekannter Maske. Die publizierten Fehlermaße fließen nicht in die lokale Rangliste ein.

| Thema | Befund und Übertragbarkeit |
| --- | --- |
| Diffusion, TV und GMRF | [Anisotrope TV](https://ipa.math.uni-heidelberg.de/ipa-bib-generate/Papers/lenzen_berger_ssvm2015.pdf#page=6) erhöht auf fünf Testbildern die Ähnlichkeit gegenüber TV um 0,017–0,046 bei Optimierung mit bekannter Referenz. [Anisotrope Diffusion](https://mss.academiaromana-is.ro/mem_sc_st_2019/4_Barbu_MSS%202019.pdf#page=13) erreicht 36,13 statt 29,69 dB bei harmonischer Füllung, die Stichprobe ist wenig dokumentiert. Das [Raum-Zeit-GMRF](https://charlesbouman.org/publications/orig-pdf/oe-2014.pdf#page=5) nutzt spätere Aufnahmen, die hier fehlen. |
| NLM und PatchMatch | [Mehrere Quellen pro Patch](https://cs.uwaterloo.ca/~jorchard/academic/Wong_ICIP08.pdf#page=3) bringen auf vier Bildern 1,03–2,46 dB gegenüber einer Quelle. [Rotation und Skalierung](https://gfx.cs.princeton.edu/pubs/Barnes_2010_TGP/generalized_pm.pdf#page=1) erweitern die Suche, ersetzen aber keine Messstütze. Bei zufälligen Ausfällen auf Monarch liegen [Blockoperatoren](https://www.aimsciences.org/article/doi/10.3934/ipi.2018058?viewType=HTML) bei 27,25 gegenüber 26,63 dB mit IDI-BM3D. [SPG-SC](https://mdpi-res.com/d_attachment/micromachines/micromachines-12-01205/article_deploy/micromachines-12-01205-v2.pdf#page=10) gewinnt auf 13 Farbbildern mit Textmasken und 50–80 % zufälligem Ausfall 0,45 dB gegen gewichtete Kernnormminimierung. |
| Wavelets, CS und Wörterbücher | [Gerichtete Framelets](https://www.cambridge.org/core/services/aop-cambridge-core/content/view/8F79ED004D4AE6C29616341B6932B00A/S1446181117000219a.pdf/image_inpainting_from_partial_noisy_data_by_directional_complex_tight_framelets.pdf#page=6) schlagen auf Barbara (512×512, rauschfrei) die Shearlet-Referenz bei 50 % zufälligem Ausfall um 1,56 dB, bei 80 % nur um 0,03 dB. Bei [BPFA auf 256×256 STEM](https://arxiv.org/pdf/2112.11955#page=5) bringen zufällige Messpositionen bei 10 % Abtastung rund 1 dB gegenüber Zeilensprüngen. Unsere Maske steht fest. |
| STEM und Gitter | [FSHNet](https://openaccess.thecvf.com/content/ICCV2021/papers/He_A_Hybrid_Frequency-Spatial_Domain_Model_for_Sparse_Image_Reconstruction_in_ICCV_2021_paper.pdf#page=1) erreicht auf 45 synthetischen Beispielen bei 3,125 % Abtastung und Dosis 10 pro Messpixel 25,85 dB gegenüber 18,38 mit CSNet. Es nutzt vier Teilaufnahmen. Ein Gewinn bei Drift oder Defekten auf einem Einzelbild bleibt unbelegt. |
| Zeilenlücken und Cutoff | [SPM-Vergleich, Tab. S5](https://arxiv.org/pdf/2609.10638#page=30) auf fünf synthetischen Oberflächenfamilien mit sechs Lückenbreiten und bekannter Maske ergibt 0,071 RMSE für TV, 0,080 für CS, 0,082 für NLM und 0,086 für Kalman mit RTS. Bei [Scanabbruch](../research/Vault/Reddy-Kalinin.md) fehlen dem Rückwärtslauf spätere Messungen. |
| Ensembles | [Stacking](https://statistics.berkeley.edu/sites/default/files/tech-reports/367.pdf#page=6) senkt bei 100 Aufteilungen des Housing-Datensatzes den mittleren quadratischen Testfehler von 20,9 auf 19,0. [Noise2Self](https://proceedings.mlr.press/v97/batson19a/batson19a.pdf#page=5) verbessert NLM bei synthetischer Entrauschung von 28,9 auf 30,4 dB. Benachbarte Scanfehler können abhängig sein. [Luftbilder aus 47 Gebieten](https://www.biom.uni-freiburg.de/mitarbeiter/dormann/kattenborn-2022-isprs-open-journal-of-photogrammetry-and-remote-sensing.pdf) zeigen bis knapp 30 % Überschätzung bei zufälliger Kachelteilung. Herkunftsgruppen zusammenhalten. |
| Unsicherheit | [EMOS](https://www.wavestoweather.de/publications/previous_publications/gneiting_2005a.pdf#page=1) senkt bei Luftdruck nach rollender Anpassung über 40 Tage den CRPS von 1,66 beim biasbereinigten Ensemble auf 1,39 und verändert dabei auch das Mittel. [Konforme Quantilregression](https://arxiv.org/pdf/1905.03222#page=5) verkürzt im heteroskedastischen Simulationsbeispiel die Intervalle von 2,91 auf 1,99 bei rund 91 % Abdeckung. Die marginale Garantie setzt Austauschbarkeit voraus. Sie gilt nicht automatisch je Pixel. |
| Hinweise zu GP, Kalman und Netzen | Im [SPM-Vergleich](https://arxiv.org/pdf/2609.10638#page=30) erreicht GP 0,091 RMSE. In der separaten Komponentenstudie senkt RTS den RMSE des Filters um 6,61 %. Für Jan sind innere Lücken und Abbrüche getrennt zu prüfen. Für Philipp ist die [FSHNet-Ablation](https://openaccess.thecvf.com/content/ICCV2021/papers/He_A_Hybrid_Frequency-Spatial_Domain_Model_for_Sparse_Image_Reconstruction_in_ICCV_2021_paper.pdf#page=1) aufschlussreich. Bei Training mit 5 % und Test mit 3,125 % sinkt der PSNR ohne Frequenzstart von 25,39 auf 22,10 dB. |

[Werkzeuge und Lizenzen](audit_tables.md#werkzeuge-und-lizenzen)

## Reproduktion

[Vorabfestlegung](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/81#issuecomment-7792655004) · [v3-Läufe](audit_tables.md#herkunft) · [Prüfsummen und Rechenweg](audit_tables.md#reproduktion) · [Orakel und innere Teilungen](audit_tables.md#was-ein-orakel-leisten-könnte)

`train_spread.py`, `oracles.py` und `controls.py` sind **lokale Analyseskripte zu #81** und nicht Teil des Repositorys. [#86](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/86) führt einen eigenen Vergleich durch. Die 65 archivierten Reihen enthalten Kontrollen und Kalibrierungen. Für CS außerhalb von STEM und die native GMRF-Streuung liegen nur [Standard-Randmittel](audit_tables.md#ergänzende-standardwerte) vor.

**Grenzen.** Fold 0 ist Standard, Calibration liegt jeweils im Folgefold modulo fünf. Die Basiswerte auf 0 und 1 waren bekannt. Folds 2–4 enthalten Bilder der Parameterwahl. Die 19 STEM-Kacheln stammen aus nur zwei Frames, Fold 0 ist untypisch. Auch AFM und PFM können weitere Abhängigkeiten enthalten. Bewertet wurden künstliche Lücken in gemessenen Bereichen. Kein Verfahren wurde neu ausgewählt.
