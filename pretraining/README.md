# Externe Trainingsdaten lokal vorbereiten

Philipps Paket vom 16.12.2026 liefert 5.236 Bilder für optionales Vortraining. Die Offline-Evaluation der Challenge läuft unabhängig davon. Alle Befehle gelten ab dem Repository-Stamm mit Python ab 3.11. Der Import benötigt nur NumPy. Das ZIP kann außerhalb des Repositories bleiben.

## Fertiges Teampaket

```bash
python -m pretraining.prepare_data --archive ~/Downloads/pretraining_datasets.zip
```

Der Import liest ausschließlich die vier bekannten NPZ-Dateien, prüft ihre SHA-256-Werte aus [sources.json](sources.json), Dimensionen, Werte und Gruppen und legt sie in `data/external/processed/` ab. Dort bleiben sie von Git ausgeschlossen. Vorhandene Dateien werden geprüft und beibehalten. Eine andere Version des Pakets benötigt eigene Prüfsummen. Kein Skript aus dem Archiv wird ausgeführt.

## Selbst aus Rohdaten erzeugen

Die Aufbereitung basiert auf Philipps `prepare_data.py`. Sie benötigt keine Challenge-Daten und lädt nichts automatisch herunter. Für den Nachbau die benötigten Originaldateien nach `data/external/raw/` legen. Die Graphensimulation hat Seed 0 und braucht keine Rohdatei. Die Links führen zu den von Philipp angegebenen Quellen, jeweils CC BY 4.0 laut Teambericht.

| Dataset | Eingabe | Ergebnis |
|---|---|---|
| `mos2` | [Moses und Reinhart](https://zenodo.org/records/8432222) · `MoS2_analysis_processed_data.pkl` | 262 × 224 × 224, 262 IDs |
| `basno3` | [Parker, Lee et al.](https://zenodo.org/records/23348710) · `AFM.zip` | 11 × 512 × 512, 6 Proben |
| `simulated_graphene` | Simulation von Philipp | 300 × 256 × 256, 300 IDs |
| `warwick` | [Ede](https://zenodo.org/records/3689490) · `96x96_stem_crops.npy` | 4.663 × 96 × 96, 4.315 geschätzte Herkunftsgruppen |

Für MoS₂ nur eine aus der Originalquelle überprüfte Datei verwenden. Der eingeschränkte Pickle-Loader ersetzt keine Herkunftsprüfung. Im Zweifel die geprüften NPZ-Dateien des Teampakets verwenden.

```bash
python -m pip install -r pretraining/requirements.txt
python -m pretraining.prepare_data --dataset simulated_graphene
python -m pretraining.prepare_data --all
```

`--all` bereitet fehlende Dateien vor. Zum separaten Nachbau `--root data/rebuild` ergänzen und gegebenenfalls Rohdateien unter `data/rebuild/raw/` ablegen. Die ZIP-Prüfsummen gelten nur für die gelieferten Dateien. Unterschiedliche Kompression kann bei identischen Bildwerten andere Dateihashes ergeben. Mit NumPy 2.5.5 und SciPy 1.18.1 waren die simulierten Bilder und IDs identisch zum Teampaket. Die drei experimentellen Rohquellen wurden beim Import nicht neu verarbeitet.

## Übergabe an Trainingsmethoden

Mit `np.load(path, allow_pickle=False)` öffnen. `images` ist ein endliches Float32-Array (N,H,W). `sample_ids` bezeichnet zusammengehörige Bilder innerhalb einer Quelle. `source` und `license` sind skalare Zeichenketten. IDs vor dem Zuschneiden gruppieren. Warwick-IDs sind Näherungen. Die IDs dieser vier externen Quellen enthalten keine Gruppenzuordnung der 122 Challenge-Aufnahmen.

- AFM ist bereits nivelliert. MoS₂ und BaSnO₃ für den vorgeschlagenen Versuch 2× vergrößern und auf 256 × 256 zuschneiden. STEM in Originalauflösung lassen. Warwick nur für Einzelpixel, kleine Blobs und die zwei Linienmasken einsetzen.
- Die Dateien sind pro vollständigem Bild auf Median 0 und IQR 1 skaliert. Im Trainingsadapter nach Zuschnitt und Maskierung erneut anhand der sichtbaren Pixel normalisieren. Dieselbe Transformation für die Zielwerte verwenden. Verlust nur auf zusätzlich verdeckten Pixeln.
- Nur extern vortrainieren. Fine-Tuning, Kalibrierung und Validierung auf den jeweils vorgesehenen Challenge-Gruppen durchführen. [Ausschlüsse und Vergleich](../research/Vault/Pretraining.md) beachten.
