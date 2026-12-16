# Reddy & Kalinin verstehen und fair übertreffen

[Start](Start.md) · [Versuchsplan](Versuchsplan.md) · [Kalibrierung](Unsicherheit.md) · 16.12.2026

**Unsere Referenz für Challenge 1.27** ist die Idee des sequenziellen Schätzers. Das Paper zeigt, wie man unzuverlässige Scanzeilen erkennt, ihren Einfluss reduziert und Lücken von beiden Seiten schließt. Bei uns liefert die Maske die Positionen der fehlenden Werte schon mit. Deshalb sollten wir zwei Gegner ernst nehmen, den Kalman-Filter mit Rückwärtsglättung und Total Variation (TV). Einen direkt vergleichbaren Challenge-Score liefert das Paper nicht.

**Quelle** · Surya Prakash Reddy und Sergei V. Kalinin, [Physics-Informed Sequential Reconstruction of Scanning Probe Microscopy Images with Calibrated Uncertainty, arXiv:2609.10638v1](https://arxiv.org/pdf/2609.10638v1). Ausgewertet wurde die lokale 40-seitige Version einschließlich Supplement. Für die gemeinsame Lektüre zuerst Abb. 1–2 zur Methode, dann Abb. 5 mit dem Text auf S. 12 und schließlich Tabellen S2, S5 und S6 lesen. Die Modellnummern entscheiden darüber, welche Aussage zulässig ist.

## Die Idee an einer einzigen Spalte

Man stelle sich einen Scan vor, der gerade einen Hügel hinaufläuft. Der letzte Wert beträgt 0,70, die geschätzte Zunahme pro Zeile 0,02. Der Filter erwartet als Nächstes 0,72. Fallen sechs Zeilen aus, landet eine ungebremste lineare Prognose bei 0,82. Vielleicht lag der Gipfel aber schon in der Lücke. Erst die nächste brauchbare Messung auf der anderen Seite verrät, dass es inzwischen bergab geht.

![Ein synthetischer Hügel mit innerer Lücke und mit abgebrochenem Scan](RTS.png)

**Eigener Lehrversuch mit dem S2-Kern der Autoren.** Die graublaue Fläche kennzeichnet verdeckte Zeilen. Orange ist die Prognose aus der Vergangenheit. Die blaugrünen Punkte zeigen, was nach Berücksichtigung der späteren Messwerte daraus wird. Die gestrichelte Kurve ist die bekannte Referenz. Beide Versuche sehen bis Zeile 31 dieselben Werte.

| Zeile 38, wahrer Wert 0,69452 | Vorwärts | Nach RTS | Rohe Standardabweichung nach RTS |
|---|---:|---:|---:|
| Zeilen 32–43 fehlen | 0,87252 | 0,67695 | 0,06946 |
| Ab Zeile 32 fehlt alles | 0,87252 | 0,87096 | 0,18800 |

Links sinkt der absolute Fehler an dieser Stelle von 0,178 auf 0,018. Rechts liegen die beiden Schätzungen fast übereinander. Das erklärt den Unterschied zwischen einer inneren Lücke und `cutoff`. Die Zahlen illustrieren einen konstruierten Einzelfall.

## Was M07 Schritt für Schritt macht

1. **Scanrichtung nutzen.** Ein Bild besteht aus schnellen Zeilen entlang x. Die Zeilennummer k steigt auf der langsamen Achse. Für jede Spalte schätzt M07 separat den aktuellen Wert s und seine Änderung d pro Zeile. Das Modell nimmt an, dass sich der lokale Trend kurzfristig fortsetzt. Die Prozessvarianz Q erlaubt Abweichungen. Das ist der physikalische Bezug zur Aufnahme. Eine vollständige Simulation der Spitze oder der Probe findet nicht statt.
2. **Qualität schätzen.** Die Autoren prüfen pro Zeile die mittlere absolute Abweichung vom Median, die Streuung benachbarter Differenzen und die Abweichung von bis zu fünf vorherigen Zeilen. Nach einem ersten Filterlauf kommt ein Hinweis auf Spitzenänderungen hinzu. Dafür vergleichen sie die typische Größe der Vorhersagefehler einer Zeile mit einem Referenzabschnitt. Die vier Faktoren werden multipliziert. Alle Pixel derselben Zeile bekommen dasselbe Gewicht q. Eine echte Stufe kann so wie ein Defekt aussehen.
3. **Vorhersagen und korrigieren.** Erwarteter Wert ist s + d. Die Differenz zwischen Messwert und Prognose heißt Innovation. Der Kalman-Gewinn bestimmt, wie stark die Innovation den Wert und die Steigung korrigiert. Bei schlechter Qualität steigt die angenommene Messvarianz auf R / max(q, 0,000001). Dadurch sinkt der Einfluss der Messung.
4. **Rauschen anpassen.** Nach der Anlaufphase aktualisiert der Filter R auf Zeilen mit mittlerer Qualität über 0,7. Von der mittleren quadratischen Innovation zieht er den durch die Zustandsunsicherheit erklärten Anteil ab. Der alte Schätzwert zählt zu 95 %, der neue zu 5 %. So wird eine unsichere Vorhersage nicht vollständig als Messrauschen verbucht.
5. **Noch einmal vorwärts, einmal rückwärts.** Der zweite Vorwärtslauf nutzt die ergänzten Qualitätsgewichte. Der Rauch–Tung–Striebel-Glätter (RTS) geht anschließend von der letzten Zeile zurück. Er korrigiert jede Zeile anhand der Differenz zwischen dem inzwischen geglätteten Folgezustand und der damaligen Prognose für diesen Folgezustand. Zwei Rechendurchläufe benötigen hier nur eine Aufnahme. Eine physische Rückmessung wäre ein zusätzlicher Datensatz.

### Die Rechnung hinter dem Gewicht

Für S2 gelten nach Gleichung 3 und Tabelle S3 auf der normierten Skala

$$
z_k=\begin{bmatrix}s_k\\d_k\end{bmatrix},\quad
A=\begin{bmatrix}1&1\\0&1\end{bmatrix},\quad
C=\begin{bmatrix}1&0\end{bmatrix},\quad
Q=\mathrm{diag}(0{,}0004,0{,}0001).
$$

Die Vorhersage lautet $z^-_k=A z_{k-1}$ mit Kovarianz $P^-_k=A P_{k-1} A^T+Q$. Für die Wertkomponente ist der Gewinn $K_s=P^-_{ss}/(P^-_{ss}+R_{eff})$. Nehmen wir $P^-_{ss}=0{,}01$, den Startwert $R=0{,}0025$, die Prognose 0,72 und einen Messwert von 0,42.

| Qualität q | Effektive Messvarianz | Gewinn | Korrigierter Wert |
|---:|---:|---:|---:|
| 1 | 0,0025 | 0,80 | 0,480 |
| 0,01 | 0,25 | 0,0385 | 0,708 |

**q bewertet die Eingabe. σ beschreibt die Unsicherheit der Ausgabe.** Nach einer langen Lücke kann der nächste Messwert zuverlässig sein, obwohl der vorhergesagte Zustand noch sehr unsicher ist. Die Rohkarte für die geschätzte Oberfläche ergibt sich aus der Wurzel des geglätteten Varianzeintrags. Clipping und datenabhängige Gewichte schränken ihre probabilistische Interpretation ein. Wenn wir einen verrauschten Messwert vorhersagen, müssen wir die Beobachtungsvarianz berücksichtigen oder die Gesamtstreuung direkt an verdeckten Messwerten kalibrieren.

## Welche Ergebnisse müssen wir tatsächlich schlagen?

| Modell | Verwendete Information | Welche Aussage das Paper trägt |
|---|---|---|
| M07 | Zwei Zustände, Qualitätsgewichtung, eine Aufnahme, keine laterale Korrektur | Hauptmodell für die experimentelle Interpretation. Auf realen Bildern fehlt eine vollständige saubere Pixelreferenz. |
| M10 | Wie M07 plus seitliche Korrektur und Fusion von Hin- und Rückmessung | Archivierter Methodenvergleich in Abb. 5B–D und Tabelle S5. Andere Eingaben als bei uns. |
| M08 | Wie M07 plus Fusion beider Messrichtungen | Separater Kalibrierungsversuch in Tabelle S6. Auf beschädigten Pixeln steigt die Abdeckung eines nominellen 95-%-Intervalls von 72,23 % auf 90,87 %. 54 synthetische Fälle zur Kalibrierung, 54 weitere zum Test. |

### Der Rangwechsel in Tabelle S5

Mittlerer RMSE in den beschädigten Regionen über fünf synthetische Oberflächenfamilien und sechs Lückenbreiten. Die Oberflächen wurden vor der Beschädigung auf 0 bis 1 normiert. Kleinere Werte sind besser.

| Methode | Defektposition unbekannt | Maske gegeben |
|---|---:|---:|
| Total Variation | 0,435 | **0,071** |
| Non-Local Means | 0,438 | 0,082 |
| Compressed Sensing | 0,365 | 0,080 |
| Gaußprozess | 0,289 | 0,091 |
| Kalman + RTS, M10 | **0,166** | 0,086 |

Bei bekannter Maske liegt TV rund 17 % unter dem Fehler von M10. TV bevorzugt Flächen mit wenig Variation und lässt einzelne scharfe Übergänge zu. Für körnige Texturen und atomare Gitter kann es zu stark vereinfachen. Der Vergleich umfasst ausgefallene Zeilen. Weder die anderen Maskentypen noch die CRPS-Wertung sind damit abgedeckt. **0,071 ist kein Zielwert für den Hackathon-Server.**

### Welche Komponenten lohnen sich?

Im separaten Vergleich mit 120 synthetischen Fällen, zwölf Modellvarianten und zwei Ausgabestufen entstehen 2.880 Einträge. Tabelle S4 berichtet im Mittel 9,50 % weniger RMSE durch Qualitätsgewichtung und 6,61 % weniger durch RTS. Sechs statt zwei Zustandsgrößen bringen keinen klaren Vorteil. Die getestete laterale Korrektur erhöht den Fehler im Mittel um 3,35 %, die konkrete Fusion beider Messrichtungen um 66,26 %. Diese Effekte stammen aus gepaarten Variantenvergleichen. Sie lassen sich weder addieren noch als Ergebnis für M07 allein lesen. Die Autoren weisen auf die Abhängigkeit mehrerer Einträge desselben Falls hin.

## Unser Vergleich auf denselben Bildern

1. **Drei Referenzen fixieren.** Lineare Interpolation aus der [PFM-Probe](PFM-Probe.md), TV mit festgehaltenen Messwerten und eine maskenbewusste S2-Variante mit RTS. Letztere als Anpassung kennzeichnen. Separat auf synthetisch beschädigten vollständigen Zeilen prüfen, wie gut M07 den Defekt selbst entdeckt.
2. **Die Maske korrekt nutzen.** Bei fehlenden Pixeln das Messupdate überspringen, die Kovarianz weiterpropagieren und diese Pixel aus der Rauschschätzung nehmen. Bei fehlender erster Zeile pro Spalte mit einer breiten Anfangsverteilung starten. Der Originalcode übernimmt direkt die erste Beobachtung. Unveränderte NaNs würden die Rechnung vergiften. Bekannte Pixel vor Ausgabe zurücksetzen.
3. **Unsere Verbesserungen einzeln testen.** Bei inneren Linienlücken RTS gegen den reinen Vorwärtsfilter messen. Bei `cutoff` die Steigung mit wachsender Entfernung dämpfen und gegen Median und letzte Zeile vergleichen. Bei lokalen Löchern zusätzlich die horizontale Richtung nutzen. Bei STEM eine periodische Alternative prüfen. Die experimentellen Gittertests des Papers betreffen STM, eine andere Messmethode als HAADF-STEM.
4. **Fair kalibrieren.** Auch TV und Interpolation erhalten eine empirische Fehlerkarte aus Maskentyp, Randabstand und lokalem Kontrast. Für S2 rohe und nachkalibrierte Streuung getrennt zeigen. Alle Varianten auf denselben reservierten Bildern kalibrieren und auf anderen Bildern testen. Keine benachbarten Patches über die Teilmengen verteilen.
5. **Erfolg vorab definieren.** Vorschlag für die Gruppe ist ein niedrigerer mittlerer CRPS gegenüber beiden starken Referenzen bei mindestens gleich gutem NRMSE. Zusätzlich 90-%-Abdeckung, Kalibrierfehler und Wand- oder Gittertreue pro Maskenart ausweisen. Bei Zielkonflikten klar benennen, welche Messgröße sich verschlechtert. Die [Challenge](../../challenge/Introduction.md#scoring) gibt keine einzelne kombinierte Rangzahl vor.

## Lehrversuch reproduzieren

Mit aktivierter Projektumgebung aus dem Repository-Stamm. Die Befehle legen den externen Code außerhalb des Projekts ab. [Originalkern](https://github.com/SergeiVKalinin/spm-reconstruction/blob/b8a45b11b7442a52fb3036d74e484a8150cbaf4f/spm_reconstruct/_base.py) · [M07-Ablauf](https://github.com/SergeiVKalinin/spm-reconstruction/blob/b8a45b11b7442a52fb3036d74e484a8150cbaf4f/spm_reconstruct/M07_S2_CT_G0_P1/model.py) · [Versuchscode](../rts_demo.py)

```bash
ref=$(mktemp -d)
git clone https://github.com/SergeiVKalinin/spm-reconstruction.git "$ref"
git -C "$ref" checkout b8a45b11b7442a52fb3036d74e484a8150cbaf4f
python research/rts_demo.py "$ref"
```

Der Versuch isoliert die Vorwärts- und Rückwärtsfunktionen mit einer einzigen synthetischen Spalte. Er gibt die Position der Lücken vor und verwendet dort den Platzhalter null mit dem Qualitätsminimum 10⁻⁶ des Originalkerns. Damit bleibt ein winziger Messeinfluss erhalten, der die kleine Differenz beim Scanabbruch erklärt. Im strikten Modell ohne Messupdate wäre die Korrektur am unbeobachteten Ende null. Der Versuch verwendet keinen automatischen Detektor und reproduziert weder das vollständige M07 noch das archivierte Benchmark-Experiment.
