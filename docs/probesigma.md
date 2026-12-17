# σ-Faktor pro Bild aus den Prüfmasken · #106

**Ein Faktor pro Bild aus dem gespeicherten Prüffehler senkt den CRPS von strongweight mit `distance` auf 3.660 Fällen von 0,033620 auf 0,032160 (−4,34 %).** Ohne STEM sind es −4,08 % (0,028894 → 0,027715). Der Mittelwert bleibt bitgleich, die NRMSE bleibt 0,056302. Der Anteil zu sicherer Fälle (≤ 80 % Abdeckung) fällt von 20,5 auf **9,2 %**, der zu unsicherer (≥ 99 %) von 32,2 auf **21,6 %**. Der Kalibrierfehler sinkt von 0,1573 auf 0,1205. Die Abdeckung steigt insgesamt von 88,53 auf 92,51 %, bei Scanabbrüchen von 85,53 auf 90,17 %.

γ wurde nur auf Calibration gewählt: 0,75 in vier Rotationen, 1 in Rotation 2 (innerer Gewinn −1,8 bis −5,2 %). Der Gewinn bleibt bei jeder der 94 Gruppenauslassungen negativ (−0,00141 bis −0,00150), ohne STEM bei allen 75. Die Vertauschungskontrolle bringt nur −0,72 %. Der Gewinn stammt also aus der Bildzuordnung, nicht aus einer breiteren Verteilung von σ. Log k und der log-Quotient aus tatsächlichem Fehler auf H und σ_distance korrelieren mit 0,87. **Go für eine Übernahme in die σ-Stufe der Finalisten.** `unc_err_corr` bleibt mit 0,1388 unverändert, weil ein konstanter Faktor je Bild die Korrelation innerhalb des Bildes nicht ändert.

## Vergleich auf Validation

Validation aller fünf Rotationen von strongweight (Satz 3, zwei Prüfmasken, λ = 0,02, Manifest `a0640ec1…`). Wiederholungen, dann Bilder, dann die 30 bzw. 25 Zellen gleich gewichtet. Anteile zählen Fälle. **D** ist der gespeicherte `distance`-Kalibrator, **D · k^γ** die gewählte Variante, γ = 1 nur beschreibend.

| Auswahl | σ | Fälle | CRPS | Δ CRPS | Abdeckung (%) | Cutoff (%) | Kalibrierfehler | r | ≤ 80 % | ≥ 99 % |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Full | D | 3.660 | 0,033620 | – | 88,53 | 85,53 | 0,1573 | 0,1388 | 20,49 | 32,21 |
| Full | **D · k^γ** | 3.660 | **0,032160** | −4,34 % | 92,51 | 90,17 | 0,1205 | 0,1388 | 9,18 | 21,64 |
| Full | ohne Clip | 3.660 | 0,031949 | −4,97 % | 93,45 | 90,48 | 0,1094 | 0,1388 | 5,66 | 17,84 |
| Full | Vertauschung | 3.660 | 0,033377 | −0,72 % | 89,34 | 88,63 | 0,1498 | 0,1388 | 19,26 | 30,63 |
| Full | γ = 1 fest | 3.660 | 0,031941 | −4,99 % | 93,60 | 90,90 | 0,1088 | 0,1388 | 6,31 | 17,90 |
| Ohne STEM | D | 3.090 | 0,028894 | – | 89,53 | 85,34 | 0,1566 | 0,1661 | 17,70 | 32,52 |
| Ohne STEM | **D · k^γ** | 3.090 | **0,027715** | −4,08 % | 93,19 | 90,66 | 0,1248 | 0,1661 | 7,90 | 23,40 |
| Ohne STEM | ohne Clip | 3.090 | 0,027524 | −4,74 % | 94,33 | 90,98 | 0,1137 | 0,1661 | 3,72 | 20,10 |
| Ohne STEM | Vertauschung | 3.090 | 0,028704 | −0,66 % | 90,28 | 88,99 | 0,1498 | 0,1661 | 17,44 | 32,82 |
| STEM | D | 570 | 0,052522 | – | 84,54 | 86,29 | 0,1599 | 0,0297 | 35,61 | 30,53 |
| STEM | **D · k^γ** | 570 | **0,049940** | −4,92 % | 89,79 | 88,22 | 0,1032 | 0,0297 | 16,14 | 12,11 |

