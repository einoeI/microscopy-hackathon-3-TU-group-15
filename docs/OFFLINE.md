# Trust the Fill lokal evaluieren

Alle Befehle ab Repository-Stamm. Die fünf NPZ-Dateien und fünf Manifeste des Teams müssen unter `challenge/data/` liegen. Für einen anderen Pfad bei `prepare` und `run` jeweils `--source PFAD` angeben. Der Client wird ausschließlich mit `load_data` am lokalen Pfad verwendet. Die vollständigen Referenzbilder bleiben bis zum Vorliegen numerischer Arrays separat.

## Umstieg auf Benchmark v3

**Alle Methoden neu rechnen.** Der alte Stand mit Manifest `cf81fe52…` trennte ähnliche Bilder und nutzte ein abweichendes SSIM-Fenster. Vorhandene Ergebnisse aufbewahren. Bei einem bisherigen Checkout in den folgenden Befehlen für `prepare` und `run` jeweils `--root runs/v3` ergänzen. Auch bestehende Umgebungen mit `python -m pip install -r requirements-eval.txt` aktualisieren. Checkpoints aus einer anderen Aufteilung nur verwenden, wenn sämtliche damaligen Trainingsbilder auch im aktuellen Train liegen.

## Erster Lauf

Python 3.12 oder neuer, getestet auf Python 3.14.11 (macOS arm64). Bei einer anderen unterstützten Version den ersten Befehl entsprechend anpassen. Für die Offline-Pipeline genügen die Pakete in [requirements-eval.txt](../requirements-eval.txt). Nach Installation laufen Generator, Methoden und Berichte lokal.

```bash
python3.14 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-eval.txt
python -m trustfill prepare
python -m trustfill run --mode quick
python -m trustfill run --mode standard --workers 4
python -m trustfill run --mode full --workers 4
python -m pytest -q
```

Der letzte ausgegebene Report-Pfad enthält `overall.csv`. Mit fünf Referenzvarianten entstehen bei Quick 150, bei Standard 3.600 und bei Full 18.300 Validierungsvorhersagen. Die effektiven Fallzahlen gelten für das gemeinsame Manifest. Für Full mit diesen fünf Referenzen rund 13 GB Platz inklusive Rohcache einplanen. Samples können den Bedarf deutlich erhöhen. `--workers` parallelisiert Methoden auf der CPU. Auf einer GPU mit einem Prozess beginnen.

| Modus | Verwendung |
|---|---|
| quick | Rotation 1, ein Validierungsbild und bis zu zwei Kalibrierbilder je Kanal, je erste Zusatzmaske pro Typ. Train nutzt Replikat 0. Die 30 Validierungsfälle testen die Integration. |
| standard | Rotation 1 mit 74 Train-, 24 Calibration- und 24 Validation-Bildern, je 30 Fälle. Dies ist der gemeinsame Entwicklungsvergleich. |
| full | Alle fünf Rotationen. Jedes Bild liefert einmal OOF-Vorhersagen für alle 30 Fälle. Kalibrierung und gegebenenfalls Training pro Rotation neu bestimmen. |
| exploratory | Gleiche Abdeckung wie Full, für trainingsfreie Methoden ohne Checkpoint. Ränge sind wie bei Quick diagnostisch. |

**Die Vergleichseinheit ist ein Paar aus Kanal und Zusatzmaskentyp.** Ein einzelnes Bild hat sechs Aufgaben mit je fünf Wiederholungen. Lokale Fehler betreffen nur ursprünglich sichtbare Messungen. Full nach Methodenwahl auf denselben Aufnahmen ist keine unabhängige Testschätzung.

## Gemeinsame Fälle und Gruppierung

`prepare` erzeugt `runs/dataset/{manifest.json,manifest.sha256,masks.npz}`. Beim erneuten Aufruf prüft es vorhandene Fälle. Seed 152026 erzeugt für die zehn lokalen Originaldateien 3.660 Fälle ohne Auslassungen. Erwartete Manifest-SHA-256 auf dem geprüften Stand ist `a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615`. Vor direkten Vergleichen Hash und Fall-IDs abgleichen. Auch anders gepackte Originaldateien können den Hash ändern. Abweichungen vor dem Vergleich klären.

Die Originalmaske M bleibt in der Challenge-Datei. Der Generator speichert H bitgepackt pro Bild und erfasst Geometrie, Überlappung, Randkontakt, Prüfsummen und ausgelassene Fälle im Manifest. Für Blobs, Lakes und Linien zieht er bis zu vier Vorschläge und bevorzugt gültige SSIM-Zentren, wenig Überlappung und wenig Kontakt. Cutoff hält ab einer früheren Zeile alle verbleibenden Messungen zurück, rund 30, 20, 40, 10 und 50 Prozent des gemessenen Präfixes. Jede Methode sieht nur M ∪ H. Die Metriken verwenden nur H. Details stehen im [Vertrag](EVALUATION.md).

