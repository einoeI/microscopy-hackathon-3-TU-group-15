# Gelernte Mischgewichte für Trust the Fill · #40

**Was bringt eine Ortsabhängigkeit der Gewichte?** Der entscheidende Vergleich
ist die lernende Mischung gegen dieselbe Mischung mit pro Bild gemittelten
Gewichten. Gegen `harmonic` allein zeigt sich, ob der zusätzliche Aufwand
überhaupt hilft. Der [Selektor #35](selector.md) ist eine weitere praktische
Referenz. Er hatte keinen harmonischen Kandidaten. Ein Vorteil ihm gegenüber
würde für sich genommen den Nutzen der Ortsabhängigkeit nicht belegen.

[Ursprünglicher Versuchsplan vom 16.12.2026](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/blob/dad330e126df74de89b5ab3f706878256dba5b35/docs/learned_ensemble.md)
vor der ersten Validierung von `pixel`. Die [nachträglichen Klarstellungen
zu Verlust und Zellzahl](pixel.md#nachträgliche-klarstellungen-zum-versuchsplan)
beschreiben die beim Fit verwendeten Formeln.
[Vertrag](EVALUATION.md) · [Offline-Protokoll](OFFLINE.md) ·
[Ausgangslage und bisherige OOF-Mittelwerte](lookup.md).

## Drei Stufen

| Stufe | Entscheidung | Lernsignal und Aufwand |
|---|---|---|
| Bildweise, #35 | Eine Methode für das ganze Bild anhand sichtbarer Bildmerkmale, Kanal und Aufgabe | CPU, Ridge oder Extra Trees schätzen je Kandidat die Fall-NRMSE. Nur die gewählte Methode läuft bei der Rekonstruktion. |
| Punktweise, `point` | Ein 1×1-Netz mischt an jedem Ort mit denselben Parametern. Keine Nachbarmerkmale außer dem bereits berechneten Abstand und den Kandidaten selbst. | 556 Parameter. Alle verfügbaren Kandidaten müssen laufen. |
| Räumlich, `cnn` | Ein kleines Faltungsnetz darf zusätzlich Verläufe der Maske, der Mittelwerte und der Abweichungen in einer 17×17-Umgebung auswerten. | 33.092 Parameter. Derselbe Kandidatensatz und dasselbe Ziel wie bei `point`. |

Es gibt 122 Bilder und 94 operative Gruppen. Die vielen Nachbarpixel und die
30 Ableitungen pro Bild sind voneinander abhängig. Ein freier Regressor könnte
Messskalen oder lokale Strukturen aus wenigen Aufnahmen nachbilden und weit
außerhalb aller Vorschläge extrapolieren. Beide Netze hier geben ausschließlich
Gewichte aus. Am Pixel liegt das Ergebnis im geschlossenen Intervall der
verfügbaren Vorschläge, bei identischen Vorschlägen steht es fest. Ein
gemeinsamer Fehler aller Verfahren lässt sich so ebenso wenig korrigieren
wie eine fehlende Struktur außerhalb dieses Intervalls. Die Beschränkung
garantiert weder bessere Fehler noch stufenlose Übergänge.

## Vom maskierten Bild zu vier Logits

1. Die feste Reihenfolge ist **harmonic, nlm, patch, fourier**. Verwende
   [harmonic aus #58](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/pull/58)
   bei `f0fd88e` mit `max_residual=1e-6`, die eingefrorenen Einstellungen von
   [NLM und PatchMatch](../configs/lookup_candidates.json) sowie
   [Fourier](../configs/fourier.json) nur auf STEM. Keines dieser Verfahren
   trainiert auf weiteren Bildern. Die Parameterhistorie bleibt eine Grenze.
   Aus der Ablage der zurückgehaltenen Fälle ausschließlich die geprüften
   Float32-Mittel lesen. In der regulären Inferenz die vorhandenen Adapter
   auf genau demselben `Input` mit ihren eigenen Parametern ausführen.
2. V ist die sichtbare Menge, B die Gesamtmaske für fehlend. B vereinigt die
   ursprünglichen Lücken mit der Zusatzmaske. Rechne Mittel m und
   Populationsstandardabweichung s in Float64 nur auf V, bei s = 0 setze s = 1.
   Jedes verfügbare Mittel wird zu zᵢ = (μᵢ − m) / s. Die Werte auf V sind
   die wieder eingesetzten Messungen. Für das Netz liegen alle Ebenen in
   Float32 vor. Weder das Ziel H noch das Kennzeichen der ursprünglichen
   Lücken sind einzeln zugänglich.
3. Der Eingang hat 18 Ebenen in dieser Reihenfolge.

   | Ebenen ab 0 | Inhalt |
   |---|---|
   | 0–3 | zᵢ, nur als Merkmale auf [−8, 8] begrenzt |
   | 4–9 | min(8, abs(zᵢ − zⱼ)) für 01, 02, 03, 12, 13, 23 |
   | 10 | B als 0 oder 1 |
   | 11 | log(1 + d) / log(33), d = [euklidischer Abstand](https://docs.scipy.org/doc/scipy/reference/generated/scipy.ndimage.distance_transform_edt.html) zum nächsten sichtbaren Pixel in px |
   | 12 | max(0, Zeile − letzte Zeile mit sichtbarem Wert) / Bildhöhe. Auch ursprüngliche Abbrüche sind enthalten. |
   | 13–17 | Kanal als One-Hot in [API-Reihenfolge](../trustfill/api.py) |

   Fehlende Mittel und alle sie betreffenden Paare erhalten den Merkmalswert
   null. Verfügbarkeit kommt aus der Kandidatendefinition und dem Kanal.
   Keine Maskenart als Netzmerkmal, kein Pfadkennzeichen, kein σ, kein
   gespeicherter Fehler, keine ID, Fallreihenfolge, Seed- oder Foldnummer.
   Die Basismethoden behalten ihre reguläre API einschließlich Seed und
   Aufgabenart. Der Seed steuert dort beispielsweise die Patchsuche.
4. `point` hat zwei 1×1-Faltungen 18→24→4 mit SiLU dazwischen.
   `cnn` hat vier 3×3-Faltungen 18→32→32→32→32, Dilatationen 1, 2, 4, 1,
   jeweils gleich viel Nullpadding, Schritt 1 und SiLU, danach 1×1 von
   32 auf 4. Alle Faltungen haben Bias, kein Pooling, keine Normalisierung
   über andere Bilder. Die Zahlen ergeben sich aus 19×24 + 25×4 bzw.
   (18×9+1)×32 + 3×(32×9+1)×32 + 33×4.
5. Die letzte Schicht startet mit Gewichten null und Bias (log 6, 0, 0, 0),
   davor PyTorch-Standardinitialisierung. Setze das Logit eines inaktiven
   Kandidaten **vor** [Softmax](https://docs.pytorch.org/docs/2.14/generated/torch.nn.Softmax.html)
   auf −∞. Normalisiere über die Kandidatenachse pro Pixel. Anfangs erhält
   harmonic 6/8 außerhalb von STEM und 6/9 auf STEM. Für die Ausgabe die
   **unbegrenzten** Originalmittel mit den nichtnegativen Gewichten mischen,
   die Gewichtssumme in Float64 nochmals auf eins normieren und sichtbare
   Werte exakt zurücksetzen. Erst die Ausgabeschnittstelle rundet auf Float32.
6. Bei nicht endlichen aktiven Logits oder ungültiger Gewichtssumme fällt
   das ganze Bild auf harmonic zurück, mit eigenem Pfad. Die internen
   Rückfälle der Basisadapter gelten weiter, etwa harmonic → axes bei
   Solverfehler, NLM und PatchMatch → axes bei fehlender Stütze, Fourier →
   Glättung bei fehlendem Gitter. Fehlende Pflichtmittel, leeres V, defekte
   Checkpoints und falsche Provenienz sind Fehler. Nie still einen Fall
   auslassen oder einen fehlenden STEM-Lauf als planmäßig maskiert ausgeben.

## Training und Auswahl

- V3-Manifest `a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615`,
  Fallseed 152026. Für äußeren Fold k ist k die Validation und (k+1) mod 5
  die Calibration. Nur die übrigen drei Partitionen sind Train. Der
  [innere Split aus #35](../research/selector_fit.py) hält jede einmal
  vollständig zurück. Gruppenschnitt, Bildmitgliedschaft, eindeutige Fälle
  und Hashes vor dem Fit prüfen. Dieses Vorgehen setzt trainingsfreie
  Basisadapter voraus. Bei einer trainierten Basis wären für jeden inneren
  und äußeren Split eigene, von allen jeweiligen Prüfgruppen unabhängige
  Fits und Vorhersagen nötig. Eine gemeinsame OOF-Tabelle genügte dann nicht.
- Pro Fall c mit lokal bekannten, zusätzlich verdeckten Pixeln H verwende
  die NRMSE der Mischung. Im Verlust rechne mit den unbeschnittenen zᵢ und
  dem mit m und s standardisierten Ziel. Multipliziere den RMSE in diesen
  Einheiten mit s / R. R ist nur im Verlust die Spannweite aller vor der
  Zusatzmaske bekannten Werte des Falls, bei null eins. Außerhalb H den
  Fehler vor der Reduktion ausblenden, keine NaN-Multiplikation.
  Für einen definierten Gradienten bei perfektem Fit steht im
  Trainingsverlust √(MSE / R² + 10⁻¹²), wobei MSE in Originaleinheiten
  gemessen wird. Für innere Prüfung und Auswertung entfällt der Zusatz.
- Addiere 0,0002 × Mittel über H der Summe (wᵢ − 1/K)² über die K aktiven
  Verfahren. Bei der Auswahl zählt nur der unregularisierte Fehler.
  **Nachträgliche Klarstellung zur Zellzahl.** Das Fallgewicht ist
  1 / (Z × Bilder dieser Zelle × Wiederholungen dieses Bilds in der Zelle).
  Z zählt die in der jeweiligen Teilmenge vertretenen Kanal-Masken-Zellen.
  Für jedes Teiltraining neu bestimmen. In allen Fits war Z = 30. Jede Epoche
  permutiert alle Fit-Fälle einmal. Bei einer Teilmenge von b Fällen aus N
  ist die Zielfunktion N/b mal die gewichtete Summe. Kein Pixel-Pooling
  über Bilder. Nur im Fit mit Wahrscheinlichkeit 1/2 horizontal spiegeln,
  gemeinsam für alle Ebenen, Ziel und H. Keine Drehung der Scanrichtung,
  keine zusätzlichen Ziele aus ursprünglichen Lücken.
- [AdamW](https://docs.pytorch.org/docs/2.14/generated/torch.optim.AdamW.html)
  mit Lernrate 0,002, β = (0,9, 0,999), ε = 10⁻⁸, Gewichtszerfall 0,0001,
  globaler Gradientennorm höchstens 1. Batch 16 ganze 256×256-Bilder,
  Float32. Trainingsseed 152026 für beide Modelle. Jeder einzelne Fit
  beginnt mit neu gesetztem Generator. Keine Aktualisierung auf inneren
  Prüfgruppen. Deterministische Algorithmen, kein cuDNN-Benchmark und
  kein TF32. Für andere Software- oder GPU-Versionen ist [bitweise
  Übereinstimmung nicht garantiert](https://docs.pytorch.org/docs/2.14/notes/randomness.html).
- Vergleiche genau zwei Architekturen. Prüfe nach 2, 4 und 8 Epochen bis
  zur vorab zeitlich begrenzten Obergrenze. Je Prüfzeitpunkt alle drei
  inneren Prüfpartitionen auf Fallebene zusammenführen, Wiederholungen,
  Bilder und dann die 30 Zellen mitteln. Frühstopp durch Wiederwahl des
  inneren Minimums je Architektur, bei Gleichstand die frühere Epoche.
  Das kleinere der beiden Minima bestimmt `pixel`, bei Gleichstand
  `point`. Pro Architektur von vorn auf ganz Train für die so bestimmte
  Epochenzahl anpassen. Die andere Architektur bleibt eine vorab definierte
  Kontrolle. Kein äußeres Ergebnis ändert diese Entscheidungen.
- Für Fold 0 und 1 beide Refit-Modelle zusätzlich mit Seeds 152027 und
  152028 trainieren. Architektur und Epochen bleiben fix. Eigene
  Kalibrierung pro Seed. Berichte Einzelwerte, Mittelwert und
  Stichprobenstandardabweichung über drei Seeds. Keine Seedwahl und kein
  Mitteln von Vorhersagen der Seeds. Quick hat eigene Modelle mit Replikat 0,
  Standard benutzt den Stand von Full-Fold 0.
- Pro Fold, Architektur und Seed eine eigene lokale Datei `model.pt`
  neben `training.json` mit Modellhash, Train-Bildern, Gruppen, Fallhash,
  Seed, geprüfter Ablage und Auswahlverweis. Der zentrale Runner erhält
  den gewählten Checkpoint mit Provenienz und expliziten `sources`.
  Lade nur geprüfte lokale Tensorzustände mit
  [weights_only=True](https://docs.pytorch.org/docs/2.14/generated/torch.load.html).
  Keine Modellauswahl nach der ersten äußeren Vorhersage.

## Budget und Abbruch

Ein Prozess, bis zu drei CPU-Rechenthreads, keine DataLoader-Worker.
Der Pilot nimmt nur den inneren Split mit Fit 3 + 4 und Prüfung 2 in
Train 0. Beide Architekturen je zwei Epochen, ein innerer Prüflauf.
Zeit mit CUDA-Synchronisierung, reservierten und belegten Gerätespeicher
sowie Prozess-RSS messen. Die Pilotgewichte werden verworfen. Für die
Hochrechnung pro Architektur 18 innere Fits einschließlich Quick, je
höchstens 1.500 Fit- und 780 Prüffälle, und 10 Refits mit je höchstens
2.220 Fällen ansetzen. Prüfe die Obergrenzen 8, 4, 2 in dieser Reihenfolge.
Wähle die größte, deren Hochrechnung einschließlich Laden und Pilot mit
25 % Reserve in 7.200 Sekunden passt. Sonst anhalten und melden. Die
Zeitgrenze gilt zusätzlich während des Trainings. Weder Pilotfehler noch
Validierungszahlen bestimmen das Budget.

Auf der RTX 3090 jeweils nur die aktuellen Train-Partitionen im
Gerätespeicher halten. Ein Stapel aus vier z-Ebenen, drei Geometrieebenen,
Ziel und H in Float32 kostet bei 2.220 Bildern knapp 4,9 GiB.
Zusätzliche Merkmale pro Batch bilden. Bei Speicherdruck keine weiteren
Jobs starten, Batch vor dem Gesamtfit auf 8, dann 4 senken und neu messen.
Abbruch bei nicht endlichem Trainingsverlust, inkonsistenten Daten oder
drohender Überschreitung von 5 GiB RAM, 16 GiB VRAM, 15 GiB eigenen Dateien
oder weniger als 15 GiB freiem Platz je Laufwerk. Keine Fremddaten ändern.
Standard-Vorhersagen erhalten. Die geprüfte Basisablage wird nur gelesen.

## Auswertung und Kontrollen

Zuerst alle Modelle fixieren. Für jede vollständige Rekonstruktion separat
mit [constant](../trustfill/calibration.py) die relative Streuung je Kanal
nur aus Calibration schätzen. Auswertung mit den [zentralen Metriken](../trustfill/metrics.py)
auf H, PSNR höchstens 100 dB. Pro Zelle erst Wiederholungen, dann Bilder
mitteln. In Full die Bilder aller Folds innerhalb der Zelle zusammenführen,
zuletzt alle vorhandenen Zellen gleich gewichten.

- Vergleiche `pixel`, `point`, `cnn`, harmonic, NLM, PatchMatch und auf
  STEM Fourier. Dazu `axes`, `patch_smooth`, [Lookup](lookup.md),
  [Selektor](selector.md), Gleichgewichtung genau der aktiven Kandidaten
  und das arithmetische Mittel der gelernten Gewichte über B als einheitliche
  Mischung für das ganze Bild. Letztere Kontrolle verwendet dieselben
  Kandidaten und dasselbe Netz und entfernt nur die Ortsabhängigkeit.
- Das Fallorakel wählt nach tatsächlicher NRMSE auf H das beste einzelne
  verfügbare Verfahren der vier, bei Gleichheit in Kandidatenreihenfolge.
  Eigene Calibration nach derselben Orakelregel. Es begrenzt nur die
  harte Auswahl in diesem Satz, weder Mischungen noch CRPS. Ausschließlich
  Diagnose im Auswerter.
- Kernfrage für Fold 1 mit und ohne STEM sind die gepaarten Differenzen
  in NRMSE und CRPS gegenüber harmonic und Selektor. Zusätzlich je Fold
  und über alle Folds ohne Cutoff und nur STEM-Cutoff. Einzelne Rückfälle
  und Sonderpfade nach Fällen und betroffenen H-Pixeln mit `axes` auf genau
  derselben Teilmenge vergleichen. Die pfadweise Streuung wird nicht neu
  angepasst. Zeiten für Grundverfahren, Zusatzaufwand und Training trennen.
- Übergänge an horizontalen und vertikalen V–H-Kanten sowie im Inneren an
  H–H-Kanten messen. Pro Fall und vorhandener Kategorie den mittleren
  absoluten Fehler der **vorzeichenbehafteten** Nachbardifferenz durch R
  teilen. Dasselbe für H–H-Kanten, an denen das größte Gewicht den
  Kandidaten wechselt. Immer dieselben Kanten für alle Vergleiche verwenden.
  Zusätzlich mittlere halbe L1-Differenz benachbarter Gewichte auf H–H.
  Lokale Gewichtskarten des Hauptmodells für Replikat 0 je Bild und Maske.
  Keine Übergangs- oder Kartenanalyse dient der Auswahl.

Die Ergebnisse der Basen in Folds 0 und 1 sind bereits bekannt. Fold 0
ist die Standardrotation und bei STEM untypisch. Folds 2–4 enthalten die
Bilder der früheren Basisparameterwahl. Full bleibt beschreibend. Die 19
STEM-Kacheln stammen aus nur zwei Frames mit unbekannter Zuordnung.
Weitere AFM/PFM-Abhängigkeiten sind möglich. Eine Kalibriergruppe bei KPFM
ist schwach. Die lokalen Zusatzlücken ersetzen keinen unabhängigen Test.

## Leckageprüfungen

| Risiko | Verbindliche Gegenprobe |
|---|---|
| H, ursprüngliche Lücke oder Wahrheit als Merkmal | Werte unter B verändern, bei gleichem sichtbaren Bild, B und Kandidaten identische Eingaben und Gewichte verlangen. |
| Zielabhängige Normierung | Extremes unsichtbares Ziel einsetzen. Nur Verlust und dessen Nenner dürfen sich ändern. |
| Seed, ID, Fold oder Metadaten als Schlüssel zum Ziel | Bei festen Mitteln Seed und Aufgabenart tauschen. Der Merkmalsweg nimmt nur Bild, B, Kanal und Mittel an. |
| Geänderte Masken oder vertauschte OOF-Mittel | Manifest, Fallidentität, Seed, sichtbare Werte und Mittelhash prüfen. Falsche Zuordnung oder manipulierte Datei muss scheitern. |
| Für andere Folds angepasste Basen oder σ als Eingang | Nur fest benannte trainingsfreie Adapter samt Fingerprints zulassen. Rohmittel ohne σ laden. Adapter mit Checkpoint zurückweisen. |
| Gruppe verteilt auf Fit und Stopp oder äußere Rollen | Gruppe über Folds duplizieren und den Split scheitern lassen. Vollständigkeit jeder inneren Prüfmenge prüfen. |
| Falscher Fold beim Wiederladen | Checkpointhash, Bildmitgliedschaft und Train-Fallhash gegen Split prüfen. Fremden Stand und verändertes Modell ablehnen. |
| Ursprüngliche Lücken oder Messungen im Verlust | Ziele außerhalb H verändern und unveränderten Verlust samt Gradienten prüfen. |
| Unbeabsichtigte Gewichtung großer Bilder, langer Masken oder vieler Replikate | Ungleiche Wiederholungszahlen und H-Flächen gegen handgerechnetes Zellmittel testen. |
| Fourier außerhalb STEM oder erfundener Ersatz | Inaktives Logit extrem vergrößern. Gewicht muss null bleiben, aktive Gewichte summieren sich auf eins. Fehlendes Pflichtmittel scheitert. |
| Kalibrierung mit äußeren Zielwerten | Kalibrierung aus der nächsten Partition nachrechnen und gegenüber dem Runner prüfen. Orakel nur im Bericht erzeugen. |
| Unterschiede zwischen Ablage und Ausführung | Für die reguläre Mischung den live erzeugten Mittelwert, die Streuung und Fall-IDs mit der Auswertung aus gespeicherten Basen vergleichen. |

Die vorhandene [Netzvorlage](../examples/neural.py) verwendet bereits
[PyTorch](https://github.com/pytorch/pytorch/blob/main/LICENSE).
[Conv2d](https://docs.pytorch.org/docs/2.14/generated/torch.nn.Conv2d.html)
deckt beide Architekturen auf CPU und CUDA ab. SciPy ist bereits Teil des
Offline-Stacks. Die neue Logik beschränkt sich auf die Merkmale, das
maskierte Mischen, den gruppierten Fit und die gepaarten Diagnosen.
