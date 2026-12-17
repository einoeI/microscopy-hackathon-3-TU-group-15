# Entscheidungen und Rückfälle bei der Selbstprüfung · #34

[Ergebnisse und Reproduktion](selfweight.md) · [Prüfbericht](../research/selfweight_report.py)

Die Spalten für NRMSE und CRPS zeigen **jeweils die angegebene Regel / axes** auf denselben Fällen und denselben Pixeln von H. Ein Kandidat zählt nur bei positivem Gewicht in der endgültigen Vorhersage. „Nur Fourier-Adapter“ schließt dessen Glättungsrückfall ein. „Nur NLM“ kann auch Pixel enthalten, an denen NLM auf die Achsenreferenz zurückfällt.

- Die Zeilen für die Kandidatenwahl zerlegen die Fälle je Regel. Gitterfit und Glättung unterteilen die Fälle mit Fourier-Anteil. Die Zeilen mit Pfeil zeigen Teilmengen der jeweils vorherigen Kategorie.
- Die drei NLM-Falltypen unterscheiden reine Patchnutzung, gemischte Fälle und vollständigen Rückfall auf H. Für Patch- und Rückfallpixel wird nur der ausgewählte Bildteil neu bewertet. Die Kreuzungen von Gitter oder Glättung mit Patch oder Rückfall erfordern positive Gewichte für beide Kandidaten. Allgemein können sich die Zeilen überschneiden.
- Die Mittelung verwendet nur die jeweils vertretenen Wiederholungen, Bilder und Kanal-Masken-Gruppen. Die Pixelzahl beschreibt den Umfang. Zeilen mit null Fällen entfallen. Bei identischen Mittelwerten können die separat kalibrierten Streuungen unterschiedliche CRPS ergeben.
- Die zweite Tabelle je STEM-Abschnitt vergleicht die Gittererkennung auf den beiden inneren Masken mit der Fourier-Einzelmethode auf der endgültigen Eingabe, unabhängig vom gewählten Gewicht. Jede Methodenspalte nennt dort **NRMSE / CRPS**.
- Die vollständige JSON-Auswertung enthält auch jeden Fold einzeln und die Prüfsumme der jeweiligen Fallmenge. Die Folds 2–4 enthalten Kacheln aus der Parameterwahl. Die 120 STEM-Fälle von Fold 0 sind Teil beider Gesamtvergleiche.

## STEM · Fold 0 · 120 Fälle