Die D-Zeilen stimmen mit [#86](spreadcal.md) überein. Der CRPS sinkt in allen sechs Maskenarten (Cutoff −1,9 %, Einzelpixel −10,0 %) und in allen fünf Folds (−3,5 bis −5,1 %). In Fold 2, der mit D schon 93,38 % abdeckt, steigt die Abdeckung auf 96,32 %.

| Rotation | Calibration | Fälle innen | γ (Clip / ohne) | CRPS innen D | CRPS innen gewählt | Korrelation innen |
| --- | ---: | ---: | --- | ---: | ---: | ---: |
| 0 | 1 | 660 | 0,75 / 0,75 | 0,032830 | 0,031400 (−4,36 %) | 0,85 |
| 1 | 2 | 660 | 0,75 / 0,75 | 0,031029 | 0,030037 (−3,20 %) | 0,82 |
| 2 | 3 | 660 | 1 / 0,75 | 0,038220 | 0,036232 (−5,20 %) | 0,87 |
| 3 | 4 | 720 | 0,75 / 0,75 | 0,028481 | 0,027693 (−2,77 %) | 0,85 |
| 4 | 0 | 660 | 0,5 / 0,5 | 0,030850 | 0,030298 (−1,79 %) | 0,86 |

## Verfahren

strongweight ([#61](strongweight.md)) verdeckt je Bild zwei innere Prüfmasken aus den sichtbaren Messungen, füllt sie mit jedem Mitglied und speichert in den Metadaten die gemittelte Fehler-Gram-Matrix G (Fehler relativ zur sichtbaren Spannweite der Prüfeingabe) und die Gewichte w. Der relative Prüffehler der fertigen Mischung ist damit r = √(wᵀGw). Er braucht keine neue Inferenz und keine Zielwerte auf H.

$$
k = \mathrm{clip}\!\left(\frac{r}{\bar r},\ 0{,}5,\ 2\right), \qquad \sigma_\text{neu} = \sigma_\text{distance}\cdot k^{\gamma}, \qquad \gamma \in \{0;\ 0{,}25;\ 0{,}5;\ 0{,}75;\ 1\}.
$$

- r̄ ist das geometrische Mittel von r auf Calibration je Kanal und Maskenart von H. Wiederholungen, dann Bilder, dann Maskenarten werden gleich gewichtet. Unter zwei Herkunftsgruppen gilt die Kanalstufe wie im [Kalibrator](../trustfill/calibration.py). Fehlt G oder ist wᵀGw = 0, gilt k = 1.
- γ = 0 gibt das gespeicherte σ_distance unverändert zurück. Der Mittelwert bleibt bitgleich.
- γ wird je Rotation nur auf Calibration gewählt, wie in [#32](finalists.md): pro Kanal eine Herkunftsgruppe auslassen, D und r̄ auf den übrigen Gruppen anpassen, mittleren CRPS über die gestützten Zellen minimieren, bis 0,1 % über dem Minimum das kleinere γ. KPFM hat innen nur eine Gruppe und fällt dort heraus. Danach Neuanpassung von r̄ auf der ganzen Calibration. Validation k nutzt Fold (k + 1) mod 5.
- „ohne Clip“ nutzt k = r/r̄ unbeschnitten und wird getrennt gewählt.
- **Vertauschung** (Kontrolle): Jedes Validierungsbild erhält r eines anderen Bildes derselben Zelle und Rotation, gleiches γ. Damit bleibt die Verteilung von k erhalten, die Bildzuordnung geht verloren.

## Grenzen

- **Überdeckung.** Die Auswahl minimiert nur den CRPS. Weil k um 1 streut, ist der Mittelwert von k^γ größer als 1. Die mittlere Abdeckung liegt dann über 90 % (92,51 %). Ein zusätzlicher globaler Faktor mit der Abdeckungsregel aus [#86](spreadcal.md) ist der naheliegende nächste Schritt, wurde hier aber nicht gewählt.
- **Korrelation σ/Fehler.** `unc_err_corr` wird je Bild berechnet und ändert sich durch einen Bildfaktor nicht. Für diese Kennzahl braucht es räumliche Information wie die Uneinigkeit aus #86.
- **Grundlage.** Lokaler Full-Lauf von strongweight, nicht von regionweight. Die Rohvorhersagen stammen aus dem gemeinsamen Cache. Für Rotation 0 reproduziert der Cache die gespeicherte Kalibrierung exakt. σ_distance aller Validierungsfälle ist die Neuanpassung desselben Kalibrators auf denselben Rohmitteln. Wo die Laufdateien vorlagen, stimmen Mittelwert, Metadaten, σ und alle fünf Kennzahlen bei γ = 0 bitgleich überein (381 Fälle aus Rotation 0 zum Zeitpunkt des Laufs).
- **Explorativ.** Die Idee entstand aus den bekannten lokalen Diagnosen von [#29](spread.md). Die Folds 2–4 enthalten Bilder früherer Parameterwahl. STEM bleibt explorativ (19 Kacheln, zwei Frames). KPFM hat in Calibration nur eine Gruppe und erhält r̄ auf Kanalebene.
- 29,5 % der Validierungsfälle werden beschnitten (k-Quantile 5/50/95 %: 0,31 / 1,01 / 3,09 ohne Clip). Alle 3.660 Fälle haben eine Gram-Matrix. Kein Rückfall auf k = 1.

## Übertrag auf regionweight und regionprobe

Die Funktionen `factor`, `scaled`, `Reference`, `choose` und die Auswertung sind unabhängig von strongweight. Nur `probe_error` muss den Prüffehler der jeweiligen Mischung liefern.

- **regionweight (#76).** Die Metadaten enthalten `names`, die Gewichtszeilen je Tiefenbereich (`weights`), `mass` und `probe_px`, aber keine Gram-Matrizen. `evidence` in [regionweight](../examples/regionweight.py) berechnet sie offline aus den gespeicherten Prüfvorhersagen (`regionweight_probes.Memo`), ohne neue Inferenz: `stats.image` für das ganze Bild, `stats.regions[j]` für die drei weichen Tiefenbereiche.
- **Bildfaktor zuerst.** r² = Σⱼ mⱼ · wⱼᵀ Gⱼ wⱼ / Σⱼ mⱼ mit der Prüfmasse mⱼ = `probe_px[j]`. Danach r̄, γ und Auswertung unverändert wie hier.
- **Regional als zweite Stufe.** kⱼ = clip(rⱼ / r̄ⱼ, 0,5, 2) mit r̄ⱼ je Kanal, Maskenart und Bereich. Auf den fehlenden Pixeln gilt k(p) = Σⱼ πⱼ(p) · kⱼ mit `membership(x.mask_kind, 3, depth(x, x.mask))`. Bereiche mit Route `few`, `zero` oder `deep` erhalten den Bildfaktor.
- **regionprobe (#93)** nutzt vier statt zwei Prüfmasken. r wird damit weniger verrauscht, sonst gilt dasselbe.
- Für künftige Läufe die Gram-Matrizen direkt in die Metadaten schreiben. Das ändert den Cache-Schlüssel, nicht den Mittelwert.

## Reproduktion

```bash
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m research.probesigma --run runs/<root>/full-<id> \
  --source challenge/data --out runs/106
python -m pytest -q tests/test_probesigma.py
```

Laufzeit 197 s auf einem Kern, Spitze 0,41 GiB. Der Lauf liest nur `run.json`, `splits.json`, `strongweight_distance/<k>/` und den Rohcache. Er prüft, dass der Cache die gespeicherte Kalibrierung exakt reproduziert, dass Mittelwert, Metadaten und σ der Validation mit Cache und Neuanpassung übereinstimmen und dass γ = 0 alle fünf Kennzahlen der gespeicherten Zeile bitgleich ergibt.
