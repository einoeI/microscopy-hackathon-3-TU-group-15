# STEM mit Fourier-Modell und Phasenanpassung · #9

**Der Vergleich mit reiner Glättung fällt je nach Kacheln und Masken anders aus.**
In Fold 0 ist die Glättung auf allen neun Gitterfällen besser. In Fold 1 hat der
Gitterfit in 84 von 90 Paaren den niedrigeren NRMSE. In allen fünf Folds
liegen der vollständige Adapter und die reine Glättung im mittleren NRMSE
vor `axes`. Die Folds 2–4 enthalten die Kacheln der Parameterwahl.

## Fünf Rotationen mit eingefrorener Methode

Die Folds sind nullbasiert. Fold 0 entspricht Rotation 1 im
[Auswertungsvertrag](EVALUATION.md). Jede der 19 Kacheln kommt einmal in
Validation vor, mit sechs Zusatzmasken und jeweils fünf Replikaten. Für alle
570 Fälle stimmen Fall-ID, Seed und Zielpixel H paarweise überein. Die Tabellen
zeigen Mittelwerte der Fallmetriken. Kleinere Fehler sind besser.

**Alle Fälle.** `fourier` bezeichnet den vollständigen Adapter einschließlich
Rückfall. Für die Kontrolle lief die reine Mehrskalen-Gaußglättung auf jeder
sichtbaren Eingabe. In den 231 Rückfällen sind ihre Vorhersagen mit denen des
Adapters bitgleich. Für `fourier` und `axes` wurde die Streuung je Rotation
getrennt auf Calibration bestimmt (`constant`). Dafür dienen jeweils die
Kacheln des nächsten Folds, nach Fold 4 wieder Fold 0. Für die Glättung
vergleichen wir nur den NRMSE.

| Fold | Validation-Kacheln | Gitter / Fälle | NRMSE fourier / Glättung / axes | CRPS fourier / axes | Inferenz fourier / axes (s) |
|---:|---|---:|---:|---:|---:|
| 0 | 0004, 0008, 0012, 0017 | 9/120 | 0,075035 / 0,071675 / 0,104425 | 0,054120 / 0,079280 | 5,415 / 0,396 |
| 1 | 0000, 0003, 0010, 0011 | 90/120 | 0,098860 / 0,103174 / 0,111783 | 0,057615 / 0,065968 | 4,705 / 0,404 |
| 2 | 0001, 0015, 0018 | 60/90 | 0,094658 / 0,099689 / 0,109702 | 0,056873 / 0,067284 | 3,837 / 0,289 |
| 3 | 0006, 0009, 0013, 0014 | 90/120 | 0,090972 / 0,096852 / 0,110948 | 0,055828 / 0,070390 | 5,310 / 0,373 |
| 4 | 0002, 0005, 0007, 0016 | 90/120 | 0,082707 / 0,089299 / 0,096924 | 0,059000 / 0,071700 | 4,886 / 0,430 |

**Nur Fälle mit Gitterfit.** Auf den 339 Fällen mit akzeptiertem Gitter
vergleichen wir den Fit einschließlich Phasenkorrektur und geglättetem
Residuum mit der reinen Glättung und `axes`. Als Sieg zählt ein strikt
niedrigerer NRMSE des Fits gegenüber der Glättung. Die letzte Spalte
beschränkt diesen Vergleich auf die Maske `cutoff`.

| Fold | NRMSE Gitterfit | NRMSE Glättung | NRMSE axes | Siege des Fits | Davon bei cutoff |
|---:|---:|---:|---:|---:|---:|
| 0 | 0,325116 | 0,280311 | 0,339116 | 0/9 | 0/9 |
| 1 | 0,106249 | 0,112000 | 0,123458 | 84/90 | 10/15 |
| 2 | 0,107102 | 0,114649 | 0,126076 | 60/60 | 10/10 |
| 3 | 0,094304 | 0,102144 | 0,110835 | 86/90 | 11/15 |
| 4 | 0,091980 | 0,100770 | 0,109398 | 89/90 | 14/15 |

### Was die Kacheln belegen

- **Fold 0** war die ursprüngliche Validation. Alle neun Gitterfälle stammen
  aus `cutoff`, zwei von `0004`, fünf von `0008` und zwei von `0012`. Auf `0017`
  greift durchgehend die Glättung. Auch die spätere Sichtung der Peakstärken
  dieser vier Kacheln führte zu keiner Änderung.