| Regel | Pfad | Fälle | Pixel auf H | NRMSE Regel / axes | CRPS Regel / axes |
|---|---|---:|---:|---:|---:|
| Mischung | Nur Fourier-Adapter | 13 | 145.819 | 0,231053 / 0,464325 | 0,153192 / 0,362428 |
| Mischung | Nur NLM | 4 | 9.506 | 0,045009 / 0,045473 | 0,032706 / 0,035568 |
| Mischung | Fourier-Adapter + NLM | 103 | 1.023.008 | 0,088256 / 0,096085 | 0,064732 / 0,070458 |
| Mischung | Gitterfit | 9 | 168.653 | 0,373596 / 0,388095 | 0,277257 / 0,289256 |
| Mischung | Glättung statt Gitter | 107 | 1.000.174 | 0,066005 / 0,115540 | 0,046819 / 0,090926 |
| Mischung | ↳ Schwache Peaks | 107 | 1.000.174 | 0,066005 / 0,115540 | 0,046819 / 0,090926 |
| Mischung | NLM · nur Patches im Fall | 46 | 316.851 | 0,035496 / 0,042255 | 0,030127 / 0,034414 |
| Mischung | NLM · gemischter Fall | 61 | 715.663 | 0,088205 / 0,097911 | 0,064695 / 0,070741 |
| Mischung | NLM · Patchpixel | 107 | 838.961 | 0,043974 / 0,070830 | 0,032530 / 0,050239 |
| Mischung | ↳ Scanabbruch | 7 | 9.310 | 0,078555 / 0,209290 | 0,042789 / 0,128078 |
| Mischung | ↳ Übrige Masken | 100 | 829.651 | 0,037058 / 0,043138 | 0,030478 / 0,034671 |
| Mischung | NLM · Rückfallpixel | 61 | 193.553 | 0,094042 / 0,105491 | 0,068288 / 0,074302 |
| Mischung | ↳ Beide Achsen | 30 | 14.509 | 0,042039 / 0,044660 | 0,032873 / 0,036378 |
| Mischung | ↳ Eine Achse | 24 | 48.828 | 0,039373 / 0,044782 | 0,031078 / 0,035314 |
| Mischung | ↳ Median ohne Stütze | 4 | 57 | 0,120847 / 0,381672 | 0,077427 / 0,309874 |
| Mischung | ↳ Median bei Scanabbruch | 7 | 130.159 | 0,351471 / 0,362245 | 0,246980 / 0,254522 |
| Mischung | Gitterfit + Patch | 7 | 9.310 | 0,078555 / 0,209290 | 0,042789 / 0,128078 |
| Mischung | Gitterfit + Rückfall | 7 | 130.159 | 0,351471 / 0,362245 | 0,246980 / 0,254522 |
| Mischung | Glättung + Patch | 96 | 823.027 | 0,037110 / 0,043302 | 0,030497 / 0,034725 |
| Mischung | Glättung + Rückfall | 50 | 60.512 | 0,043074 / 0,054714 | 0,032793 / 0,038514 |
| Harte Wahl | Nur Fourier-Adapter | 78 | 922.508 | 0,076599 / 0,106667 | 0,054448 / 0,080133 |
| Harte Wahl | Nur NLM | 42 | 255.825 | 0,063410 / 0,067240 | 0,040215 / 0,043343 |
| Harte Wahl | Gitterfit | 8 | 135.988 | 0,375868 / 0,392255 | 0,278880 / 0,292145 |
| Harte Wahl | Glättung statt Gitter | 70 | 786.520 | 0,067452 / 0,116993 | 0,047242 / 0,091317 |
| Harte Wahl | ↳ Schwache Peaks | 70 | 786.520 | 0,067452 / 0,116993 | 0,047242 / 0,091317 |
| Harte Wahl | NLM · nur Patches im Fall | 26 | 157.788 | 0,035617 / 0,041640 | 0,030129 / 0,034275 |
| Harte Wahl | NLM · gemischter Fall | 16 | 98.037 | 0,077727 / 0,079362 | 0,045381 / 0,047787 |
| Harte Wahl | NLM · Patchpixel | 42 | 209.903 | 0,037314 / 0,042326 | 0,028952 / 0,032800 |
| Harte Wahl | ↳ Scanabbruch | 1 | 1.387 | 0,036997 / 0,043113 | 0,020875 / 0,024361 |
| Harte Wahl | ↳ Übrige Masken | 41 | 208.516 | 0,037378 / 0,042169 | 0,030567 / 0,034488 |
| Harte Wahl | NLM · Rückfallpixel | 16 | 45.922 | 0,084468 / 0,084468 | 0,047906 / 0,049663 |
| Harte Wahl | ↳ Beide Achsen | 13 | 7.928 | 0,047703 / 0,047703 | 0,033733 / 0,036308 |
| Harte Wahl | ↳ Eine Achse | 2 | 6.716 | 0,047242 / 0,047242 | 0,033426 / 0,035989 |
| Harte Wahl | ↳ Median bei Scanabbruch | 1 | 31.278 | 0,195221 / 0,195221 | 0,090731 / 0,090045 |

| Gitterfits innen | Fourier außen | Fälle | Mischung | Hart | axes | Glättung |
|---|---|---:|---:|---:|---:|---:|
| 0 | Glättung | 106 | 0,054106 / 0,038504 | 0,054511 / 0,038592 | 0,110870 / 0,084769 | 0,054603 / 0,039727 |
| 1 | Glättung | 2 | 0,157233 / 0,087910 | 0,157233 / 0,087921 | 0,512379 / 0,426941 | 0,157233 / 0,087410 |
| 2 | Gitter | 9 | 0,373596 / 0,277257 | 0,372617 / 0,276616 | 0,388095 / 0,289256 | 0,332746 / 0,241407 |
| 2 | Glättung | 3 | 0,289788 / 0,193135 | 0,289788 / 0,193171 | 0,496078 / 0,404586 | 0,289788 / 0,191329 |

## STEM · Fold 1 · 120 Fälle

