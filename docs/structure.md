# Strukturtreue und RMS-Höhenvariation auf H ohne Nivellierung · #30

**In 34 von 2.037 NRMSE-Siegen (1,7 %) verschlechterte sich bei Strongweight gegenüber harmonischer Interpolation mindestens ein Strukturmaß.** Alle 34 Fälle stammen aus 22 Bildern mit simuliertem Scanabbruch. In jedem sank auch der CRPS.

Für den [vorab festgelegten Hauptvergleich](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/30#issuecomment-7792691970) war in 2.421 von 3.660 Fällen mindestens ein Strukturmaß auf den zusätzlich verdeckten Messwerten H stabil bestimmbar. Die übrigen 1.239 bleiben offen. Ohne STEM gab es 34 Konflikte bei 1.991 Siegen, ohne Scanabbruch keinen bei 1.744.

## Was die Pixelwerte übersehen

Die **RMS-Höhenvariation auf H ohne Nivellierung** enthält auch Neigung und großräumige Form. In allen 34 Fällen unterschätzte Strongweight sie um mindestens fünf Prozentpunkte des gemessenen RMS-Werts stärker als die harmonische Lösung. Bei `topography/topography_0032/cutoff/3` sank die NRMSE von 0,119650 auf 0,113180, die rekonstruierte Höhenvariation von 59,58 % auf 50,14 % des Messwerts.

**Nachträglicher, explorativer Vergleich.** Bei Scanabbrüchen in AFM-Höhe und Topographie trat dieser Verlust bei 34 von 163 Siegen (20,9 %) und 33 von 197 Fällen ohne Sieg (16,8 %) auf. Bei den 99 Niederlagen waren es 33 (33,3 %), bei den 98 Gleichständen keine. Der Verlust war bei Scanabbruch verbreitet (67/360). Ein besonderer Zusammenhang mit NRMSE-Siegen ist nicht belegt.

**Nachträgliche Ebenenkorrektur.** Nach getrenntem Ebenenabzug für Messung und beide Rekonstruktionen blieben 26 der 34 Konflikte bestehen. Bei `topography/topography_0025/cutoff/1` schrumpfte die zusätzliche Abweichung von 26,08 auf 2,23 Prozentpunkte.

## Wie gut decken die Pixelintervalle ab?

An 4.343 stabilen PFM-Amplitudenminima in 130 Fällen erreichten die nominellen 90-%-Intervalle von Strongweight **52,40 % Abdeckung mit `constant` und 63,39 % mit `distance`**. Die [Streuung aus #32](finalists.md) wurde nachträglich verglichen. Auf ganz H derselben Fälle betrug die Abdeckung 79,73 % und 81,70 %. Konstantes σ kann gefährdete Stellen im Bild nicht markieren.

Bei 458 stabil messbaren Scanabbrüchen sank die Abdeckung mit `constant` von 91,42 % in Zeilen 1–4 auf 67,15 % ab Zeile 33. Dort erreichte die RMS horizontaler Differenzen nur 2,37 % des Messwerts. Bei STEM bestand keiner der 570 Fälle die Referenzprüfung für Säulenkandidaten. Verlust, zusätzliche Peaks und Lagefehler bleiben unbestimmt.

## Anhang

### Messregeln und Fallzahlen

[Protokoll vom 17.12.2026, 02:19 UTC](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/30#issuecomment-7792691970) · [Messcode](../research/structure_metrics.py) · [Bericht](../research/structure_report.py) · [Auswertungsvertrag](EVALUATION.md)

Ein Fall umfasst Bild, Maskenart und Wiederholung. Alle Profile, Nachbarn und Fenster liegen in H. Die echten Fehlstellen bleiben unbekannt. Die Referenz entscheidet über die Messbarkeit. R ist P95 − P5 auf H und muss positiv sein. Ein Konflikt erfordert eine NRMSE-Verbesserung auf H um mehr als 10⁻⁶ und einen Anstieg eines Primärverlusts um mindestens 0,05. Mehrfach messbare Fälle zählen in der Vereinigung einmal. KPFM trägt ausschließlich zur Tiefendiagnose bei.

| Primärdiagnose | Alle | Messbar | NRMSE-Siege | Konflikte | Anteil an Siegen |
| --- | ---: | ---: | ---: | ---: | ---: |
| RMS der AFM-Höhe | 630 | 628 | 504 | 9 | 1,8 % |
| RMS der Topographie | 1.530 | 1.528 | 1.357 | 25 | 1,8 % |
| PFM-Wandprofil | 630 | 130 | 88 | 0 | 0,0 % |
| STEM-Peaks | 570 | 0 | – | – | – |
| Cutoff ab Zeile 33 | 610 | 458 | 244 | 0 | 0,0 % |
| Vereinigung | 3.660 | 2.421 | 2.037 | 34 | 1,7 % |
| Vereinigung ohne STEM | 3.090 | 2.347 | 1.991 | 34 | 1,7 % |
| Vereinigung ohne Cutoff | 3.050 | 1.857 | 1.744 | 0 | 0,0 % |
| Nur STEM-Cutoff | 95 | 74 | 46 | 0 | 0,0 % |

<details>
<summary>Alle Vergleiche gegen die beiden Kontrollen</summary>

K / S zählt Konflikte je NRMSE-Sieg unter den messbaren Fällen. Null Konflikte sind auch möglich, wenn beide Verfahren dieselbe Struktur verlieren.

| Vergleich | Alle | Messbar | NRMSE-Siege | Konflikte | Anteil an Siegen | Davon PFM | Davon RMS | Ohne STEM K / S |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Strongweight gegen Harmonisch | 3.660 | 2.421 | 2.037 | 34 | 1,7 % | 0 | 34 | 34 / 1.991 |
| Wavelet gegen Harmonisch | 3.660 | 2.421 | 2.153 | 0 | 0,0 % | 0 | 0 | 0 / 2.095 |
| NLM gegen Harmonisch | 3.660 | 2.421 | 734 | 51 | 6,9 % | 0 | 51 | 51 / 693 |
| axes gegen Harmonisch | 3.660 | 2.421 | 594 | 80 | 13,5 % | 0 | 80 | 80 / 558 |
| Strongweight gegen axes | 3.660 | 2.421 | 2.293 | 98 | 4,3 % | 20 | 78 | 98 / 2.233 |
| Harmonisch gegen axes | 3.660 | 2.421 | 1.825 | 164 | 9,0 % | 6 | 158 | 164 / 1.788 |
| Wavelet gegen axes | 3.660 | 2.421 | 2.002 | 124 | 6,2 % | 9 | 115 | 124 / 1.964 |
| NLM gegen axes | 3.660 | 2.421 | 1.600 | 32 | 2,0 % | 3 | 29 | 32 / 1.533 |
| Fourier gegen axes | 570 | 74 | 58 | 0 | 0,0 % | – | – | – |
| Fourier gegen Harmonisch | 570 | 74 | 42 | 0 | 0,0 % | – | – | – |

</details>

### Höhenvariation und Frequenzleistung

Die RMS-Höhenvariation ist die Wurzel der mittleren quadratischen Abweichung vom Mittelwert auf H, ohne Nivellierung. Je Schachbretthälfte aus 4 × 4-Blöcken brauchen wir ≥ 64 Pixel. Die Referenz-RMS muss ≥ 0,005 R sein, die Teilwerte dürfen sich um höchstens 20 % des Gesamtwerts unterscheiden. Der Primärverlust ist der Betrag der Abweichung des Verhältnisses Rekonstruktion/Messung von 1.

**Vorab festgelegte Beispielauswahl.** Gezeigt wird der untere Median nach Verlustanstieg, bei Gleichstand nach Fall-ID, zuerst im Hauptvergleich und sonst im ersten alphabetisch sortierten Paar mit Konflikt. Ohne Konflikte dient die mittlere messbare Fall-ID. Das Beispiel für die Höhenvariation ist `topography/topography_0032/cutoff/3` (Fold 3, 6.067 Prüfwerte).

| Größe | Referenz | Harmonisch | Strongweight |
| --- | ---: | ---: | ---: |
| RMS relativ zu den Messwerten auf H | 100 % | 59,58 % | 50,14 % |
| Absolute Abweichung vom RMS-Verhältnis 1 | 0 | 0,4042 | 0,4986 |
| NRMSE | – | 0,119650 | 0,113180 |
| Normierter Gauß-CRPS | – | 0,070796 | 0,063711 |
| Abdeckung auf H | – | 67,53 % | 72,79 % |
| σ in % der Bildspanne | – | 7,10 % | 6,75 % |

**Nachträgliche Kontrollen.** Die Aufteilung nach Scanabbruch und NRMSE-Ausgang war nicht vorab festgelegt. Bei einem Gleichstand beträgt der absolute NRMSE-Unterschied höchstens 10⁻⁶. In 97 der 98 Gleichstände waren die Mittelwertbilder identisch. „Ohne Sieg“ fasst Niederlagen und Gleichstände zusammen.

| NRMSE-Ausgang | Fälle | RMS-Fehler um ≥ 5 Prozentpunkte größer | Anteil |
| --- | ---: | ---: | ---: |
| Sieg | 163 | 34 | 20,9 % |
| Ohne Sieg | 197 | 33 | 16,8 % |
| Davon Niederlagen | 99 | 33 | 33,3 % |
| Davon Gleichstände | 98 | 0 | 0,0 % |

Nur für die ursprünglichen 34 Konflikte haben wir [per kleinster Quadrate](https://numpy.org/doc/stable/reference/generated/numpy.linalg.lstsq.html) jeweils eine eigene Ebene a + bx + cy auf H abgezogen. Alle 34 Referenzen bestanden auch danach die Stabilitätsprüfung mit unverändertem R. Der Bezugswert ist nun die RMS der Messung nach Ebenenabzug. Die ursprüngliche NRMSE und die Fallauswahl blieben fest. Bei AFM-Höhe blieben 4 von 9, bei Topographie 22 von 25 Konflikten bestehen.

<details>
<summary>RMS-Höhenvariation ohne Nivellierung, radiale Leistung und Ausschlüsse</summary>

Vollständige 16 × 16-Fenster auf Raster 8, Mittelwert abziehen, separables [Hann-Fenster](https://numpy.org/doc/stable/reference/generated/numpy.hanning.html), [2D-FFT](https://numpy.org/doc/stable/reference/generated/numpy.fft.fft2.html), quadrierte Beträge durch die Summe der quadrierten Fenstergewichte teilen. Mittlere Leistung in [1, 2), [2, 4), [4, 8] geteilt durch 16 Zyklen/Pixel. Je Band ≥ 4 Fenster, Leistung > 10⁻¹² R², Unterschied zwischen abwechselnden Fenstern in Zeilenfolge ≤ 50 % des Gesamtwerts. Fenster können überlappen. Zur Einordnung siehe [Jacobs, Junge und Pastewka](https://doi.org/10.1088/2051-672X/aa51f8).

Verhältnisse gelten je stabiler Teilmenge. „Abw.“ mittelt die absolute Abweichung von 1 vor der Aggregation. Dämpfung und Verstärkung können sich im mittleren Verhältnis aufheben.

| Kanal | Verfahren | RMS | Abw. RMS | Niedrig | Mittel | Hoch | Abw. hoch |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| AFM-Höhe | axes | 0,7901 | 0,2127 | 0,2176 | 0,2491 | 0,2165 | 0,7957 |
| AFM-Höhe | Harmonisch | 0,8688 | 0,1342 | 0,1324 | 0,0899 | 0,0140 | 0,9860 |
| AFM-Höhe | Wavelet | 0,8747 | 0,1284 | 0,1314 | 0,0896 | 0,0141 | 0,9859 |
| AFM-Höhe | NLM | 0,8610 | 0,1457 | 0,3643 | 0,3931 | 3,7769 | 3,8574 |
| AFM-Höhe | Strongweight | 0,8811 | 0,1214 | 0,2445 | 0,2576 | 0,8429 | 1,2355 |
| Topographie | axes | 0,7354 | 0,2648 | 0,1268 | 0,1364 | 0,3519 | 0,8772 |
| Topographie | Harmonisch | 0,7765 | 0,2236 | 0,0412 | 0,0206 | 0,0032 | 0,9968 |
| Topographie | Wavelet | 0,7946 | 0,2055 | 0,0407 | 0,0202 | 0,0034 | 0,9966 |
| Topographie | NLM | 0,8486 | 0,1598 | 0,1886 | 0,2137 | 1,4297 | 1,4731 |
| Topographie | Strongweight | 0,8277 | 0,1735 | 0,1458 | 0,1763 | 0,8852 | 1,1079 |

| Kanal | Merkmal | Messbar / alle | Zu wenig Stütze | Instabil | Bilder | Fälle je Fold 0–4 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| AFM-Höhe | RMS | 628 / 630 | 0 | 2 | 21 | 120 / 120 / 120 / 118 / 150 |
| AFM-Höhe | Niedrig | 83 / 630 | 528 | 19 | 14 | 22 / 23 / 10 / 13 / 15 |
| AFM-Höhe | Mittel | 86 / 630 | 528 | 16 | 14 | 22 / 21 / 10 / 18 / 15 |
| AFM-Höhe | Hoch | 81 / 630 | 528 | 21 | 14 | 22 / 17 / 8 / 15 / 19 |
| Topographie | RMS | 1.528 / 1.530 | 0 | 2 | 51 | 300 / 300 / 328 / 300 / 300 |
| Topographie | Niedrig | 205 / 1.530 | 1.297 | 28 | 34 | 45 / 33 / 39 / 44 / 44 |
| Topographie | Mittel | 203 / 1.530 | 1.297 | 30 | 34 | 45 / 33 / 36 / 43 / 46 |
| Topographie | Hoch | 211 / 1.530 | 1.297 | 22 | 34 | 45 / 33 / 40 / 43 / 50 |

Separat, ohne Eingang in die Primärzählung, steigt die Abweichung der hohen Frequenzleistung bei 17 von 167 NRMSE-Siegen unter 292 messbaren Fällen um mindestens 0,05. In allen 17 liegt Strongweight über und die harmonische Lösung unter der Referenz. Bei `topography/topography_0039/lakes/1` sinkt die NRMSE von 0,106411 auf 0,085888, das Leistungsverhältnis steigt von 0,00095 auf 2,74040.

</details>

### PFM-Amplitude

In 130 von 630 Fällen aus 15 Bildern finden wir mindestens drei stabile Querprofile. Die übrigen 500 fallen aus. Ein Amplitudental ist ein Wandkandidat. Seine [beobachtete Breite](https://journals.aps.org/prb/abstract/10.1103/PhysRevB.75.174109) hängt auch von der Auflösung ab.

Bei `pfm_amplitude/pfm_amplitude_0003/lakes/2` verbessert harmonische Interpolation gegenüber `axes` die NRMSE von 0,137939 auf 0,131958. Die Ausfälle steigen von sieben auf acht der acht Referenzprofile. Das zweite Profil nach Referenzkontrast zeigt den Unterschied.

| Mittleres Querprofil | Lage relativ zum Zentrum | Breite | Abweichung der Breite | Kontrast / Referenz |
| --- | ---: | ---: | ---: | ---: |
| Messung auf H | 0 px | 4,818 px | 0 px | 100 % |
| axes | −1 px | 3,772 px | −1,046 px | 70,93 % |
| Harmonisch | kein Tal über der Schwelle | – | – | – |

Das 90-%-Intervall (Mittelwert ± 1,645 σ) beschreibt einzelne Pixelwerte. Es liefert kein Konfidenzintervall für Wandlage oder Breite. Ausgewertet werden die nächstgelegenen Pixel der ursprünglichen Referenzminima, auch bei vollständigem Verlust. Die nachträgliche Kontrolle verändert ausschließlich σ. Die gespeicherten Strongweight-Mittelwerte und die 130 Fälle bleiben gleich.

| Strongweight, 130 Fälle | An 4.343 Referenzminima | Auf ganz H |
| --- | ---: | ---: |
| constant | 52,40 % | 79,73 % |
| distance (nachträglich) | 63,39 % | 81,70 % |

<details>
<summary>Profilkriterien und alle Verfahren mit konstanter Streuung</summary>

Ausgehend von strikten Zeilen- oder Spaltenminima liefert der Strukturtensor im 5 × 5-Umfeld die Normale (zentrale Differenzen im inneren 3 × 3, Kohärenz ≥ 0,5). Drei [bilineare](https://docs.scipy.org/doc/scipy/reference/generated/scipy.ndimage.map_coordinates.html) Profile von −6 bis +6 px bei Tangentialversatz −1/0/+1 px müssen jeweils ein eindeutiges Minimum mit [Prominenz](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.find_peaks.html) ≥ 0,15 R, Abstand zur Mitte ≤ 1 px und Breite bei halber Prominenz 1–7 px aufweisen. Gegenüber dem mittleren Profil sind höchstens 1 px Versatz und Breiten- und Kontrastverhältnisse in [2/3, 1,5] zulässig. Auswahl nach absteigender Prominenz, Zentren ≥ 4 px auseinander.

| Verfahren | Ausfall¹ | Fehlt | Mehrfach | Eindeutig² | Lagefehler (px) | Breitenfehler (px) | Breite / Ref. | Kontrast / Ref. |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| axes | 86,54 % | 64,99 % | 3,23 % | 193 / 43 | 1,163 | 1,037 | 1,034 | 0,656 |
| Harmonisch | 100,00 % | 97,85 % | 0,00 % | 12 / 8 | 0,789 | 1,670 | 1,438 | 0,348 |
| Wavelet | 100,00 % | 97,20 % | 0,00 % | 15 / 11 | 0,579 | 1,794 | 1,422 | 0,353 |
| NLM | 94,82 % | 71,68 % | 1,11 % | 252 / 71 | 1,173 | 1,111 | 1,067 | 0,685 |
| Strongweight | 99,62 % | 90,32 % | 0,10 % | 118 / 37 | 0,906 | 1,369 | 1,115 | 0,460 |

¹ Primärverlust ist der Ausfallanteil bei fehlendem oder mehrfachem Minimum oder Überschreitung der Lage-, Breiten- oder Kontrasttoleranz im mittleren Profil. Bei 100 % Ausfall der harmonischen Kontrolle kann der Verlust ihr gegenüber nicht weiter steigen. Gegen `axes` hat Strongweight 20 Konflikte bei 113 Siegen.

² Eindeutige Profile / Fälle. Nur für diese gelten die vier rechten Spalten. Lage- und Breitenfehler sind absolute Beträge. Die drei rechten Spalten der nächsten Tabelle beziehen sich auf Fälle mit mindestens einem Ausfall.

| Verfahren | H | Referenzminima | Fehlerhafte Profile | H auf diesen Fällen | Fälle mit Fehler |
| --- | ---: | ---: | ---: | ---: | ---: |
| axes | 79,84 % | 63,40 % | 61,90 % | 79,83 % | 129 |
| Harmonisch | 79,55 % | 49,46 % | 49,46 % | 79,55 % | 130 |
| Wavelet | 79,55 % | 49,61 % | 49,61 % | 79,55 % | 130 |
| NLM | 79,76 % | 64,07 % | 62,88 % | 79,76 % | 130 |
| Strongweight | 79,73 % | 52,40 % | 52,27 % | 79,73 % | 130 |

</details>

### HAADF-STEM

Die 19 Kacheln stammen aus zwei Frames ohne Einzelzuordnung. Auch bei den 75 Fällen mit mindestens fünf stabilen Peaks liegt der Skalen-F1 im Median bei 0,493 und höchstens bei 0,727. Die fehlende Messbarkeit gilt für alle sechs Verfahren einschließlich Fourier.

| Kriterium auf den Messwerten, nacheinander | Ausgeschlossen | Verbleiben | Verbleiben je Fold 0–4 |
| --- | ---: | ---: | ---: |
| Alle STEM-Fälle | – | 570 | 120 / 120 / 90 / 120 / 120 |
| Mindestens ein vollständiges 7 × 7-Fenster auf H | 332 | 238 | 47 / 40 / 41 / 56 / 54 |
| Mindestens fünf auf beiden Skalen lokalisierte Peaks | 163 | 75 | 2 / 12 / 15 / 20 / 26 |
| Zusätzlich Skalen-F1 ≥ 0,75 | 75 | 0 | 0 / 0 / 0 / 0 / 0 |

<details>
<summary>Subpixelmessung und kontrolliertes Gitter</summary>

Strikte lokale Maxima gegenüber acht Nachbarn nach Gaußglättung (σ 0,7 und 1,0 px, Radius 2), Höhe ≥ P60 auf H und ≥ 0,12 R über dem Median des äußeren 7 × 7-Rings. Der [Schwerpunkt](https://atomap.org/api_documentation.html) der positiven Überschüsse im geglätteten 3 × 3 liefert Subpixelkoordinaten. Wir mitteln beide Positionen bei Skalenabstand ≤ 0,75 px. Der Skalen-F1 ist die doppelte Paarzahl geteilt durch die Summe beider Peakzahlen.

Bei Messung und Rekonstruktion gelten dieselben Schwellen. Die [eindeutige Zuordnung](https://docs.scipy.org/doc/scipy/reference/generated/scipy.optimize.linear_sum_assignment.html) bis 1,5 px maximiert zunächst die Trefferzahl und minimiert dann die Gesamtdistanz. Ungepaarte Vorhersagen nahe instabilen Referenzmaxima (≤ 1,5 px) bleiben unklar. Nenner sind stabile Referenzpeaks für Verluste und beurteilbare Vorhersagepeaks für zusätzliche Peaks. Der Lagefehler mittelt die euklidischen Abstände der Treffer. Primärverlust ist 1 − F1.

Das [kontrollierte Gitter](../tests/test_structure.py) hat 36 Gaußspitzen im Abstand 12 px. Der Sprung des hellsten Pixels verzerrt die Schwerpunktlage. Ohne Pixelgröße bleiben Längen in Pixeln.

| Kontrollsignal | Verloren | Zusätzlich | Mittlerer Lagefehler |
| --- | ---: | ---: | ---: |
| Identisch | 0/36 | 0/36 | 0 px |
| Horizontal um 0,6 px verschoben | 0/36 | 0/36 | 0,885 px |
| Eine Spitze entfernt und eine andere eingefügt | 1/36 | 1/36 | < 0,001 px bei 35 Treffern |
| Keine Spitze | 36/36 | – | – |

</details>

### Scanabbruch

Zeilen zählen ab der ersten H-Zeile, einschließlich leerer Zeilen. Von 610 Abbrüchen haben 484 H in allen Bändern. 458 aus 118 Bildern liefern zudem stabile horizontale Differenzen, davon 384 ohne STEM. Erstes Ausschlusskriterium sind bei 121 Abbrüchen zu wenige Paare und bei 31 instabile Differenzen. Jede Tiefe benötigt ≥ 32 benachbarte H-Paare je gerader und ungerader Startspalte, wahre Differenzen-RMS ≥ 0,001 R und eine Abweichung zwischen den Teilwerten ≤ 30 % der gemeinsamen RMS.

Strongweight auf denselben Fällen über alle Tiefen. Das Verhältnis vergleicht die RMS horizontaler Differenzen mit der Messung. Der relative Fehler teilt die RMS der Differenzfehler durch die wahre Differenzen-RMS. Ab Zeile 33 ist er der Primärverlust. Bei flacher Rekonstruktion sind Verhältnis und Fehler 0 und 1.

| Tiefe in Zeilen | NRMSE | Abdeckung 90 % | RMS-Verhältnis | Relativer Fehler | NRMSE ohne STEM | Abdeckung ohne STEM | RMS-Verhältnis ohne STEM |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 1–4 | 0,060995 | 91,42 % | 0,3998 | 0,8378 | 0,056438 | 91,02 % | 0,4642 |
| 5–8 | 0,088915 | 80,93 % | 0,2766 | 0,9663 | 0,086692 | 78,96 % | 0,3228 |
| 9–16 | 0,105859 | 74,17 % | 0,0791 | 0,9807 | 0,103764 | 71,78 % | 0,0838 |
| 17–32 | 0,116490 | 70,28 % | 0,0477 | 0,9923 | 0,112424 | 68,06 % | 0,0478 |
| ≥ 33 | 0,130651 | 67,15 % | 0,0237 | 0,9981 | 0,120624 | 66,05 % | 0,0220 |

<details>
<summary>Kontrollen, STEM und Abdeckung auf allen vollständig besetzten Abbrüchen</summary>

In `stem/stem_0012/cutoff/2` (Fold 0, deskriptives Beispiel) trägt nur harmonische Interpolation zu Strongweight bei. Beide liefern NRMSE 0,265241 und ab Zeile 33 ein RMS-Verhältnis von 0,0174. Die erste Tabelle umfasst die 74 stabilen STEM-Abbrüche, die zweite die übrigen Verfahren auf allen 458 stabilen Abbrüchen.

| STEM ab Zeile 33 | NRMSE | Abdeckung 90 % | RMS-Verhältnis | Relativer Fehler |
| --- | ---: | ---: | ---: | ---: |
| axes | 0,217088 | 70,07 % | 0,0000 | 1,0000 |
| Harmonisch | 0,168400 | 73,66 % | 0,0111 | 0,9998 |
| Wavelet | 0,168400 | 73,46 % | 0,0111 | 0,9998 |
| NLM | 0,217088 | 68,19 % | 0,0000 | 1,0000 |
| Strongweight | 0,170762 | 71,54 % | 0,0308 | 0,9994 |
| Fourier | 0,194991 | 68,18 % | 0,0398 | 0,9996 |

| Verfahren | Zeilentiefe | NRMSE | Abdeckung 90 % | RMS-Verhältnis | Relativer Fehler |
| --- | ---: | ---: | ---: | ---: | ---: |
| Harmonisch | 1–4 | 0,064641 | 91,15 % | 0,3463 | 0,8569 |
| Harmonisch | 5–8 | 0,091173 | 80,92 % | 0,1722 | 0,9489 |
| Harmonisch | 9–16 | 0,106046 | 75,29 % | 0,1048 | 0,9788 |
| Harmonisch | 17–32 | 0,117448 | 70,98 % | 0,0575 | 0,9924 |
| Harmonisch | ≥ 33 | 0,130762 | 67,94 % | 0,0266 | 0,9982 |
| Wavelet | 1–4 | 0,063533 | 91,36 % | 0,3510 | 0,8547 |
| Wavelet | 5–8 | 0,091132 | 80,75 % | 0,1721 | 0,9501 |
| Wavelet | 9–16 | 0,106084 | 75,08 % | 0,1041 | 0,9790 |
| Wavelet | 17–32 | 0,117447 | 70,77 % | 0,0576 | 0,9924 |
| Wavelet | ≥ 33 | 0,130762 | 67,73 % | 0,0266 | 0,9982 |
| NLM | 1–4 | 0,065736 | 91,30 % | 0,5950 | 0,8764 |
| NLM | 5–8 | 0,121053 | 74,39 % | 0,5173 | 1,1131 |
| NLM | 9–16 | 0,131038 | 70,00 % | 0,0000 | 1,0000 |
| NLM | 17–32 | 0,132754 | 69,69 % | 0,0000 | 1,0000 |
| NLM | ≥ 33 | 0,140591 | 69,12 % | 0,0000 | 1,0000 |
| axes | 1–4 | 0,130278 | 70,46 % | 0,0000 | 1,0000 |
| axes | 5–8 | 0,130764 | 70,34 % | 0,0000 | 1,0000 |
| axes | 9–16 | 0,131038 | 70,97 % | 0,0000 | 1,0000 |
| axes | 17–32 | 0,132754 | 70,65 % | 0,0000 | 1,0000 |
| axes | ≥ 33 | 0,140591 | 70,07 % | 0,0000 | 1,0000 |

NRMSE / Abdeckung auf den 484 Fällen mit H in allen fünf Bändern, wie in [#31](midterm.md).

| Verfahren | 1–4 | 5–8 | 9–16 | 17–32 | ≥ 33 |
| --- | ---: | ---: | ---: | ---: | ---: |
| axes | 0,12983 / 71,1 % | 0,13033 / 71,1 % | 0,13067 / 71,6 % | 0,13254 / 71,1 % | 0,14074 / 70,4 % |
| Harmonisch | 0,06432 / 91,3 % | 0,09061 / 81,4 % | 0,10552 / 75,8 % | 0,11723 / 71,4 % | 0,13064 / 68,2 % |
| Wavelet | 0,06321 / 91,5 % | 0,09058 / 81,2 % | 0,10555 / 75,5 % | 0,11723 / 71,2 % | 0,13064 / 68,0 % |
| NLM | 0,06501 / 91,5 % | 0,12029 / 75,2 % | 0,13067 / 70,6 % | 0,13254 / 70,2 % | 0,14074 / 69,4 % |
| Strongweight | 0,06078 / 91,5 % | 0,08843 / 81,3 % | 0,10517 / 74,8 % | 0,11617 / 70,8 % | 0,13041 / 67,5 % |

</details>

### Folds und Kontrollen

Full nutzt `constant`, kalibriert auf Fold (k+1) mod 5 für Validation k. Fold 0 ist Standard (Rotation 1) und für STEM untypisch. Basisergebnisse für Folds 0/1 waren bekannt. Folds 2–4 enthalten Bilder der Parameterwahl. Die Auswertung ist beschreibend. Wiederholungen und Kacheln sind abhängig, auch weitere AFM/PFM-Abhängigkeiten sind möglich.

NRMSE / normierter Gauß-CRPS nutzen die Bildspanne vor H. Wir mitteln je Fall über auswertbare Stellen, dann Wiederholungen, Bilder und die vertretenen Kanal-Masken-Zellen (bei Full alle 30) gleich. Häufigkeiten zählen Fälle. Messbarkeit, Siege und Konflikte gelten für Strongweight gegen harmonische Interpolation.

| Fold | Fälle | Strongweight | Harmonisch | axes | Messbar | Siege | Konflikte |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 0 | 720 | 0,056679 / 0,037009 | 0,059568 / 0,038448 | 0,071539 / 0,047561 | 471 | 399 | 9 |
| 1 | 720 | 0,057136 / 0,036305 | 0,060851 / 0,038191 | 0,066604 / 0,041742 | 481 | 390 | 9 |
| 2 | 720 | 0,054160 / 0,035272 | 0,057926 / 0,036916 | 0,062139 / 0,040065 | 486 | 429 | 5 |
| 3 | 720 | 0,060712 / 0,038317 | 0,065361 / 0,040435 | 0,072279 / 0,045182 | 471 | 409 | 8 |
| 4 | 780 | 0,054072 / 0,035007 | 0,057751 / 0,036640 | 0,062456 / 0,041630 | 512 | 410 | 3 |
| Full | 3.660 | 0,056302 / 0,036240 | 0,060021 / 0,037980 | 0,066813 / 0,043166 | 2.421 | 2.037 | 34 |

<details>
<summary>Strukturmaße, Teilmengen und alle Pixelwerte</summary>

Jeweils Strongweight / harmonisch / `axes`. RMS-Abweichungen der Höhenvariation und PFM-Ausfall sind Anteile. Je Fold sind 23 / 34 / 11 / 26 / 36 PFM-Fälle und 94 / 92 / 87 / 91 / 94 Abbrüche messbar.

| Fold | Abw. RMS AFM | Abw. RMS Topogr. | PFM-Ausfall | Gradienten-RMS ab 33 | Rel. Fehler ab 33 |
| --- | ---: | ---: | ---: | ---: | ---: |
| 0 | 0,126 / 0,159 / 0,228 | 0,151 / 0,197 / 0,249 | 1,000 / 1,000 / 0,939 | 0,018 / 0,025 / 0,000 | 1,000 / 1,000 / 1,000 |
| 1 | 0,091 / 0,100 / 0,189 | 0,179 / 0,221 / 0,263 | 0,996 / 1,000 / 0,850 | 0,037 / 0,040 / 0,000 | 0,995 / 0,995 / 1,000 |
| 2 | 0,099 / 0,106 / 0,201 | 0,182 / 0,241 / 0,276 | 1,000 / 1,000 / 1,000 | 0,020 / 0,022 / 0,000 | 1,000 / 1,001 / 1,000 |
| 3 | 0,143 / 0,154 / 0,219 | 0,180 / 0,229 / 0,269 | 0,992 / 1,000 / 0,882 | 0,021 / 0,026 / 0,000 | 0,998 / 0,998 / 1,000 |
| 4 | 0,143 / 0,149 / 0,224 | 0,175 / 0,228 / 0,266 | 0,996 / 1,000 / 0,827 | 0,022 / 0,019 / 0,000 | 0,998 / 0,998 / 1,000 |
| Full | 0,121 / 0,134 / 0,213 | 0,174 / 0,224 / 0,265 | 0,996 / 1,000 / 0,865 | 0,024 / 0,027 / 0,000 | 0,998 / 0,998 / 1,000 |

Messbar / NRMSE-Siege / Konflikte.

| Fold | Ohne STEM | Ohne Cutoff | STEM-Cutoff |
| --- | ---: | ---: | ---: |
| 0 | 456 / 399 / 9 | 360 / 345 / 0 | 15 / 0 / 0 |
| 1 | 466 / 381 / 9 | 369 / 337 / 0 | 15 / 9 / 0 |
| 2 | 474 / 418 / 5 | 375 / 361 / 0 | 12 / 11 / 0 |
| 3 | 455 / 396 / 8 | 360 / 342 / 0 | 16 / 13 / 0 |
| 4 | 496 / 397 / 3 | 393 / 359 / 0 | 16 / 13 / 0 |
| Full | 2.347 / 1.991 / 34 | 1.857 / 1.744 / 0 | 74 / 46 / 0 |

NRMSE / CRPS. Quick ist die Fallauswahl aus Full mit unveränderter Kalibrierung.

| Teilmenge | Fold | Fälle | axes | Harmonisch | Wavelet | NLM | Strongweight | Fourier |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Full | Quick | 30 | 0,053956 / 0,035409 | 0,048625 / 0,032184 | 0,047936 / 0,031940 | 0,052644 / 0,034474 | 0,046549 / 0,031197 | – |
| Full | 0 | 720 | 0,071539 / 0,047561 | 0,059568 / 0,038448 | 0,058764 / 0,038163 | 0,069539 / 0,045852 | 0,056679 / 0,037009 | – |
| Full | 1 | 720 | 0,066604 / 0,041742 | 0,060851 / 0,038191 | 0,060136 / 0,037885 | 0,063460 / 0,039803 | 0,057136 / 0,036305 | – |
| Full | 2 | 720 | 0,062139 / 0,040065 | 0,057926 / 0,036916 | 0,057135 / 0,036618 | 0,058753 / 0,038182 | 0,054160 / 0,035272 | – |
| Full | 3 | 720 | 0,072279 / 0,045182 | 0,065361 / 0,040435 | 0,064425 / 0,040076 | 0,069178 / 0,043277 | 0,060712 / 0,038317 | – |
| Full | 4 | 780 | 0,062456 / 0,041630 | 0,057751 / 0,036640 | 0,057113 / 0,036392 | 0,060026 / 0,040474 | 0,054072 / 0,035007 | – |
| Full | Alle | 3.660 | 0,066813 / 0,043166 | 0,060021 / 0,037980 | 0,059252 / 0,037683 | 0,064021 / 0,041456 | 0,056302 / 0,036240 | – |
| Ohne STEM | 0 | 600 | 0,063318 / 0,039632 | 0,059178 / 0,036950 | 0,058293 / 0,036653 | 0,062510 / 0,038998 | 0,055537 / 0,035383 | – |
| Ohne STEM | 1 | 600 | 0,055309 / 0,035686 | 0,050527 / 0,032828 | 0,049861 / 0,032569 | 0,054702 / 0,035133 | 0,047677 / 0,031487 | – |
| Ohne STEM | 2 | 630 | 0,050249 / 0,033260 | 0,047239 / 0,031018 | 0,046458 / 0,030753 | 0,048728 / 0,032367 | 0,043771 / 0,029660 | – |
| Ohne STEM | 3 | 600 | 0,062611 / 0,038880 | 0,057707 / 0,035881 | 0,056758 / 0,035558 | 0,060947 / 0,037916 | 0,053393 / 0,034025 | – |
| Ohne STEM | 4 | 660 | 0,053839 / 0,034112 | 0,049900 / 0,031799 | 0,049337 / 0,031588 | 0,053107 / 0,033688 | 0,047120 / 0,030484 | – |
| Ohne STEM | Alle | 3.090 | 0,056866 / 0,036178 | 0,052715 / 0,033574 | 0,051956 / 0,033306 | 0,055810 / 0,035495 | 0,049331 / 0,032091 | – |
| Ohne Cutoff | 0 | 600 | 0,049659 / 0,033431 | 0,045535 / 0,030742 | 0,044578 / 0,030399 | 0,048563 / 0,032619 | 0,042110 / 0,029088 | – |
| Ohne Cutoff | 1 | 600 | 0,053579 / 0,034095 | 0,049375 / 0,031844 | 0,048523 / 0,031476 | 0,050581 / 0,032427 | 0,044898 / 0,029636 | – |
| Ohne Cutoff | 2 | 600 | 0,050687 / 0,034466 | 0,046892 / 0,031310 | 0,045949 / 0,030954 | 0,047299 / 0,032716 | 0,042161 / 0,029246 | – |
| Ohne Cutoff | 3 | 600 | 0,056562 / 0,035612 | 0,052141 / 0,032842 | 0,051026 / 0,032412 | 0,053728 / 0,034155 | 0,046808 / 0,030462 | – |
| Ohne Cutoff | 4 | 650 | 0,052596 / 0,036876 | 0,048956 / 0,032363 | 0,048195 / 0,032065 | 0,050206 / 0,035890 | 0,044876 / 0,030586 | – |
| Ohne Cutoff | Alle | 3.050 | 0,052334 / 0,034753 | 0,048329 / 0,031696 | 0,047413 / 0,031339 | 0,049818 / 0,033432 | 0,043950 / 0,029684 | – |
| STEM-Cutoff | 0 | 20 | 0,407477 / 0,301285 | 0,177198 / 0,108159 | 0,177196 / 0,108200 | 0,391296 / 0,283037 | 0,181716 / 0,111261 | 0,258746 / 0,168228 |
| STEM-Cutoff | 1 | 20 | 0,144370 / 0,086008 | 0,128846 / 0,073817 | 0,128831 / 0,073829 | 0,141576 / 0,084274 | 0,131770 / 0,073932 | 0,135520 / 0,080079 |
| STEM-Cutoff | 2 | 15 | 0,148754 / 0,084033 | 0,140832 / 0,081411 | 0,140804 / 0,081394 | 0,146481 / 0,081987 | 0,145618 / 0,083317 | 0,133925 / 0,076557 |
| STEM-Cutoff | 3 | 20 | 0,219161 / 0,156054 | 0,170926 / 0,109340 | 0,170884 / 0,109414 | 0,214449 / 0,150229 | 0,171629 / 0,112432 | 0,173577 / 0,113479 |
| STEM-Cutoff | 4 | 20 | 0,107954 / 0,074791 | 0,103414 / 0,062038 | 0,103352 / 0,061998 | 0,106365 / 0,073213 | 0,097052 / 0,059205 | 0,101421 / 0,065289 |
| STEM-Cutoff | Alle | 95 | 0,208532 / 0,143403 | 0,144423 / 0,087244 | 0,144393 / 0,087260 | 0,202852 / 0,137314 | 0,145554 / 0,088277 | 0,162044 / 0,101999 |
| STEM | Quick | 6 | 0,076194 / 0,048599 | 0,062163 / 0,041028 | 0,061576 / 0,040750 | 0,071217 / 0,045299 | 0,061373 / 0,039539 | 0,070674 / 0,045206 |
| STEM | 0 | 120 | 0,104425 / 0,079280 | 0,061127 / 0,044440 | 0,060648 / 0,044200 | 0,097656 / 0,073267 | 0,061251 / 0,043512 | 0,075035 / 0,054120 |
| STEM | 1 | 120 | 0,111783 / 0,065968 | 0,102151 / 0,059640 | 0,101236 / 0,059151 | 0,098490 / 0,058486 | 0,094973 / 0,055577 | 0,098860 / 0,057615 |
| STEM | 2 | 90 | 0,109702 / 0,067284 | 0,100673 / 0,060508 | 0,099843 / 0,060078 | 0,098855 / 0,061439 | 0,095715 / 0,057718 | 0,094658 / 0,056873 |
| STEM | 3 | 120 | 0,110948 / 0,070390 | 0,095975 / 0,058649 | 0,095094 / 0,058145 | 0,102103 / 0,064721 | 0,089990 / 0,055483 | 0,090972 / 0,055828 |
| STEM | 4 | 120 | 0,096924 / 0,071700 | 0,089155 / 0,056002 | 0,088215 / 0,055609 | 0,087699 / 0,067620 | 0,081881 / 0,053100 | 0,082707 / 0,059000 |
| STEM | Alle | 570 | 0,106601 / 0,071116 | 0,089245 / 0,055603 | 0,088437 / 0,055192 | 0,096861 / 0,065300 | 0,084185 / 0,052834 | 0,088119 / 0,056677 |

</details>

<details>
<summary>Inferenzzeit und Sonderpfade gegen axes</summary>

Fehler für Full, Inferenzzeiten aus den Archiven. Parallelbetrieb und unterschiedliche Messzeitpunkte können die Zeiten verzerren. Fourier verwendet nur STEM (120 Standard-, 570 Full-Fälle).

| Verfahren | Fälle | NRMSE | CRPS | Standard (s) | Full (s) |
| --- | ---: | ---: | ---: | ---: | ---: |
| axes | 3.660 | 0,066813 | 0,043166 | 2,51 | 12,23 |
| Harmonisch | 3.660 | 0,060021 | 0,037980 | 21,07 | 102,79 |
| Wavelet | 3.660 | 0,059252 | 0,037683 | 112,90 | 621,69 |
| NLM | 3.660 | 0,064021 | 0,041456 | 80,92 | 413,98 |
| Strongweight | 3.660 | 0,056302 | 0,036240 | 719,66 | 3.439,68 |
| Fourier | 570 | 0,088119 | 0,056677 | 5,31 | 23,68 |

Gepaarte NRMSE / CRPS je Pfad. [NLM](nlm.md) unterscheidet vollständige, teilweise und fehlende Stützung auf H. [Wavelet](wavelet.md#abbruch-und-rückfälle) beendet regulär nach Iterationslimit oder Toleranz. [Fourier](fourier.md) nutzt bei kollinearen oder schwachen Peaks Glättung. [Strongweight](strongweight_tables.md#pfade-im-full-lauf) hat ein oder mehrere Mitglieder mit positivem Gewicht. Gleiche Mittelwerte können durch unterschiedliche Kalibrierung andere CRPS-Werte ergeben.

| Verfahren | Pfad | Fälle | NRMSE / CRPS | axes |
| --- | --- | ---: | ---: | ---: |
| axes | interpolation | 3.050 | 0,052334 / 0,034753 | 0,052334 / 0,034753 |
| axes | median | 610 | 0,139209 / 0,085230 | 0,139209 / 0,085230 |
| Harmonisch | solved | 3.660 | 0,060021 / 0,037980 | 0,066813 / 0,043166 |
| Wavelet | limit | 3.654 | 0,059281 / 0,037734 | 0,066807 / 0,043158 |
| Wavelet | tolerance | 6 | 0,111696 / 0,057879 | 0,160861 / 0,102367 |
| NLM | fallback | 14 | 0,164712 / 0,108268 | 0,164712 / 0,107408 |
| NLM | mixed | 2.048 | 0,065630 / 0,041493 | 0,068273 / 0,043177 |
| NLM | supported | 1.598 | 0,043959 / 0,030956 | 0,047692 / 0,032535 |
| Strongweight | mixture | 3.219 | 0,056155 / 0,036130 | 0,065620 / 0,042177 |
| Strongweight | single | 441 | 0,044687 / 0,031800 | 0,058759 / 0,041623 |
| Fourier | collinear | 36 | 0,051097 / 0,036599 | 0,071436 / 0,053698 |
| Fourier | lattice | 339 | 0,108475 / 0,066465 | 0,126242 / 0,077751 |
| Fourier | weak_peaks | 195 | 0,070951 / 0,051848 | 0,096477 / 0,076836 |

</details>

### Lokal reproduzieren

Die [Offline-Umgebung](OFFLINE.md) mit [requirements-eval.txt](../requirements-eval.txt) genügt. `DATA` enthält die Challenge-Daten, `OUT` ist ein eigener Ausgabeordner. `BANK` ist die [Ablage aus #61](strongweight_oof.md) mit Quellverweisen und Strongweight-Lauf. `WAVE` enthält den Full-Lauf aus #15. `FINALISTS` enthält `comparison-strongweight/{summary,cases}.json` und die zugehörige `calibration-*.json` aus [#32](finalists.md). Alle Eingaben werden nur gelesen.

```bash
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m trustfill prepare --source "$DATA" --root "$OUT"
python -m pytest -q tests/test_structure.py
args=(--source "$DATA" --root "$OUT" --store "$BANK" --wavelet "$WAVE")
python -m research.structure "${args[@]}"
python -m research.structure_report "${args[@]}" --finalists "$FINALISTS"
```

Der [Messdurchgang](../research/structure.py) erfordert ein neues `OUT/structure` und prüft 18.870 Archivvorhersagen (196,11 s, 501 MiB RSS). Auf vorhandenen Fallwerten genügt der letzte Aufruf mit den gesetzten Variablen. Er prüft die ursprünglichen Quellen und die eingefrorene Kalibrierung, ergänzt `posthoc` in `summary.json` und erstellt [fünf lokale Abbildungen](../research/structure_figures.py). Keine neue Inferenz, Parameterwahl oder Serverwertung. Abbildungen, Detailwerte und der englische Textvorschlag bleiben lokal.

<details>
<summary>Archivkennungen und Prüfsummen</summary>

| Verfahren | Archiv | Erzeugender Commit |
| --- | --- | --- |
| axes, NLM | `full-93368b7091a348a9` | `3e68612` |
| Harmonisch | `full-b39ae599e4d11d88` | `f0fd88e` |
| Wavelet | `full-4a27ab215751148f` | `f3a9ec4` |
| Strongweight | `full-58d8efdf085e8c1f` | `9d70708` |
| Fourier | `full-fc8c684e685625f9` | `d1f23d4` |

v3 `a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615`, Seed 152026. Fall-IDs sortiert mit je einem abschließenden Zeilenumbruch.

| Auswahl | Fälle | SHA-256 |
| --- | ---: | --- |
| Quick | 30 | `0ca354ffdd83ba5145fc040dfb8d48bdf216834ea19b6cb6ded49cf6ec602261` |
| Standard | 720 | `dc6e5098b5c0c4c7c49ae03f8f6a31af147a282cbaf52049b0a4679fa46808bf` |
| Full | 3.660 | `2cfd5b3a51930dcbab93ed0fc7c5111ddf8386996f7f9aa517d486805471dc9f` |

SHA-256 der eingefrorenen Kalibrierdatei aus #32 ist `60c4f4577fd2c0d5d048c1f191827fabf757670fe92854be8eb0717c86f47c5f`. Die NRMSE, der CRPS und die Abdeckung mit `distance` stimmen auf H für alle 130 Fälle mit den archivierten Werten überein.

</details>
