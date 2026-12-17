# Stationäre Wavelets nach harmonischer Interpolation · #15

**Die Wavelet-Stufe verbessert ihren harmonischen Start in Standard um 1,35 % bei der NRMSE und 0,74 % beim CRPS.** Der größere Teil des Vorsprungs gegenüber `axes` entsteht schon beim Wechsel zu `harmonic`. Vom NRMSE-Gewinn von 0,012775 entfallen 0,011971 (93,7 %) auf den Start und 0,000804 (6,3 %) auf die anschließende Schrumpfung. Die Inferenz dauert mit Wavelets 112,90 s gegenüber 22,95 s für den harmonischen Start allein.

**Der Zusatznutzen bleibt ohne STEM erhalten.** Auf 600 Standard-Fällen sinken NRMSE / CRPS von 0,059178 / 0,036950 auf 0,058293 / 0,036653. Die 20 STEM-Scanabbrüche erklären zwar 60,1 % des gesamten NRMSE-Gewinns gegenüber `axes`, aber nur 0,01 % des Gewinns gegenüber `harmonic`. Bei diesen Abbrüchen liegen die NRMSE-Werte von Wavelet und Start bei 0,177196 und 0,177198.

Auf Train fiel die Wahl auf **sym4 mit zwei Ebenen und weicher Schwelle von 0,12 bis 0,03**. Die beiden Startvarianten, ihre Einzelkontrollen und die Glättung wurden auf identischen Fällen geprüft.