- **Fold 1** umfasst die Kalibrierkacheln von Fold 0. Auf `0000`, `0003` und `0010` akzeptiert
  der Adapter jeweils alle 30 Fits. Davon gewinnen 27, 28 und 29. Auf `0011`
  greift immer die Glättung. Fünf der sechs Niederlagen betreffen `cutoff`,
  eine betrifft `blobs`. Selbst bei Beschränkung auf `cutoff` liegt der Fit
  hier im Mittel vorn (0,119265 gegenüber 0,121393 für die Glättung).
- **Folds 2–4** enthalten genau die elf Train-Kacheln der ursprünglichen
  Parameterwahl. Ihre Ergebnisse sind rein beschreibend. In Replikat 0
  erkennt der Adapter auf diesen Kacheln in 48 von 66 Fällen ein Gitter.
  Der Fit gewinnt alle 48 Paare (NRMSE 0,096429 gegenüber 0,104131).

**War Fold 1 ungesehen?** Die erhaltenen Skripte zur Parameterwahl für #9
verwenden nur `data.select(cases, "standard", 0, "train")`. Keine der vier
Kacheln von Fold 1 gehört dazu. Der Methodenstand `04045ac` lag vor Quick und
Standard fest. Die spätere Änderung am Adapter in `22051c4` betrifft nur die
Typprüfung von `phase_sigma`. Für die Parameterwahl ist keine Sichtung der
vier Einzelbilder dokumentiert. Die IDs und Rollen waren bekannt. Eine frühere
Sichtung lässt sich nicht ausschließen.

Zur Kalibrierung von Fold 0 dienten in Quick `0003` und `0011`, in Standard
alle vier Kacheln. Die aggregierten Kalibrierwerte wurden geprüft. Für beide
Methoden lagen alle 120 Rohvorhersagen von Fold 1 bereits vor. Der Runner hat
die Streuung für Fold 1 auf den drei Kacheln von Fold 2 neu bestimmt.

**Grenze des Vergleichs.** Die 19 Kacheln stammen aus nur zwei Frames (15 + 4).
Die Zuordnung fehlt. Kacheln eines Frames können in mehreren Rollen vorkommen.
Auch die vier Kacheln von Fold 0 lassen sich keinem Frame sicher zuordnen.
Wiederholte Masken derselben Kachel sind abhängig. Alle Ergebnisse sind
explorativ und erlauben keine Aussage über unabhängige Frames oder die
ursprüngliche Lücke. Bewertet wird nur H auf zuvor sichtbaren Pixeln.

## Standard im Detail · Fold 0 (Rotation 1)

Auf den 120 Fällen von Fold 0 sinkt der NRMSE gegenüber `axes` um 28,1 %,
der normierte Gauß-CRPS um 31,7 %. Die 111 Rückfälle auf die Glättung
tragen hier 96,4 % zum summierten NRMSE-Gewinn gegenüber `axes` bei.
Dieser Anteil gilt nur für Fold 0.

| Zusatzmaske | Rückfälle | NRMSE fourier | NRMSE axes | CRPS fourier | CRPS axes |
|---|---:|---:|---:|---:|---:|
| scan_lines | 20/20 | 0,037443 | 0,043206 | 0,030739 | 0,034549 |
| random_lines | 20/20 | 0,036452 | 0,053061 | 0,030838 | 0,036421 |
| lakes | 20/20 | 0,045252 | 0,045977 | 0,033405 | 0,035979 |
| blobs | 20/20 | 0,037359 | 0,039454 | 0,031101 | 0,034027 |
| dropped_pixels | 20/20 | 0,034957 | 0,037373 | 0,030412 | 0,033420 |
| cutoff | 11/20 | 0,258746 | 0,407477 | 0,168228 | 0,301285 |
| **STEM** | **111/120** | **0,075035** | **0,104425** | **0,054120** | **0,079280** |

### Gepaarte Kontrolle des Gitterpfads

Auf den neun `cutoff`-Fällen mit erkanntem Gitter liegt der NRMSE des Fits
im Mittel um 0,044805 über dem der Glättung.

| Mittlerer NRMSE | Nur Gaußglättung | Adapter mit Gitterauswahl | axes |
|---|---:|---:|---:|
| 9 Fälle mit Gitterfit | 0,280311 | 0,325116 | 0,339116 |
| 111 Fälle mit Rückfall | 0,054758 | 0,054758 | 0,085396 |
| Alle 120 Standardfälle | **0,071675** | 0,075035 | 0,104425 |

