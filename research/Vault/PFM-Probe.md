# Wie viel verrät die Richtung einer Lücke?

[Start](Start.md) · [Versuchsplan](Versuchsplan.md) · [Mikroskopie](Mikroskopie.md)

**Eigener Vorversuch, 15.12.2026.** Auf den 21 lokal vorliegenden PFM-Amplitudenbildern hilft es bei dünnen schrägen Lücken, horizontal und vertikal zu interpolieren und beide Schätzungen zu mitteln. Bei abgebrochenen Scans schneidet die Fortschreibung der letzten gültigen Zeile hingegen schlechter ab als der globale Median. Das spricht dafür, den Scanabbruch separat zu behandeln.

## Messwerte

Kleiner ist besser. Der Fehler ist der RMSE geteilt durch die Spannweite der nach dem Abdecken noch sichtbaren Werte. M zählt die verfügbaren Testmasken, N die auswertbaren Zielbilder.

| Maske | M | N | Median | horizontal | vertikal | beide Achsen |
|---|---:|---:|---:|---:|---:|---:|
| blobs | 3 | 21 | 0.1170 | 0.0687 | 0.0680 | **0.0589** |
| cutoff | 3 | 18 | **0.1215** | 0.1215 | 0.1551 | 0.1551 |
| dropped_pixels | 3 | 21 | 0.1190 | 0.0467 | 0.0457 | **0.0392** |
| lakes | 4 | 21 | 0.1120 | 0.0940 | 0.0934 | **0.0815** |
| random_lines | 4 | 21 | 0.1166 | 0.0779 | 0.0867 | **0.0440** |
| scan_lines | 4 | 21 | 0.1201 | 0.1201 | **0.0530** | 0.0530 |

## Reproduzieren

Im Repository nach dem PFM-Download gemäß README mit der aktivierten Projektumgebung ausführen.

```bash
python research/pfm_probe.py
```

Der [Versuchscode](../pfm_probe.py) braucht nur NumPy (hier 2.5.5). Er prüft, ob die Löcher exakt den NaN-Positionen entsprechen. Dann legt er jede Maske auf jedes *andere* Bild. Nur neu verdeckte, vorher bekannte Pixel liefern Referenzwerte. Versuche ohne solche Pixel entfallen. Erst werden die Fehler je Zielbild und Maskentyp gemittelt, dann über die Zielbilder. Der Test liest keine Serverantworten.

Für jede Achse interpolieren wir zwischen den nächsten sichtbaren Werten linear. Am Rand gilt der letzte sichtbare Wert. Fehlt auf einer Achse jede Stützstelle, nutzt die kombinierte Variante allein die andere. Ohne gültige Achse greift der Median aller sichtbaren Werte. Das erklärt den Gleichstand mit dem Median bei horizontalem Füllen komplett fehlender Zeilen.

## Bezug zum Kalman-Filter

Bei `scan_lines` nutzt die lineare Interpolation bereits Messwerte oberhalb und unterhalb der Lücke. Hier muss [Kalman mit RTS](Reddy-Kalinin.md) zeigen, ob die zusätzlich geschätzte Steigung hilft. Bei `cutoff` war der Median besser als das Kopieren der letzten Zeile. Eine fortgeschriebene Steigung könnte noch stärker abdriften. Deshalb im [Folgeversuch](Versuchsplan.md) den Fehler nach Abstand von der letzten Messung aufschlüsseln. Die Tabelle oben enthält bisher nur Median und Interpolation.

## Was offen bleibt

- Die ursprünglichen Löcher bleiben bestehen. Die Eingaben sind also doppelt maskiert. Besonders bei Scanabbrüchen können sich Masken vollständig überdecken. Es gibt nur drei bis vier Masken pro Typ und wiederverwendete Bilder. Kleine Differenzen sind kein belastbarer Rangvergleich.
- Die wahre Spannweite ist geheim. Die Zahlen sind **keine Serverwerte**. Auch Wandlage, Kalibrierung und Laufzeit wurden hier nicht gemessen.
- Für den nächsten Test bei `cutoff` die Restfehler gegen die Entfernung zur letzten Zeile auftragen. Eine gewichtete Mischung aus Randwert und Median sollte mit zunehmender Entfernung weniger vom Rand abhängen. Die Gewichte auf anderen Bildern bestimmen. Erst so lässt sich prüfen, wo die lokale Information ihren Nutzen verliert.
