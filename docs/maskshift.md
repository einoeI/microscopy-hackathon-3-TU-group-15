# Übertragbarkeit der Streuung nach Originalmaske · #104

**Zwischenstand. Die Full-Werte für strongweight folgen.**

Lokal fehlt in jedem Bild M ∪ H, offiziell nur M. Leichte Originalmasken (blobs, lakes, random_lines) lassen lokal fast nur H fehlen und ähneln damit der offiziellen Lage. Schwere Originalmasken (scan_lines, dropped_pixels, cutoff) verdecken zusätzlich viele Pixel ohne Bezug zu H. [research/maskshift.py](../research/maskshift.py) teilt die gespeicherten Full-Fälle danach auf. σ wird nicht verändert.

## Sichtbare Spannweite beim Export

Exportiert wird σ = relative Streuung × sichtbare Spannweite. Offiziell ist nur M verdeckt, die Spannweite also größer oder gleich der lokalen. Faktor je Fall `Spannweite(nur M verdeckt) / Spannweite(M ∪ H verdeckt)`, alle 3.660 Fälle unabhängig von der Methode. Mittel gewichtet wie die Auswertung (Wiederholungen → Bilder → Kanal-Masken-Zellen).

| H-Art | Mittel | Median | 90-%-Quantil | Maximum | Anteil > 1 |
|---|---:|---:|---:|---:|---:|
| scan_lines | +2,85 % | +1,06 % | +7,16 % | +79,8 % | 77,0 % |
| random_lines | +0,47 % | 0,00 % | +0,93 % | +34,9 % | 18,7 % |
| lakes | +0,24 % | 0,00 % | 0,00 % | +14,7 % | 8,2 % |
| blobs | +0,06 % | 0,00 % | 0,00 % | +10,5 % | 4,4 % |
| dropped_pixels | +0,86 % | 0,00 % | +2,21 % | +15,0 % | 47,7 % |
| cutoff | +10,13 % | +0,91 % | +16,89 % | +269,3 % | 53,4 % |
| Alle | +2,44 % | 0,00 % | +4,18 % | +269,3 % | 34,9 % |
