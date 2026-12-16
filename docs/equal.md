# Zwei gleichgewichtete Ensembles · #38

**STEM.** Fourier und NLM senken als einfaches Mittel (`equal`) gegenüber `axes` die NRMSE um **19,16 %** und den normierten Gauß-CRPS um **21,36 %**. Beide Werte sind in allen sechs Maskengruppen besser als bei `axes`. **Fourier allein ist insgesamt genauer und schneller.** Beim Scanabbruch ist der Abstand besonders groß.

**Alle fünf Kanäle.** Das Mittel aus `axes` und NLM (`equal_axes`) senkt die NRMSE gegenüber `axes` um **5,05 %** und den CRPS um **4,53 %**. Bei gleicher konstanter Kalibrierung schlägt es auch NLM. Der kleinste CRPS in diesem Vergleich stammt von NLM mit Distanzkalibrierung. Dessen 90-%-Intervall deckt allerdings nur 85,65 % der Prüfwerte ab.

Kandidaten und Gewichtung waren [vor dem ersten Ensemble-Vergleich festgelegt](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/38#issuecomment-7779866417). Die Validation-Ergebnisse der Einzelverfahren waren bereits bekannt. Die Ergebnisse sind explorativ. Die 120 STEM-Fälle sind Teil der 720 Fälle und dürfen nicht hinzugezählt werden.

## Standard · Rotation 1

Jede Zeile enthält die vollständige Fallzahl des jeweiligen Vergleichs. Pro Kanal und Maske werden erst die Wiederholungen je Bild und dann die Bilder gemittelt. Die Gruppen zählen gleich viel. `nlm_constant` verwendet dieselbe Kalibrierart wie die beiden Ensembles und `axes`. Die Zeile `nlm` zeigt denselben Mittelwert mit der Distanzkalibrierung aus #14. Die Zeit summiert die in den Validierungsvorhersagen gespeicherten Inferenzzeiten einschließlich Cache-Treffern.

| Vergleich | Methode | NRMSE ↓ | CRPS ↓ | SSIM ↑ | Abdeckung 90 % | Inferenz |
|---|---|---:|---:|---:|---:|---:|
| STEM · 120 | `axes` | 0,104425 | 0,079280 | 0,6523 | 88,78 % | 0,396 s |
| STEM · 120 | `fourier` | 0,075035 | 0,054120 | 0,6899 | 92,81 % | 5,212 s |
| STEM · 120 | `nlm_constant` | 0,097656 | 0,073267 | 0,6802 | 89,55 % | 13,716 s |
| STEM · 120 | `nlm` | 0,097656 | 0,068785 | 0,6802 | 90,22 % | 13,716 s |
| STEM · 120 | **`equal`** | 0,084420 | 0,062347 | 0,6896 | 89,99 % | 19,146 s |
| Alle · 720 | `axes` | 0,071539 | 0,047561 | 0,6519 | 89,62 % | 2,457 s |
| Alle · 720 | `nlm_constant` | 0,069539 | 0,045852 | 0,6613 | 89,96 % | 81,289 s |
| Alle · 720 | `nlm` | 0,069539 | 0,042413 | 0,6613 | 85,65 % | 81,289 s |
| Alle · 720 | **`equal_axes`** | 0,067928 | 0,045408 | 0,6682 | 89,86 % | 84,478 s |

### Woher kommt der STEM-Vorteil?

Die Zellen zeigen **NRMSE / CRPS** bei konstanter Kalibrierung. Je Maske wurden vier Kacheln mit fünf Realisierungen geprüft. Die letzte Zeile fasst die 100 Fälle der ersten fünf Zeilen zusammen.

| STEM · Maske | equal | axes | fourier | nlm_constant |
|---|---:|---:|---:|---:|
| scan_lines | 0,037279 / 0,030252 | 0,043206 / 0,034549 | 0,037443 / 0,030739 | 0,039126 / 0,031065 |
| random_lines | 0,036747 / 0,030413 | 0,053061 / 0,036421 | 0,036452 / 0,030838 | 0,038941 / 0,031131 |
| lakes | 0,043711 / 0,032547 | 0,045977 / 0,035979 | 0,045252 / 0,033405 | 0,044792 / 0,033200 |
| blobs | 0,036482 / 0,030427 | 0,039454 / 0,034027 | 0,037359 / 0,031101 | 0,036659 / 0,030827 |
| dropped_pixels | 0,034700 / 0,029886 | 0,037373 / 0,033420 | 0,034957 / 0,030412 | 0,035121 / 0,030344 |
| cutoff | 0,317598 / 0,220556 | 0,407477 / 0,301285 | 0,258746 / 0,168228 | 0,391296 / 0,283037 |
| ohne cutoff | 0,037784 / 0,030705 | 0,043814 / 0,034879 | 0,038293 / 0,031299 | 0,038928 / 0,031313 |

Der Scanabbruch macht 74,88 % der summierten NRMSE-Verbesserung und 79,46 % der CRPS-Verbesserung gegenüber `axes` aus. Dort setzt `axes` den Median der sichtbaren Messungen ein. Im Vergleich mit Fourier allein fällt das Mittel gerade bei dieser Maske zurück. Ohne Scanabbruch liegt `equal` im Mittel leicht vor beiden konstant kalibrierten Einzelverfahren. Die Regel blieb für alle Masken gleich.

`equal` senkt die NRMSE gegenüber `axes` in 117 von 120 Fällen. Den größten Rückschritt zeigt `stem/stem_0004/lakes/2` mit 0,051756 gegenüber 0,050556. Für SSIM haben 89 der 120 Fälle gültige Referenzfenster. Der STEM-Vergleich umfasst sechs der 30 Gruppen.

### Zweite Kontrolle auf allen Kanälen

`equal_axes` verbessert gegenüber `axes` die NRMSE in 28 von 30 Gruppen und den CRPS in allen 30. Bei fehlenden Scanlinien in AFM-Höhe und Topografie steigt die NRMSE. Bei `afm_height/afm_height_0011/scan_lines/1` steigt sie von 0,024841 auf 0,035036. Ohne Scanabbruch bleibt der mittlere NRMSE-Vorteil erhalten (0,046446 gegenüber 0,049659).

Gegenüber `nlm_constant` gewinnt `equal_axes` in 22 Gruppen bei der NRMSE und in 20 beim CRPS. Auf den 120 STEM-Fällen ist die NRMSE von NLM allein niedriger als bei `equal_axes` (0,097656 gegenüber 0,098777). Beide Kontrollen dienen als feste Vergleichswerte für #34.

## Welche Pfade tragen das Ergebnis?

Die [Pfadauswertung](../research/equal_report.py) prüft Manifest, Rollen, gespeicherte Fallpaare und Kalibrierungs-IDs. Sie rekonstruiert das Mittel aus den Einzelergebnissen und prüft auf exakte Gleichheit nach Float32-Konvertierung. Die [NLM-Pfadmaske](../research/nlm_paths.py) wird mit H geschnitten. Gleiche Zahlen allein belegen keinen Rückfall.

Die beiden Metrikspalten vergleichen **Ensemble / axes** auf denselben Fällen und denselben ausgewählten Pixeln. Je Pfad werden nur die vorhandenen Wiederholungen, Bilder und Gruppen gemittelt. Die Zeilen überlappen sich. Die Pixelzahlen beschreiben die Häufigkeit und sind keine Gewichte für das Gesamtergebnis.

### STEM · Fourier + NLM

In 111 von 120 Fällen greift die Mehrskalen-Gaußglättung, immer wegen schwacher Peaks. Alle neun Gitterfits betreffen Scanabbrüche. Auf 27,75 % der Prüfwerte fällt NLM auf `axes` zurück. Dann geht der Fourier-Wert weiterhin zur Hälfte ein. Die vier Kombinationen aus Fourier- und NLM-Pfad zerlegen alle 1.178.333 Prüfwerte.

| Pfad | Fälle | Pixel auf H | NRMSE | CRPS |
|---|---:|---:|---:|---:|
| Gitterfit | 9 | 168.653 | 0,377869 / 0,388095 | 0,281271 / 0,289256 |
| Gaußglättung | 111 | 1.009.680 | 0,083849 / 0,115271 | 0,062974 / 0,090825 |
| Gitterfit + Patch | 9 | 10.077 | 0,055164 / 0,199397 | 0,031527 / 0,126886 |
| Gitterfit + Rückfall | 9 | 158.576 | 0,387834 / 0,394030 | 0,293070 / 0,296057 |
| Glättung + Patch | 110 | 841.282 | 0,040167 / 0,107965 | 0,031245 / 0,083228 |
| Glättung + Rückfall | 65 | 168.398 | 0,093054 / 0,124562 | 0,068817 / 0,094439 |
| Nur Patches im Fall | 46 | 316.851 | 0,035497 / 0,042255 | 0,030136 / 0,034414 |
| Gemischter Fall | 73 | 854.826 | 0,085115 / 0,106290 | 0,062623 / 0,079428 |
| Nur Rückfall im Fall | 1 | 6.656 | 0,376013 / 0,511762 | 0,299754 / 0,431390 |
| Patchpixel | 119 | 851.359 | 0,039748 / 0,086739 | 0,030809 / 0,064405 |
| ↳ Scanabbruch | 19 | 21.708 | 0,053240 / 0,304748 | 0,032443 / 0,213073 |
| ↳ übrige Masken | 100 | 829.651 | 0,037050 / 0,043138 | 0,030482 / 0,034671 |
| Rückfallpixel | 74 | 326.974 | 0,093189 / 0,113912 | 0,067460 / 0,083050 |
| ↳ beide Achsen | 30 | 14.509 | 0,042168 / 0,044660 | 0,032930 / 0,036378 |
| ↳ eine Achse | 24 | 48.828 | 0,040332 / 0,044782 | 0,031355 / 0,035314 |
| ↳ ohne Achse, Median | 4 | 57 | 0,197786 / 0,381672 | 0,142643 / 0,309874 |
| ↳ Scanabbruch, Median | 20 | 263.580 | 0,333102 / 0,412770 | 0,238325 / 0,307010 |

### Alle Kanäle · axes + NLM

Die ersten vier Zeilen gruppieren die Prüfwerte danach, wie `axes` sie rekonstruiert. Auf 25,09 % der Prüfwerte nutzt auch NLM die Achsenreferenz. Dort bleibt die NRMSE identisch. Unterschiede im CRPS stammen auf diesen Pixeln ausschließlich aus der Kalibrierung der Gesamtregel. Beim Scanabbruch erreichen Patches nur 153.057 von 1.902.384 Prüfwerten (8,05 %). Bei den übrigen Masken schrumpft der NRMSE-Vorteil auf den Patchpixeln gegenüber der Achsenreferenz von 0,062077 auf 0,003846.

| Pfad | Fälle | Pixel auf H | NRMSE | CRPS |
|---|---:|---:|---:|---:|
| Beide Achsen | 479 | 2.376.595 | 0,045535 / 0,049155 | 0,031748 / 0,033730 |
| Eine Achse | 240 | 3.623.652 | 0,039488 / 0,040793 | 0,028292 / 0,029474 |
| Keine Achse, Median | 120 | 8.612 | 0,088877 / 0,146895 | 0,052782 / 0,089539 |
| Scanabbruch, Median | 120 | 1.902.384 | 0,175342 / 0,180939 | 0,113973 / 0,118212 |
| Nur Patches im Fall | 322 | 2.428.852 | 0,036453 / 0,040346 | 0,027310 / 0,029011 |
| Gemischter Fall | 396 | 5.472.919 | 0,077707 / 0,081736 | 0,050610 / 0,053164 |
| Nur Rückfall im Fall | 2 | 9.472 | 0,343660 / 0,343660 | 0,274478 / 0,271712 |
| Patchpixel | 718 | 5.926.655 | 0,052715 / 0,066266 | 0,034968 / 0,043892 |
| ↳ Scanabbruch | 118 | 153.057 | 0,100100 / 0,162177 | 0,059483 / 0,103119 |
| ↳ übrige Masken | 600 | 5.773.598 | 0,043238 / 0,047084 | 0,030065 / 0,032046 |
| Rückfallpixel | 398 | 1.984.588 | 0,102625 / 0,102625 | 0,069561 / 0,069736 |
| ↳ beide Achsen | 151 | 99.823 | 0,094180 / 0,094180 | 0,067621 / 0,067939 |
| ↳ eine Achse | 127 | 135.378 | 0,053961 / 0,053961 | 0,035300 / 0,035967 |
| ↳ ohne Achse, Median | 5 | 60 | 0,253260 / 0,253260 | 0,198248 / 0,196072 |
| ↳ Scanabbruch, Median | 120 | 1.749.327 | 0,181587 / 0,181587 | 0,119816 / 0,119012 |

## PFM-Amplitudenprofile

Die [Profildiagnose](../research/equal_profiles.py) verwendet waagrechte und senkrechte Fenster von 17 Pixeln ohne ursprüngliche Messlücke. Im Referenzprofil muss das tiefste Minimum mittig auf H liegen und das einzige ausgeprägte Minimum sein. [SciPy find_peaks](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.find_peaks.html) prüft das negierte Profil mit einer Mindestprominenz von 10 % der vor Zusatzmaskierung bekannten Bildspannweite. Dieselbe Schwelle gilt für alle Rekonstruktionen. Ein einzelnes Minimum gilt als verbreitert, wenn seine Breite bei halber Prominenz das 1,5-Fache der Referenzbreite übersteigt.

| Methode | Kein ausgeprägtes Minimum | Ein Minimum, nicht verbreitert | Ein verbreitertes Minimum | Mehrere Minima |
|---|---:|---:|---:|---:|
| axes | 13.537 | 11.661 | 1.359 | 1.161 |
| NLM | 15.610 | 10.325 | 941 | 842 |
| equal_axes | 15.165 | 10.995 | 1.162 | 396 |

Auf **27.718 Profilen** erzeugt das Mittel weniger Mehrfachminima als die beiden Einzelverfahren. Gegenüber `axes` bleiben aber häufiger keine ausgeprägten Minima übrig. Von 9.939 Profilen mit je einem Minimum in beiden Einzelverfahren verlieren 42 beim Mitteln das Minimum und zwei zeigen mehrere. Von 8.896 Profilen, bei denen beide Einzelminima innerhalb der Breitentoleranz liegen, werden 19 erst durch das Mittel zu breit. Ein Beispiel für eine zusätzliche Aufspaltung ist `pfm_amplitude/pfm_amplitude_0011/scan_lines/0`.

Ein fehlendes Minimum kann unter die Schwelle gefallen oder aus dem Fenster gewandert sein. Mehrere Minima sind ein Hinweis auf mögliche Doppelkonturen. Die Profile überlappen sich, dieselben Stellen können in mehreren Masken vorkommen. Die Auswertung erfasst die Form des gemessenen Amplitudensignals. Auch die [instrumentelle Auflösung beeinflusst das PFM-Profil](https://arxiv.org/abs/0801.4086). Aus diesen Zahlen lassen sich weder einzelne Domänenwände sicher identifizieren noch intrinsische Wandbreiten bestimmen.

## Feste Regel und Schnittstelle

[STEM-Konfiguration](../configs/equal.json) · [Alle Kanäle](../configs/equal_all.json) · [Adapter](../examples/equal.py)

`equal` mittelt auf STEM den [Fourier-Adapter](fourier.md) aus #50 (`22051c4`) und [NLM](nlm.md) aus #51 (`eff598f`). `equal_axes` mittelt auf allen Kanälen `axes` aus `7873e16` und denselben NLM-Adapter. Es gibt keine Auswahl nach Bild, Maske oder Pfad. Die zweite Regel halbiert die Abweichung von NLM gegenüber `axes` genau dort, wo NLM Patches nutzt. Bei NLM-Rückfall bleibt der Mittelwert von `axes` erhalten. Die kalibrierte Streuung kann sich trotzdem unterscheiden.

Beide Regeln laden trainingsfreie Adapter aus lokalen Experimentdateien. Ein Fall liefert allen Kandidaten dieselbe Maske, sichtbare Werte in Originaleinheiten und denselben Seed. Die API prüft und rundet jeden Mittelwert wie im Einzellauf auf Float32. [NumPy mean](https://numpy.org/doc/stable/reference/generated/numpy.mean.html) mittelt entlang der Kandidatenachse in Float64. Der Runner speichert das Ergebnis in Float32. Das braucht weder einen zusätzlichen Fit wie bei einem [VotingRegressor](https://scikit-learn.org/stable/modules/generated/sklearn.ensemble.VotingRegressor.html) noch neue Pakete. Fehlende oder ungültige Kandidaten lassen den Fall scheitern.

Für den direkten Vergleich erhält jede Methode auf **Calibration** einen eigenen relativen RMSE je Kanal (`constant`). Er skaliert auf dem Zielbild mit der sichtbaren Spannweite. Die Ensemble-Kalibrierung verwendet die Fehler des Mittels. Die Streuungen der Kandidaten und ihre Uneinigkeit gehen nicht ein. `nlm_constant` isoliert den Vergleich der Mittelwerte bei gleichem Kalibrierverfahren. `nlm` zeigt zusätzlich die Distanzkalibrierung aus #14 mit identischen Mittelwerten.

### Übergabe für #34

```python
from examples.equal import load_candidates, run_candidates

members = load_candidates(params["candidates"])  # einmal bei der Initialisierung
predictions = run_candidates(members, x)         # neu für jede Eingabemaske
```

Der Schlüssel ist der Methodenname aus der jeweiligen Experimentdatei. `predictions[name]` enthält die geprüfte `Prediction` samt Pfadmetadaten. Für weitere trainingsfreie `predict`-Adapter wie einen künftigen PatchMatch-Eintrag die Zuordnung in `params.candidates` ergänzen, den gemeinsamen Kanal- und Maskenumfang einhalten und alle dynamischen Module, Konfigurationen und Ressourcen in `sources` eintragen. Dazu die separaten Methoden für den Vergleich ergänzen. Die hier ausgewerteten Listen bleiben eingefroren. Training, Factories als Mitglieder und Checkpoints sind ausgeschlossen, weil deren Fold-Prüfung beim Runner liegt. Die Pfadauswertung unterstützt die beiden hier festgelegten Paare.

## Komplementarität nur auf Train

Der [Train-Vergleich](../research/equal_train.py) bildet je Fall die [Pearson-Korrelation](https://numpy.org/doc/stable/reference/generated/numpy.corrcoef.html) der vorzeichenbehafteten Fehler auf H und mittelt wie bei den übrigen Metriken. Für alle Fälle war die Korrelation definiert. Die Diagnose beeinflusst weder die Liste noch die Gewichte.

| Paar | Train-Fälle | Mittel | Kleinster Maskenwert | Größter Maskenwert |
|---|---:|---:|---|---|
| Fourier + NLM | 330 | 0,9195 | lakes 0,8409 | dropped_pixels 0,9645 |
| axes + NLM | 2.220 | 0,7497 | random_lines 0,6401 | cutoff 0,9481 |

Damit haben die beiden STEM-Verfahren häufig ähnliche Fehler. Die Korrelation allein erfasst deren Größe und systematische Verschiebungen nur unvollständig.

## Reproduktion und Nachweise

[Offline-Anleitung](OFFLINE.md) · [Vertrag](EVALUATION.md) · Methodenstand `3f7e377` mit den vorläufig eingebundenen Abhängigkeiten #50 und #51. Seed 152026, Fold 0, v3-Manifest-SHA-256 `a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615`.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -m pytest -q
python -m trustfill prepare --source challenge/data --root runs/issue-38
for cfg in equal equal_all
do
  python -m research.equal_train --config "configs/$cfg.json" \
    --source challenge/data --root runs/issue-38
done
for mode in quick standard
do
  for cfg in equal equal_all
  do
    python -m trustfill run --config "configs/$cfg.json" --mode "$mode" \
      --source challenge/data --root runs/issue-38 --workers 1 --no-plots
  done
done
for run in runs/issue-38/quick-* runs/issue-38/standard-*
do
  python -m research.equal_report "$run"
done
```

Der letzte Schritt setzt einen eigenen Laufordner mit genau diesen Experimenten voraus. Jede lokale `splits.json` enthält die exakten Falllisten je Rolle. Die folgenden SHA-256-Prüfsummen beziehen sich auf die alphabetisch sortierten Validation-IDs mit einem LF nach jeder ID. Die [Diagnose](../research/equal_report.py) gibt die Prüfsummen für alle drei Rollen und jede Pfadteilmenge aus.

| Vergleich | Train / Calibration / Validation | SHA-256 der Validation-IDs |
|---|---:|---|
| STEM · Quick | 66 / 12 / 6 | `c3e6b44c88fa5eb417c06374a7f5426986f24d4b15e138b6530a4f52cb9046ff` |
| STEM · Standard | 330 / 120 / 120 | `575930a9eaf1a40081ad9b00d4408dd088f3732703d6b0c0d10a48d1c2e1dea3` |
| Alle · Quick | 444 / 60 / 30 | `0ca354ffdd83ba5145fc040dfb8d48bdf216834ea19b6cb6ded49cf6ec602261` |
| Alle · Standard | 2220 / 720 / 720 | `dc6e5098b5c0c4c7c49ae03f8f6a31af147a282cbaf52049b0a4679fa46808bf` |

### Quick · Funktionsprüfung

| Vergleich | Methode | NRMSE ↓ | CRPS ↓ | SSIM ↑ | Abdeckung 90 % | Inferenz |
|---|---|---:|---:|---:|---:|---:|
| STEM · 6 | `axes` | 0,076194 | 0,047244 | 0,6485 | 95,84 % | 0,018 s |
| STEM · 6 | `fourier` | 0,070674 | 0,046883 | 0,6871 | 96,04 % | 0,273 s |
| STEM · 6 | `nlm_constant` | 0,071217 | 0,044379 | 0,6824 | 95,83 % | 0,620 s |
| STEM · 6 | `nlm` | 0,071217 | 0,041698 | 0,6824 | 96,42 % | 0,620 s |
| STEM · 6 | **`equal`** | 0,070500 | 0,045178 | 0,6884 | 95,93 % | 0,913 s |
| Alle · 30 | `axes` | 0,053956 | 0,035899 | 0,6752 | 94,36 % | 0,092 s |
| Alle · 30 | `nlm_constant` | 0,052644 | 0,035118 | 0,6823 | 94,42 % | 3,302 s |
| Alle · 30 | `nlm` | 0,052644 | 0,031392 | 0,6823 | 89,77 % | 3,302 s |
| Alle · 30 | **`equal_axes`** | 0,051514 | 0,034687 | 0,6889 | 94,41 % | 3,511 s |

Ein CPU-Worker mit Python 3.14.4, keine GPU. Die CLI-Zeiten einschließlich Kalibrierung, aller Vergleichsmethoden und Bericht betrugen auf STEM 7,27 s (Quick) und 75,49 s (Standard), auf allen Kanälen 21,55 s und 314,20 s. Die Ensemble-Regeln übernahmen 18 bzw. 90 Rohvorhersagen aus Quick. `axes` und NLM teilten außerdem die identischen STEM-Fälle zwischen beiden Konfigurationen. Deshalb sind die CLI-Zeiten keine Kaltstartmessungen. Die parallele Arbeit an #18 kann die Laufzeiten beeinflussen. Die höchste Prozess-RSS betrug 432,9 MiB im Train-Vergleich und 423,1 MiB bei den Standard-Läufen.

153 Tests bestanden. Alle vier Läufe waren vollständig. Auf Calibration ergab die unabhängige Nachrechnung aus den gespeicherten Einzelmitteln dieselbe relative Streuung. Auf jeder Validation-Maske stimmte das daraus berechnete σ exakt mit dem gespeicherten Float32-Wert überein. Im eigenen Laufordner wurden alle Kandidaten neu berechnet. Erst nach Abgleich von Manifest, Rollen, Seeds, Software und Modellprüfsummen wurden die Ergebnisse mit den früheren Einzelvergleichen abgeglichen. Die Mittelwerte, σ und Pfadmetadaten stimmen mit #9 (`22051c4`) und #14 (`8bf25dc`, derselbe Adapter wie in `eff598f`) exakt überein. Alle Standard-Vorhersagen bleiben lokal.

**Grenzen.** Die vier STEM-Validierungskacheln `stem_0004`, `stem_0008`, `stem_0012` und `stem_0017` gehören zu einer Sammlung aus nur zwei Frames mit unbekannter Einzelzuordnung. Dieselben Ursprungsframes können mehrere Rollen enthalten. Auch bei AFM/PFM sind weitere Abhängigkeiten möglich. KPFM hat zwei Kalibrierbilder aus nur einer Gruppe. Dort fällt die Distanzkalibrierung auf den Kanalwert zurück. Die lokalen Ziele sind ursprünglich sichtbare Messungen mit Zusatzmaske. Es gab keinen offiziellen Serveraufruf.