**STEM ist explorativ.** Die 19 Kacheln stammen laut Philipp aus zwei Frames (15 + 4). Die Einzelzuordnung fehlt. Zwei Frames erlauben keine unabhängige Dreiteilung. Die fünf operativen Rotationen können Kacheln desselben Frames in mehreren Rollen enthalten. Auch bei AFM/PFM sind weitere Abhängigkeiten möglich. Gleiche AFM-/PFM-Nummern bleiben vorsorglich zusammen. Das versionierte [Standardmapping](../configs/groups.json) verbindet zusätzlich KPFM 0/3, 1/9, 2/5, 4/8 und 6/7 sowie AFM-Höhe 4/19 und 9/20 samt PFM-Partnern. Die hohe Ähnlichkeit auf gemeinsam sichtbaren Pixeln nach kleiner Verschiebung begründet diese vorsorgliche Gruppierung. Sie belegt keine gemeinsame Proben-ID und berechtigt nicht dazu, Bilder gegenseitig aufzufüllen. Alle übrigen Bilder dienen mangels Metadaten als vorläufige Einheiten. Diese Annahmen und fehlende Rollen stehen unter `limitations` im Manifest, Lauf und Bericht.

Für bestätigte Zuordnungen eine lokale JSON-Datei unter `data/` verwenden. `groups` ordnet echte Bild-IDs aus den Manifesten einer gemeinsamen Herkunft zu. `folds` kann Gruppen fest einem Fold 0 bis 4 zuweisen. Das folgende Schema verwendet Platzhalter.

```json
{
  "groups": {"<Bild-ID A>": "<Probe>", "<Bild-ID B>": "<Probe>"},
  "folds": {"<Probe>": 0}
}
```

```bash
python -m trustfill prepare --mapping data/groups.json --root runs/grouped
python -m trustfill run --root runs/grouped --mode full
```

Nicht zugewiesene Gruppen verteilt der Generator kanalbalanciert. Eine einseitige AFM-/PFM-Zuweisung nimmt das Gegenstück mit. Ein Override kann Gruppen zusammenführen oder umbenennen. Widersprüche innerhalb bekannter Paare führen zum Abbruch. Gruppen bleiben bei ungleich großen Folds intakt. Ohne Kalibrierfälle für einen Kanal erhalten betroffene Validierungsfälle einen Fehlerstatus. Ohne Validierung bleibt die Gruppe leer. Die Gruppen stehen in `run.json`, `splits.json` und je Fall in `cases.csv`. Ein neuer Datenseed oder eine andere Zuordnung braucht einen eigenen `--root`. Für andere Modellseeds bei identischen Fällen `dataset_seed` auf 152026 setzen und nur `seed` ändern.

## Eigene Methode

1. [Trainingsfreie Vorlage](../examples/free.py) nach `examples/my_method.py` kopieren. Eigene Implementierung und Tests in eigenen Dateien halten.
2. [Experiment](../configs/experiment.json) nach `configs/my_experiment.json` kopieren. `axes` als Referenz behalten und in `methods` einen eigenen Eintrag ergänzen.
3. `python -m trustfill run --config configs/my_experiment.json --mode quick` ausführen. Für einen Spezialisten `datasets` und `masks` einschränken. Diese Filter gelten für alle Rollen. Direkte Vergleiche gemeinsam in einem Experiment durchführen.

```json
"my_method": {
  "predict": "examples.my_method:predict",
  "params": {"quantile": 0.4},
  "calibration": "distance"
}
```

[API](../trustfill/api.py) und [Beispielkonfiguration](../configs/templates.json) sind der Vertrag für Adapter.

