# Welche Pfade nimmt der Selektor?

[Ergebnis und Reproduktion](selector.md) · [Berechnung](../research/selector_report.py) · [Pfade der Kandidaten](../research/lookup_report.py)

Alle Zeilen vergleichen die vollständige Methode mit `axes` auf **denselben Fällen oder denselben Zielpixeln H**. Wir mitteln über vorhandene Wiederholungen eines Bildes und Maskentyps, dann Bilder und zuletzt vertretene Kanal-Masken-Zellen. Der CRPS verwendet die jeweils für den gesamten Kanal kalibrierte Streuung. Bei identischen Mittelwerten können deshalb die CRPS-Werte voneinander abweichen.

## Entscheidungen pro Bild

Bei weniger als vier Fit-Gruppen greift die Kanalwahl. Das betrifft ausschließlich KPFM mit drei Train-Gruppen pro Rotation. Hier gewinnt immer die Glättung. Eine Wahl ohne Kanalstütze, ein Gleichstand am Minimum und eine Begrenzung negativer Fehlerschätzungen treten in keinem der drei äußeren Vergleiche auf.

Die ersten Ebenen beschreiben den Weg zur Entscheidung und die gewählte Methode. Bei NLM und PatchMatch bezeichnet „teilweise gestützt“ Fälle mit gestützten und ungestützten Zielpixeln. Die Kennzahlen gelten hier für den gesamten Fall. Die STEM-Zeilen beschreiben den Gitterdetektor unabhängig von der späteren Wahl. Bei einem Merkmal ohne Stütze fehlen alle sichtbaren Paare oder Tripel der entsprechenden Richtung. Der Merkmalswert ist dann null. Die verschiedenen Ebenen überlappen sich. Angegeben sind alle beobachteten Pfade.

| Pfad | Lauf | Fälle | NRMSE Selektor / axes | CRPS Selektor / axes |
| --- | ---: | ---: | ---: | ---: |
| Extra Trees | Standard | 660 | 0,060044 / 0,070355 | 0,040145 / 0,048258 |
| Extra Trees | Full | 3.360 | 0,058612 / 0,066399 | 0,038407 / 0,043990 |
| Rückfall auf Kanalwahl | Standard | 60 | 0,072520 / 0,076274 | 0,042429 / 0,044773 |
| Rückfall auf Kanalwahl | Full | 300 | 0,065661 / 0,068470 | 0,038191 / 0,039870 |
| Extra Trees → Achsen | Standard | 25 | 0,025934 / 0,025934 | 0,019041 / 0,020231 |
| Extra Trees → Achsen | Full | 144 | 0,044908 / 0,044908 | 0,026723 / 0,027569 |
| Extra Trees → Fourier | Standard | 95 | 0,075206 / 0,104676 | 0,054195 / 0,079345 |
| Extra Trees → Fourier | Full | 467 | 0,094040 / 0,114806 | 0,059243 / 0,074543 |
| Extra Trees → NLM | Standard | 90 | 0,025836 / 0,027836 | 0,021956 / 0,023297 |
| Extra Trees → NLM | Full | 404 | 0,033222 / 0,036432 | 0,026299 / 0,029388 |
| Extra Trees → PatchMatch | Standard | 134 | 0,068998 / 0,074740 | 0,043858 / 0,047694 |
| Extra Trees → PatchMatch | Full | 716 | 0,057249 / 0,061609 | 0,036668 / 0,039830 |
| Extra Trees → Glättung | Standard | 316 | 0,064776 / 0,068961 | 0,040303 / 0,042676 |
| Extra Trees → Glättung | Full | 1.629 | 0,046908 / 0,049911 | 0,031922 / 0,033996 |
| Kanalwahl → Glättung | Standard | 60 | 0,072520 / 0,076274 | 0,042429 / 0,044773 |
| Kanalwahl → Glättung | Full | 300 | 0,065661 / 0,068470 | 0,038191 / 0,039870 |
| Rauschmaß in y-Richtung ohne Stütze | Full | 3 | 0,026897 / 0,026897 | 0,018877 / 0,019432 |
| STEM · kollineare Peaks | Full | 36 | 0,047310 / 0,071436 | 0,035618 / 0,053698 |
| STEM · Gitter erkannt | Standard | 9 | 0,372602 / 0,388095 | 0,276084 / 0,289256 |
| STEM · Gitter erkannt | Full | 339 | 0,109086 / 0,126242 | 0,066802 / 0,077751 |
| STEM · schwache Peaks | Standard | 111 | 0,066448 / 0,115271 | 0,047237 / 0,090825 |
| STEM · schwache Peaks | Full | 195 | 0,068806 / 0,096477 | 0,050844 / 0,076836 |
| NLM · teilweise gestützt | Standard | 14 | 0,031773 / 0,033281 | 0,024469 / 0,025765 |
| NLM · teilweise gestützt | Full | 111 | 0,032691 / 0,036423 | 0,023907 / 0,026623 |
| NLM · voll gestützt | Standard | 76 | 0,020782 / 0,023132 | 0,019707 / 0,021178 |
| NLM · voll gestützt | Full | 293 | 0,027330 / 0,030728 | 0,023803 / 0,026692 |
| PatchMatch · teilweise gestützt | Standard | 92 | 0,064162 / 0,069141 | 0,041840 / 0,045100 |
| PatchMatch · teilweise gestützt | Full | 542 | 0,054794 / 0,059056 | 0,035377 / 0,038596 |
| PatchMatch · voll gestützt | Standard | 42 | 0,064472 / 0,070610 | 0,041152 / 0,045406 |
| PatchMatch · voll gestützt | Full | 174 | 0,062513 / 0,066970 | 0,039908 / 0,043263 |