Bei `stem/stem_0004/lakes/2` schneidet die Glättung mit 0,057609 schlechter
ab als `axes` mit 0,050556.

Die 90-%-Abdeckung liegt für `fourier` in Fold 0 insgesamt bei 92,8 %, bei `cutoff`
jedoch nur bei 57,4 %. Bei `stem/stem_0012/cutoff/2` steigt der NRMSE trotz
Gitterfit von 0,0443 in den ersten vier Zeilen auf 0,4823 in Tiefe 33–105.
Dort deckt das Intervall nur noch 6,0 % der zurückgehaltenen Messwerte ab.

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
  konstant. Über alle fünf Folds entfallen 195 Rückfälle auf `weak_peaks`
  und 36 auf `collinear`. In Fold 0 waren es ausschließlich `weak_peaks`.

**Phasenbeispiel.** Für `stem/stem_0008/cutoff/0` liegt der erste Peak bei
(fᵧ, fₓ) = (0,001349, 0,069616) Zyklen/Pixel. Die globale Phase im sichtbaren
Bereich ist 1,403 rad für A cos(2π f·r + φ) mit Ursprung links oben.
Auf H ergibt ein separater Fit derselben Frequenz 1,297 rad für die Vorhersage
und 1,025 rad für die Referenz. Der absolute zirkuläre Abstand beträgt
0,272 rad. Der Median über die neun Gitterfälle von Fold 0 beträgt 0,402 rad.
Bei schwachem Kontrast ist dieser einzelne Phasenwert empfindlich. Die [Tests](../tests/test_fourier.py)
prüfen zusätzlich bekannte Frequenzen und Phasen, Zeilendrift, Aliase,
verdeckte Werte und die Rückfallregel.

## Reproduktion und lokale Übergabe

Erstmessung am 16.12.2026 mit [Konfiguration](../configs/fourier.json)
und Adapter auf Commit `04045ac`, Seed 152026, Python 3.14.4 mit
[Offline-Paketen](../requirements-eval.txt).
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
| Standard · Fold 0 | 120 | 111 | 0,075035 / 0,104425 | 0,054120 / 0,079280 | 5,118 / 0,396 s |

Die Inferenzzeiten der Erstmessung summieren `inference_s` auf Validation
einschließlich der ursprünglichen Zeiten für Cachetreffer. Quick nutzt
`stem_0008` mit Replikat 0 und zwölf Calibration-Fälle. Standard übernahm bei
der Erstmessung pro Methode 18 Rohvorhersagen aus Quick und kalibrierte neu.
Beide Methoden zusammen einschließlich Berichten und Abbildungen benötigten 7,93 s in Quick und 14,91 s in Standard auf einem
Ryzen 7 5800X (ein Worker, Spitzen-RSS 473 MiB, keine GPU).

Die erste Messung liegt in `quick-1ba03b7aad82e10f` und `standard-d7a6e5fb9e14fbb4`.
Die Typprüfung für `phase_sigma` ändert den Adapter-Hash. Die zugehörigen Läufe
heißen `quick-cad1382a51389391` und `standard-afedb45dc652ab21`. Zum Vergleich
der beiden Standardläufe dient die SHA-256 der 120 `fourier`-Vorhersagen
(nach Fall-ID sortiert, je Fall `mean` gefolgt von `std`, Float32 little-endian
in C-Reihenfolge) `3cd11a4279791474904200fb4d4843c26a39237d466b8f8c0450f6792d647908`.

Je nach Umgebung können die Laufnamen abweichen. In `reports/*/datasets.csv` die
STEM-Zeilen und in `groups.csv` die sechs Masken verwenden. `results.json`
verweist auf die vollständigen lokalen Vorhersagen. Die sortierten Standard-IDs
(eine je Zeile, LF einschließlich letztem Zeilenende) haben SHA-256
`575930a9eaf1a40081ad9b00d4408dd088f3732703d6b0c0d10a48d1c2e1dea3`.

### Fünf Rotationen nachrechnen

Für den Vergleich über fünf Folds wurde der Standard-Lauf von `22051c4` für Fold 0
weiterverwendet. Für jeden weiteren Fold `k` erhielt
[`runner.run_method`](../trustfill/runner.py) die unveränderte Standard-Konfiguration
mit `identity["folds"] = [k]`. Der Runner ruft damit `split(cases, config, fold=k)`
auf und kalibriert jede Methode neu. Alle drei Rollen stimmen in jedem Fold
Fall für Fall mit `full` überein. Das wurde vor der Auswertung geprüft.
Adapter, Auswahlregel, Schwellen, Parameter und Runner blieben unverändert.