- `predict(x: Input) -> Prediction` erhält ein 2D-Array mit NaN an allen Lücken, `x.mask` mit True für fehlend, `dataset`, `mask_kind`, `config` aus `params` und einen fallstabilen 32-Bit-`seed`. Für Zufall etwa `np.random.default_rng(x.seed)` verwenden. Keine IDs, Rollen, ursprünglichen Daten oder Ausgaben anderer Fälle laden. Bei bildweiser Optimierung Zustand je Fall zurücksetzen. Vorfüllung und Statistik nur aus sichtbaren Pixeln bilden.
- `Prediction(mean, std_raw=None, samples=None, metadata={})` erwartet CPU-Arrays in Originaleinheiten und JSON-Metadaten. `mean` und eventuelles `std_raw` haben Bildgröße. Samples haben Form (K,H,W) mit K ≥ 2. Ihr Mittel selbst zurückgeben. Ohne `std_raw` verwendet der Runner die Stichprobenstreuung mit ddof=1. Rohstreuung darf null sein. Kalibriertes σ muss auf der Gesamtmaske nach Float32-Konvertierung endlich und positiv sein. Der Runner stellt beobachtete Messwerte in Mittel und Samples wieder her und setzt dort σ auf null. Numerische NumPy-Skalare in Metadaten werden in JSON-Zahlen umgewandelt.
- `constant` schätzt relativen RMSE je Kanal. `mask` schätzt einen Wert je Kanal und Maskentyp. `distance` unterscheidet zusätzlich nach euklidischer Entfernung zu sichtbaren Pixeln mit Grenzen 2, 4, 8, 16, 32 px. Masken- und Distanzstufen benötigen mindestens zwei Kalibriergruppen. Bei schwächerer Stützung wird zuerst der Maskenwert, dann der Kanalwert verwendet. Auch eine einzelne Gruppe reicht für den Kanalwert. Dies betrifft insbesondere KPFM und ist als `single_group_channels` ausgewiesen. Fehlt die Kalibrierung eines Kanals oder scheitert ein Fall, wird der Kanal als fehlerhaft ausgewiesen. Andere Kanäle bleiben auswertbar. `scale` multipliziert native Streuung mit der Wurzel des mittleren quadrierten standardisierten Fehlers. Die sichtbare Spannweite skaliert die empirischen Karten. Für die feineren Schätzungen zählt die Zahl der zugeordneten Gruppen, keine Kachelzahl. Die relative Untergrenze beträgt 10⁻⁶. Siehe [Sampler](../examples/probabilistic.py).

### Training und Checkpoints

Die [Netzvorlage](../examples/neural.py) benötigt optional PyTorch (getestet mit 2.15.0). `python -m pip install torch` für die lokale CPU-Umgebung, für CUDA den zum Host passenden Build verwenden. `python -m trustfill run --config configs/templates.json` prüft alle Vorlagen mit vier kleinen Trainingsschritten auf Challenge-Train. Die Vorlage ist ein Integrationstest.

- `train(examples, config, seed, destination)` erhält eine wiederholt durchlaufbare Folge von `TrainingExample(x, target, holdout)`. Das 2D-Ziel ist außerhalb von H NaN. Verlust durch boolesche Indizierung auf H bilden. Nur hier trainieren, zusätzliche Train-Masken, Zuschnitte und Augmentationen ziehen. Einen einzelnen Checkpoint an `destination` schreiben.
- `factory` anstelle von `predict` benennt eine Funktion wie `examples.neural:build`. Sie bekommt die Parameter samt aufgelöstem `checkpoint` und gibt einen aufrufbaren Rekonstruktor zurück. Das Modell beim ersten Cache-Fehler laden. `params.device` kann etwa `cpu`, `cuda` oder `mps` sein, sofern das Modell es unterstützt.
- Einen vorhandenen Stand als `"checkpoint": "runs/weights/fold-{fold}.pt"` und `"provenance": "Quelle, Version und Trainingsgruppen"` am Methodeneintrag angeben. Ohne `train` nur laden, mit `train` als Startpunkt für Fine-Tuning auf den aktuellen Train-Gruppen verwenden. Für externes Vortraining kann der Pfad für alle Folds gleich sein. Bei Framework-Checkpoints `model.pt` neben `training.json` erhalten. Der Runner prüft dann Hash und ursprüngliche Trainingsbilder. Bei fremden Checkpoints muss der Autor die zulässige Herkunft, Gruppentrennung und Version sicherstellen.

### Getrennte Schnittstelle für externes Vortraining

Die Aufbereitung gehört zu [feature/pretraining-data](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/tree/9712a7a/pretraining). Der Runner benötigt diese Dateien nicht. [load_pretraining](../trustfill/pretraining.py) liest die vier vorbereiteten Archive jeweils separat mit `allow_pickle=False`. Es erwartet `images` als Float32 (N,H,W), `sample_ids` als Strings (N,) sowie `source` und `license` als String-Skalare. Vor dem Zuschneiden nach Quelle und `archive.groups` trennen. Warwick-IDs sind Näherungen.

```python
from pathlib import Path
from trustfill.pretraining import load_pretraining

archive = load_pretraining(Path("data/external/processed/warwick.npz"))
indices = next(iter(archive.groups.values()))
example = archive.example(indices[0], "stem", "blobs", seed=42)
```

