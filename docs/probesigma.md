# σ-Faktor pro Bild aus den Prüfmasken · #106

ERGEBNIS

## Vergleich auf Validation

TABELLE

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

GRENZEN

## Übertrag auf regionweight und regionprobe

Die Funktionen `factor`, `scaled`, `Reference`, `choose` und die Auswertung sind unabhängig von strongweight. Nur `probe_error` muss den Prüffehler der jeweiligen Mischung liefern.

- **regionweight (#76).** Die Metadaten enthalten `names`, die Gewichtszeilen je Tiefenbereich (`weights`), `mass` und `probe_px`, aber keine Gram-Matrizen. `evidence` in [regionweight](../examples/regionweight.py) berechnet sie offline aus den gespeicherten Prüfvorhersagen (`regionweight_probes.Memo`), ohne neue Inferenz: `stats.image` für das ganze Bild, `stats.regions[j]` für die drei weichen Tiefenbereiche.
- **Bildfaktor zuerst.** r² = Σⱼ mⱼ · wⱼᵀ Gⱼ wⱼ / Σⱼ mⱼ mit der Prüfmasse mⱼ = `probe_px[j]`. Danach r̄, γ und Auswertung unverändert wie hier.
- **Regional als zweite Stufe.** kⱼ = clip(rⱼ / r̄ⱼ, 0,5, 2) mit r̄ⱼ je Kanal, Maskenart und Bereich. Auf B gilt k(p) = Σⱼ πⱼ(p) · kⱼ mit `membership(x.mask_kind, 3, depth(x, x.mask))`. Bereiche mit Route `few`, `zero` oder `deep` erhalten den Bildfaktor.
- **regionprobe (#93)** nutzt vier statt zwei Prüfmasken. r wird damit weniger verrauscht, sonst gilt dasselbe.
- Für künftige Läufe die Gram-Matrizen direkt in die Metadaten schreiben. Das ändert den Cache-Schlüssel, nicht den Mittelwert.

## Reproduktion

```bash
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
python -m research.probesigma --run runs/<root>/full-<id> \
  --source challenge/data --out runs/106
python -m pytest -q tests/test_probesigma.py
```

Der Lauf liest nur `run.json`, `splits.json`, `strongweight_distance/<k>/` und den Rohcache. Er prüft, dass der Cache die gespeicherte Kalibrierung exakt reproduziert, dass Mittelwert, Metadaten und σ der Validation mit Cache und Neuanpassung übereinstimmen und dass γ = 0 alle fünf Kennzahlen der gespeicherten Zeile bitgleich ergibt.
