# STEM mit Fourier-Modell und Phasenanpassung · #9

**Explorativer Vergleich vom 16.12.2026.** Auf 120 gepaarten STEM-Fällen sinken
NRMSE um 28,1 % und normierter Gauß-CRPS um 31,7 % gegenüber `axes`.
**Nur 9 Fälle nutzen das Gittermodell.** 111 Fälle fallen auf räumliche Glättung
zurück. Auf sie entfallen 96,4 % der summierten NRMSE-Verbesserung.
Der Vergleich bewertet damit das Gesamtverfahren. Er isoliert den Beitrag
der Phasenanpassung nicht.

## Standard · Rotation 1

Die vier Validierungskacheln `stem_0004`, `stem_0008`, `stem_0012` und `stem_0017`
liefern je fünf Realisierungen pro Zusatzmaske. Alle 120 Fall-IDs und Seeds
stimmen paarweise überein. Kleinere Fehler sind besser.

| Zusatzmaske | Rückfälle | NRMSE fourier | NRMSE axes | CRPS fourier | CRPS axes |
|---|---:|---:|---:|---:|---:|
| scan_lines | 20/20 | 0,037443 | 0,043206 | 0,030739 | 0,034549 |
| random_lines | 20/20 | 0,036452 | 0,053061 | 0,030838 | 0,036421 |
| lakes | 20/20 | 0,045252 | 0,045977 | 0,033405 | 0,035979 |
| blobs | 20/20 | 0,037359 | 0,039454 | 0,031101 | 0,034027 |
| dropped_pixels | 20/20 | 0,034957 | 0,037373 | 0,030412 | 0,033420 |
| cutoff | 11/20 | 0,258746 | 0,407477 | 0,168228 | 0,301285 |
| **STEM** | **111/120** | **0,075035** | **0,104425** | **0,054120** | **0,079280** |

Bei den neun Gitterfits beträgt der mittlere NRMSE 0,325116 gegenüber 0,339116
für `axes`, bei den 111 Rückfällen 0,054758 gegenüber 0,085396. Die Teilmengen
unterscheiden sich in der Schwierigkeit. Alle Gitterfits betreffen `cutoff`.
Bei `stem/stem_0004/lakes/2` schneidet die Glättung mit 0,057609 schlechter
ab als `axes` mit 0,050556.

Beide Methoden verwenden `constant`, getrennt auf den 120 Calibration-Fällen
von vier Kacheln bestimmt. Die Streuung ist innerhalb eines Bildes konstant.
Die 90-%-Abdeckung liegt für `fourier` insgesamt bei 92,8 %, bei `cutoff`
jedoch nur bei 57,4 %. Bei `stem/stem_0012/cutoff/2` steigt der NRMSE trotz
Gitterfit von 0,0443 in den ersten vier Zeilen auf 0,4823 in Tiefe 33–105.
Dort deckt das Intervall nur noch 6,0 % der zurückgehaltenen Messwerte ab.

Die 19 STEM-Kacheln stammen aus **zwei Frames** (15 + 4), die Einzelzuordnung fehlt.
Die operativen Folds können denselben Ursprungsframe enthalten. Bewertet wird nur
die Zusatzmaske H auf zuvor sichtbaren Pixeln. Aussagen zu unabhängigen Frames
oder zur ursprünglichen Lücke lassen sich daraus nicht ableiten.

## Methode und Phasenkontrolle