MoS₂ (224²) unterstützt AFM-Höhe und Topografie, BaSnO₃ (512²) AFM-Höhe, simuliertes Graphen (256²) und Warwick (96²) STEM. Bei Warwick sind nur dropped_pixels, blobs, random_lines und scan_lines zulässig. `example` akzeptiert optional `transform(image, rng)` für Zuschnitt und Augmentation. Erst danach entstehen Masken mit dem gemeinsamen Generator und die Standardisierung aus sichtbarem Mittelwert und Standardabweichung. Dieselbe Transformation gilt für die Ziele. Ausschließlich extern vortrainieren. Fine-Tuning, Kalibrierung und Bewertung bleiben bei den vorgesehenen Challenge-Rollen. [Ausschlüsse beachten](../research/Vault/Pretraining.md).

## Ergebnisse lesen und neu gewichten

Unter `runs/<mode>-<Hash>/` liegen die Laufdateien. Den vom CLI gedruckten Pfad als `RUN` einsetzen.

```bash
RUN='runs/standard-<Hash>'
python -m trustfill rank "$RUN" --ranking configs/ranking.json
python -m trustfill plot "$RUN" --case pfm_amplitude/pfm_amplitude_0001/cutoff/0
```

| Datei oder Verzeichnis | Inhalt |
|---|---|
| `run.json`, `splits.json`, `timing/` | Konfiguration, Manifest, Gruppierung, Code- und Checkpointhashes, Umgebung, Rollen, Laufzeit und soweit verfügbar Spitzen-RSS |
| `results.json` | Rohmetriken, Fallstatus, Messzeiten und Pfade. `prediction` verweist relativ zum Arbeitsverzeichnis auf das vollständige NPZ mit `mean`, `std`, optional `std_raw` und Metadaten. `samples_path` verweist bei Samplern auf das Rohcache-NPZ mit `samples`. Diesen Cache für spätere Stichprobenanalysen mit aufbewahren. |
| `<Methode>/<Fold>/` | Kalibrierung, Cache-Statistik und ggf. Trainingslog und Modell. Trainierte Vorhersagen liegen unter dem Checkpointhash. |
| `reports/<Zeit>-<Hash>/` | `cases.csv`, `groups.csv`, `datasets.csv`, `overall.csv`, `matrix_nrmse.csv`, `matrix_crps.csv`, `paired_differences.csv`, `cutoff_depth.csv`, `effective_weights.csv`, `incomplete.csv`, Rankingkonfiguration und Prüfsummen |
| `figures/` | Vergleich für Zeilen und Abbruch, sofern vorhanden. Grau markiert ausgeblendete Regionen. Signal bei 1./99. Perzentil, Fehler und σ gemeinsam bis zum größten 99. Perzentil. Auf Wunsch mit `--no-plots` überspringen. |

In [ranking.json](../configs/ranking.json) Gewichte, Version, Referenz oder Verlusttransformation ändern und `rank` aufrufen. Frühere Berichte bleiben erhalten. Die Ranking-Prüfsumme bezieht sich auf die kanonische JSON-Konfiguration. Der Bericht entsteht aus gespeicherten Werten ohne Modellexport oder Inferenz. Die Primärränge (`*_rank`) sortieren nach NRMSE bzw. CRPS. Für die beiden Teamrankings `*_weighted_rank` und `*_score` verwenden. Höherer Score ist besser, null bedeutet Gleichstand mit der Referenz. Gepaarte Deltas sind Kandidat minus Referenz in der jeweiligen Originalmetrik. Bei fehlender Referenz oder fehlenden Fällen entfallen betroffene Ränge. Rohmittel können Teilmengen beschreiben, deshalb Nenner und Status prüfen.