| Regel | Pfad | Fälle | Pixel auf H | NRMSE Regel / axes | CRPS Regel / axes |
|---|---|---:|---:|---:|---:|
| Mischung | Nur Fourier-Adapter | 14 | 180.805 | 0,116132 / 0,133560 | 0,065755 / 0,076523 |
| Mischung | Nur NLM | 8 | 41.067 | 0,073281 / 0,087514 | 0,049248 / 0,058764 |
| Mischung | Fourier-Adapter + NLM | 98 | 967.640 | 0,094214 / 0,109279 | 0,056231 / 0,064734 |
| Mischung | Gitterfit | 90 | 898.151 | 0,106011 / 0,123458 | 0,060245 / 0,070190 |
| Mischung | Glättung statt Gitter | 22 | 250.294 | 0,065067 / 0,072050 | 0,046870 / 0,051834 |
| Mischung | ↳ Schwache Peaks | 7 | 84.650 | 0,074447 / 0,085681 | 0,052421 / 0,057468 |
| Mischung | ↳ Kollinear | 15 | 165.644 | 0,061130 / 0,073495 | 0,043825 / 0,052991 |
| Mischung | NLM · nur Patches im Fall | 54 | 395.226 | 0,092602 / 0,111172 | 0,054479 / 0,064979 |
| Mischung | NLM · gemischter Fall | 52 | 613.481 | 0,090035 / 0,103733 | 0,052651 / 0,060555 |
| Mischung | NLM · Patchpixel | 106 | 849.788 | 0,086182 / 0,107931 | 0,051348 / 0,063547 |
| Mischung | ↳ Scanabbruch | 10 | 9.675 | 0,087963 / 0,125291 | 0,052112 / 0,073326 |
| Mischung | ↳ Übrige Masken | 96 | 840.113 | 0,085826 / 0,104459 | 0,051195 / 0,061592 |
| Mischung | NLM · Rückfallpixel | 52 | 158.919 | 0,071979 / 0,086633 | 0,047069 / 0,055029 |
| Mischung | ↳ Beide Achsen | 23 | 16.130 | 0,047072 / 0,058935 | 0,035717 / 0,042602 |
| Mischung | ↳ Eine Achse | 19 | 16.196 | 0,076069 / 0,099227 | 0,045621 / 0,059326 |
| Mischung | ↳ Median bei Scanabbruch | 10 | 126.593 | 0,137210 / 0,138418 | 0,082459 / 0,081831 |
| Mischung | Gitterfit + Patch | 79 | 636.723 | 0,103125 / 0,121369 | 0,058673 / 0,069112 |
| Mischung | Gitterfit + Rückfall | 39 | 125.934 | 0,071361 / 0,088425 | 0,045517 / 0,054926 |
| Mischung | Glättung + Patch | 19 | 180.672 | 0,036911 / 0,061507 | 0,029927 / 0,043836 |
| Mischung | Glättung + Rückfall | 7 | 24.311 | 0,094758 / 0,096063 | 0,066100 / 0,066722 |
| Harte Wahl | Nur Fourier-Adapter | 92 | 962.813 | 0,107522 / 0,123040 | 0,061539 / 0,071024 |
| Harte Wahl | Nur NLM | 28 | 226.699 | 0,064210 / 0,073710 | 0,043848 / 0,049311 |
| Harte Wahl | Gitterfit | 87 | 871.934 | 0,106324 / 0,123456 | 0,060349 / 0,070187 |
| Harte Wahl | Glättung statt Gitter | 5 | 90.879 | 0,118549 / 0,123352 | 0,071266 / 0,078550 |
| Harte Wahl | ↳ Schwache Peaks | 3 | 64.000 | 0,144516 / 0,148519 | 0,088441 / 0,096754 |
| Harte Wahl | ↳ Kollinear | 2 | 26.879 | 0,055617 / 0,063104 | 0,033136 / 0,038221 |
| Harte Wahl | NLM · nur Patches im Fall | 16 | 94.715 | 0,045506 / 0,056905 | 0,033602 / 0,039595 |
| Harte Wahl | NLM · gemischter Fall | 12 | 131.984 | 0,082914 / 0,090515 | 0,054093 / 0,059028 |
| Harte Wahl | NLM · Patchpixel | 28 | 174.306 | 0,047872 / 0,069778 | 0,034845 / 0,046589 |
| Harte Wahl | ↳ Scanabbruch | 4 | 4.093 | 0,081127 / 0,147734 | 0,050962 / 0,088386 |
| Harte Wahl | ↳ Übrige Masken | 24 | 170.213 | 0,041222 / 0,054187 | 0,031622 / 0,038229 |
| Harte Wahl | NLM · Rückfallpixel | 12 | 52.393 | 0,093056 / 0,093056 | 0,061113 / 0,061615 |
| Harte Wahl | ↳ Beide Achsen | 5 | 4.958 | 0,081284 / 0,081284 | 0,052251 / 0,053227 |
| Harte Wahl | ↳ Eine Achse | 3 | 1.082 | 0,034201 / 0,034201 | 0,028650 / 0,031306 |
| Harte Wahl | ↳ Median bei Scanabbruch | 4 | 46.353 | 0,163684 / 0,163684 | 0,102438 / 0,100313 |