- Der [Adapter](../examples/fourier.py) standardisiert nur sichtbare Werte.
  Für die Peaksuche entfernt er einen langsamen Hintergrund und fenstert den
  gemessenen Ausschnitt mit einem [Tukey-Fenster](https://docs.scipy.org/doc/scipy/reference/generated/scipy.signal.windows.tukey.html).
  Die [2D-FFT](https://docs.scipy.org/doc/scipy/reference/generated/scipy.fft.fft2.html)
  der gewichteten Sichtbarkeit macht Aliase erkennbar. Ab 0,2 der
  Gleichkomponente scheidet ein Peak aus. Über 0,85 außerhalb des Bereichs
  um den Ursprung gilt die Abtastung als mehrdeutig. Jede akzeptierte
  Schwingung wird unter demselben Fenster abgezogen, bevor die nächste
  geprüft wird. Zum Einfluss ungleichmäßiger
  Abtastung siehe [VanderPlas](https://arxiv.org/abs/1703.09824).
- Der Adapter verfeinert die Peaklage zwischen den FFT-Stützstellen. Bis zu
  zwölf Frequenzen kommen infrage. Ihre Phase muss in mindestens drei von
  vier Quadranten übereinstimmen. Für das Gitter sind mindestens
  zwei Richtungen mit einem absoluten Kosinus des Zwischenwinkels ≤ 0,92 nötig.
  Ein [regularisierter linearer Fit](https://numpy.org/doc/stable/reference/generated/numpy.linalg.solve.html)
  passt Offset, Sinus und Kosinus gemeinsam an den Beobachtungen an.
  Eine zweite, entlang der Scanrichtung gewichtete Anpassung (σ = 4 Zeilen)
  lässt die Phase lokal variieren. Hinter der letzten Messung wird das Mittel
  der letzten acht beobachteten Zeilenkoeffizienten fortgesetzt. Stark schwankende
  Komponenten klingen schneller ab. Ein geglättetes Residuum ergänzt lokale
  Unterschiede. Zur Bedeutung der Phase siehe [Hÿtch et al.](https://doi.org/10.1016/S0304-3991(98)00035-7).
- **Rückfall** bei zu wenig Stützstellen, mehrdeutiger Abtastung, zu wenigen
  stabilen Peaks oder fast parallelen Richtungen. Dann werden nur sichtbare
  Messungen mit [Gauß-Filtern](https://docs.scipy.org/doc/scipy/reference/generated/scipy.ndimage.gaussian_filter.html)
  über vier Skalen (σ = 24, 8, 3 und 1,3 Pixel) gemittelt, jeweils normiert
  über die lokale Stütze. Ohne nahe Stütze bleibt die gröbere Schätzung,
  in großer Entfernung der sichtbare Mittelwert. Konstante Bilder bleiben
  konstant. Alle Rückfälle in der Validierung hatten den Grund `weak_peaks`.

**Phasenbeispiel.** Für `stem/stem_0008/cutoff/0` liegt der erste Peak bei
(fᵧ, fₓ) = (0,001349, 0,069616) Zyklen/Pixel. Die globale Phase im sichtbaren
Bereich ist 1,403 rad für A cos(2π f·r + φ) mit Ursprung links oben.
Auf H ergibt ein separater Fit derselben Frequenz 1,297 rad für die Vorhersage
und 1,025 rad für die Referenz. Der absolute zirkuläre Abstand beträgt
0,272 rad, der Median über die neun Gitterfälle 0,402 rad. Bei schwachem
Kontrast ist dieser einzelne Phasenwert empfindlich. Die [Tests](../tests/test_fourier.py)
prüfen zusätzlich bekannte Frequenzen und Phasen, Zeilendrift, Aliase,
verdeckte Werte und die Rückfallregel.

## Reproduktion und lokale Übergabe

[Konfiguration](../configs/fourier.json) und Adapter auf Commit `04045ac`,
Seed 152026, Python 3.14.4 mit [Offline-Paketen](../requirements-eval.txt).
Parameterwahl nur auf den elf Train-Kacheln. Kein Checkpoint, keine externen
Ressourcen. Aus dem Repository-Stamm mit aktivierter Umgebung ausführen.
Bei getrennter Datenablage `SOURCE` und `OUT` entsprechend setzen.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
SOURCE=challenge/data
OUT=runs/issue-9
python -m trustfill prepare --source "$SOURCE" --root "$OUT"
test "$(cat "$OUT/dataset/manifest.sha256")" = a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615 || exit 1
python -m pytest -q
python -m trustfill run --config configs/fourier.json --mode quick --workers 1 --source "$SOURCE" --root "$OUT"
python -m trustfill run --config configs/fourier.json --mode standard --workers 1 --source "$SOURCE" --root "$OUT"
```

| Lauf | Paare | Rückfälle | NRMSE fourier / axes | CRPS fourier / axes | Inferenz fourier / axes |
|---|---:|---:|---:|---:|---:|
| Quick · Funktionsprüfung | 6 | 5 | 0,070674 / 0,076194 | 0,046883 / 0,047244 | 0,261 / 0,018 s |
| Standard | 120 | 111 | 0,075035 / 0,104425 | 0,054120 / 0,079280 | 5,118 / 0,396 s |

Die Inferenzzeiten summieren `inference_s` auf Validation einschließlich der
ursprünglichen Zeiten für Cachetreffer. Quick nutzt `stem_0008` mit Replikat 0
und zwölf Calibration-Fälle. Standard übernimmt pro Methode 18 Rohvorhersagen
aus Quick und kalibriert neu. Beide Methoden zusammen einschließlich Berichten
und Abbildungen benötigten 7,93 s in Quick und 14,91 s in Standard auf einem
Ryzen 7 5800X (ein Worker, Spitzen-RSS 473 MiB, keine GPU).

Die lokalen Laufnamen sind `quick-1ba03b7aad82e10f` und `standard-d7a6e5fb9e14fbb4`.
Je nach Umgebung kann der Hash abweichen. In `reports/*/datasets.csv` die
STEM-Zeilen und in `groups.csv` die sechs Masken verwenden. `results.json`
verweist auf die vollständigen lokalen Vorhersagen. Die sortierten Standard-IDs
(eine je Zeile, LF einschließlich letztem Zeilenende) haben SHA-256
`575930a9eaf1a40081ad9b00d4408dd088f3732703d6b0c0d10a48d1c2e1dea3`.

Die folgende Diagnose vergleicht fertige Vorhersagen mit der lokalen Referenz
auf H und berechnet die Phasenabweichung nach der Auswertung. Den ausgegebenen
Standard-Lauf einsetzen.

```bash
python - "$OUT/standard-d7a6e5fb9e14fbb4" <<'PY'
import json, sys
from pathlib import Path
import numpy as np
from trustfill import data

run = Path(sys.argv[1])
info = json.loads((run / "run.json").read_text())
digest, cases = data.load(Path(info["source"]), run.parent / "dataset")
assert digest == info["manifest"]
lookup = {c.case_id: c for c in cases}
errors, fallbacks = [], 0
for row in json.loads((run / "results.json").read_text()):
    if row["method"] != "fourier":
        continue
    case = lookup[row["case_id"]]
    with np.load(row["prediction"], allow_pickle=False) as archive:
        meta = json.loads(str(archive["metadata"]))
        if meta["fallback"]:
            fallbacks += 1
            continue
        fy, fx = meta["frequency_yx"][0]
        y, x = np.nonzero(case.holdout)
        theta = 2 * np.pi * (fy * y + fx * x)
        design = np.column_stack([np.ones_like(theta), np.cos(theta), np.sin(theta)])
        values = np.column_stack([archive["mean"][y, x], case.truth[y, x]])
        _, a, b = np.linalg.lstsq(design, values, rcond=None)[0]
        predicted, reference = np.arctan2(-b, a)
        errors.append(abs(np.angle(np.exp(1j * (predicted - reference)))))
        print(case.case_id, fy, fx, meta["phase_rad"][0], predicted, reference)
print("Rückfälle", fallbacks, "Gitterfits", len(errors), "Median [rad]", np.median(errors))
PY
```