## Zielpixel nach Verfahren und Stützung

NLM und PatchMatch liefern die Rückfallmasken in ihren Metadaten. Für die Auswertung werden sie mit H geschnitten. Auf Rückfallpixeln prüft der Bericht die exakte Übereinstimmung der Mittelwerte mit `axes`. Für Fourier zählt der tatsächlich ausgeführte Gitterfit oder der jeweilige Glättungsgrund. Ein Fall kann mehrere Zeilen belegen. Jedes Zielpixel zählt in der folgenden Tabelle genau einmal.

| Pfad | Lauf | Fälle | Zielpixel | NRMSE Selektor / axes | CRPS Selektor / axes |
| --- | ---: | ---: | ---: | ---: | ---: |
| Achsen · beide Achsen | Standard | 5 | 5.552 | 0,038838 / 0,038838 | 0,022890 / 0,023759 |
| Achsen · beide Achsen | Full | 38 | 29.783 | 0,053399 / 0,053399 | 0,031472 / 0,032264 |
| Achsen · Median ohne Achse | Full | 13 | 785 | 0,138560 / 0,138560 | 0,074696 / 0,074506 |
| Achsen · eine Achse | Standard | 20 | 539.261 | 0,013029 / 0,013029 | 0,015191 / 0,016704 |
| Achsen · eine Achse | Full | 119 | 2.648.788 | 0,044235 / 0,044235 | 0,026250 / 0,026966 |
| Fourier · Glättung bei kollinearen Peaks | Full | 19 | 187.234 | 0,049649 / 0,076990 | 0,038073 / 0,059406 |
| Fourier · Gitterfit | Standard | 9 | 168.653 | 0,372602 / 0,388095 | 0,276084 / 0,289256 |
| Fourier · Gitterfit | Full | 329 | 3.616.892 | 0,109022 / 0,126695 | 0,066886 / 0,078141 |
| Fourier · Glättung bei schwachen Peaks | Standard | 86 | 711.819 | 0,066467 / 0,115522 | 0,047276 / 0,090890 |
| Fourier · Glättung bei schwachen Peaks | Full | 119 | 1.308.691 | 0,068194 / 0,095402 | 0,050103 / 0,075404 |
| NLM · Rückfall · beide Achsen | Standard | 14 | 8.316 | 0,036077 / 0,036077 | 0,028248 / 0,029003 |
| NLM · Rückfall · beide Achsen | Full | 97 | 46.191 | 0,059797 / 0,059797 | 0,038856 / 0,039429 |
| NLM · Rückfall · Median ohne Achse | Full | 4 | 19 | 0,203497 / 0,203497 | 0,159683 / 0,158345 |
| NLM · Rückfall · eine Achse | Full | 16 | 8.351 | 0,017564 / 0,017564 | 0,017743 / 0,019458 |
| NLM · mit Stütze | Standard | 90 | 781.978 | 0,024494 / 0,026571 | 0,021230 / 0,022641 |
| NLM · mit Stütze | Full | 404 | 3.170.453 | 0,031818 / 0,035426 | 0,025659 / 0,028925 |
| PatchMatch · Rückfall · beide Achsen | Standard | 24 | 1.186 | 0,048721 / 0,048721 | 0,037386 / 0,038528 |
| PatchMatch · Rückfall · beide Achsen | Full | 168 | 7.443 | 0,044219 / 0,044219 | 0,033150 / 0,034322 |
| PatchMatch · Rückfall · Median bei Cutoff | Standard | 62 | 764.117 | 0,115613 / 0,115613 | 0,067642 / 0,067006 |
| PatchMatch · Rückfall · Median bei Cutoff | Full | 352 | 4.280.095 | 0,118604 / 0,118604 | 0,070310 / 0,069735 |
| PatchMatch · Rückfall · Median ohne Achse | Standard | 1 | 2 | 0,607171 / 0,607171 | 0,543467 / 0,536507 |
| PatchMatch · Rückfall · Median ohne Achse | Full | 5 | 25 | 0,344082 / 0,344082 | 0,300478 / 0,296817 |
| PatchMatch · Rückfall · eine Achse | Standard | 6 | 1.004 | 0,042965 / 0,042965 | 0,032413 / 0,034647 |
| PatchMatch · Rückfall · eine Achse | Full | 22 | 1.566 | 0,040366 / 0,040366 | 0,031368 / 0,032361 |
| PatchMatch · mit Stütze | Standard | 134 | 737.497 | 0,066401 / 0,076234 | 0,042375 / 0,048821 |
| PatchMatch · mit Stütze | Full | 716 | 3.559.411 | 0,052926 / 0,061475 | 0,034182 / 0,039955 |
| Glättung | Standard | 376 | 4.191.858 | 0,067221 / 0,071270 | 0,040974 / 0,043338 |
| Glättung | Full | 1.929 | 20.968.260 | 0,051597 / 0,054550 | 0,033489 / 0,035465 |