[Alle Folds](#alle-fünf-folds) · [Grenzen](#aussagebereich) · [Verfahren](#was-die-wavelet-stufe-verändert) · [Train-Auswahl](#wahl-auf-train) · [Kanten und STEM](#kanten-und-periodische-fehler) · [Pfade](#abbruch-und-rückfälle) · [Laufzeit](#laufzeit-und-abdeckung) · [Reproduktion](#reproduktion)

## Vergleich mit den Startwerten

Die Zahlenpaare bedeuten **NRMSE / normierter Gauß-CRPS**, kleiner ist besser. `wavelet` startet harmonisch. `wavelet_swap` ändert nur den Start zu `axes`. Die Glättung ist [patch_smooth](patch.md) mit 96 Schritten ab `axes`. Jede Variante erhält ihre eigene konstante relative Streuung je Kanal (`constant`) aus Calibration. CRPS-Unterschiede enthalten damit auch die Wirkung der jeweiligen Streuung.

| Lauf | Fälle | Wavelet | Harmonisch | Wavelet ab axes | Glättung | axes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Quick | 30 | 0,047936 / 0,033191 | 0,048625 / 0,033409 | 0,051602 / 0,035047 | 0,050900 / 0,034354 | 0,053956 / 0,035899 |
| Standard | 720 | 0,058764 / 0,038163 | 0,059568 / 0,038448 | 0,068512 / 0,046332 | 0,066786 / 0,044577 | 0,071539 / 0,047561 |
| Full | 3.660 | 0,059252 / 0,037683 | 0,060021 / 0,037980 | 0,064099 / 0,041997 | 0,062635 / 0,040655 | 0,066813 / 0,043166 |

**Standard ist der vorab festgelegte Hauptvergleich.** Gegen `axes` sinken NRMSE und CRPS um 17,86 % und 19,76 %. Gegen den harmonischen Start gewinnt Wavelet in 28 von 30 Zellen bei der NRMSE und in 26 beim CRPS. In 631 von 720 Einzelpaaren ist die NRMSE kleiner. Diese Paare sind voneinander abhängig. Die SSIM steigt von 0,67121 auf 0,67660.

Die stärkste mittlere Verbesserung gegenüber `harmonic` liegt bei Topographie mit zufälligen Linien (−0,002760 NRMSE). Die größte Verschlechterung betrifft PFM-Amplitude mit fehlenden Einzelpixeln (+0,000140). Im ungünstigsten Standard-Paar gegenüber dem Start, PFM-Amplitude 0014 mit Einzelpixeln, Replikat 4, steigt die NRMSE von 0,086979 auf 0,088352. Diese Beispiele sind nach beobachteter Differenz gewählt.

**Der Start ist wichtig.** Ab `axes` senkt dieselbe Wavelet-Stufe die Standard-NRMSE auf 0,068512. Die einfache Glättung ist dort mit 0,066786 genauer und rund dreimal schneller. Ab `harmonic` liegt die Stufe mit 0,058764 vor beiden.

### Alle fünf Folds

**Full ist beschreibend.** In jedem Fold sinken NRMSE und CRPS gegenüber dem harmonischen Start. Über alle 3.660 Fälle sind es 1,28 % und 0,78 %, gegenüber `axes` 11,32 % und 12,70 %. Die Stufe verbessert in allen 30 Zellen die NRMSE des harmonischen Starts und in 26 Zellen seinen CRPS. Die vier CRPS-Nachteile betreffen Cutoff. Ohne STEM beträgt die Verbesserung gegenüber dem Start 1,44 % NRMSE und 0,80 % CRPS. Der einzige mittlere NRMSE-Nachteil gegenüber `axes` in Standard und Full betrifft AFM-Höhe mit Scanlinien (Full 0,013936 gegenüber 0,011936).

Der Vorsprung gegenüber `axes` ist in Fold 0 besonders groß. Beim Wechsel von `axes` zu `harmonic` sinkt die NRMSE für STEM-Cutoff in Fold 0 um 0,230278, in Fold 1 um 0,015524. Die anschließende Wavelet-Stufe ändert sie in beiden Folds um weniger als 0,00002. Die Verbesserungen ohne Cutoff sind daher für die Frage nach der Wavelet-Stufe aufschlussreicher. Sie betragen in Standard 2,10 % NRMSE und 1,12 % CRPS gegenüber dem harmonischen Start.

| Fold | Fälle | Wavelet | Harmonisch | Wavelet ab axes | Glättung | axes |
| ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 720 | 0,058764 / 0,038163 | 0,059568 / 0,038448 | 0,068512 / 0,046332 | 0,066786 / 0,044577 | 0,071539 / 0,047561 |
| 1 | 720 | 0,060136 / 0,037885 | 0,060851 / 0,038191 | 0,063882 / 0,040494 | 0,062341 / 0,039236 | 0,066604 / 0,041742 |
| 2 | 720 | 0,057135 / 0,036618 | 0,057926 / 0,036916 | 0,059458 / 0,038909 | 0,058252 / 0,037716 | 0,062139 / 0,040065 |
| 3 | 720 | 0,064425 / 0,040076 | 0,065361 / 0,040435 | 0,069321 / 0,043836 | 0,067707 / 0,042462 | 0,072279 / 0,045182 |
| 4 | 780 | 0,057113 / 0,036392 | 0,057751 / 0,036640 | 0,060144 / 0,040721 | 0,058911 / 0,039587 | 0,062456 / 0,041630 |
| Gesamt | 3.660 | 0,059252 / 0,037683 | 0,060021 / 0,037980 | 0,064099 / 0,041997 | 0,062635 / 0,040655 | 0,066813 / 0,043166 |

<details>
<summary>Je Fold ohne STEM, ohne Cutoff und nur STEM-Cutoff</summary>

Ohne STEM bleiben 24 Zellen, ohne Cutoff 25 und für STEM-Cutoff eine. Die separaten Quick-Zeilen dienen nur zur Funktionsprüfung und gehen nicht ins Gesamtmittel ein. Die Fourier-Kontrolle ist nur für STEM definiert.

| Ausschnitt | Fold | Fälle | Wavelet | Harmonisch | Wavelet ab axes | Glättung | axes | Fourier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Ohne STEM | Quick (0) | 24 | 0,044526 / 0,030638 | 0,045240 / 0,030846 | 0,046412 / 0,032432 | 0,045824 / 0,031699 | 0,048397 / 0,033063 | – |
| Ohne STEM | 0 | 600 | 0,058293 / 0,036653 | 0,059178 / 0,036950 | 0,060568 / 0,038517 | 0,059493 / 0,037384 | 0,063318 / 0,039632 | – |
| Ohne STEM | 1 | 600 | 0,049861 / 0,032569 | 0,050527 / 0,032828 | 0,053366 / 0,034950 | 0,051949 / 0,033766 | 0,055309 / 0,035686 | – |
| Ohne STEM | 2 | 630 | 0,046458 / 0,030753 | 0,047239 / 0,031018 | 0,048297 / 0,032499 | 0,047483 / 0,031493 | 0,050249 / 0,033260 | – |
| Ohne STEM | 3 | 600 | 0,056758 / 0,035558 | 0,057707 / 0,035881 | 0,060193 / 0,037889 | 0,058859 / 0,036732 | 0,062611 / 0,038880 | – |
| Ohne STEM | 4 | 660 | 0,049337 / 0,031588 | 0,049900 / 0,031799 | 0,052390 / 0,033450 | 0,051214 / 0,032499 | 0,053839 / 0,034112 | – |
| Ohne STEM | Gesamt | 3.090 | 0,051956 / 0,033306 | 0,052715 / 0,033574 | 0,054791 / 0,035332 | 0,053626 / 0,034253 | 0,056866 / 0,036178 | – |
| Ohne Cutoff | Quick (0) | 25 | 0,032892 / 0,026324 | 0,033713 / 0,026585 | 0,034077 / 0,026832 | 0,033707 / 0,026323 | 0,036852 / 0,027833 | – |
| Ohne Cutoff | 0 | 600 | 0,044578 / 0,030399 | 0,045535 / 0,030742 | 0,046145 / 0,031970 | 0,045710 / 0,031265 | 0,049659 / 0,033431 | – |
| Ohne Cutoff | 1 | 600 | 0,048523 / 0,031476 | 0,049375 / 0,031844 | 0,050422 / 0,032641 | 0,049562 / 0,031896 | 0,053579 / 0,034095 | – |
| Ohne Cutoff | 2 | 600 | 0,045949 / 0,030954 | 0,046892 / 0,031310 | 0,047553 / 0,033136 | 0,046941 / 0,032259 | 0,050687 / 0,034466 | – |
| Ohne Cutoff | 3 | 600 | 0,051026 / 0,032412 | 0,052141 / 0,032842 | 0,053110 / 0,034032 | 0,052267 / 0,033282 | 0,056562 / 0,035612 | – |
| Ohne Cutoff | 4 | 650 | 0,048195 / 0,032065 | 0,048956 / 0,032363 | 0,049894 / 0,035831 | 0,049130 / 0,034960 | 0,052596 / 0,036876 | – |
| Ohne Cutoff | Gesamt | 3.050 | 0,047413 / 0,031339 | 0,048329 / 0,031696 | 0,049172 / 0,033388 | 0,048473 / 0,032605 | 0,052334 / 0,034753 | – |
| STEM-Cutoff | Quick (0) | 1 | 0,181569 / 0,087859 | 0,181574 / 0,087879 | 0,238919 / 0,118426 | 0,236040 / 0,116348 | 0,238964 / 0,118340 | 0,235842 / 0,115964 |
| STEM-Cutoff | 0 | 20 | 0,177196 / 0,108200 | 0,177198 / 0,108159 | 0,406801 / 0,302163 | 0,385442 / 0,280119 | 0,407477 / 0,301285 | 0,258746 / 0,168228 |
| STEM-Cutoff | 1 | 20 | 0,128831 / 0,073829 | 0,128846 / 0,073817 | 0,143880 / 0,086063 | 0,140633 / 0,083353 | 0,144370 / 0,086008 | 0,135520 / 0,080079 |
| STEM-Cutoff | 2 | 15 | 0,140804 / 0,081394 | 0,140832 / 0,081411 | 0,148456 / 0,083674 | 0,144989 / 0,081148 | 0,148754 / 0,084033 | 0,133925 / 0,076557 |
| STEM-Cutoff | 3 | 20 | 0,170884 / 0,109414 | 0,170926 / 0,109340 | 0,218778 / 0,156467 | 0,212807 / 0,149123 | 0,219161 / 0,156054 | 0,173577 / 0,113479 |
| STEM-Cutoff | 4 | 20 | 0,103352 / 0,061998 | 0,103414 / 0,062038 | 0,107616 / 0,074525 | 0,106495 / 0,072939 | 0,107954 / 0,074791 | 0,101421 / 0,065289 |
| STEM-Cutoff | Gesamt | 95 | 0,144393 / 0,087260 | 0,144423 / 0,087244 | 0,208088 / 0,143573 | 0,200867 / 0,136083 | 0,208532 / 0,143403 | 0,162044 / 0,101999 |

</details>

### Wirkung der Stufe nach Maskenart

Die Differenzen beziehen sich jeweils auf **Wavelet minus eigener Start**. Negative Zahlen bedeuten einen Vorteil der Stufe. Je Zeile und Methode gibt es 120 Standard- und 610 Full-Fälle. Für Cutoff verändert sich die harmonische Fortsetzung im Mittel kaum.

| Maske | Standard · harmonisch | Standard · axes | Full · harmonisch | Full · axes |
| --- | ---: | ---: | ---: | ---: |
| Scanlinien | −0,000936 / −0,000332 | −0,003477 / −0,001643 | −0,000833 / −0,000304 | −0,002744 / −0,001421 |
| Zufällige Linien | −0,001189 / −0,000325 | −0,006211 / −0,001724 | −0,001057 / −0,000344 | −0,005638 / −0,001640 |
| Lakes | −0,000460 / −0,000338 | −0,002823 / −0,001707 | −0,000459 / −0,000299 | −0,002566 / −0,001512 |
| Blobs | −0,001308 / −0,000512 | −0,002977 / −0,001415 | −0,001211 / −0,000490 | −0,002787 / −0,001380 |
| Einzelpixel | −0,000893 / −0,000206 | −0,002084 / −0,000816 | −0,001019 / −0,000347 | −0,002073 / −0,000874 |
| Cutoff | −0,000039 / +0,000001 | −0,000593 / −0,000068 | −0,000033 / +0,000003 | −0,000479 / −0,000188 |

## Aussagebereich

Die [v3-Auswertung](EVALUATION.md) bewertet nur H, also nachträglich ausgeblendete Messwerte. Die ursprünglichen Lücken haben lokal keine Zielwerte. Pro Bild und Maskenart zählt zuerst das Mittel der Replikate, dann das Mittel der Bilder je Zelle, schließlich das gleich gewichtete Mittel der vertretenen Zellen. In Full gehen die Bilder der fünf Rotationen gemeinsam ein. Ein Mittel der fünf Fold-Mittel hätte andere Gewichte.

- Fold 0 entspricht Standard (Rotation 1). Die Parameterwahl nutzte ausschließlich die Bilder der Folds 2–4. Calibration liegt für Fold k auf (k + 1) mod 5. Fold 1 diente in Rotation 1 also bereits zur Schätzung der Streuung. Die Ergebnisse der Basismethoden für Fold 0 und 1 waren **vor der Festlegung bekannt**.
- Die Folds 2–4 überschneiden sich mit der Parameterwahl der Wavelets und der Basismethoden. Ihre Werte und das Full-Mittel sind beschreibend. Quick prüft die Integration und trifft keine Rangentscheidung.
- **STEM bleibt explorativ.** 19 Kacheln stammen aus nur zwei Frames (15 + 4), die Einzelzuordnung fehlt. Derselbe Frame kann in mehreren Rollen vorkommen. Fold 0 ist mit nur neun Gitterfits in 120 Fällen untypisch. Auch bei AFM/PFM sind weitere Abhängigkeiten möglich. Für KPFM gibt es in der Standard-Kalibrierung nur eine Herkunftsgruppe.
- Die lokale Spannweite vor der Zusatzmaske normiert die Fehler nur im Auswerter. Die Rekonstruktion kennt ausschließlich die sichtbaren Messungen. Die PSNR-Obergrenze bleibt 100 dB. Keine Serverauswertung.

## Was die Wavelet-Stufe verändert

Der [Adapter](../examples/wavelet.py) arbeitet pro Eingabe ohne gelernte Gewichte. Er verwendet die vollständige Lückenmaske und standardisiert mit Mittelwert und Standardabweichung der **noch sichtbaren** Pixel. `axes` und [harmonic](../examples/harmonic.py) liefern dieselben Startbilder wie die beiden Kontrollen. Bei einem Scanabbruch startet `axes` mit dem sichtbaren Median. Der harmonische Start löst das diskrete Laplace-Problem mit festen Messpunkten und freiem Bildrand. Der Löser akzeptiert ein maximales absolutes Gleichungsresiduum von höchstens 10⁻⁶ nach der Standardisierung.

1. Das aktuelle Bild symmetrisch fortsetzen, pro Seite mindestens um `(Filterlänge − 1) × (2^Ebenen − 1)` Pixel. Bis zum nächsten Vielfachen von `2^Ebenen` ergänzen. So verbindet die periodische Implementierung die gegenüberliegenden Bildränder im Nutzbereich eines Schritts nicht direkt.
2. [Stationäre 2D-Wavelets](https://pywavelets.readthedocs.io/en/latest/ref/swt-stationary-wavelet-transform.html) ohne Dezimation anwenden (`trim_approx=True`, `norm=False`). Die grobe Approximation behalten. Jeden horizontalen, vertikalen und diagonalen Detailkoeffizienten mit [Soft Thresholding](https://pywavelets.readthedocs.io/en/latest/ref/thresholding-functions.html) um die Schwelle gegen null verschieben, höchstens bis null.
3. [Rücktransformieren](https://pywavelets.readthedocs.io/en/latest/ref/iswt-inverse-stationary-wavelet-transform.html), zuschneiden und **alle Messwerte in jedem Schritt** wieder einsetzen. Die Schwelle fällt in den ersten acht Schritten geometrisch von 0,12 bis zum gewählten Endwert und bleibt dann konstant. Ab Schritt 8 endet die Iteration bei einer RMS-Änderung von höchstens 10⁻⁴ auf der gesamten Lücke in standardisierten Einheiten, spätestens nach Schritt 12. Float64 bis zur Ausgabe, keine Begrenzung auf die sichtbare Spannweite.

Das ist eine feste Folge aus Schrumpfung und Projektion. [Elad et al. (2005)](https://doi.org/10.1016/j.acha.2005.03.005) motivieren die Kombination von Masken und sparsamer Darstellung. Hier gibt es nur eine Wavelet-Basis je Versuch, keine Zerlegung in mehrere Bildkomponenten und keine Konvergenzbehauptung. [#19](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/19) verwendet DCT.

[PyWavelets 1.10.0](https://pypi.org/project/PyWavelets/1.10.0/) liefert Transformation, Inverse und Schwellenfunktion lokal auf CPU. Die Paketmetadaten nennen MIT und BSD-3-Clause für mitgelieferte Komponenten. Das getestete Linux-Wheel meldet in `pywt.__version__` den Wert 1.8.0. Distributionsmetadaten und Revision `4bd3a5f` stimmen mit der [Veröffentlichung 1.10.0](https://github.com/PyWavelets/pywt/releases/tag/v1.10.0) überein. Ohne das optionale Paket nennt der Adapter die [Installationsdatei](../configs/wavelet-requirements.txt).

## Wahl auf Train

[Vorabfestlegung am 16.12.2026 um 22:13 Uhr](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/15#issuecomment-7785982552) · [Festgeschrieben um 22:26 Uhr vor Quick](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/15#issuecomment-7786304277) · [Suchlauf](../research/wavelet_train.py) · [Konfiguration](../configs/wavelet.json)

Alle 74 Train-Bilder von Fold 0, sechs Masken und nur Replikat 0 ergeben 444 Fälle. Die kleinste ungerundete mittlere NRMSE über 30 gleich gewichtete Zellen entscheidet. Bei exaktem Gleichstand gewinnt der erste Eintrag in Tabellenreihenfolge, innerhalb einer Zeile zuerst `axes`. Die Filter vergleichen kurze und längere Stützweiten. Bei `db2` ist der Einfluss einer zweiten Ebene getrennt messbar. Die Endschwellen unterscheiden sich um den Faktor zehn.

| Wavelet | Ebenen | Endschwelle | Start axes | Start harmonic |
|---|---:|---:|---:|---:|
| Nur Start | – | – | 0,065156 | 0,060508 |
| db2 | 1 | 0,003 | 0,063846 | 0,060198 |
| db2 | 1 | 0,030 | 0,063175 | 0,060055 |
| db2 | 2 | 0,003 | 0,063452 | 0,060196 |
| db2 | 2 | 0,030 | 0,062643 | 0,060053 |
| sym4 | 2 | 0,003 | 0,063381 | 0,059995 |
| sym4 | 2 | 0,030 | 0,062534 | **0,059744** |

Sowohl der harmonische Start allein als auch die reine Glättung `patch_smooth` (0,061501) liegen auf Train vor allen sechs Varianten mit Achsenstart. Für die Validierung blieben genau die beiden Varianten der letzten Zeile. `wavelet` startet harmonisch, `wavelet_swap` mit `axes`. Die Wahl gilt global und für alle Folds. Kein Nachjustieren anhand der Validierung.

## Kanten und periodische Fehler

**Kanten.** Wir verwenden nur horizontale und vertikale Nachbarpaare mit zwei bekannten Referenzwerten, von denen mindestens einer in H liegt. Pro Fall zählen die stärksten 10 % nach dem Betrag der wahren Differenz, aufgerundet. Bei Gleichstand kommen horizontale Paare vor vertikalen, jeweils in Zeilenreihenfolge. Die Wertepaare zeigen hier **RMSE der gerichteten Differenz / RMSE an den zugehörigen H-Pixeln**, jeweils geteilt durch die Bildspannweite. Ein Pixel mit mehreren ausgewählten Nachbarn zählt pro Fall nur einmal für den zweiten Wert. Der Vergleich erfasst Fehler an echten starken Übergängen. Er misst die Zahl neu erfundener Kanten außerhalb dieser Auswahl nicht.

Die Stufe senkt den normierten Gradientenfehler an 1.868.586 starken Übergängen in Standard um **1,19 %** gegenüber `harmonic`. Die NRMSE an den 2.067.587 beteiligten Zielpixeln sinkt um **1,65 %**. Auch ohne STEM fallen beide Fehler. Der Start mit `axes` erzielt ohne STEM einen etwas kleineren Gradientenfehler (0,073542 gegenüber 0,073656), aber größere Fehler an den Pixeln. Auf STEM in Full liegen beide Kantenfehler von Fourier unter denen der Wavelets.

<details>
<summary>Fehler an den stärksten 10 % der Übergänge und den beteiligten Zielpixeln</summary>

| Auswahl | Fälle | Kanten | Wavelet | Harmonisch | Wavelet ab axes | Glättung | axes | Fourier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Quick · alle | 30 | 99.696 | 0,055894 / 0,061693 | 0,056887 / 0,062816 | 0,056696 / 0,065682 | 0,056905 / 0,065288 | 0,058802 / 0,068402 | – |
| Standard · alle | 720 | 1.868.586 | 0,076647 / 0,074761 | 0,077571 / 0,076012 | 0,076860 / 0,085165 | 0,077608 / 0,083917 | 0,078391 / 0,088308 | – |
| Standard · ohne STEM | 600 | 1.601.201 | 0,073656 / 0,073998 | 0,074420 / 0,075226 | 0,073542 / 0,076708 | 0,074427 / 0,076060 | 0,074198 / 0,079386 | – |
| Standard · STEM | 120 | 267.385 | 0,088612 / 0,077815 | 0,090176 / 0,079154 | 0,090129 / 0,118991 | 0,090329 / 0,115345 | 0,095166 / 0,123996 | 0,088651 / 0,093389 |
| Standard · ohne Cutoff | 600 | 1.519.975 | 0,073394 / 0,060266 | 0,074496 / 0,061756 | 0,073167 / 0,061659 | 0,074497 / 0,061906 | 0,074823 / 0,065310 | – |
| Standard · STEM-Cutoff | 20 | 50.326 | 0,107502 / 0,196344 | 0,107562 / 0,196363 | 0,112791 / 0,435391 | 0,108478 / 0,412809 | 0,114281 / 0,436045 | 0,107777 / 0,283848 |
| Full · alle | 3.660 | 9.433.321 | 0,086434 / 0,079155 | 0,087364 / 0,080389 | 0,086738 / 0,084238 | 0,087395 / 0,083310 | 0,088202 / 0,087071 | – |
| Full · ohne STEM | 3.090 | 7.997.917 | 0,063169 / 0,068513 | 0,063837 / 0,069608 | 0,062926 / 0,071769 | 0,063867 / 0,071106 | 0,063366 / 0,073855 | – |
| Full · STEM | 570 | 1.435.404 | 0,179492 / 0,121720 | 0,181471 / 0,123512 | 0,181986 / 0,134114 | 0,181504 / 0,132127 | 0,187545 / 0,139933 | 0,175498 / 0,120295 |
| Full · ohne Cutoff | 3.050 | 7.665.904 | 0,082021 / 0,066175 | 0,083132 / 0,067647 | 0,082059 / 0,067750 | 0,083136 / 0,067786 | 0,083688 / 0,071052 | – |
| Full · STEM-Cutoff | 95 | 269.800 | 0,205413 / 0,173795 | 0,205502 / 0,173874 | 0,207222 / 0,232125 | 0,205730 / 0,225356 | 0,207849 / 0,232545 | 0,204672 / 0,190592 |

</details>

**Die STEM-Kacheln in Fold 0 sind untypisch.** Dort akzeptiert Fourier nur in 9 von 120 Fällen ein Gittermodell. Wavelet erzielt die niedrigere NRMSE. In allen vier anderen Folds hat Fourier die niedrigere STEM-NRMSE. Über die 570 Fälle liegt Fourier bei der NRMSE knapp vorn, Wavelet beim CRPS. Ohne Cutoff liegt Fourier in Full bei beiden Fehlermaßen vorn (0,073335 / 0,047613 gegenüber 0,077246 / 0,048778 auf 475 Fällen). Beim Scanabbruch wirkt vor allem der harmonische Start. Die folgenden Paare zeigen wieder NRMSE / CRPS.

| Fold | Fit / Fälle | Wavelet | Harmonisch | Wavelet ab axes | Glättung | axes | Fourier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 9 / 120 | 0,060648 / 0,044200 | 0,061127 / 0,044440 | 0,100287 / 0,077595 | 0,095961 / 0,073351 | 0,104425 / 0,079280 | 0,075035 / 0,054120 |
| 1 | 90 / 120 | 0,101236 / 0,059151 | 0,102151 / 0,059640 | 0,105944 / 0,062668 | 0,103909 / 0,061119 | 0,111783 / 0,065968 | 0,098860 / 0,057615 |
| 2 | 60 / 90 | 0,099843 / 0,060078 | 0,100673 / 0,060508 | 0,104102 / 0,064552 | 0,101328 / 0,062608 | 0,109702 / 0,067284 | 0,094658 / 0,056873 |
| 3 | 90 / 120 | 0,095094 / 0,058145 | 0,095975 / 0,058649 | 0,105834 / 0,067628 | 0,103102 / 0,065381 | 0,110948 / 0,070390 | 0,090972 / 0,055828 |
| 4 | 90 / 120 | 0,088215 / 0,055609 | 0,089155 / 0,056002 | 0,091161 / 0,069807 | 0,089701 / 0,067939 | 0,096924 / 0,071700 | 0,082707 / 0,059000 |
| Alle | 339 / 570 | 0,088437 / 0,055192 | 0,089245 / 0,055603 | 0,101327 / 0,068655 | 0,098667 / 0,066262 | 0,106601 / 0,071116 | 0,088119 / 0,056677 |

**Periodizität auf STEM.** Ein synthetischer [Verschiebungstest](../tests/test_wavelet.py) verschiebt einen kompakten Bildausschnitt um eine Zeile nach unten und drei Spalten nach links. Bei allen drei Kombinationen aus Filter und Ebenenzahl unterscheidet sich das Ergebnis im Bildinneren um höchstens 10⁻¹², je nachdem, ob vor oder nach einem Schrumpfungsschritt verschoben wird. Ein Randimpuls erscheint nicht an der gegenüberliegenden Seite. Das prüft den Wavelet-Schritt. Start, Bildrand und Messmaske können das Gesamtbild weiterhin beeinflussen.

Für die folgenden Werte verwenden wir auf H das um seinen Fallmittelwert zentrierte, spannweitennormierte Residuum. Die Beträge der komplexen Projektionen werden durch die Zahl der H-Pixel geteilt. Die Paare zeigen **Raster / Gitterfrequenz**.

- Raster zählt alle STEM-Fälle. Aus der 4×4-Phasentabelle der Residuensummen verwenden wir den größten Fourier-Betrag außerhalb des Gleichanteils. Das erfasst achsenparallele und diagonale Komponenten mit Perioden zwei oder vier Pixel.
- Die zweite Zahl betrachtet nur Fälle mit akzeptiertem [Fourier-Gitter](fourier.md). Das Residuum jeder Methode wird auf die erste aus sichtbaren Messungen erkannte Frequenz projiziert. Der Betrag kann echte, unvollständig rekonstruierte Struktur anzeigen. Beide Maße reagieren auch auf die Geometrie von H. Ein kleiner Betrag schließt lokale Artefakte nicht aus.

Beim Raster liegt Wavelet in Fold 0 um 0,19 % über dem harmonischen Start und in Full um 1,12 % darunter. Es gibt damit **keinen durchgängigen Anstieg** an den untersuchten Rasterperioden. Am erkannten Gitter bleibt mehr Struktur im Fehler. Auf den 339 Fällen mit Gitterfit sinkt der mittlere Betrag gegenüber `harmonic` um 6,21 %, ist aber 2,54-mal so hoch wie bei Fourier. Die Diagnose bevorzugt Frequenzen, die Fourier selbst ausgewählt hat.

| Fold | Wavelet | Harmonisch | Wavelet ab axes | Glättung | axes | Fourier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 0,0016809 / 0,0054197 | 0,0016777 / 0,0054231 | 0,0017847 / 0,0060597 | 0,0024492 / 0,0058347 | 0,0019639 / 0,0060768 | 0,0022304 / 0,0042404 |
| 1 | 0,0030032 / 0,0089040 | 0,0030367 / 0,0093901 | 0,0031122 / 0,0080516 | 0,0030764 / 0,0093732 | 0,0035724 / 0,0081944 | 0,0030928 / 0,0036381 |
| 2 | 0,0024350 / 0,0091132 | 0,0024666 / 0,0095750 | 0,0025611 / 0,0070712 | 0,0024846 / 0,0095440 | 0,0031292 / 0,0075511 | 0,0024374 / 0,0030315 |
| 3 | 0,0020165 / 0,0083147 | 0,0020578 / 0,0088529 | 0,0021955 / 0,0082787 | 0,0021841 / 0,0088420 | 0,0026216 / 0,0086322 | 0,0020554 / 0,0041538 |
| 4 | 0,0021554 / 0,0093392 | 0,0021815 / 0,0100654 | 0,0021955 / 0,0090915 | 0,0021867 / 0,0100581 | 0,0025267 / 0,0097254 | 0,0021201 / 0,0034615 |
| Alle | 0,0022489 / 0,0084675 | 0,0022745 / 0,0090285 | 0,0023597 / 0,0078022 | 0,0024758 / 0,0090280 | 0,0027435 / 0,0081946 | 0,0023846 / 0,0033333 |

## Abbruch und Rückfälle

In Quick und Standard erreichen beide Varianten auf **allen** Fällen die feste Höchstzahl ohne Erfüllung der Toleranz. In Full erreicht `wavelet` die Toleranz auf 6 von 3.660 Fällen (0,16 %). In dieser Teilmenge liegt bereits `harmonic` bei 0,111698 / 0,057901. Ein Abbruch an der Schrittgrenze belegt keine Konvergenz.

Kein Fall in Quick, Standard oder Full benötigte einen der vier Sonderwege. Bei einem Fehler des harmonischen Lösers liefert der Adapter direkt dessen `axes`-Rückfall, bei einer nicht endlichen Iteration den unveränderten Start. Ohne Lücken bleibt das Bild erhalten, konstante Messwerte ergeben eine konstante Rekonstruktion. Mangels solcher Fälle gibt es für diese Wege keine gepaarten Fehlerwerte. Wenn kein einziger Messwert sichtbar ist oder PyWavelets fehlt, meldet der Adapter einen Fehler.

Die Tabellen vergleichen auf den jeweils gleichen Fällen und Zielpixeln NRMSE / CRPS. Jede Teilmenge gewichtet nur die darin vertretenen Bilder und Zellen. Die Zeilen lassen sich deshalb nicht nach ihrer Fallzahl zum Gesamtergebnis mitteln.

| Lauf | Variante | Stoppgrund | Fälle | H-Pixel | NRMSE / CRPS | axes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Quick | `wavelet` | Schritt 12 | 30 | 389.784 | 0,047936 / 0,033191 | 0,053956 / 0,035899 |
| Quick | `wavelet_swap` | Schritt 12 | 30 | 389.784 | 0,051602 / 0,035047 | 0,053956 / 0,035899 |
| Standard | `wavelet` | Schritt 12 | 720 | 7.911.243 | 0,058764 / 0,038163 | 0,071539 / 0,047561 |
| Standard | `wavelet_swap` | Schritt 12 | 720 | 7.911.243 | 0,068512 / 0,046332 | 0,071539 / 0,047561 |
| Full | `wavelet` | Schritt 12 | 3.654 | 39.733.650 | 0,059281 / 0,037734 | 0,066807 / 0,043158 |
| Full | `wavelet` | Toleranz | 6 | 100.337 | 0,111696 / 0,057879 | 0,160861 / 0,102367 |
| Full | `wavelet_swap` | Schritt 12 | 3.660 | 39.833.987 | 0,064099 / 0,041997 | 0,066813 / 0,043166 |

<details>
<summary>Pixelpfade des Achsenstarts und Rückfälle der Fourier-Kontrolle</summary>

**Achsenstart.** Bei `wavelet_swap` trennt die Auswertung die Zielpixel danach, ob der Startwert Stützpunkte in beiden Richtungen, nur einer oder keiner Richtung hat. Bei Cutoff gilt der sichtbare Median für alle Lücken. Ein Fall kann mehrere Zeilen berühren. Die H-Pixel sind disjunkt. Die Wavelet-Stufe bearbeitet danach alle Lücken.

| Lauf | Pfad | Fälle | H-Pixel | Wavelet ab axes | axes |
| --- | ---: | ---: | ---: | ---: | ---: |
| Quick | Beide Achsen | 20 | 113.500 | 0,032868 / 0,026905 | 0,035514 / 0,027852 |
| Quick | Median bei Cutoff | 5 | 97.041 | 0,139231 / 0,076121 | 0,139476 / 0,076230 |
| Quick | Median ohne Achse | 5 | 394 | 0,091684 / 0,045264 | 0,151465 / 0,080163 |
| Quick | Eine Achse | 10 | 178.849 | 0,028640 / 0,024702 | 0,030676 / 0,025610 |
| Standard | Beide Achsen | 479 | 2.376.595 | 0,045971 / 0,032318 | 0,049155 / 0,033730 |
| Standard | Median bei Cutoff | 120 | 1.902.384 | 0,180345 / 0,118144 | 0,180939 / 0,118212 |
| Standard | Median ohne Achse | 120 | 8.612 | 0,079992 / 0,047849 | 0,146895 / 0,089539 |
| Standard | Eine Achse | 240 | 3.623.652 | 0,038117 / 0,028146 | 0,040793 / 0,029474 |
| Full | Beide Achsen | 2.434 | 11.913.483 | 0,048254 / 0,033427 | 0,051300 / 0,034794 |
| Full | Median bei Cutoff | 610 | 9.606.049 | 0,138729 / 0,085042 | 0,139209 / 0,085230 |
| Full | Median ohne Achse | 610 | 45.438 | 0,076143 / 0,044860 | 0,129862 / 0,078577 |
| Full | Eine Achse | 1.220 | 18.269.017 | 0,042994 / 0,030464 | 0,045117 / 0,031688 |

**Fourier auf STEM.** Die [Kontrolle](../configs/fourier.json) erlaubt bis zu zwölf Peaks und verwendet eine Phasenbreite von vier Pixeln. Bei zu schwachen oder kollinearen Peaks greift die Glättung des Fourier-Adapters. Die Spalte Wavelet zeigt die gewählte Variante auf denselben Fällen. Sie verwendet kein Gittermodell.

| Lauf | Pfad | Fälle | H-Pixel | Wavelet | Fourier | axes |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| Quick | Gitterfit | 1 | 19.712 | 0,181569 / 0,087859 | 0,235842 / 0,115964 | 0,238964 / 0,118340 |
| Quick | Schwache Peaks | 5 | 59.055 | 0,037577 / 0,034513 | 0,037640 / 0,033067 | 0,043640 / 0,033025 |
| Standard | Gitterfit | 9 | 168.653 | 0,258257 / 0,178912 | 0,372602 / 0,276084 | 0,388095 / 0,289256 |
| Standard | Schwache Peaks | 111 | 1.009.680 | 0,053676 / 0,038855 | 0,066296 / 0,047202 | 0,115271 / 0,090825 |
| Full | Kollinear | 36 | 364.041 | 0,041664 / 0,033418 | 0,051097 / 0,036599 | 0,071436 / 0,053698 |
| Full | Gitterfit | 339 | 3.632.847 | 0,111897 / 0,065524 | 0,108475 / 0,066465 | 0,126242 / 0,077751 |
| Full | Schwache Peaks | 195 | 2.093.049 | 0,062759 / 0,045644 | 0,070951 / 0,051848 | 0,096477 / 0,076836 |

</details>

## Laufzeit und Abdeckung

**SSIM und Abdeckung beziehen sich auf Full.** Die Zeiten sind die summierten Inferenzzeiten der jeweiligen Validation einschließlich der bei Cache-Treffern gespeicherten ursprünglichen Zeiten. Die harmonische Lösung ist in der Wavelet-Zeit enthalten. Die Wavelet-Variante benötigt in Standard 4,92-mal so lange wie der harmonische Start allein. Beim Vergleich der Laufzeiten sind parallel laufende Jobs und die unterschiedlichen Messzeitpunkte zu berücksichtigen.

| Methode | Full SSIM | Full Abdeckung 90 % | Quick (s) | Standard (s) | Full (s) |
| --- | ---: | ---: | ---: | ---: | ---: |
| `wavelet` | 0,67950 | 91,55 % | 3,81 | 112,90 | 621,69 |
| `harmonic` | 0,67557 | 91,54 % | 0,55 | 22,95 | 102,79 |
| `wavelet_swap` | 0,66661 | 91,28 % | 3,33 | 86,60 | 480,90 |
| `patch_smooth` | 0,67050 | 91,38 % | 1,11 | 27,67 | 132,77 |
| `axes` | 0,65516 | 91,18 % | 0,10 | 2,63 | 12,23 |

## Läufe und Prüfnachweis

Manifest-SHA-256 `a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615`, Seed 152026. Die Prüfsummen der Fall-IDs bilden jeweils sortierte UTF-8-IDs mit einem Zeilenumbruch je ID ab. Jeder Adapter sieht ausschließlich das Bild mit NaN in allen Lücken, Gesamtmaske, Kanal, Maskenart, Konfiguration und Seed.

Die gemeinsamen Quick- und Standard-Läufe enthalten fünf Methoden. Auf STEM kommt die passende Fourier-Kontrolle hinzu. Für Full liefen wegen des Platzlimits beide Wavelet-Varianten getrennt. Bereits vorhandene Full-Vorhersagen von `axes`, `patch_smooth` und `fourier` aus [#37](lookup.md) sowie `harmonic` aus [#58](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/58) wurden nur gelesen. Die maßgeblichen Stände sind `fd62401` für die integrierten Basismethoden und `f0fd88e` für die harmonische Lösung. Die Zusatzabhängigkeit PyWavelets ist der einzige Unterschied zwischen den verglichenen Paketlisten.

Der Bericht prüft Manifest, Rollen und Fall-IDs, die im Modellfingerabdruck enthaltenen Adapter- und Framework-Dateien, Seeds, Kalibrierung, Status und vorhandene Messwerte. Für überlappende Achsenreferenzen müssen alle neun Metriken übereinstimmen. Er bildet die gemeinsame Rangliste aus den vollständigen Zeilen der fünf Methoden. Die isolierten Full-Teilläufe ohne eigene Achsenreferenz haben für sich keine vergleichbaren Ränge.

| Auswahl | Bilder × Masken × Wiederholungen | Fälle | SHA-256 der Fall-IDs |
| --- | ---: | ---: | --- |
| Train | 74 × 6 × 1 | 444 | `080c72893b84bd3eaa5b3cda51e1516668df4adf792e20ab37f676f4146a8f0d` |
| Quick | 5 × 6 × 1 | 30 | `0ca354ffdd83ba5145fc040dfb8d48bdf216834ea19b6cb6ded49cf6ec602261` |
| Standard | 24 × 6 × 5 | 720 | `dc6e5098b5c0c4c7c49ae03f8f6a31af147a282cbaf52049b0a4679fa46808bf` |
| Full | 122 × 6 × 5 | 3.660 | `2cfd5b3a51930dcbab93ed0fc7c5111ddf8386996f7f9aa517d486805471dc9f` |

Alle vier eigenen Läufe verwenden den sauberen Stand `f3a9ec4` und die vor Quick festgeschriebene Auswahl. Die SHA-256-Prüfsumme von `configs/wavelet.json` ist `7ca6c0b5912bf1eccc23305da45a5d8d736e99c96935ff9071cb5535a1fe1598`. Die Kennungen hängen von der jeweiligen Umgebung ab.

| Umfang | Laufkennung | Commit |
| --- | --- | --- |
| Quick, fünf Methoden | `quick-472bb320f1f082ae` | `f3a9ec4` |
| Standard, fünf Methoden | `standard-3ec0fd3a351e5fe8` | `f3a9ec4` |
| Full, Wavelet ab harmonic | `full-4a27ab215751148f` | `f3a9ec4` |
| Full, Wavelet ab axes | `full-2c87f4638867fc8c` | `f3a9ec4` |
| Quick, Fourier und axes | `quick-cad1382a51389391` | `22051c4` |
| Standard (Fold 0) und Full, Fourier und axes | `full-fc8c684e685625f9` | `d1f23d4` |
| Full, Glättung und axes | `full-93368b7091a348a9` | `3e68612` |
| Full, harmonisch und axes | `full-b39ae599e4d11d88` | `f0fd88e` |

**Prüfergebnis.** Keine fehlgeschlagenen Fälle. Auf den 720 gemeinsamen Fällen je Methode waren in Standard und Full alle neun Metriken und die gespeicherten Arrays für Mittelwert und Standardabweichung exakt gleich. Unabhängig aus den Einzelzeilen nachgerechnete NRMSE- und CRPS-Mittel stimmen mit den gemeinsamen CSV-Berichten bis auf 10⁻¹⁴ überein. Alle 3.600 Standard-Vorhersagen bleiben lokal verfügbar. Nach der Kompression ließ sich aus jeder der 30 Zellen je ein Beispiel beider Wavelet-Varianten auch über `trustfill.storage.load_prediction` laden.

**Aufwand.** Python 3.14.4, Ryzen 7 5800X, ein Worker und ein CPU-Thread, keine GPU. Die Train-Suche dauerte 508,24 s. Der CLI-Aufwand einschließlich Kalibrierung, Auswertung und Cache-Nutzung betrug 31,90 s für Quick und 516,83 s für Standard. Die Full-Teilläufe dauerten 334,56 s ab `axes` und 431,99 s ab `harmonic`, zusammen mit der Platzfreigabe dazwischen 13 min 41 s. Die anschließende gemeinsame Full-Auswertung benötigte 107,19 s. Der höchste gemessene physische Speicherbedarf eines Prozesses (RSS) betrug 476 MiB (Auswertung), die höchste gemessene Belegung im Laufordner 4,61 GiB. Die Zeiten der wiederverwendeten Kontrollen stammen aus den jeweiligen ursprünglichen Läufen. Fourier allein benötigte auf STEM 0,30 s, 5,31 s und 23,68 s Inferenz für Quick, Standard und Full.

**Tests.** 268 Tests bestanden mit der Wavelet-Erweiterung, darunter alle 27 [Adapter-](../tests/test_wavelet.py) und [Auswertungstests](../tests/test_wavelet_report.py) für #15. Die neun ausgelassenen Selector-Tests bestanden in einer zweiten Umgebung mit [Selector-Abhängigkeiten](../configs/selector-requirements.txt). Der direkte Aufruf ohne PyWavelets in der Basisumgebung nennt die nachzuinstallierende Datei. Ruff prüft die fünf eigenen Python-Dateien ohne Befund einschließlich Formatierung. Die projektweite Prüfung meldet in der unveränderten Abhängigkeit [test_harmonic.py](../tests/test_harmonic.py#L66) die ungenutzte Variable `xx` (RUF059).

## Reproduktion

Vorausgesetzt sind die fünf lokalen Challenge-Archive samt Manifesten, Python ab 3.12 und der harmonische Adapter aus [#58](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/58) bei `f0fd88e`. Nach Installation in einer eigenen Umgebung laufen alle Schritte offline. Wer nur das festgeschriebene Paar benötigt, kann die Train-Suche und den anschließenden Dateivergleich auslassen.

```bash
set -eo pipefail
R=runs/wavelet
D=challenge/data
python -m venv "$R/venv"
. "$R/venv/bin/activate"
python -m pip install -r requirements-eval.txt -r configs/wavelet-requirements.txt
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m pytest -q
python -m trustfill prepare --source "$D" --root "$R"
test "$(cat "$R/dataset/manifest.sha256")" = a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615
python -m research.wavelet_train --source "$D" --root "$R"
cmp "$R/wavelet.json" configs/wavelet.json
for MODE in quick standard; do
  for METHOD in wavelet fourier; do
    python -m trustfill run --source "$D" --root "$R" --mode "$MODE" \
      --config "configs/$METHOD.json" --workers 1 --no-plots \
      | tee "$R/$METHOD-$MODE.log"
  done
  W=$(awk '$2 ~ /^a0640ec1/ {print $1}' "$R/wavelet-$MODE.log")
  F=$(awk '$2 ~ /^a0640ec1/ {print $1}' "$R/fourier-$MODE.log")
  if [ "$MODE" = standard ]; then S=$W; fi
  EXTRA=()
  if [ "$MODE" = full ]; then EXTRA=(--standard "$S"); fi
  python -m research.wavelet_report --root "$R" --source "$D" \
    --runs "$W" --fourier "$F" "${EXTRA[@]}"
done
```

Für einen gemeinsamen Full-Lauf mit allen fünf Methoden und Rohcache sind zusätzlich zur Standard-Ausgabe schätzungsweise 13 GiB oder mehr nötig. Bei ausreichend Platz und Zeit lässt er sich durch Anhängen von `full` an die Modusliste einschalten. Das Skript setzt einen Laufpfad ohne Leerzeichen voraus. Der zweite Aufruf nutzt bereits gespeicherte Kontrollen.

Die [Auswertung](../research/wavelet_report.py) schreibt `wavelet_report/<Modus>/comparison.json` und die gemeinsamen Ranglisten. Unter `metrics` und `paths` stehen NRMSE und CRPS, unter `edges` normierter Gradientenfehler und Kantenpixel-NRMSE, unter `spectra` die normierten Projektionsbeträge. `count` zählt bei `edges` Nachbarpaare, sonst Zielpixel.

<details>
<summary>Full mit bereits vorliegenden Kontrollen und getrennten Wavelet-Läufen</summary>

Die gemessene Variante verwendet die passenden Full-Verzeichnisse als `COMMON` für [lookup_candidates.json](../configs/lookup_candidates.json), `HARMONIC` für die Einträge `axes` und `harmonic` aus [wavelet.json](../configs/wavelet.json) und `F` für [fourier.json](../configs/fourier.json). Diese drei Variablen vor dem Berichtsaufruf auf die Full-Verzeichnisse setzen. `S` ist der Standard-Ordner aus der Schleife oben. Aus der festgeschriebenen Konfiguration jeweils nur einen der beiden Wavelet-Einträge übernehmen.

```bash
python - "$R" <<'PY'
import json, sys
from pathlib import Path
cfg = json.loads(Path("configs/wavelet.json").read_text())
for name in ("wavelet_swap", "wavelet"):
    one = dict(cfg, mode="full", methods={name: cfg["methods"][name]})
    (Path(sys.argv[1]) / (name + "_full.json")).write_text(json.dumps(one))
PY
for NAME in wavelet_swap wavelet; do
  python -m trustfill run --source "$D" --root "$R" --mode full \
    --config "$R/${NAME}_full.json" --workers 1 --no-plots \
    | tee "$R/$NAME-full.log"
done
W=$(awk '$2 ~ /^a0640ec1/ {print $1}' "$R/wavelet-full.log")
SWAP=$(awk '$2 ~ /^a0640ec1/ {print $1}' "$R/wavelet_swap-full.log")
python -m research.wavelet_report --root "$R" --source "$D" \
  --runs "$W" "$SWAP" "$COMMON" "$HARMONIC" --fourier "$F" --standard "$S"
```

Für den gemessenen Platzbedarf wurden die fertigen NPZ-Dateien nach Standard und jedem Full-Teillauf verlustfrei als ZIP mit Deflate komprimiert. Die eingebetteten Dateien wurden byteweise verglichen. Anschließend wurden nur entbehrliche eigene Rohcaches freigegeben. Die Befehle oben behalten unkomprimierte Dateien und Caches und benötigen entsprechend mehr Platz.

</details>
