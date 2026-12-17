# LaMa mit externem Vortraining · #49

[Adapter](../examples/lama.py) · [Generator](../examples/lama_ffc.py) · [Konvertierung](../examples/lama_convert.py) · [Vortraining](../examples/lama_pretrain.py) · [Experiment](../configs/lama.json) · [Gemeinsames Vortrainingsmodul #22](../examples/pretrain_common.py) · [Offline-Vertrag](EVALUATION.md)

Auf allen **3.660 Full-Fällen** (fünf Rotationen) senkt LaMa nach 4.000 Feinabstimmungsschritten gegenüber `axes_distance` bei gleicher Distanzkalibrierung die NRMSE um **16,2 %** und den normierten CRPS um **17,7 %**. Nach 1.000 Schritten sind es 16,0 % und 17,5 %. Damit liegt LaMa lokal vor der Residual U-Net (#43) und dem Diffusionsmodell (#23) aus denselben Nachtläufen.

## Reproduktion

Vom Repository-Stamm mit der [Offline-Umgebung](OFFLINE.md), PyTorch 2.14.1 mit CUDA und den lokal gebauten [externen Datensätzen](../pretraining/README.md) starten. `big-lama.zip` stammt von [huggingface.co/smartywu/big-lama](https://huggingface.co/smartywu/big-lama). Die SHA-256 von `best.ckpt` beginnt mit `fccb7adffd53`. Die Konvertierung lädt mit `weights_only=True` und behält nur die Generator-Tensoren. Gewichte und Läufe bleiben lokal unter `runs/`.

```bash
python -m examples.lama_convert --checkpoint "$CKPT" --output runs/weights/big-lama-generator.pt
python -m examples.lama_pretrain --generator runs/weights/big-lama-generator.pt --data data/external/processed --output runs/weights/lama-pretrain.pt
python -m trustfill prepare --source challenge/data --root runs/lama
python -m trustfill run --source challenge/data --root runs/lama --config configs/lama.json --mode quick
python -m trustfill run --source challenge/data --root runs/lama --config configs/lama.json --mode standard
python -m trustfill run --source challenge/data --root runs/lama --config configs/lama.json --mode full
```

## Verfahren

Der big-lama-Generator mit Fast-Fourier-Faltungen ([Suvorov et al.](https://github.com/advimman/lama), Commit `786f5936`, Apache 2.0) ist nach `examples/lama_ffc.py` portiert. Alle BatchNorm-Schichten sind eingefroren, die Fourier-Einheit rechnet in float32. Der sichtbare Wertebereich wird auf 0,1–0,9 abgebildet und in drei Kanäle kopiert. Die Ausgabe ist das Kanalmittel. Normierung und Vorfüllung nutzen nur sichtbare Pixel.

Das Vortraining verwendet ausschließlich externe Daten (MoS2, BaSnO3, simuliertes Graphen, Warwick-STEM) mit künstlichen Lücken und ohne Challenge-Bilder. Es startet von den konvertierten big-lama-Gewichten und läuft 10.000 Schritte mit Batch 8 und Lernrate 10⁻⁴ (Tesla V100 oder T4, float32). Die Feinabstimmung pro Rotation nutzt nur Train-Bilder und verlustbehaftet nur die Prüfmaske H. Calibration schätzt die Streuung. Beide Varianten verwenden float32, Batch 8, Lernrate 3·10⁻⁵ und Distanzkalibrierung.

## Vergleich auf v3

Code-Stand `b636fdb`, Seed 152026, Manifest-SHA-256 `a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615`. Die Schrittvarianten der Nachtläufe sind hier als Methoden nachgetragen. Läufe `full-1328a68cfa228d94` und `standard-2be99ad9e418b367`, Exit-Code 0, keine Fehler.

**Full, fünf Rotationen, 3.660 Validierungsfälle**

| Methode | NRMSE ↓ | CRPS ↓ | SSIM ↑ | Abdeckung 90 % |
|---|---:|---:|---:|---:|
| lama_s4000 | **0,05597** | **0,03326** | **0,7016** | 0,8884 |
| lama_s1000 | 0,05613 | 0,03332 | 0,7001 | 0,8879 |
| axes_distance | 0,06681 | 0,04040 | 0,6552 | 0,8859 |

Im Full-Lauf brauchte `lama_s4000` im Mittel je Rotation 41,0 min Feinabstimmung und 0,037 s Vorhersage pro Fall. Der Checkpoint ist 409 MB groß. Für `lama_s1000` sind diese Werte nicht einzeln erfasst.

## Grenzen

- Die Schrittzahl wurde auf denselben Validierungsfällen verglichen, auf denen die Tabelle beruht. Der Unterschied zwischen 1.000 und 4.000 Schritten liegt unter 0,3 % und ist keine belastbare Rangfolge.
- Nur lokale Zahlen, keine Serverergebnisse. Auf den ursprünglichen Lücken liegen keine lokalen Zielwerte vor.
- Der GPU-Speicher ist offen. Die Laufzeit des Vortrainings wurde nicht einzeln erfasst.
- Die Generatorgewichte stammen aus Fotodaten (Places2) und gehen über das Vortraining in alle Rotationen ein.
- Die 19 STEM-Kacheln stammen aus zwei Frames mit unbekannter Einzelzuordnung. STEM-Ergebnisse sind deshalb nur explorativ. Weitere AFM/PFM-Abhängigkeiten sind möglich.
- Eine Kontrolle ohne externes Vortraining gibt es für LaMa nicht.
