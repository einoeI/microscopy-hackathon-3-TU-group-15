# Gewichte pro Bild durch Selbstprüfung · #34

## Verfahren

[Adapter](../examples/selfweight.py) · [STEM](../configs/selfweight.json) · [Alle Kanäle](../configs/selfweight_all.json) · [Gleichgewichtung](equal.md) · [Auswertungsvertrag](EVALUATION.md)

Jeder Eingabefall erhält genau einen Gewichtsvektor für das ganze Bild. Auf STEM treten Fourier und NLM an, auf allen fünf Kanälen `axes` und NLM. Pro Paar verwenden Gleichgewichtung, harte Wahl und Mischung dieselben Kandidaten. `smooth` ist eine separate Kontrolle. Sie verwendet die sichtbare Normierung, die vier Stufen von [`_smooth`](../examples/fourier.py) und die Begrenzung auf den sichtbaren Wertebereich des Fourier-Adapters. Sie sucht keine Peaks.

1. **Innere Prüfung.** Der Adapter sieht die Gesamtmaske M ∪ H und die übrigen Messungen. Aus diesen Messungen verdeckt er probeweise eine weitere Teilmenge I. Jede Prüfung beginnt wieder mit der ursprünglichen Eingabe. [Die v3-Geometrien](../trustfill/masks.py) erzeugen zufällige Pixel, gemessene Zeilen, Linien, kleine Kreise oder größere unregelmäßige Flächen. Bei Linien, Kreisen und Flächen zählt unter bis zu vier Vorschlägen der größte Anteil noch sichtbarer Pixel an der vorgeschlagenen Fläche. Beim Scanabbruch bleibt ab einer früheren Zeile alles verborgen. Die ersten drei Zielhorizonte umfassen rund 30 %, 20 % und 40 % des verbliebenen Scanpräfixes. Leere und doppelte Prüfmasken sowie Masken ohne Restmessung scheiden aus. Der Zufallsstrom startet mit `[34, x.seed]`.
2. **Fehler auf I.** [`run_candidates`](../examples/equal.py) übergibt jedem Kandidaten dieselbe neue Maske und setzt alle verdeckten Werte auf NaN. NLM und Fourier schätzen ihre Normierung neu. Pro Prüfung werden die Fehler auf I durch die Spannweite der noch sichtbaren Werte geteilt (Ersatzwert eins). Mit einer Zeile je Kandidat und einer Spalte je Prüfwert ergibt die Fehlermatrix E den Beitrag `E Eᵀ / |I|`. G ist das Mittel über die Prüfungen. Die Nebendiagonale berücksichtigt, ob Fehler sich verstärken oder ausgleichen.
3. **Gewichte.** Die harte Wahl nimmt die kleinste Diagonale von G, bei Gleichstand den alphabetisch ersten Namen. Die Mischung minimiert `wᵀ G w / d + λ ‖w − u‖²` unter `w ≥ 0` und `Σ w = 1`. Dabei ist d der Mittelwert der Diagonale und u die Gleichgewichtung. Der Strafterm zieht die Lösung zum einfachen Mittel. [SciPy SLSQP](https://docs.scipy.org/doc/scipy/reference/optimize.minimize-slsqp.html) unterstützt die Nebenbedingungen auch für mehr als zwei Kandidaten und ist bereits im Offline-Umfeld installiert. Werte unter 10⁻¹² werden vor der abschließenden Normierung auf null gesetzt. Ohne verwendbare Prüfung gilt G = 0. Bei d = 0 mittelt die Mischung gleich, die harte Wahl folgt ihrer Gleichstandsregel. Fehler von Kandidaten oder Optimierer führen zum Fallfehler.
4. **Endgültige Vorhersage.** Alle Messungen in I stehen wieder zur Verfügung. Jedes Verfahren mit positivem Gewicht rechnet neu, während M ∪ H verborgen bleibt. Die geprüften Float32-Mittel werden in Float64 gewichtet und im Runner als Float32 gespeichert. Pro Regel, Kanal und Rotation schätzt der Runner auf Calibration den relativen RMSE der gesamten Vorhersage (`constant`). Die Streuung skaliert auf dem Zielbild mit der sichtbaren Spannweite. Auch `nlm_constant` und `smooth` haben eine eigene Kalibrierung.

Die innere Maskierung ist von der Selbstprüfung in [Noise2Self](https://proceedings.mlr.press/v97/batson19a.html) inspiriert, die Anpassung an zurückgehaltene Vorhersagen von [Breimans Stacked Regressions](https://doi.org/10.1023/A:1018046112532). Hier können benachbarte Messfehler abhängig sein. Zusätzlich kann eine weitere Lücke die Gittererkennung oder die Zahl brauchbarer Patches ändern. Gerade bei einem Scanabbruch kann der frühere Bildteil wenig über den späteren Verlauf aussagen.

### Auswahl und Geltungsbereich

Der [vorab festgelegte Suchraum](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/34#issuecomment-7780515961) umfasst die ersten ein bis drei Prüfmasken und λ aus 0,005, 0,02, 0,1 und 0,5. Der [Train-Vergleich](../research/selfweight_train.py) bildet die NRMSE der Mischung auf den äußeren Prüfwerten **ausschließlich auf Train von Fold 0**. Die beiden Paare teilen sich auf STEM dieselben NLM-Aufrufe. Die Reihenfolge der Mittelung ist Wiederholungen, Bilder und schließlich gleich gewichtete Kanal-Masken-Gruppen. Innerhalb von 0,1 % relativ zum besten Wert gewinnt die geringste Zahl der Prüfmasken, danach der kleinere Fehler. Die harte Wahl übernimmt die Zahl und Lage der Prüfmasken.

[Vor Quick und Validation festgelegt](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/34#issuecomment-7781080994) wurden **zwei innere Prüfungen und λ = 0,005** für beide Paare. Die Tabelle zeigt das jeweilige Minimum der Train-NRMSE je Prüfzahl. Die 330 STEM-Fälle sind in den 2.220 Fällen enthalten.

| Train von Fold 0 | 1 Prüfung | 2 Prüfungen | 3 Prüfungen | Abstand von 2 zum Minimum |
|---|---:|---:|---:|---:|
| Fourier + NLM · 330 Fälle | 0,089086 | **0,089028** | 0,088951 | 0,0865 % |
| axes + NLM · 2.220 Fälle | 0,060694 | **0,060618** | 0,060581 | 0,0605 % |

Die beiden Kandidatenlisten stammen aus [#38](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/53) auf `2703e02` mit [#50](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/50) auf `22051c4` und [#51](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/51) auf `eff598f`. Die gemeinsame Basis war `7873e16`. Die früheren Einzel- und Gleichgewichtungsergebnisse waren bekannt. Für eine spätere Erweiterung einen trainingsfreien `predict`-Adapter in allen drei Kandidatenlisten und als Einzelvergleich eintragen. Dazu die dynamisch geladenen Dateien und Ressourcen unter `sources` ergänzen. Der Prüfbericht und die Train-Auswahl sind auf die beiden hier untersuchten Paare zugeschnitten. Weder PatchMatch noch externe Daten gingen ein.

### Reproduktion

V3-Manifest-SHA-256 `a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615`, Seed 152026. Mit dem [Offline-Umfeld](OFFLINE.md) vom Repository-Stamm in einem eigenen Laufordner ausführen.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
export CUDA_VISIBLE_DEVICES=""
source_dir=challenge/data
root=runs/issue-34
python -m pytest -q
python -m trustfill prepare --source "$source_dir" --root "$root"
python -m research.selfweight_train --source "$source_dir" --root "$root"
for mode in quick standard full
do
  for cfg in selfweight selfweight_all
  do
    if [ "$mode" = full ] && [ "$cfg" = selfweight_all ]; then continue; fi
    python -m trustfill run --source "$source_dir" --root "$root" \
      --mode "$mode" --config "configs/$cfg.json" --workers 1 --no-plots
  done
done
for run in "$root"/quick-* "$root"/standard-* "$root"/full-*
do
  python -m research.selfweight_report "$run" > "$run/selfweight.json"
done
```

Der [Prüfbericht](../research/selfweight_report.py) gleicht Manifest, Quellprüfsummen, Rollen, Fälle, Seeds und Kalibrierungs-IDs ab. Er prüft das gespeicherte σ gegen die jeweilige Kanalstreuung und die Mischgewichte unabhängig über die geschlossene Lösung für zwei Kandidaten. Aus den gespeicherten Einzelvorhersagen baut er die drei Mittelwerte erneut auf. Die Pfade ergeben sich aus den Metadaten und den NLM-Rückfallmasken geschnitten mit H. Der Bericht enthält je Pfad die Zahl der Gruppen, Fälle und Prüfwerte, das Paar NRMSE/CRPS je Methode sowie die SHA-256 der sortierten Fall-IDs mit LF nach jeder ID. `mix/` und `hard/` zählen einen Kandidatenpfad nur bei positivem Gewicht. Ohne dieses Präfix beschreibt der Pfad die Einzelmethode, auch wenn sie in der Mischung kein Gewicht hatte.
