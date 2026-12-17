# Regionweight · Helfen Regionen, und wie viel?

**Ja. Der Gewinn ist klein.** Auf 3.660 lokalen Fällen senken drei weiche Tiefenstufen je Bild die NRMSE gegenüber einem Bildgewicht für dieselben fünf Kandidaten von 0,055868 auf 0,055662. Das sind **0,000206 oder 0,37 %**. Ohne STEM beträgt der Vorteil **0,000237 oder 0,49 %**. Alle fünf Folds zeigen in dieselbe Richtung. Rund 59 % der NRMSE-Verbesserung durch Regionen stammen von Lakes.

**Der größere Teil des Vorsprungs gegenüber strongweight entsteht schon mit einem Bildgewicht.** Vom Unterschied von 0,000640 NRMSE entfallen 32,2 % auf Regionen. Die übrigen 67,8 % entstehen beim Wechsel des Kandidatensatzes. Die [Auswahl auf Train](regionweight_tables.md#auswahl-auf-train) bevorzugt in allen fünf Folds die Selbstprüfung im jeweiligen Bild. Im inneren Vergleich erhöht ein zusätzlich gelernter Anker den Fehler insgesamt, vor allem bei STEM-Scanabbrüchen.

**Vorschlag für die Teamentscheidung.** Regionweight mit `distance` erfüllt die [Regel aus #32](finalists.md#wer-gewinnt-nach-der-vorgeschlagenen-regel) und die zusätzliche Bedingung ohne STEM. Es erreicht **0,055662 NRMSE / 0,033260 CRPS** gegenüber 0,056302 / 0,033620 mit strongweight. Der Aufwand pro lokaler Testeingabe ist ungefähr doppelt so hoch. Die Ergebnisse sind explorativ. Die Probe blieb lokal.

[Issue #76](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/76) · [Vorab eingefrorene Wahl](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/76#issuecomment-7792041196) · [Alle Folds und Kontrollen](regionweight_tables.md#folds-bei-konstanter-streuung) · [Gruppenauslassungen](regionweight_tables.md#gruppenauslassungen) · [Rückfälle gegen axes](regionweight_tables.md#rückfälle-und-sonderpfade-gegen-axes) · [Reproduktion](#reproduktion)

Die fehlende Fläche B setzt sich aus der ursprünglichen Lücke M und der künstlichen Testlücke H zusammen. Eine Region umfasst Pixel ähnlicher Tiefe in B. Für jedes Bild verdeckt `regionweight` zweimal weitere sichtbare Messungen, füllt diese Prüflücken mit allen fünf Verfahren und lernt aus den Fehlern vor Ort. **Selbst L3** kombiniert die Vorschläge nah am Rand, in mittlerer Tiefe und tief in der Lücke unterschiedlich. Die Übergänge sind weich. **Selbst L1** verwendet dieselben Vorschläge, Prüfmasken und dieselbe Regularisierung mit einem Gewichtsvektor für das Bild. **Gelernt L3** verwendet nur auf Train bestimmte Gewichte, die alle Bilder einer Zelle teilen. Eine Zelle entspricht einem Datensatz und einer Maskenart.

## H1 und H3 · gleiche Fälle und konstante Streuung

Alle Zahlenpaare sind **NRMSE / CRPS**. Kleinere Werte sind besser. Die erste Tabelle mittelt über Wiederholungen je Bild, dann Bilder je Zelle, dann die Zellen gleich. Full fasst die Fälle der fünf Rotationen vor dem Mitteln zusammen. Alle Verfahren im direkten Vergleich verwenden dieselben Fälle und die Kalibrierart `constant`.

| Fold | n | Selbst L3 | Selbst L1 | Gelernt L3 | strongweight | axes |
|---|---:|---:|---:|---:|---:|---:|
| Full | 3.660 | 0,055662 / 0,035939 | 0,055868 / 0,036074 | 0,056808 / 0,036798 | 0,056302 / 0,036240 | 0,066813 / 0,043166 |
| 0 | 720 | 0,055906 / 0,036656 | 0,056111 / 0,036771 | 0,058549 / 0,038508 | 0,056679 / 0,037009 | 0,071539 / 0,047561 |
| 1 | 720 | 0,056728 / 0,036055 | 0,056864 / 0,036168 | 0,057557 / 0,036428 | 0,057136 / 0,036305 | 0,066604 / 0,041742 |
| 2 | 720 | 0,053353 / 0,034937 | 0,053631 / 0,035128 | 0,053701 / 0,035122 | 0,054160 / 0,035272 | 0,062139 / 0,040065 |
| 3 | 720 | 0,060079 / 0,038008 | 0,060357 / 0,038175 | 0,061350 / 0,038605 | 0,060712 / 0,038317 | 0,072279 / 0,045182 |
| 4 | 780 | 0,053484 / 0,034736 | 0,053643 / 0,034845 | 0,054014 / 0,035888 | 0,054072 / 0,035007 | 0,062456 / 0,041630 |

**H1 · Regionen gegen Bildgewicht.** Die NRMSE-Differenz L3 minus L1 reicht beim Weglassen je einer Herkunftsgruppe von −0,000218 bis −0,000187. Ohne STEM sind es −0,000246 bis −0,000214. Beide Spannen sind schmaler als der jeweilige Vorteil. Der CRPS sinkt um 0,000135 und ohne STEM um 0,000155. Die NRMSE sinkt bei allen sechs Maskenarten im Mittel, am deutlichsten bei Lakes (−0,000731) und Scanlinien (−0,000269). Bei isolierten Einzelpixeln bleiben −0,000016.

**H3 · Regionen gegen strongweight.** Bei allen 94 Gruppenauslassungen bleibt die NRMSE von L3 kleiner. Der NRMSE-Vorteil von 0,000640 ist größer als die Spannweite von 0,000061. Auf 3.090 Fällen ohne STEM erreicht L3 0,048568 / 0,031734 gegenüber 0,049331 / 0,032091. Der NRMSE-Vorteil bleibt bei allen 75 Auslassungen zwischen 0,000731 und 0,000808. Auch in Fold 0 und 1 zusammen ohne STEM beträgt er 0,000723. Der Vorsprung hält ebenso gegenüber harmonic, wavelet, fixedweight und finalmix B. Die [vollständige Übersicht](regionweight_tables.md#verfahren-und-teilmengen) enthält pixel, alle Einzelverfahren und die Glättungskontrolle patch_smooth.

**Herkunft des Gewinns.** Die Tabelle zeigt positive Fehlerreduktionen. Zuerst wird bei unveränderter Bildregel von den Mitgliedern aus #61 auf die fünf aus #76 gewechselt. Danach kommen die Regionen hinzu. In allen 3.660 Fällen reichen die Prüfstellen für L1 aus. Die Aufteilung gilt für diese Reihenfolge. Sie trennt den Nutzen der Regionen von der gemeinsamen Änderung der Mitglieder, erlaubt aber keine Zuschreibung an einzelne Verfahren.

| Fälle | Fehler | strongweight → L1 | L1 → L3 | Gesamt | Anteil Regionen |
|---|---|---:|---:|---:|---:|
| Alle | NRMSE | +0,0004337 | +0,0002059 | +0,0006396 | 32,2 % |
| Alle | CRPS | +0,0001661 | +0,0001347 | +0,0003008 | 44,8 % |
| Ohne STEM | NRMSE | +0,0005266 | +0,0002370 | +0,0007636 | 31,0 % |
| Ohne STEM | CRPS | +0,0002018 | +0,0001553 | +0,0003572 | 43,5 % |
| Ohne Cutoff | NRMSE | +0,0004747 | +0,0002221 | +0,0006967 | 31,9 % |
| Ohne Cutoff | CRPS | +0,0001731 | +0,0001435 | +0,0003166 | 45,3 % |
| STEM-Cutoff | NRMSE | +0,0000511 | +0,0001210 | +0,0001721 | 70,3 % |
| STEM-Cutoff | CRPS | +0,0000222 | +0,0001513 | +0,0001734 | 87,2 % |

**STEM-Cutoff bleibt eine Schwäche.** Für die 95 Fälle lautet die NRMSE von L3 0,145382. Gegen L1 reicht die Differenz von −0,000542 bis +0,000256, gegen strongweight von −0,000622 bis +0,000075. Für beide Vergleiche gilt **kein belastbarer Unterschied**. Die Prozentanteile dieser Zeilen sind wegen des kleinen Gesamtunterschieds instabil. Wavelet alleine erreicht hier 0,144393. Auf den 40 STEM-Scanabbrüchen von Fold 0 und 1 zusammen liegt L3 hinter L1 und strongweight. Eine Sonderregel wurde nicht eingeführt.

## H2 · Hilft der gelernte Anker?

**Im Mittel aller Kanäle verschlechtert der gelernte Anker das Ergebnis.** Wir vergleichen **beides L3 minus selbst L3** auf zurückgehaltenen inneren Train-Fällen mit gleichen Prüfmasken und λ = 0,02. Bei STEM-Cutoff steigt die NRMSE um 0,005910. Ohne STEM ist der Effekt klein und in der Gegenrichtung. Bei knapper Stützung bleibt auch dort kein NRMSE-Vorteil.

| Innere Fälle | n | Zellen | Δ NRMSE | Δ CRPS |
|---|---:|---:|---:|---:|
| Alle | 3.660 | 30 | +0,000191 | +0,000244 |
| Ohne STEM | 3.090 | 24 | −0,000031 | −0,000038 |
| Ohne Cutoff | 3.050 | 25 | +0,000008 | +0,000113 |
| Cutoff | 610 | 5 | +0,001104 | +0,000903 |
| Cutoff ohne STEM | 515 | 4 | −0,000098 | −0,000095 |
| STEM-Cutoff | 95 | 1 | +0,005910 | +0,004895 |
| Knapp | 1.383 | 17 | +0,000024 | +0,000097 |
| Knapp ohne STEM | 1.166 | 14 | +0,000006 | −0,000023 |
| Mindestens 64 | 2.277 | 25 | +0,000227 | +0,000271 |
| Mindestens 64 ohne STEM | 1.924 | 20 | −0,000032 | −0,000039 |

Knapp heißt, dass mindestens eine auf B belegte Region weniger als 64 wirksame Prüfpixel hat. Die Bedingung für ungeprüfte Tiefe wird getrennt gezählt. Die Zellmengen unterscheiden sich, deshalb sind die beiden Stützungsgruppen kein direkter Vergleich untereinander.

Für den inneren CRPS schätzen wir die konstante Streuung auf den beiden Fit-Folds. Dazu lernen wir den Anker jeweils auf dem einen und messen den Fehler auf dem anderen. Die Kandidatenliste folgt der inneren Wahl auf den beiden Fit-Folds zusammen. Der dritte Fold bleibt dem Vergleich vorbehalten. Jeder Fall kommt in drei äußeren Trainingsmengen vor. Seine drei inneren Messungen werden vor der Aggregation gemittelt. Die [Spannweiten je Fold](regionweight_tables.md#h2--beides-l3-minus-selbst-l3) beziehen sich nur auf diese Diagnose.

## Sind die Gewichte wirklich bildabhängig?

Für den Vergleich zwischen Bildern halten wir Datensatz, Maskenart, Außenfold und Region fest. Jede dieser Schichten benötigt mindestens zwei Bilder. Wir mitteln erst die Wiederholungen eines Bildes und berechnen dann je Mitglied die Standardabweichung über Bilder. Die fünf Mitglieder werden gleich gemittelt, danach die verfügbaren Schichten je Zelle und die Zellen. Innerhalb eines Bildes gewichten wir die Standardabweichung der drei Regionsvektoren mit ihrer jeweiligen Fläche auf B. Es gelten jeweils Populations-Standardabweichungen in **Prozentpunkten**.

| Maske | Fälle | Schichten | Zellen | Zwischen Bildern | Im Bild |
|---|---:|---:|---:|---:|---:|
| Alle | 3.660 | 440 | 30 | 7,94 | 2,96 |
| Einzelpixel | 610 | 70 | 5 | 5,35 | 0,51 |
| Zufallslinien | 610 | 70 | 5 | 6,75 | 0,92 |
| Scanlinien | 610 | 75 | 5 | 9,77 | 2,94 |
| Blobs | 610 | 75 | 5 | 6,93 | 1,88 |
| Lakes | 610 | 75 | 5 | 9,28 | 6,31 |
| Cutoff | 610 | 75 | 5 | 9,59 | 5,23 |

Zwischen Bildern derselben Zelle und desselben Fits streuen die Gewichte im Mittel um **7,94 Prozentpunkte**, zwischen Regionen eines Bildes um **2,96**. Im ersten Wert wirken Bildgewicht und örtliche Anpassung zusammen. Die rein gelernte Kontrolle ist in jeder solchen Schicht konstant. Lokal liegt je Datensatz eine Gewichtskarte auf der ersten Lakes-Maske aus Fold 0 mit Replikat 0. Die Bilder und Karten werden nicht veröffentlicht.

### Wann bleibt es beim Anker?

Für die gewählte Variante ist der Anker das im selben Bild geschätzte L1-Gewicht. „Belegt“ zählt die Regionen mit positiver Fläche auf B. „<64“ zählt zu wenige wirksame Prüfstellen, „Tiefer“ ein Zentrum jenseits der tiefsten Prüfstelle. „Beides“ ist die Schnittmenge. Jede betroffene Region zählt nur einmal für den Anteil. B-Masse gewichtet stattdessen mit der Summe der weichen Zugehörigkeiten über die fehlende Fläche. „Ganzes Bild“ zählt Fälle, in denen alle belegten Regionen beim Anker bleiben.

| Maske | Belegt | Leer | <64 | Tiefer | Beides | Nur Anker | Anteil | B-Masse | Ganzes Bild |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Alle | 10.497 | 483 | 1.383 | 3.080 | 1.383 | 3.080 | 29,3 % | 16,2 % | 0 |
| Einzelpixel | 1.601 | 229 | 381 | 882 | 381 | 882 | 55,1 % | 11,9 % | 0 |
| Zufallslinien | 1.618 | 212 | 390 | 879 | 390 | 879 | 54,3 % | 21,1 % | 0 |
| Scanlinien | 1.788 | 42 | 2 | 407 | 2 | 407 | 22,8 % | 6,9 % | 0 |
| Blobs | 1.830 | 0 | 610 | 610 | 610 | 610 | 33,3 % | 18,9 % | 0 |
| Lakes | 1.830 | 0 | 0 | 26 | 0 | 26 | 1,4 % | 0,8 % | 0 |
| Cutoff | 1.830 | 0 | 0 | 276 | 0 | 276 | 15,1 % | 36,9 % | 0 |

**Wo der Anker überwiegt.** Bei Einzelpixeln (55,1 %) und Zufallslinien (54,3 %) übernimmt die Mehrheit der belegten Regionen das Bildgewicht. Die überwiegend schmalen Lücken geben diesen Regionen zusammen aber nur 11,9 % bzw. 21,1 % der Fläche. Bei Cutoff ist es umgekehrt. 15,1 % der Regionen fallen zurück und tragen 36,9 % der Fläche. In 1.181 Fällen haben alle belegten Regionen eigene Prüfgewichte. In 2.479 Fällen fällt ein Teil der Regionen auf das Bildgewicht zurück. Kein Fall benötigt den Anker für alle belegten Regionen. In 448 Fällen trägt nur ein einziges Mitglied zum Mittelwert bei.

Insgesamt haben 1.383 von 10.497 belegten Regionen zu wenige Prüfstellen (13,2 %). Alle diese Zentren sind zugleich tiefer als jede Prüfstelle. Bei weiteren 1.697 Regionen reicht die Prüfmenge aus, das Zentrum ist aber zu tief. Es gab weder eine Nullmatrix mit eigenem Rückfall noch einen Ausfall eines Mitglieds. Die [Pfade im Einzelnen](regionweight_tables.md#rückfälle-und-sonderpfade-gegen-axes) enthalten auch die eingebauten Rückfälle der Mitglieder, die gelernte Kontrolle und die Kalibrierung.

## Gibt es Sprünge an den Übergängen?

Weiche Gewichte vermeiden einen harten Wechsel. Sie können einen gemessenen Übergang trotzdem verschlechtern. Über 1.928.055 horizontale und vertikale H–H-Nachbarschaften mit wechselnder stärkster Region steigt der mittlere absolute Sprung von 0,011466 bei L1 auf 0,011747 bei L3. Gemessen sind 0,036129. Die absolute Abweichung vom tatsächlichen vorzeichenbehafteten Sprung steigt leicht von 0,034192 auf 0,034279. Der isolierte Beitrag der Gewichtsänderung beträgt im Mittel 0,000584 der Bildspannweite.

Bei Cutoff steigt der Sprungfehler an den Grenzkanten deutlicher (0,041928 auf 0,042498). In der tiefsten Stufe der Scanabbrüche steigt auch die NRMSE leicht von 0,129039 auf 0,129146. Bei Lakes sinkt der Grenzfehler dagegen von 0,033962 auf 0,033891. [Fehler je Region, Kanten und Messdefinition](regionweight_tables.md#fehler-nach-tiefe-und-grenzübergänge)

## Kalibrierung nach #32

Innerhalb von Calibration wird reihum eine Herkunftsgruppe ausgelassen. Das Kriterium ist der CRPS über die gestützten Zellen. KPFM hat je Fold nur ein Paar. Damit verbleiben innen 24 und außen 30 Zellen. Innerhalb von 0,1 % gewinnt die erste zulässige Stufe in der Reihenfolge constant, mask, distance. Alle Varianten behalten dieselben Mittelwerte. Alle 15 Entscheidungen für die drei Varianten von #76 ergeben `distance`. Für strongweight gilt die vorhandene Entscheidung aus [#32](finalists.md#streuung-und-endmodell).

| Modell | Wahl 0–4 | Constant | Mask | Distance | Gewählt | 90 % abgedeckt | Gewählt ohne STEM |
|---|---|---:|---:|---:|---:|---:|---:|
| Selbst L3 | distance ×5 | 0,035939 | 0,033661 | 0,033260 | 0,033260 | 88,54 % | 0,028466 |
| Selbst L1 | distance ×5 | 0,036074 | 0,033791 | 0,033409 | 0,033409 | 88,55 % | 0,028636 |
| Gelernt L3 | distance ×5 | 0,036798 | 0,034468 | 0,034051 | 0,034051 | 88,51 % | 0,028720 |
| strongweight | distance ×5 | 0,036240 | 0,033999 | 0,033620 | 0,033620 | 88,53 % | 0,028894 |

[Kalibrierung je Fold, Teilmengen und gepaarte Unterschiede](regionweight_tables.md#kalibrierung-nach-der-eingefrorenen-regel)

## Lokale Probe als Finalist

**Die Einsatzbedingungen sind erfüllt.** Bei NRMSE übertrifft der Vorsprung die jeweilige Spannweite gegenüber harmonic (0,004359 zu 0,000233), wavelet (0,003590 zu 0,000186), fixedweight (0,001879 zu 0,000216) und strongweight (0,000640 zu 0,000061). Die freie Train-Auswahl bevorzugt in keinem Fold eine einfachere Variante. Ohne STEM bleibt der Vorteil gegenüber strongweight bei jeder Gruppenauslassung erhalten.

Der [separate Eintrag](../configs/regionweight-finalist.json) bindet alle sechs vorab fixierten Checkpoints. Die [lokale Probe](../research/regionweight_finalist.py) verwendet die Prüfungen und den Paketaufbau aus #32. Bei **selbst L3** werden die gelernten Anker beim Vorhersagen nie verwendet. Alle fünf äußeren Modelle haben dieselbe Bildregel, dieselben Mitglieder und dieselbe Ridge. Deshalb kann der Adapter von Fold 0 mit dem gemeinsamen Rezept auf die Originale angewendet werden. Für die Streuung wird die bereits berechnete gemeinsame `distance`-Kalibrierung aller fünf Calibration-Folds verwendet. Sie hat keine eigene unabhängige Wertung.

Auf **122 Originalen** mit 1.655.409 fehlenden Pixeln war H leer. Der Adapter berechnete beide Prüfmasken jedes Mal neu und brauchte keine Ablage früherer Vorhersagen. Es gab keine Ausfälle. Die Inferenz dauerte 178,60 s bzw. **1,46 s pro Bild**. Mit Paketaufbau und Kanalprüfungen waren es 181,17 s. Geprüft wurden Form, Float32, Messwerte, positive Streuung in der Lücke, Nullstreuung außerhalb, Skalierung, Reihenfolge und Prüfsummen aller zehn Dateien. Der lokale Leser aus #36 bestätigte die fünf Kanäle bei gesperrtem Netzwerk. Paketkennung `9fac3fa0efba3733…`. Keine Änderung des bestehenden Katalogs oder anderer Pakete. Keine Verbindung zum Wertungsserver.

## Was diese Zahlen aussagen

- **Auswahlverzerrung.** Neun frühere Versuche mit Kombinationen waren bekannt, darunter Gleichgewichtung #38, Selbstprüfung #34, Lookup #37, Selektor #35, feste Gewichte #39, Pixelgewichte #40, Kaskade #62, strongweight #61 und finalmix #69. Allein #61 verglich 48 Einstellungen und #39 prüfte 24. #76 plante zwölf und prüfte nach dem Orakel acht je Fold. Die äußeren Ergebnisse der Bausteine und vieler Mischungen, auch auf Fold 0 und 1, waren bekannt. Diese Vorinformation beeinflusste die Fragestellung und den Kandidatensatz. Weder diese Versuche noch die Rotation ergeben unabhängige Wiederholungen.
- **Rollen.** Validation k, Calibration (k + 1) mod 5, die drei übrigen Folds für Train. Train allein bestimmt Kandidaten, Regel und gelernte Anker. Im Einsatz bestimmen die Prüfstellen des jeweiligen Bilds die örtlichen Gewichte. Nur auf Calibration wird die Streuung für den äußeren Vergleich geschätzt. Die innere H2-Diagnose wählt nichts aus. Die äußeren Werte dienen ausschließlich dem Vergleich. Die Folds 2–4 enthalten Bilder der ursprünglichen Parameterwahl mehrerer Einzelverfahren und des S2-Orakels. Sie sind beschreibend. Fold 0 entspricht Standard und ist für STEM untypisch.
- **Herkunft.** 122 Bilder und 94 operative Gruppen für Full. Die 19 STEM-Kacheln stammen aus nur zwei Frames, ohne bekannte Einzelzuordnung. Eine ausgelassene Kachel entspricht keinem ausgelassenen Frame. Weitere Abhängigkeiten zwischen AFM- und PFM-Aufnahmen sind möglich. Die Spannweiten zeigen die Empfindlichkeit gegenüber den bekannten Gruppen. Die Modelle werden beim Weglassen nicht neu gelernt. Die Werte sind explorativ.
- **Übertragung.** Auf den zusätzlichen Lücken H normiert der Auswerter mit der Bildspannweite vor H. Bei der Vorhersage stehen nur die nach der Maskierung sichtbaren Werte zur Verfügung. Die unbekannten Messwerte der echten Lücken M fehlen auch für die Bewertung. Ein Bildgewicht oder ein gelernter Anker liefert dort keine Garantie für die Fortsetzung einer Struktur.

## Warum drei Regionen?

[Vorabfestlegung](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/76#issuecomment-7791414795) · [Präzisierung zur Bildabhängigkeit](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/76#issuecomment-7791430557) · [Anker und Stützung](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/76#issuecomment-7791499237) · [Orakelentscheidung](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/76#issuecomment-7791548738) · [Diagnosen](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/76#issuecomment-7791686465)

Die [Bildmischung #61](strongweight.md) bewertet die Mitglieder an zwei weiteren Auslassungen desselben Bildes. Doch die Rangfolge kann sich mit der Tiefe der Lücke ändern. In [#40](pixel.md) lag der Vorteil örtlicher Gewichte gegenüber ihrem Bildmittel in Fold 1 bei 0,000318 NRMSE. Darum prüfen wir hier wenige Regionen mit denselben starken Vorschlägen in jeder Region.

**Gleichheitstest.** Mit den drei Mitgliedern aus #61 und zusätzlich Fourier auf STEM liefert der L1-Pfad auf je einem Train-0-Fall in jeder der 30 Zellen bitgleiche Float32-Bilder wie #61. Die eigentliche L1-Kontrolle in #76 verwendet danach den erweiterten Satz von fünf Kandidaten des zugehörigen Hauptverfahrens.

**Zielwert-Orakel.** Nur auf den 2.220 Fällen von Train 0 darf eine Diagnose die Zielwerte auf H bei der Gewichtswahl sehen. Pro Fall minimiert [SLSQP](https://docs.scipy.org/doc/scipy/reference/optimize.minimize-slsqp.html) den Fehler der gesamten weichen Mischung ohne Strafe, mit je einer Simplexbedingung pro Region. Auch die Kreuzterme zwischen Regionen gehen ein. Diese Werte zeigen den Spielraum bei idealer Wahl der Gewichte. Sie sind weder Prognosen noch eine Schranke für den Unterschied zweier unvollkommener Schätzer.

| Train-0-Orakel | NRMSE | Reduktion gegenüber L1 |
|---|---:|---:|
| L1, ein Bildgewicht | 0,05423035 | – |
| L3, drei Tiefen | 0,05389286 | 0,6223 % |
| L6, Tiefe und Struktur | 0,05382003 | 0,7566 % |

L6 unterteilt jede Tiefe mit dem Strukturanteil s/(s + Median). Die Streuung der fünf Kandidaten wird durch die sichtbare Spannweite geteilt und mit einem [Gaußfilter](https://docs.scipy.org/doc/scipy/reference/generated/scipy.ndimage.gaussian_filter.html) von 1 px Standardabweichung geglättet. Der Median stammt je Datensatz aus den Lücken B auf Train 0. Bei zwei Nullen bleibt der Strukturanteil null. Der relative Vorteil des L6-Orakels gegenüber L1 lag unter der vorab gesetzten Grenze von 1 %. Damit endet L6 nach diesem Test. Der einzige weiterverwendete Aufbau mit Regionen ist L3.

## Wie die Gewichte entstehen

**Mitglieder.** Die fünf Vorschläge sind harmonic, nlm, wavelet mit harmonischem Start, patch und der im jeweiligen Fit bessere Löser aus biharmonic und gmrf_aniso. Auf STEM ersetzt fourier den Patch-Vorschlag. Je Datensatz gewinnt die kleinere mittlere NRMSE der sechs Maskenarten. In allen [18 inneren Fits und sechs abschließenden Fits](regionweight_tables.md#auswahl-auf-train) setzt sich gmrf_aniso durch.

Die statistischen Abhängigkeiten sind groß. Auf Train 0 betrug die mittlere Fehlerkorrelation von harmonic und wavelet in [#69](finalmix.md#wie-stark-schwanken-die-gewichte) 0,977. Ein hoher Gewichtsanteil eines Mitglieds belegt daher keinen isolierten Nutzen.

**Geometrie.** Für alle fehlenden Pixel gilt der [euklidische Abstand](https://docs.scipy.org/doc/scipy/reference/generated/scipy.ndimage.distance_transform_edt.html) zur nächsten Messung. Bei Cutoff zählt stattdessen die Zeilentiefe hinter der letzten Zeile mit sichtbarer Messung, davor null. In log(1 + d) wird zwischen den Zentren 1, 4 und 12 px bzw. 4, 16 und 48 Zeilen linear interpoliert. Außerhalb bleibt das nächste Zentrum allein. Die Zentren blieben nach der Häufigkeitsprüfung auf Train 0 unverändert.

| Weiche Masse auf H, Train 0 | Nah | Mitte | Tief |
|---|---:|---:|---:|
| Einzelpixel | 99,5 % | 0,5 % | <0,1 % |
| Zufallslinien | 90,2 % | 9,8 % | <0,1 % |
| Scanlinien | 82,3 % | 17,0 % | 0,6 % |
| Blobs | 64,2 % | 34,9 % | 0,8 % |
| Lakes | 25,5 % | 46,2 % | 28,3 % |
| Cutoff | 11,1 % | 26,0 % | 62,9 % |

Die [Vorhersage](../examples/regionweight.py) an einem fehlenden Pixel p ist
$\hat y(p)=\sum_r \pi_r(p)\sum_j w_{rj}m_j(p)$.
Die Zugehörigkeiten π und jede Zeile w sind nichtnegativ und summieren sich jeweils zu eins. Die Mischung bleibt zwischen den Vorschlägen. Die Gewichte gehen stetig ineinander über. Auch stetige Gewichte können den Unterschied zwischen Nachbarpixeln verändern. Die sichtbaren Messwerte bleiben erhalten. Es gibt keine Nachbearbeitung.

**Selbstprüfung.** Zwei [Prüfmasken aus #34](../examples/selfweight.py) entfernen je eine weitere Teilmenge I aus den noch sichtbaren Pixeln. Alle Kandidaten und Abstände werden auf B ∪ I neu berechnet. Erst danach wird auf I gegen die vorher sichtbaren Messwerte verglichen. E enthält die Fehler der Mitglieder, geteilt durch die nach dem Entfernen von I sichtbare Spannweite, bei konstanter Eingabe durch eins. Pro Region verwenden wir den Mittelwert der Matrizen $E\,\mathrm{diag}(\pi_r)\,E^T/\sum\pi_r$ über die unterstützten Prüfmasken. Bei L1 ist π überall eins. Für diese mittlere Matrix G minimiert der Solver aus #61 den Ausdruck

$$
w^T G w / \mathrm{mean}(\mathrm{diag}(G)) + \lambda \lVert w-a\rVert^2
$$

auf dem Simplex. Dadurch hängt die Strafe nicht von der Pixelzahl ab. Für **selbst** ist a das Bildgewicht aus L1, dort die Gleichverteilung. Für **beides** ist a der gelernte Anker der Region, bei L1 der Zellenanker. Liegt das Zentrum tiefer als jede Prüfstelle, beträgt die summierte Prüfstärke weniger als 64 oder sind alle Fehler null, bleibt der Anker erhalten. Bei einem Ausfall wird nur das betroffene Mitglied für diese Eingabe entfernt. Die Anker werden neu normiert. Sind alle verbleibenden Anteile null, gilt die Gleichverteilung. Ein kompletter Ausfall ist ein Fehler.

**Gelernter Anker.** Der [Fit aus #39](../research/fixedweight_fit.py) minimiert die mittlere Fall-NRMSE relativ zur Gleichgewichtung, zuzüglich Ridge 0,01 zur Gleichverteilung. Zelle und Region erhalten zusätzlich 0,04 zum jeweiligen Elterngewicht. Die Schätzung je Kanal nutzt alle sechs Maskenarten. Die Zelle verwendet eine Maskenart, die Region deren mit π gewichtete Fehler auf H. Unter vier Herkunftsgruppen fällt die Region zur Zelle bzw. die Zelle zum Kanal zurück. Auf Train gibt es höchstens zwei STEM-Frames und drei KPFM-Paare. Für diese beiden Kanäle bleibt es beim gemeinsamen Kanalgewicht. Das Verfahren **gelernt** verwendet nur diese Gewichte. Es dient ausschließlich als Kontrolle und als Anker für **beides**.

**Trennung.** Die [innere Gruppenteilung](../research/selector_fit.py) hält innerhalb der drei Train-Partitionen reihum eine ganz zurück. Die jeweils anderen beiden bestimmen die Mitgliedschaft und die Anker. Die Auswertung der fertigen inneren Vorhersagen gewichtet Wiederholungen je Bild, Bilder je Kanal und Maskenart, dann die 30 Zellen gleich. Bei der Auswahl liegt die Toleranz 0,1 % relativ über dem jeweiligen Minimum. Weniger Regionen gehen vor, danach selbst vor gelernt vor beides, dann die kleinere Ridge. Nach dem Ausschluss von L6 sind nur drei bildabhängige Varianten für die Hauptwahl zugelassen. Das sind selbst L3 mit λ = 0,02 und beides L3 mit λ = 0,02 bzw. 0,2. Die freie Wahl zeigt zusätzlich die Entscheidung unter allen acht Varianten. Hätte sie in einem Fold L1 oder rein gelernte Gewichte bevorzugt, wäre die Einsatzempfehlung entfallen. Danach werden die Anker auf dem gesamten jeweiligen Train neu angepasst. Quick nutzt ein eigenes Training mit Replikat 0. Standard und Full-Fold 0 teilen dasselbe Modell.

## Laufzeit und Prüfnachweis

NRMSE / CRPS bei `constant`. Quick umfasst fünf Bilder und 30 Fälle. Standard enthält 24 Bilder und 720 Fälle. Alle 720 Fälle sind auch in Full enthalten. Die Spalte „Dauer“ enthält die verstrichene Zeit des gemeinsamen Laufs mit beiden Kontrollen und axes, einschließlich Kalibrierung, Auswertung und Bericht.

| Lauf | Fälle | Selbst L3 | axes | L3 s | Prüflücken s | L3 inkl. je Fall s | axes s | Dauer s |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| `quick-7ab36caa044f92d1` | 30 | 0,046113 / 0,031986 | 0,053956 / 0,035899 | 13,3 | 38,6 | 1,730 | 0,10 | 48,7 |
| `standard-e2105a52a0db2c2c` | 720 | 0,055906 / 0,036656 | 0,071539 / 0,047561 | 375,3 | 1000,6 | 1,911 | 2,77 | 761,0 |
| `full-2d5380123a07afb4` | 3.660 | 0,055662 / 0,035939 | 0,066813 / 0,043166 | 2309,9 | 5121,7 | 2,030 | 13,41 | 4561,1 |

Die Spalte „L3 s“ summiert die Inferenzzeiten des Runners auf Validation. Darin enthalten sind Lesen und Verifizieren der inneren Schätzungen, Gewichtsbestimmung und Neuberechnung aller fünf äußeren Mitglieder. „Prüflücken“ summiert separat die gemessene Kandidatenzeit der zwei zusätzlichen Prüfmasken. Die Addition ist eine Näherung für den Aufwand einer frischen Eingabe. Sie enthält das Laden des Zwischenspeichers, dessen Schreibzeit ist ausgenommen. Die Summen sind keine verstrichenen Laufzeiten. Der Runner übernimmt bei Treffern die ursprüngliche Inferenzzeit. Rechnerlast und Parallelität können alle Zeiten verzerren.

| Full | Inferenz s | Je Bild und Maske s |
|---|---:|---:|
| Selbst L3 | 7431,59 | 2,0305 |
| Selbst L1 | 7428,50 | 2,0296 |
| Gelernt L3 | 2214,08 | 0,6049 |
| strongweight | 3439,68 | 0,9398 |
| finalmix B | 1795,73 | 0,4906 |
| fixedweight | 1414,85 | 0,3866 |
| pixel | 1127,79 | 0,3081 |
| axes | 13,41 | 0,0037 |

Der Einzellauf auf 30 Train-Fällen dauerte für die neuen Prüflücken 33,1 s. Hochgerechnet waren das rund 4.036 s seriell und 0,845 GiB für die Ablage. Tatsächlich dauerten die fünf parallelen Teile zusammen 1.085 s einschließlich Index. Die Pilotfälle wurden wiederverwendet. Auf 3.660 Eingaben entstanden 7.320 neue Prüflücken mit 36.600 Kandidatenaufrufen. Der Zwischenspeicher belegt rund 0,98 GiB. Ein Prozess nutzte jeweils einen CPU-Thread, höchstens fünf rechneten gleichzeitig. Die Runner-Läufe nutzten vier Worker. Keine GPU.

### Prüfung

- Die [Tests des Adapters](../tests/test_regionweight.py), [der Auswahl](../tests/test_regionweight_fit.py), [der Diagnose](../tests/test_regionweight_diagnostics.py) und [der Einsatzregel](../tests/test_regionweight_finalist.py) decken unter anderem den Simplex, verdeckte Werte, Prüfmasken, Stetigkeit, den Stützungsgrenzfall, Trainingsgrenzen und die Sperre bei einer einfacheren Wahl ab. 517 Tests bestanden auf dem Issue-Branch. Im isolierten Integrationsstand mit main `cca87e0` bestanden 574. PyTorch war in der Prüfumgebung nicht installiert, daher wurde der optionale Testblock für #40 jeweils übersprungen. Die gespeicherten Ergebnisse aus #40 wurden fallweise geprüft.
- Ruff und die Formatprüfung waren für alle 17 eigenen Python-Dateien sauber. Die projektweite Ruff-Prüfung meldete fünf bestehende Befunde in `examples/biharmonic.py`, `examples/gmrf.py` und `tests/test_harmonic.py`. Diese Dateien blieben unverändert.
- Kein Fehler in den 14.640 Full-Zeilen. Die drei Vorhersagen aus #76 stimmen auf allen Fällen bitgleich mit der Nachrechnung aus den äußeren Kandidaten und den frischen Prüflücken überein. Die Gewichtsvektoren liegen an jedem fehlenden Pixel im Simplex. Auf allen 720 Standardfällen entsprechen Mittelwerte, Streuungen und Kennzahlen exakt dem Full-Fold 0. Die lokale PSNR-Obergrenze bleibt bei 100 dB. Alle fünf Gewichtskarten und die 39.833.987 H-Pixel wurden auf Vollständigkeit geprüft.
- Höchste beobachtete Summe der Prozess-RSS **2,60 GiB** bei der Kalibrierung und 2,13 GiB im Full-Lauf. Die Messung im Abstand von zwei Sekunden kann kurze Spitzen übersehen und gemeinsam genutzten Speicher mehrfach zählen. Die lokale Ablage einschließlich Umgebung, Prüflücken, Vorhersagen und Vorschau belegt rund 18,3 GiB. [Läufe, Commits und Fallprüfsummen](regionweight_tables.md#läufe-und-herkunft)

## Reproduktion

Die Basis ist `31f8a29` mit dem festen Stand `71aa209` aus #75 einschließlich GMRF `bab9298` aus #67. Die Vorhersagequellen blieben seit `1c71ee4` unverändert. Quick und Standard liefen auf diesem Commit, Full auf `10638fe`, die lokale Exportprobe auf `a609c4b`. Die folgenden Befehle setzen den Stand dieses PR voraus. Keine Änderung an Runner, API, Masken, Splits oder Rangfolge. Seed 152026, v3-Manifest `a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615`.

**Herkunft des Probenindex.** Die gespeicherte Kennung (`141e2422…`) weicht von der mit dem Stand `1b10a7f` berechneten Kennung (`791b12c4…`) ab. Für [#98](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/98#issuecomment-7800042605) wurden alle 36.600 Vorhersagefelder aus den sichtbaren Daten neu berechnet (3.660 Fälle × zwei Prüfmasken × fünf Mitglieder). Sie stimmten bytegleich mit dem Archiv überein. Das Abgabepaket berechnet die inneren Prognosen ohne Zwischenspeicher (`cached=False`).

Bash im Projektstamm. `PY` ist der Python-Interpreter einer eigenen [Offline-Umgebung](OFFLINE.md) mit [requirements-eval.txt](../requirements-eval.txt) und [regionweight-requirements.txt](../configs/regionweight-requirements.txt). Verwendet wurden Python 3.14.4, NumPy 2.5.5, SciPy 1.18.1, scikit-learn 1.10.0 und PyWavelets 1.10.0. `SOURCE` enthält die Challenge-Daten, `OUT` ist ein neuer lokaler Laufordner. Die übrigen Variablen zeigen auf vorhandene, nur gelesene Eingaben.

| Variable | Eingabe |
|---|---|
| `BANK` | [#69](finalmix.md#reproduktion), Ablage der äußeren Kandidaten mit #61 als Basis. Einschließlich `full-a1febea2fe4ce67e` und dessen `finalmix_report` |
| `STRONG` | [#61](strongweight.md), `full-58d8efdf085e8c1f` und `standard-b17925b40fdc9bf7` |
| `FIXED` | [#39](fixedweight.md), `full-089437ade7a93e20` |
| `PIXEL` | [#40](pixel.md), `full-173c6df36824a175` |
| `CHOICE` | [#32](finalists.md#lokal-reproduzieren), `calibration-be9c2998b33b9eda8b94d1037bc6b57716e17e193c5a542cc18a12b0a3e2ddc9.json` für strongweight |

Die [Datenprüfung](../research/regionweight_data.py) vergleicht den #61-Index und alle verwendeten Katalogeinträge von #69. CS ist ausgeschlossen. Sein Quellhash änderte sich seit dem damaligen Lauf. Die frühere Auswertung von finalmix B bleibt unverändert. Im Fit stammen die äußeren Vorhersagen und die NRMSE der Einzelverfahren ausschließlich von Train.

Die beiden inneren Prüfmasken brauchen eigene Vorhersagen. Dafür wurden die Vorhersagen der fünf auf Train 0 gewählten Kandidaten gespeichert. Alle inneren Fits und Refits prüfen die Löserwahl erneut auf den jeweils erlaubten Gruppen. Eine abweichende Wahl würde den Abgleich stoppen. Sie trat nie auf. Der [Zwischenspeicher](../examples/regionweight_probes.py) bindet die Vorhersagen an Kanal, Maskenart, Seed, Form, Typ, Maske und sichtbare Pixel. Eingabe und Prüfsumme werden bei jedem Zugriff geprüft. Er enthält die Schätzungen auf I, keine Zielwerte. Die deterministische Wiederverwendung ändert die pro Bild errechneten Gewichte nicht.

```bash
set -euo pipefail
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
export NUMEXPR_NUM_THREADS=1 BLIS_NUM_THREADS=1 CUDA_VISIBLE_DEVICES=""
args=(--root "$OUT" --source "$SOURCE")
fitargs=("${args[@]}" --bank "$BANK")
strong="$STRONG/full-58d8efdf085e8c1f"
"$PY" -m pytest -q
"$PY" -m trustfill prepare "${args[@]}"
manifest=$(cat "$OUT/dataset/manifest.sha256")
test "$manifest" = a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615
"$PY" -m research.regionweight_pilot "${args[@]}" --reference "$strong"
"$PY" -m research.regionweight_oracle "${fitargs[@]}"
"$PY" -m research.regionweight_probes pilot "${fitargs[@]}"
jobs=()
for i in 0 1 2 3 4; do
  "$PY" -m research.regionweight_probes generate "${fitargs[@]}" --shard "$i" --shards 5 &
  jobs+=("$!")
done
for job in "${jobs[@]}"; do wait "$job"; done
"$PY" -m research.regionweight_probes index "${fitargs[@]}" --shards 5
for k in 0 1 2 3 4; do
  "$PY" -m research.regionweight_fit "${fitargs[@]}" --fold "$k" --mode full
done
"$PY" -m research.regionweight_fit "${fitargs[@]}" --fold 0 --mode quick
"$PY" -m research.regionweight_check "${fitargs[@]}"
```

Der [Abgleich vor der Auswertung](../research/regionweight_check.py) prüft innere und äußere Train-Grenzen, Mitgliedschaft, Auswahl und Modellprüfsummen. Er vergleicht auf 30 Train-Fällen die Live-Mischung mit der aus der Ablage und schreibt die Laufkonfigurationen mit expliziten Quellen. Die sechs Modelle liegen unter `regionweight/{quick,full}/FOLD/model.pt` neben `training.json` und `inner.json`. [Festgelegte Wahl und SHA-256-Präfixe](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/76#issuecomment-7792041196) vor dem ersten äußeren Lauf vergleichen.

```bash
for mode in quick standard full; do
  "$PY" -m trustfill run "${args[@]}" --mode "$mode" --workers 4 --no-plots \
    --config "$OUT/regionweight/$mode.json" | tee "$OUT/$mode.log"
done
regionweight_run_path() {
  sed -n "s/ $manifest\$//p" "$OUT/$1.log"
}
full=$(regionweight_run_path full)
standard=$(regionweight_run_path standard)
for k in 0 1 2 3 4; do
  "$PY" -m research.regionweight_h2 "${fitargs[@]}" --fold "$k"
done
"$PY" -m research.regionweight_h2 "${fitargs[@]}"
for name in regionweight regionweight_l1 regionweight_learned; do
  "$PY" -m research.regionweight_report calibrate "${args[@]}" --full "$full" --method "$name"
done
common=("${fitargs[@]}" --full "$full" --standard "$standard" --strong "$strong")
for k in 0 1 2 3 4; do
  "$PY" -m research.regionweight_report check "${common[@]}" --fold "$k" \
    --strong-standard "$STRONG/standard-b17925b40fdc9bf7" --strong-choice "$CHOICE"
done
"$PY" -m research.regionweight_report combine "${common[@]}" --quick "$(regionweight_run_path quick)" \
  --finalmix "$BANK/full-a1febea2fe4ce67e" --fixed "$FIXED/full-089437ade7a93e20" \
  --pixel "$PIXEL/full-173c6df36824a175"
```

Die [H2-Diagnose](../research/regionweight_h2.py) schreibt `regionweight/h2.json`. Der [äußere Vergleich](../research/regionweight_report.py) schreibt `regionweight_report/comparison.json`, Einzelfälle, Kalibrierungsentscheidungen und fünf lokale Gewichtskarten in den Full-Lauf. Die Laufnamen können sich beim Nachrechnen ändern. Alle Vorhersagen einschließlich Standard, alle Modelle und Karten bleiben lokal. Für neue Bilddaten erzeugt `research.regionweight_fit.experiment(root, mode, cached=False)` die Konfiguration ohne Zwischenspeicher. Der Adapter berechnet dann beide Prüflücken direkt.

### Lokalen Export nachprüfen

Der folgende Schritt ist nur für die dokumentierte, erfolgreich geprüfte Variante vorgesehen. Er erzeugt einen neuen lokalen Ordner und überschreibt keine vorhandene Vorschau.

```bash
"$PY" -m research.regionweight_finalist "${args[@]}" --quick "$(regionweight_run_path quick)" \
  --standard "$standard" --full "$full"
```

Unter `regionweight/finalist/` stehen der Eintrag für das Finalisten-Werkzeug in `entry.json`, die Prüfungen von Quick und Standard in `native.json`, die Kalibrierungswahl in `calibration-*.json` und die Messung je Bild in `receipt.json`. Dessen Feld `preview` benennt den Ordner mit `proposal.json` und den geprüften Paketen. Die Kennung kann bei einer Reproduktion abweichen. Der Export prüft die Quellstände und die sechs Modellprüfsummen.
