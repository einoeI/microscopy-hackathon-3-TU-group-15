# Bedingtes Diffusionsmodell · #23

[Adapter](../examples/diffusion.py) · [Vortraining](../examples/diffusion_pretrain.py) · [Experiment](../configs/diffusion.json) · [Gemeinsames Vortrainingsmodul #22](../examples/pretrain_common.py) · [Offline-Vertrag](EVALUATION.md)

Auf allen **3.660 Full-Fällen** (fünf Rotationen) senkt das Diffusionsmodell nach 5.000 Feinabstimmungsschritten gegenüber `axes_distance` die NRMSE um **11,1 %**. Mit Skalenkalibrierung über die Streuung der Stichproben sinkt der normierte CRPS um **15,2 %**, mit Distanzkalibrierung um 11,7 %. Die Skalenkalibrierung deckt mit 94,1 % mehr Zielwerte ab als die angestrebten 90 %.

## Reproduktion

Vom Repository-Stamm mit der [Offline-Umgebung](OFFLINE.md), PyTorch 2.14.1 mit CUDA und den lokal gebauten [externen Datensätzen](../pretraining/README.md) starten. Gewichte und Läufe bleiben lokal unter `runs/`.

```bash
python -m examples.diffusion_pretrain --data data/external/processed --output runs/weights/diffusion-pretrain.pt
python -m trustfill prepare --source challenge/data --root runs/diffusion
python -m trustfill run --source challenge/data --root runs/diffusion --config configs/diffusion.json --mode quick
python -m trustfill run --source challenge/data --root runs/diffusion --config configs/diffusion.json --mode standard
python -m trustfill run --source challenge/data --root runs/diffusion --config configs/diffusion.json --mode full
```

## Verfahren

Eine kleine U-Net mit GroupNorm (3,03 Mio. Parameter je Netz, je eines für SPM und STEM) sagt in v-Parametrisierung mit Kosinus-Plan vorher. Bedingungen sind das sichtbare Bild mit Nullen in der Lücke und die Lückenmaske. Sichtbare Pixel gehen unverrauscht ein. Die Inferenz zieht acht Stichproben in einem Batch mit 50 DDIM-Schritten. Der Seed kommt aus dem Fall. Der Mittelwert ist die Vorhersage, die Stichprobenstreuung geht in `scale` ein. Normierung und Vorfüllung nutzen nur sichtbare Pixel. Ursprüngliche Lücken M erhalten im Training die verrauschte Achsenfüllung und tragen nicht zum Verlust bei.

Das Vortraining startet ohne Fotogewichte und verwendet ausschließlich externe Daten (MoS2, BaSnO3, simuliertes Graphen, Warwick-STEM) ohne Challenge-Bilder. Es läuft von Grund auf 20.000 Schritte mit Batch 32 und Lernrate 2·10⁻⁴ (Tesla V100 oder T4, float32). Die Feinabstimmung pro Rotation nutzt nur Train-Bilder und verlustbehaftet nur die Prüfmaske H. Calibration schätzt die Streuung. Beide Varianten verwenden float32, Batch 16, 5.000 Schritte und Lernrate 10⁻⁴. Sie unterscheiden sich nur in der Kalibrierung.

## Vergleich auf v3

Code-Stand `52f57f1`, Seed 152026, Manifest-SHA-256 `a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615`. Die Schrittvariante der Nachtläufe ist hier als Methode nachgetragen. Läufe `full-3d6df4e6f9e3b28e` und `standard-c9d67ab7f34064ac`, Exit-Code 0, keine Fehler.

**Full, fünf Rotationen, 3.660 Validierungsfälle**

| Methode | Kalibrierung | NRMSE ↓ | CRPS ↓ | SSIM ↑ | Abdeckung 90 % |
|---|---|---:|---:|---:|---:|
| diffusion_s5000 | scale | **0,05937** | **0,03427** | **0,6894** | 0,9408 |
| diffusion_s5000_distance | distance | **0,05937** | 0,03566 | **0,6894** | 0,8853 |
| axes_distance | distance | 0,06681 | 0,04040 | 0,6552 | 0,8859 |

Im Full-Lauf brauchte `diffusion_s5000` im Mittel je Rotation 28,7 min Feinabstimmung und 1,551 s Vorhersage pro Fall für acht Stichproben mit 50 DDIM-Schritten. Der Checkpoint ist 24 MB groß.

## Grenzen

- Nur eine Schrittzahl wurde gerechnet. Die Wahl der Kalibrierung beruht auf denselben Validierungsfällen wie die Tabelle.
- Die Skalenkalibrierung ist mit 94,1 % Abdeckung zu breit. Der CRPS-Vorteil gegenüber `distance` ist daher kein Beleg für räumlich korrekte Unsicherheit.
- Nur lokale Zahlen, keine Serverergebnisse. Auf den ursprünglichen Lücken liegen keine lokalen Zielwerte vor.
- Die Vorhersage ist mit 1,551 s pro Fall rund 100-mal so teuer wie bei der Residual U-Net (0,015 s) und rund 40-mal so teuer wie bei LaMa (0,037 s).
- Der GPU-Speicher ist offen. Die Laufzeit des Vortrainings wurde nicht einzeln erfasst.
- Die 19 STEM-Kacheln stammen aus zwei Frames mit unbekannter Einzelzuordnung. STEM-Ergebnisse sind deshalb nur explorativ. Weitere AFM/PFM-Abhängigkeiten sind möglich.
