# Welche Challenge-Bilder gehören zusammen? · #28

**Die 94 Gruppen bleiben unverändert.** Die Bildprüfung bestätigt die hohe Ähnlichkeit der bereits gruppierten AFM-Paare **4/19 und 9/20**. Keine neue Zuordnung erfüllt die [vorab festgelegten Kriterien](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/28#issuecomment-7794020147). Ob `strongweight` auf **beiden** STEM-Aufnahmen vor `harmonic` liegt, bleibt offen. Ohne STEM sinken NRMSE und CRPS gegenüber `harmonic` um **6,42 % und 4,42 %**.

## Was belegen die Quellen?

Die [Challenge](../challenge/Introduction.md#the-data) nennt zwei STEM-Strukturen und gemeinsame Proben für AFM-Höhe und PFM-Amplitude. Die fünf Manifeste enthalten nur ID, Kanal, Form, Maskentyp und Fehlanteil. [Philipps Bericht in der Teamzusammenfassung](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/blob/9712a7a64528fa3cac17974be3919caa1c592e6b/research/Vault/Pretraining.md#verfügbarkeit-und-gruppierung) nennt zwei Frames mit 15 und 4 Kacheln sowie eine Ähnlichkeitskette aus 24 der 42 AFM/PFM-Bilder. Die Einzelzuordnung fehlt.

[Benchmark v3](OFFLINE.md#gemeinsame-fälle-und-gruppierung) zählt 51 Topografien, fünf KPFM-Paare, 19 einzelne STEM-Kacheln und 19 AFM/PFM-Gruppen. Letztere entstehen aus 21 vorsorglichen Paaren gleicher Nummer und den zwei [AFM-Zusammenlegungen](../configs/groups.json). Eine gemeinsame Nummer belegt keine Registrierung.

## Was zeigen die sichtbaren Messungen?

**STEM.** Keines der 171 Paare belegt eine Überlappung. Über alle Verschiebungen mit mindestens 2.048 gemeinsam sichtbaren Pixeln erreichte die Pearson-Korrelation höchstens 0,982 (gedrehte Kontrolle 0,969). Am selben Versatz korrelierten die horizontalen Differenzen nur mit 0,048. Gefordert waren 0,999 und 0,99.

Von 684 möglichen Randvergleichen waren 499 auswertbar. Drei erfüllten die Kriterien und übertrafen alle 3.086 versetzten Kontrollen (Maximum 0,957). Rechts an 11 passt 1, darunter 14, links davon 12 (r = 0,982–0,988). Für den vierten Anschluss 11/12 fehlen beide Randzeilen. Das geforderte geschlossene Rechteck lässt sich damit nicht prüfen. Nach der Vorabregel bleibt die Zuordnung offen. **Die drei passenden Ränder sind trotzdem ein starker Hinweis auf benachbarte Kacheln.** 11, 1, 14 und 12 liegen in den Folds 1, 2, 3 und 0. Sind sie Nachbarn, sehen Train oder Calibration in jeder dieser Rotationen Bildinhalte direkt neben der Validation.

**Eine plausible Vierergruppe** bilden 5, 6, 13 und 16. Sie haben die niedrigsten Intensitätsmediane und je einen [Fourier-Peak](../examples/fourier.py) bei −78° bis −77° mit 13,1–13,7 px Periode (Winkel ab Bildhorizontaler, y nach unten). Bei 0, 2, 3, 9, 10, 15 und 18 liegen Peaks nahe 0° mit rund 14,4 px Periode. Acht Kacheln liefern kein stabiles Gitter, darunter alle vier aus Fold 0. Die maskierte Autokorrelation bis ±16 px trennt 11/8 Kacheln, links 12/7, rechts 11/8. Auch die Intensitätsbereiche überlappen. Die geforderte stabile Trennung 15/4 fehlt.

**AFM und PFM.** Im Suchfenster ±16 px zählte die größte absolute Korrelation bei mindestens 8.192 gemeinsamen Messpunkten. Vier gleich große Kontrollfenster je Paar lagen um 64 px versetzt. Auch die vier Quadranten und horizontale Differenzen mussten den Treffer stützen.

| Vergleich | Paare | Maximum | Kontrollmaximum | Ähnliche Paare |
|---|---:|---:|---:|---|
| AFM-Höhe | 210 | 0,991 | 0,832 | 9/20 (0,991) und 4/19 (0,987) |
| PFM-Amplitude | 210 | 0,631 | 0,492 | keine, Schwelle 0,90 |
| AFM × PFM | 441 | 0,608 | 0,657 | keine, gleiche Nummern höchstens 0,302 |

**Offene Paare.** Elf weitere Vergleiche lagen über dem 99. Perzentil ihrer Kontrollen, neun davon über Foldgrenzen hinweg. Innerhalb eines Kanals fielen auf: AFM 6/12, 9/17, 16/17, 17/20 und PFM 0/9, 0/15, 10/12, 10/15, 12/15. Kanalübergreifend waren es AFM 12 und 6 mit PFM 0 (r = −0,608 und −0,543). PFM 0/15 liegt ganz in Fold 4, AFM 12 und PFM 0 liegen dagegen in verschiedenen Folds. Sind Paare über Foldgrenzen echt, enthalten Train oder Calibration dieselbe Probenstelle wie die Validation, und die lokalen Fehler fallen zu günstig aus. Das sind Hinweise. Unterschiedliche Kontraste können echte Partner verdecken.

## Wie stark betrifft das die Auswertung?

**Mindestens 11 der 19 Prüfkacheln teilen ihren Frame mit Train und Calibration.** Die Foldgrößen ergeben über alle 3.876 möglichen 15/4-Aufteilungen 15–19 Kacheln mit Überschneidung zu Train, 11–18 zu Calibration und 11–18 zu beiden. Pro Rotation hat jede der 94 Gruppen genau eine Rolle. Zwei Frames erlauben keine unabhängige Dreiteilung. Ohne neue Zuordnung entfielen `prepare --mapping`, Neukalibrierung und Auslassung nach Frame.

[Archiv #61](strongweight.md#wie-stabil-ist-der-vergleich) · NRMSE / normierter CRPS. T/K/V sind STEM-Kacheln in Train, Calibration und Validation. `constant` kalibriert auf Fold (k+1) mod 5. Erst Wiederholungen, dann Bilder, dann Zellen gleich mitteln.

| Validation | T/K/V | Fälle | strongweight | harmonic | axes |
|---|---|---:|---:|---:|---:|
| 0 · Standard | 11/4/4 | 720 | 0,056679 / 0,037009 | 0,059568 / 0,038448 | 0,071539 / 0,047561 |
| 1 | 12/3/4 | 720 | 0,057136 / 0,036305 | 0,060851 / 0,038191 | 0,066604 / 0,041742 |
| 2 | 12/4/3 | 720 | 0,054160 / 0,035272 | 0,057926 / 0,036916 | 0,062139 / 0,040065 |
| 3 | 11/4/4 | 720 | 0,060712 / 0,038317 | 0,065361 / 0,040435 | 0,072279 / 0,045182 |
| 4 | 11/4/4 | 780 | 0,054072 / 0,035007 | 0,057751 / 0,036640 | 0,062456 / 0,041630 |
| Full | – | 3.660 | 0,056302 / 0,036240 | 0,060021 / 0,037980 | 0,066813 / 0,043166 |
| Ohne STEM | – | 3.090 | 0,049331 / 0,032091 | 0,052715 / 0,033574 | 0,056866 / 0,036178 |
| Ohne Cutoff | – | 3.050 | 0,043950 / 0,029684 | 0,048329 / 0,031696 | 0,052334 / 0,034753 |
| Nur STEM | – | 570 | 0,084185 / 0,052834 | 0,089245 / 0,055603 | 0,106601 / 0,071116 |
| STEM-Cutoff | – | 95 | 0,145554 / 0,088277 | 0,144423 / 0,087244 | 0,208532 / 0,143403 |

STEM trägt laut [#61](strongweight.md#wie-stabil-ist-der-vergleich) 27,2 % zum NRMSE- und 31,8 % zum CRPS-Vorteil der Mischung bei. Bei STEM-Cutoff gewinnt `harmonic`. Der Gesamtvorsprung hielt bei allen 94 Gruppenauslassungen. In STEM betrifft das jeweils nur eine Kachel.

Bei festen Fällen und Mittelwerten bleibt die Full-NRMSE gleich. Andere Kalibrierbilder können den CRPS ändern. Bekannt waren die Basiswerte für Fold 0 und 1. Fold 0 ist untypisch für STEM. Die Folds 2 bis 4 enthalten Bilder der Parameterwahl. Aussagen über neue Aufnahmen bleiben offen.

**Frage an die Veranstalter (Entwurf).** Could you share a metadata-only table linking each challenge ID to its STEM frame and crop coordinates or its AFM/PFM specimen, session, scan and field of view? Which channels or repeat scans cover the same area? Anonymous IDs suffice.

**[Reproduktion](../research/provenance.py)** · [v3](OFFLINE.md) `a0640ec1…`, lokale maskierte Bilder in `SOURCE`, Ausgabe `RUN/provenance.json`. Das gemeinsame Manifest blieb unverändert. Keine [externen Bilder](../research/Vault/Trainingsdaten.md).

```sh
python -m trustfill prepare --source "$SOURCE" --root "$RUN"
python -m research.provenance --source "$SOURCE" --root "$RUN"
```