Die Pfade decken 7.911.243 Zielpixel in Standard und 39.833.987 Zielpixel in Full ab.

### Rückfälle von NLM und PatchMatch insgesamt

Hier sind die Rückfallpixel je Verfahren zusammengefasst. Die Summen sind bereits in den Einzelpfaden enthalten. Für die Fehlermaße werten wir je Fall die Vereinigung seiner Rückfallpixel aus. Kein Fall mit NLM oder PatchMatch fällt auf ganz H zurück.

| Lauf | Verfahren | Fälle | Rückfallpixel | NRMSE Selektor / axes | CRPS Selektor / axes |
| --- | ---: | ---: | ---: | ---: | ---: |
| Quick | NLM | 1 | 18.178 | 0,103076 / 0,103076 | 0,058325 / 0,058269 |
| Quick | PatchMatch | 5 | 28.669 | 0,056351 / 0,056351 | 0,037277 / 0,037530 |
| Standard | NLM | 14 | 8.316 | 0,036077 / 0,036077 | 0,028248 / 0,029003 |
| Standard | PatchMatch | 92 | 766.309 | 0,092623 / 0,092623 | 0,056847 / 0,057466 |
| Full | NLM | 111 | 54.561 | 0,061294 / 0,061294 | 0,041660 / 0,042500 |
| Full | PatchMatch | 542 | 4.289.129 | 0,070052 / 0,070052 | 0,045317 / 0,046029 |