| Gitterfits innen | Fourier außen | Fälle | Mischung | Hart | axes | Glättung |
|---|---|---:|---:|---:|---:|---:|
| 0 | Glättung | 30 | 0,067435 / 0,047262 | 0,067083 / 0,047100 | 0,076758 / 0,053303 | 0,076694 / 0,050086 |
| 2 | Gitter | 90 | 0,106011 / 0,060245 | 0,106273 / 0,060341 | 0,123458 / 0,070190 | 0,112000 / 0,063716 |

## STEM · Full · 570 Fälle

| Regel | Pfad | Fälle | Pixel auf H | NRMSE Regel / axes | CRPS Regel / axes |
|---|---|---:|---:|---:|---:|
| Mischung | Nur Fourier-Adapter | 51 | 641.805 | 0,116885 / 0,150146 | 0,068586 / 0,093244 |
| Mischung | Nur NLM | 30 | 182.825 | 0,053357 / 0,063796 | 0,039088 / 0,046373 |
| Mischung | Fourier-Adapter + NLM | 489 | 5.265.307 | 0,085112 / 0,098006 | 0,054915 / 0,063788 |
| Mischung | Gitterfit | 339 | 3.632.847 | 0,108463 / 0,126242 | 0,066491 / 0,077751 |
| Mischung | Glättung statt Gitter | 201 | 2.274.265 | 0,067357 / 0,095405 | 0,050117 / 0,076407 |
| Mischung | ↳ Schwache Peaks | 172 | 1.948.357 | 0,067903 / 0,096265 | 0,050463 / 0,076687 |
| Mischung | ↳ Kollinear | 29 | 325.908 | 0,060532 / 0,071055 | 0,044777 / 0,055022 |
| Mischung | NLM · nur Patches im Fall | 243 | 1.968.185 | 0,079398 / 0,095123 | 0,050660 / 0,060892 |
| Mischung | NLM · gemischter Fall | 276 | 3.479.947 | 0,086484 / 0,100429 | 0,054022 / 0,062818 |
| Mischung | NLM · Patchpixel | 519 | 4.471.804 | 0,074282 / 0,093474 | 0,048092 / 0,060529 |
| Mischung | ↳ Scanabbruch | 53 | 63.949 | 0,089295 / 0,133643 | 0,054374 / 0,081463 |
| Mischung | ↳ Übrige Masken | 466 | 4.407.855 | 0,071280 / 0,085440 | 0,046836 / 0,056342 |
| Mischung | NLM · Rückfallpixel | 276 | 976.328 | 0,086356 / 0,103535 | 0,056463 / 0,067112 |
| Mischung | ↳ Beide Achsen | 126 | 63.320 | 0,069756 / 0,084815 | 0,047659 / 0,058229 |
| Mischung | ↳ Eine Achse | 97 | 106.438 | 0,070498 / 0,087384 | 0,046449 / 0,057546 |
| Mischung | ↳ Median ohne Stütze | 5 | 58 | 0,101376 / 0,274759 | 0,063221 / 0,212179 |
| Mischung | ↳ Median bei Scanabbruch | 53 | 806.512 | 0,151779 / 0,156789 | 0,095628 / 0,099539 |
| Mischung | Gitterfit + Patch | 311 | 2.574.048 | 0,096297 / 0,118038 | 0,057332 / 0,070966 |
| Mischung | Gitterfit + Rückfall | 173 | 772.557 | 0,097804 / 0,119352 | 0,061824 / 0,075157 |
| Mischung | Glättung + Patch | 178 | 1.730.310 | 0,040487 / 0,060129 | 0,034309 / 0,047228 |
| Mischung | Glättung + Rückfall | 89 | 188.392 | 0,062378 / 0,072488 | 0,045222 / 0,050619 |
| Harte Wahl | Nur Fourier-Adapter | 446 | 5.071.304 | 0,093570 / 0,113062 | 0,059305 / 0,074212 |
| Harte Wahl | Nur NLM | 124 | 1.018.633 | 0,057847 / 0,062800 | 0,040816 / 0,045768 |
| Harte Wahl | Gitterfit | 324 | 3.393.259 | 0,108627 / 0,126375 | 0,066578 / 0,077848 |
| Harte Wahl | Glättung statt Gitter | 122 | 1.678.045 | 0,072330 / 0,099378 | 0,052709 / 0,078861 |
| Harte Wahl | ↳ Schwache Peaks | 117 | 1.618.157 | 0,072410 / 0,099359 | 0,052926 / 0,078894 |
| Harte Wahl | ↳ Kollinear | 5 | 59.888 | 0,048337 / 0,054194 | 0,035099 / 0,042259 |
| Harte Wahl | NLM · nur Patches im Fall | 74 | 508.653 | 0,037862 / 0,045441 | 0,031553 / 0,037184 |
| Harte Wahl | NLM · gemischter Fall | 50 | 509.980 | 0,067813 / 0,069960 | 0,045244 / 0,049267 |
| Harte Wahl | NLM · Patchpixel | 124 | 728.428 | 0,047722 / 0,058498 | 0,035820 / 0,043712 |
| Harte Wahl | ↳ Scanabbruch | 18 | 21.707 | 0,087733 / 0,122636 | 0,053329 / 0,073040 |
| Harte Wahl | ↳ Übrige Masken | 106 | 706.721 | 0,039720 / 0,045670 | 0,032318 / 0,037847 |
| Harte Wahl | NLM · Rückfallpixel | 50 | 290.205 | 0,073552 / 0,073552 | 0,047906 / 0,050608 |
| Harte Wahl | ↳ Beide Achsen | 25 | 18.878 | 0,049787 / 0,049787 | 0,034960 / 0,037715 |
| Harte Wahl | ↳ Eine Achse | 7 | 10.609 | 0,047115 / 0,047115 | 0,036894 / 0,041799 |
| Harte Wahl | ↳ Median bei Scanabbruch | 18 | 260.718 | 0,147521 / 0,147521 | 0,084811 / 0,085202 |

