# Gemeinsame Vorhersagen für #39, #40 und #61

Der lokale Index liegt unter `$BANK/strongweight/oof/index.json`. `BANK` ist der Laufordner von #61, `SOURCE` das gemeinsame lokale Datenverzeichnis. Alle fünf Folds zusammen umfassen 3.660 Fälle mit je `axes`, `patch_smooth`, `nlm`, `patch`, `harmonic`, `biharmonic` und `tv`. Nur auf den 570 STEM-Fällen ist zusätzlich `fourier` vorhanden. Das ergibt 26.190 Float32-Mittelwerte in Originaleinheiten. Manifest v3 `a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615`, Seed 152026.

## Lesen

Im Projektstamm genügt für den Zugriff [research/strongweight_oof.py](../research/strongweight_oof.py) zusammen mit dem Stand von #37 auf `main`. Die zusätzlichen Adapter müssen für das Lesen der Mittelwerte nicht installiert sein. Index und Quelldateien bleiben lokal und unverändert. `root` ist der Ordner **oberhalb** von `strongweight/`. Der eigene Ausgabelauf hat einen separaten Ordner.

```python
import os
from pathlib import Path
from research import lookup_oof, strongweight_oof as bank

root = Path(os.environ["BANK"])
cases = lookup_oof.dataset(Path(os.environ["SOURCE"]), root)
fold = 0
for case, members in bank.inner_rows(root, cases, "full", fold):
    # Nur Train, hier Folds 2–4. Die Lernziele liegen auf H dieser Train-Fälle.
    harmonic = bank.load_mean(root, members["harmonic"])
    target = case.truth[case.holdout]
    residual = harmonic[case.holdout].astype(float) - target
    train_nrmse = members["harmonic"]["nrmse"]
    break
```

- `inner_rows(root, cases, mode, fold)` prüft die Gruppentrennung und öffnet ausschließlich Train-Partitionen. `mode` ist `quick`, `standard` oder `full`. Quick nutzt nur Replikat 0. Der Katalog unter `bank.read_index(root)["catalog"]` enthält Commits, Parameter und Datei-Prüfsummen.
- Erst nach dem Einfrieren der Regel darf der **Auswerter** mit `bank.evaluation_rows(root, cases, "full", fold, role)` die Mittelwerte für `role="calibration"` oder `"validation"` laden. Die Einzelfehler der Kandidaten bleiben dabei verborgen. Kalibriere jede neue Kombination auf Fold `(fold + 1) % 5`, bewerte sie auf Fold `fold`. Kein Übernehmen fremder Streuungen.
- Die eigentliche Inferenz verwendet ausschließlich das maskierte `Input`. Der Index gehört nicht in den Adapter. Insbesondere müssen innere Prüfmasken neue Vorhersagen auslösen. Keine Fall-IDs, Rollen oder Fehler als Inferenzmerkmale. `load_mean` prüft Form und Inhalt per SHA-256 und lädt kein σ.
- Die Partitionen trennen die aktuell bekannten Gruppen. Frühere Parameterwahl der Basismethoden auf Train 0 und die 19 STEM-Kacheln aus nur zwei Frames schränken die Aussage ein. Folds 2–4 sind beschreibend. Bei TV bleibt bei Erreichen des Iterationslimits das letzte Iterat erhalten.

## Aufbau auf dem Branch von #61

`LOOKUP` zeigt auf den fertigen [Laufordner aus #37](lookup.md) mit beiden Full-Läufen und `lookup/oof/`. `HARMONIC` zeigt auf die separat geprüfte Ergänzung mit `axes` und `harmonic` aus #58 in gleichem Indexformat. Der Aufbau liest die Quellordner und schreibt nur unter `BANK`. Der Index legt unter `strongweight/sources/` zwei lokale Verzeichnisverweise an. Wird ein Quellordner verschoben, müssen die Verweise auf denselben Inhalt zeigen.

```bash
export OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
python -m trustfill prepare --source "$SOURCE" --root "$BANK"
python -m research.strongweight_generate --source "$SOURCE" --root "$BANK" --threads 3
python -m research.strongweight_oof --source "$SOURCE" --root "$BANK" \
  --lookup "$LOOKUP" --harmonic "$HARMONIC"
python -m pytest -q tests/test_strongweight_oof.py
```

[Generierung](../research/strongweight_generate.py) berechnet ausschließlich die neuen Verfahren aus #54 und #57. Die Pilotmessung auf je einem Train-0-Fall pro Zelle ergab für TV nach Fallzahl gewichtet rund 21 Minuten bei einem Thread, unter der Grenze von 60 Minuten. Vier Fälle erreichten das Iterationslimit. Der Index prüft die vorliegenden Läufe gegen Code, Software, Parameter, Manifest, Rollen, Seeds und gespeicherte Fallzeilen. Er gleicht Messwerte, neu berechnete NRMSE, Prüfsummen der Mittelwerte, Zusatzmasken und alle überlappenden `axes`-Vorhersagen ab. Ein geänderter Adapter oder Kandidatensatz benötigt eine neue Prüfung. Die fünf Partitionsdateien enthalten lokale Verweise, Prüfsummen und Train-Zielwerte für die jeweils zulässigen Rotationen. Keine Arrays, Indizes oder lokalen Pfade veröffentlichen.

Für einen Neuaufbau ohne den vorhandenen harmonischen Ergänzungsindex kann `--harmonic` direkt auf das frisch erzeugte Full-Verzeichnis zeigen. Dafür dieselbe Umgebung wie für #37 und einen eigenen Laufordner verwenden. Die Full-Konfiguration lässt sich aus der unveränderten Konfiguration von #58 ableiten.

```bash
python -c 'from pathlib import Path; from trustfill.storage import save_json; from research.strongweight_generate import experiment; import sys; save_json(Path(sys.argv[1]), experiment("harmonic"))' "$HROOT/harmonic-full.json"
python -m trustfill prepare --source "$SOURCE" --root "$HROOT"
python -m trustfill run --source "$SOURCE" --root "$HROOT" --mode full \
  --config "$HROOT/harmonic-full.json" --workers 1 --no-plots
```