## Quick als Funktionstest

Die innere Kreuzvalidierung mit nur einer Maskenrealisierung wählt Ridge. Die 30 Fälle dienen der technischen Prüfung.

| Pfad | Lauf | Fälle | NRMSE Selektor / axes | CRPS Selektor / axes |
| --- | ---: | ---: | ---: | ---: |
| Ridge | Quick | 24 | 0,046441 / 0,049573 | 0,033344 / 0,034376 |
| Rückfall auf Kanalwahl | Quick | 6 | 0,068706 / 0,071490 | 0,039998 / 0,041990 |
| Ridge → Achsen | Quick | 1 | 0,015381 / 0,015381 | 0,017160 / 0,018250 |
| Ridge → Fourier | Quick | 6 | 0,070674 / 0,076194 | 0,046883 / 0,047244 |
| Ridge → NLM | Quick | 6 | 0,032995 / 0,034254 | 0,027096 / 0,028125 |
| Ridge → PatchMatch | Quick | 8 | 0,047959 / 0,050641 | 0,033563 / 0,034960 |
| Ridge → Glättung | Quick | 3 | 0,031174 / 0,035519 | 0,023570 / 0,024961 |
| Kanalwahl → Glättung | Quick | 6 | 0,068706 / 0,071490 | 0,039998 / 0,041990 |
| STEM · Gitter erkannt | Quick | 1 | 0,235842 / 0,238964 | 0,115964 / 0,118340 |
| STEM · schwache Peaks | Quick | 5 | 0,037640 / 0,043640 | 0,033067 / 0,033025 |
| NLM · teilweise gestützt | Quick | 1 | 0,099452 / 0,102255 | 0,055853 / 0,057715 |
| NLM · voll gestützt | Quick | 5 | 0,019704 / 0,020654 | 0,021345 / 0,022207 |
| PatchMatch · teilweise gestützt | Quick | 5 | 0,054730 / 0,057238 | 0,037488 / 0,039171 |
| PatchMatch · voll gestützt | Quick | 3 | 0,036674 / 0,039646 | 0,027023 / 0,027942 |

| Pfad | Lauf | Fälle | Zielpixel | NRMSE Selektor / axes | CRPS Selektor / axes |
| --- | ---: | ---: | ---: | ---: | ---: |
| Achsen · eine Achse | Quick | 1 | 30.407 | 0,015381 / 0,015381 | 0,017160 / 0,018250 |
| Fourier · Gitterfit | Quick | 1 | 19.712 | 0,235842 / 0,238964 | 0,115964 / 0,118340 |
| Fourier · Glättung bei schwachen Peaks | Quick | 5 | 59.055 | 0,037640 / 0,043640 | 0,033067 / 0,033025 |
| NLM · Rückfall · Median bei Cutoff | Quick | 1 | 18.178 | 0,103076 / 0,103076 | 0,058325 / 0,058269 |
| NLM · mit Stütze | Quick | 6 | 46.331 | 0,022173 / 0,032538 | 0,022213 / 0,027032 |
| PatchMatch · Rückfall · beide Achsen | Quick | 2 | 10 | 0,023321 / 0,023321 | 0,022483 / 0,023164 |
| PatchMatch · Rückfall · Median bei Cutoff | Quick | 2 | 28.597 | 0,103457 / 0,103457 | 0,058215 / 0,057924 |
| PatchMatch · Rückfall · eine Achse | Quick | 1 | 62 | 0,028198 / 0,028198 | 0,024991 / 0,025474 |
| PatchMatch · mit Stütze | Quick | 8 | 69.287 | 0,050446 / 0,056091 | 0,034809 / 0,038618 |
| Glättung | Quick | 9 | 118.145 | 0,056195 / 0,059499 | 0,034522 / 0,036314 |
