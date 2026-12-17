# Residual U-Net mit externem Vortraining · #43

[Adapter](../examples/resunet.py) · [Vortraining](../examples/resunet_pretrain.py) · [Experiment](../configs/resunet.json) · [Gemeinsames Vortrainingsmodul #22](../examples/pretrain_common.py) · [Offline-Vertrag](EVALUATION.md)

Auf allen **3.660 Full-Fällen** (fünf Rotationen) senkt die U-Net nach 1.000 Feinabstimmungsschritten gegenüber `axes_distance` bei gleicher Distanzkalibrierung die NRMSE um **13,4 %** und den normierten CRPS um **14,8 %**. Längeres Feinabstimmen mit 4.000 oder 10.000 Schritten bringt keinen weiteren Gewinn. In der Standard-Kontrolle auf Rotation 0 liegt das extern vortrainierte Netz bei NRMSE und CRPS um **9,4 % und 8,2 %** vor demselben Netz ohne externes Vortraining.

## Reproduktion

Vom Repository-Stamm mit der [Offline-Umgebung](OFFLINE.md), PyTorch 2.14.1 mit CUDA und den lokal gebauten [externen Datensätzen](../pretraining/README.md) starten. Gewichte und Läufe bleiben lokal unter `runs/`.

```bash
python -m examples.resunet_pretrain --data data/external/processed --output runs/weights/resunet-pretrain.pt
python -m examples.resunet_pretrain --steps 0 --output runs/weights/resunet-imagenet.pt
python -m trustfill prepare --source challenge/data --root runs/resunet
python -m trustfill run --source challenge/data --root runs/resunet --config configs/resunet.json --mode quick
python -m trustfill run --source challenge/data --root runs/resunet --config configs/resunet.json --mode standard
python -m trustfill run --source challenge/data --root runs/resunet --config configs/resunet.json --mode full
```

## Verfahren

Ein ResNet-34-Encoder (torchvision `IMAGENET1K_V1`, BatchNorm eingefroren) mit GroupNorm-Decoder erhält die Achsenfüllung, die Lückenmaske und den logarithmierten Abstand zur nächsten Messung. Der Ausgangskopf startet bei null. Das Netz lernt also eine Korrektur der [Achsenreferenz](../trustfill/reference.py). Je ein Netz für SPM-Kanäle und für STEM liegt im selben Checkpoint. Normierung und Vorfüllung nutzen nur sichtbare Pixel.

Das Vortraining verwendet ausschließlich externe Daten (MoS2, BaSnO3, simuliertes Graphen, Warwick-STEM) mit künstlichen Lücken und ohne Challenge-Bilder. Es startet vom ImageNet-Encoder und läuft 10.000 Schritte mit Batch 32 und Lernrate 3·10⁻⁴ (Tesla V100 oder T4, float32). Die Feinabstimmung pro Rotation nutzt nur Train-Bilder und verlustbehaftet nur die Prüfmaske H. Calibration schätzt die Streuung. Die Varianten unterscheiden sich nur in der Schrittzahl: float32, Batch 8, Lernrate 3·10⁻⁴, Distanzkalibrierung.

## Vergleich auf v3

Code-Stand `4dc9027`, Seed 152026, Manifest-SHA-256 `a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615`. Die Schrittvarianten der Nachtläufe sind hier als Methoden nachgetragen. Läufe `full-47166fb687dfccd6` und `standard-2caa454f80f3c3ef`, Exit-Code 0, keine Fehler.

**Full, fünf Rotationen, 3.660 Validierungsfälle**

| Methode | NRMSE ↓ | CRPS ↓ | SSIM ↑ | Abdeckung 90 % |
|---|---:|---:|---:|---:|
| resunet_s1000 | **0,05785** | **0,03441** | 0,6932 | 0,8888 |
| resunet_s4000 | 0,05809 | 0,03455 | 0,6937 | 0,8873 |
| resunet_s10000 | 0,05806 | 0,03461 | **0,6951** | 0,8874 |
| axes_distance | 0,06681 | 0,04040 | 0,6552 | 0,8859 |

Im Full-Lauf brauchte `resunet_s1000` im Mittel je Rotation 1,9 min Feinabstimmung und 0,015 s Vorhersage pro Fall. Der Checkpoint ist 196 MB groß. Für die übrigen Varianten sind diese Werte nicht einzeln erfasst.

**Standard, Rotation 0, 720 Validierungsfälle (Kontrolle für #22)**

| Methode | NRMSE ↓ | CRPS ↓ |
|---|---:|---:|
| resunet_s4000 (mit externem Vortraining) | **0,05828** | **0,03515** |
| resunet_scratch_s4000 (nur ImageNet-Encoder) | 0,06430 | 0,03829 |
| axes_distance | 0,07154 | 0,04411 |

## Grenzen

- Die Schrittzahl wurde auf denselben Validierungsfällen verglichen, auf denen die Tabelle beruht. Die Unterschiede zwischen 1.000, 4.000 und 10.000 Schritten liegen unter 0,5 % und sind damit keine belastbare Rangfolge.
- Nur lokale Zahlen, keine Serverergebnisse. Auf den ursprünglichen Lücken liegen keine lokalen Zielwerte vor.
- Der GPU-Speicher ist offen. Die Laufzeit des Vortrainings wurde nicht einzeln erfasst.
- Die 19 STEM-Kacheln stammen aus zwei Frames mit unbekannter Einzelzuordnung. STEM-Ergebnisse sind deshalb nur explorativ. Weitere AFM/PFM-Abhängigkeiten sind möglich.
- Die Kontrolle ohne externes Vortraining gibt es nur für Rotation 0 und 4.000 Schritte.
