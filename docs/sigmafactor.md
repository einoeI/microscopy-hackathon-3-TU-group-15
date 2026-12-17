# Lohnt ein fester Faktor auf die Distanzstreuung?

LEAD

## Wahl in Calibration

CHOICES

## Validation

VALIDATION

## KPFM mit gepoolter Calibration

KPFM

## Empfehlung

RECOMMENDATION

## Vorgehen

[Modul](../research/sigmafactor.py) · [Tests](../tests/test_sigmafactor.py) · [#86](spreadcal.md#was-wurde-vorab-festgelegt) · [Rankingkonfiguration](../configs/ranking.json)

Grundlage ist strongweight (Satz 3, zwei Prüfmasken, λ = 0,02) mit der Distanzkalibrierung D aus dem lokalen Full-Lauf auf `1b10a7f`. Nur σ ändert sich: σ_a = a · σ_D, angewandt in Float32 wie die Nutzlast. Der Mittelwert ist für jedes a byte-identisch, NRMSE und SSIM bleiben fest. `unc_err_corr` ist skaleninvariant. Es bewegen sich nur CRPS, `calib_error` und die Abdeckungen. Bewertet werden a ∈ {0,75; 0,85; 1,0}, für die Kurve zusätzlich 0,70 bis 1,00 in Schritten von 0,05.

**Auswahl nur in Calibration.** Für Validation k dient ausschließlich Fold (k + 1) mod 5. Für jedes innere Prüfbeispiel bleibt seine ganze Herkunftsgruppe aus dem kanalweisen Fit von D heraus, wie in #32 und #86. KPFM hat je Fold nur eine Gruppe und fehlt deshalb innen (24 Zellen). axes erhält auf denselben inneren Fällen seine eigene konstante Streuung mit derselben Auslassung. Drei Regeln wählen aus {0,75; 0,85; 1,0}:

1. **CRPS** allein, kleinster mittlerer CRPS über die 24 Zellen.
2. **Teamgewichte** aus `configs/ranking.json` (40 % CRPS, 20 % NRMSE, 15 % SSIM, 15 % `calib_error`, 10 % `unc_err_corr`), relativ zu axes je Zelle, berechnet mit [`trustfill.report`](../trustfill/report.py). Größter mittlerer Zellscore.
3. **Abdeckungsregel aus #86.** Zulässig ist a nur, wenn der Abstand der mittleren 90-%-Abdeckung zu 90 % weder insgesamt noch bei Cutoff gegenüber a = 1 wächst. Danach kleinster CRPS, bis 0,1 % gleichauf entscheidet |a − 1|.

Gleichstände gehen an den Faktor näher bei eins. Erst danach liest das Modul Validation. Dort wird D wie im Runner auf der ganzen Calibration neu angepasst. Jede bereits archivierte Validation-Streuung des Laufs muss byte-gleich reproduziert werden. Die Aggregation folgt dem [Vertrag](EVALUATION.md#auswertung-und-rankings): Wiederholungen je Bild und Maskenart, dann Bilder je Zelle, dann die 30 Zellen gleich. Der gewichtete Score stammt aus `trustfill.report` gegen axes mit konstanter Streuung.

**KPFM.** Wie in den Paketen werden alle fünf Calibration-Folds zusammengeführt. Weil strongweight trainingsfrei ist, ist jeder KPFM-Mittelwert unabhängig von der Rotation, insgesamt 300 Fälle aus fünf Paaren. Für jede der fünf Gruppen werden `constant`, `mask` und `distance` auf den übrigen vier angepasst und auf der ausgelassenen bewertet.

```bash
python -m research.sigmafactor --root RUNROOT --run full-9e978e153b1696a1 \
  --source challenge/data --out OUTDIR
```

## Grenzen

LIMITS