**Wiederaufnahme** funktioniert durch denselben Aufruf. Rohvorhersagen liegen unter `runs/cache/`, unabhängig von der Kalibrierung. Cache-Identität umfasst Manifest, Software, relevante Framework- und Adapterdateien, Parameter, Seeds und Checkpoint. Die Adapterdatei wird auch bei Dekoratoren und aufrufbaren Objekten erfasst, ebenso statisch erkennbare lokale Importe und explizite Dateipfade unter `params`. Dynamisch geladene Module und zusätzliche Ressourcen in `"sources": ["examples/helper.py"]` angeben. Nur vertrauenswürdige lokale Python-Adapter verwenden. Das Framework isoliert Daten über die API, es ist keine Sandbox. Die Validierung wird pro Fall atomar gespeichert. Nach einem Abbruch werden fertige Checkpoints und Fälle wiederverwendet, die Kalibrierung erneut aus Rohvorhersagen gebildet. Bei unveränderten Trainingsfällen und Modellparametern nutzen mehrere Kalibrierungen denselben Trainingsstand. [FileLock](https://py-filelock.readthedocs.io/en/latest/) synchronisiert parallele Schreibzugriffe auf geteilte Trainingsstände und den Rohcache je Kanal. Unfertiges Training startet von vorn. Fehler erscheinen mit Fall-ID im Bericht und führen zu einem Fehlercode.

### Ergebnisse aus mehreren Checkouts

Die oberste Ebene vergleicht vollständige Kombinationen aus Rekonstruktion und Kalibrierung. Für einen Methodenvergleich bei gleicher Kalibrierung bei gemischten Läufen unter `calibration/<Art>/` nachsehen. Die Referenz muss dort dieselbe Kalibrierung verwenden. Für die isolierte Wirkung des Abstands `axes_distance` gegen `axes_mask` vergleichen. Der Vergleich `axes_mask` gegen `axes` misst den Beitrag der Maskenart. Die Mittelwerte müssen identisch sein.

Für ein gemeinsames Ranking aus getrennten Versuchen die jeweiligen `run.json` und `results.json` lokal in eigene Ordner legen. Die vollständigen Vorhersagen werden dafür nicht benötigt. Beispiel mit zwei Läufen und frei gewählten Ordnernamen

```bash
python -m trustfill rank runs/team/a runs/team/b --ranking configs/ranking.json
```

Der Bericht landet unter dem ersten Lauf. Manifest, Fallmenge, Modus, Seeds, zentrale Framework-Dateien und Referenz müssen zusammenpassen. Jede Konfiguration braucht die gleiche Referenz. Doppelte Methodennamen müssen übereinstimmen, andernfalls verschiedene Namen vergeben. Abweichende Rohwerte auch bei sehr kleinen Plattformunterschieden vor einem Vergleich prüfen.

Für langsame trainingsfreie Methoden kann man je einen Prozess mit einer auf einen Kanal beschränkten Konfiguration starten. Danach die vollständige Konfiguration mit demselben `--root` ausführen. Die Rohvorhersagen werden wiederverwendet und die Kalibrierung für den vollständigen Vergleich neu bestimmt. Getrennte Kanalläufe haben verschiedene Fälle und können nicht per `rank` zusammengefügt werden.

### Lokale Abgabeprüfung

```bash
python -m trustfill export "$RUN" --method axes --fold 0
```

Die Methode und die nullbasierte Rotation müssen ausdrücklich gewählt werden. Das Beispiel prüft das Format. Die Teamentscheidung über den Finalisten, seine Gewichte und Kalibrierung bleibt offen. Der Befehl lädt den zugehörigen Checkpoint und Kalibrierstand, rekonstruiert die ursprünglichen Masken mit der originalen Maskenart und prüft lokal mit `pack_predictions`. Pro gewähltem Kanal entstehen unter `exports/` ein vollständiges NPZ und ein NPZ nur für die fehlenden Pixel sowie ein gemeinsames `export.json` mit Prüfsummen. Der Lauf muss alle sechs Maskentypen abdecken. Es erfolgen weder Training noch Upload. Ergebnisse auf den Originalmasken sind keine lokale OOF-Messung.

### Implementierungsentscheidungen

Die [PFM-Probe](../research/pfm_probe.py) liefert die Achsenidee. [NumPy interp](https://numpy.org/doc/stable/reference/generated/numpy.interp.html) setzt am Rand den nächsten Wert fort, [SciPy EDT](https://docs.scipy.org/doc/scipy/reference/generated/scipy.ndimage.distance_transform_edt.html) liefert den euklidischen Abstand und [scikit-image SSIM](https://scikit-image.org/docs/stable/api/skimage.metrics.html#skimage.metrics.structural_similarity) die benötigte lokale Karte. Die Bibliotheken laufen offline auf CPU. Die Geometrien orientieren sich an `baseline/trustfill`. Der geprüfte öffentliche Scoring-Code verwendet die Standardparameter von `structural_similarity` mit 7×7-Fenster, gleichgewichteten Pixeln, Stichprobenkovarianz und gespiegelten Bildrändern. Zentren mit unbekannter Referenz im Fenster entfallen. Kein gültiges Fenster bedeutet NA mit Grund. Die unbekannte vollständige Spannweite wird durch die vor Zusatzmaskierung bekannte Spannweite ersetzt. Diese Näherungen erlauben keine Gleichsetzung mit offiziellen Scores.