| Gitterfits innen | Fourier außen | Fälle | Mischung | Hart | axes | Glättung |
|---|---|---:|---:|---:|---:|---:|
| 0 | Glättung | 223 | 0,063288 / 0,047333 | 0,063756 / 0,047519 | 0,090672 / 0,071315 | 0,064345 / 0,047927 |
| 1 | Glättung | 5 | 0,087344 / 0,056858 | 0,090237 / 0,057433 | 0,209237 / 0,175806 | 0,086878 / 0,056735 |
| 2 | Gitter | 339 | 0,108463 / 0,066491 | 0,108568 / 0,066526 | 0,126242 / 0,077751 | 0,114333 / 0,068561 |
| 2 | Glättung | 3 | 0,289788 / 0,193135 | 0,289788 / 0,193171 | 0,496078 / 0,404586 | 0,289788 / 0,191329 |

## Alle · Fold 0 · 720 Fälle

| Regel | Pfad | Fälle | Pixel auf H | NRMSE Regel / axes | CRPS Regel / axes |
|---|---|---:|---:|---:|---:|
| Mischung | Nur axes | 8 | 252.489 | 0,018374 / 0,018374 | 0,017942 / 0,018623 |
| Mischung | Nur NLM | 2 | 23.666 | 0,204507 / 0,211300 | 0,137185 / 0,142794 |
| Mischung | axes + NLM | 710 | 7.635.088 | 0,067316 / 0,071602 | 0,044890 / 0,047630 |
| Mischung | axes · beide Achsen | 478 | 2.375.713 | 0,045224 / 0,049162 | 0,031529 / 0,033732 |
| Mischung | axes · eine Achse | 240 | 3.623.652 | 0,039097 / 0,040793 | 0,028014 / 0,029474 |
| Mischung | axes · Median ohne Stütze | 120 | 8.612 | 0,062493 / 0,146895 | 0,039499 / 0,089539 |
| Mischung | axes · Median bei Scanabbruch | 119 | 1.879.600 | 0,174123 / 0,181238 | 0,112115 / 0,118591 |
| Mischung | NLM · nur Patches im Fall | 322 | 2.428.852 | 0,035931 / 0,040346 | 0,027063 / 0,029011 |
| Mischung | NLM · gemischter Fall | 388 | 5.220.430 | 0,077024 / 0,081746 | 0,049944 / 0,053169 |
| Mischung | NLM · nur Rückfall im Fall | 2 | 9.472 | 0,343660 / 0,343660 | 0,275161 / 0,271712 |
| Mischung | NLM · Patchpixel | 710 | 5.678.736 | 0,047318 / 0,066271 | 0,031686 / 0,043895 |
| Mischung | ↳ Scanabbruch | 118 | 153.057 | 0,070329 / 0,162177 | 0,041092 / 0,103119 |
| Mischung | ↳ Übrige Masken | 592 | 5.525.679 | 0,042716 / 0,047090 | 0,029805 / 0,032051 |
| Mischung | NLM · Rückfallpixel | 390 | 1.980.018 | 0,102668 / 0,102668 | 0,069505 / 0,069740 |
| Mischung | ↳ Beide Achsen | 151 | 99.823 | 0,094180 / 0,094180 | 0,067513 / 0,067939 |
| Mischung | ↳ Eine Achse | 119 | 130.808 | 0,054110 / 0,054110 | 0,035155 / 0,035982 |
| Mischung | ↳ Median ohne Stütze | 5 | 60 | 0,253260 / 0,253260 | 0,198790 / 0,196072 |
| Mischung | ↳ Median bei Scanabbruch | 120 | 1.749.327 | 0,181587 / 0,181587 | 0,119998 / 0,119012 |
| Harte Wahl | Nur axes | 191 | 3.203.460 | 0,072395 / 0,072395 | 0,043758 / 0,044115 |
| Harte Wahl | Nur NLM | 529 | 4.707.783 | 0,071414 / 0,074823 | 0,047699 / 0,050018 |
| Harte Wahl | axes · beide Achsen | 77 | 217.585 | 0,068337 / 0,068337 | 0,041141 / 0,041482 |
| Harte Wahl | axes · eine Achse | 119 | 2.830.885 | 0,046793 / 0,046793 | 0,030838 / 0,031417 |
| Harte Wahl | axes · Median ohne Stütze | 15 | 1.205 | 0,146897 / 0,146897 | 0,087342 / 0,087053 |
| Harte Wahl | axes · Median bei Scanabbruch | 10 | 153.785 | 0,127628 / 0,127628 | 0,074107 / 0,073947 |
| Harte Wahl | NLM · nur Patches im Fall | 291 | 2.254.323 | 0,035822 / 0,039234 | 0,027147 / 0,028634 |
| Harte Wahl | NLM · gemischter Fall | 236 | 2.443.988 | 0,084923 / 0,088955 | 0,054771 / 0,057759 |
| Harte Wahl | NLM · nur Rückfall im Fall | 2 | 9.472 | 0,343660 / 0,343660 | 0,275102 / 0,271712 |
| Harte Wahl | NLM · Patchpixel | 527 | 2.984.941 | 0,049413 / 0,068842 | 0,032953 / 0,045781 |
| Harte Wahl | ↳ Scanabbruch | 108 | 139.893 | 0,070786 / 0,159641 | 0,041095 / 0,101423 |
| Harte Wahl | ↳ Übrige Masken | 419 | 2.845.048 | 0,044324 / 0,047223 | 0,031014 / 0,032533 |
| Harte Wahl | NLM · Rückfallpixel | 238 | 1.722.842 | 0,110277 / 0,110277 | 0,075168 / 0,075519 |
| Harte Wahl | ↳ Beide Achsen | 107 | 70.804 | 0,092973 / 0,092973 | 0,066555 / 0,067139 |
| Harte Wahl | ↳ Eine Achse | 21 | 43.275 | 0,046294 / 0,046294 | 0,031904 / 0,033500 |
| Harte Wahl | ↳ Median ohne Stütze | 4 | 57 | 0,381672 / 0,381672 | 0,314310 / 0,309874 |
| Harte Wahl | ↳ Median bei Scanabbruch | 110 | 1.608.706 | 0,180763 / 0,180763 | 0,119423 / 0,118540 |