Die erste Tabelle summiert `inference_s` der Validation einschließlich der
gespeicherten Zeiten für Cachetreffer. Für Fold 0 stammt die Zeit aus dem
Nachlauf mit Typprüfung. Die vier zusätzlichen Rotationen benötigten zusammen
22,93 s einschließlich Datenprüfung und Berichten, die separate Kontrolle
aller 570 Fälle mit Nachrechnung der neun Metriken 19,20 s. Spitzen-RSS
461 MiB bei einem CPU-Worker. Alle 1.140 Vorhersagen bleiben lokal.

Die CLI wählt bei `run --mode standard` nur Fold 0. Für dieselben fünf
Fallauswahlen in einem Lauf dient `--mode full`. Beim Nachrechnen unten
den ausgegebenen Laufordner einsetzen. Alternativ akzeptiert die Diagnose
die fünf einzelnen Standard-Ordner als Argumente.

```bash
python -m trustfill run --config configs/fourier.json --mode full --workers 1 --no-plots --source "$SOURCE" --root "$OUT"
python - "$OUT/full-<Hash>" <<'PY'
import json, sys
from pathlib import Path
import numpy as np
from examples.fourier import _smooth
from trustfill import adapters, data, runner

runs = [Path(p) for p in sys.argv[1:]]
info = json.loads((runs[0] / "run.json").read_text())
digest, cases = data.load(Path(info["source"]), runs[0].parent / "dataset")
cfg = dict(info["config"], mode="standard")
rows = {}
for run in runs:
    meta = json.loads((run / "run.json").read_text())
    assert meta["manifest"] == digest and meta["models"] == info["models"]
    assert dict(meta["config"], mode="standard") == cfg
    for r in json.loads((run / "results.json").read_text()):
        key = (r["fold"], r["case_id"], r["method"])
        assert key not in rows and r["status"] == "ok"
        rows[key] = r

assert len(rows) == 1140
params = cfg["methods"]["fourier"]["params"]
errors = []
for k in range(5):
    pairs = []
    for c in runner.split(cases, cfg, fold=k)["validation"]:
        f, a = (rows[k, c.case_id, m] for m in ("fourier", "axes"))
        inp = adapters.make_input(c, params, cfg["seed"])
        assert inp.seed == f["seed"] == a["seed"]
        visible = ~inp.mask
        obs = inp.image[visible].astype(float)
        z = np.zeros(visible.shape)
        z[visible] = (obs - obs.mean()) / obs.std()
        smooth = obs.mean() + obs.std() * _smooth(z, visible)
        mean = adapters.checked_array(np.clip(smooth, obs.min(), obs.max()), inp, "mean")
        h = c.holdout
        residual = (mean[h] - c.truth[h].astype(float)) / f["data_range"]
        score = np.sqrt(np.mean(residual**2))
        with np.load(f["prediction"], allow_pickle=False) as archive:
            meta = json.loads(str(archive["metadata"]))
            fit = meta["fallback"] is None
            if not fit:
                assert mean.tobytes() == archive["mean"].tobytes()
            if k == 0 and fit:
                fy, fx = meta["frequency_yx"][0]
                y, x = np.nonzero(h)
                theta = 2 * np.pi * (fy * y + fx * x)
                design = np.column_stack([np.ones_like(theta), np.cos(theta), np.sin(theta)])
                values = np.column_stack([archive["mean"][h], c.truth[h]])
                _, u, v = np.linalg.lstsq(design, values, rcond=None)[0]
                pred, ref = np.arctan2(-v, u)
                errors.append(abs(np.angle(np.exp(1j * (pred - ref)))))
                if c.case_id == "stem/stem_0008/cutoff/0":
                    print(c.case_id, fy, fx, meta["phase_rad"][0], pred, ref)
        pairs.append([f["nrmse"], score, a["nrmse"], f["crps"], a["crps"], fit])
    values = np.array(pairs)
    used = values[:, 5].astype(bool)
    lattice = values[used, :3]
    print(k, len(lattice), "/", len(pairs), values[:, :5].mean(axis=0),
          lattice.mean(axis=0), sum(lattice[:, 0] < lattice[:, 1]))
    if k == 0:
        gain = values[:, 2] - values[:, 0]
        print("Gewinnanteil der Rückfälle", gain[~used].sum() / gain.sum())
print("Median des absoluten Phasenfehlers in Fold 0 [rad]", np.median(errors))
PY
```
