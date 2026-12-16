# Finalisten vorbereiten und lokal prüfen · #32

**Alle 122 Originalbilder sind eindeutig zugeordnet.** Für jedes Bild liefert das Manifest genau eine der sechs Maskenarten. Die Verfahren können die vorhandenen Schlüssel direkt verwenden. Für die Abgabe zählt ausschließlich die echte Lücke M. Der Client packt je gewähltem Datensatz Mittelwert und Standardabweichung aller fehlenden Pixel in Originaleinheiten.

**Auf den 3.660 lokalen Fällen hat fixedweight unter den hier geprüften Kandidaten die kleinste NRMSE.** Mit `distance` liegen NRMSE und CRPS bei 0,057541 und 0,034431, gegenüber 0,066813 und 0,043166 bei `axes`. Ab Zeile 33 eines Scanabbruchs deckt das 90-%-Intervall 84,08 % ab. Auf STEM-Cutoff ist harmonic besser. Für #69 und die noch ausstehenden Teambeiträge liegt hier keine Vergleichszahl vor.

**Stand vor der Teamentscheidung.** Die Vorschläge zu Gewichten, Kalibrierung und Auswahl stehen zur Diskussion. Es gab keinen Kontakt zum Bewertungsserver. Auswahl, Freigabe und formale Einreichung stehen aus.

[Abgabeformat](#was-der-challenge-client-erwartet) · [Vergleich](#vergleich-auf-denselben-fällen) · [Unsicherheit](#wie-viel-ändert-eine-andere-streuung) · [Vorschlag](#vorschlag-für-die-entscheidung) · [Reproduktion](#lokal-reproduzieren) · [Checkliste](#checkliste-bis-19-uhr-wien-am-17122026)

## Was der Challenge-Client erwartet

Alle 122 lokalen Eingaben haben **genau eine** Originalmaske M und einen der sechs unterstützten Schlüssel. Die Tabelle zählt Bilder nach dem `mask_kind` im gelieferten Manifest. Jede der 30 Zellen ist besetzt. Insgesamt fehlen 1.655.409 von 7.995.392 Pixeln. Die Werte der echten Lücken kennt nur der Veranstalter.

| Datensatz | Einheit | scan_lines | random_lines | lakes | blobs | dropped_pixels | cutoff | Bilder |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| afm_height | nm | 4 | 4 | 4 | 3 | 3 | 3 | 21 |
| pfm_amplitude | gelieferte Amplitude | 4 | 4 | 4 | 3 | 3 | 3 | 21 |
| topography | nm | 9 | 9 | 9 | 8 | 8 | 8 | 51 |
| kpfm | V | 2 | 2 | 2 | 2 | 1 | 1 | 10 |
| stem | gelieferte Intensität | 4 | 3 | 3 | 3 | 3 | 3 | 19 |

1. [Challenge 1.27](../challenge/Introduction.md) erlaubt einen oder mehrere Datensätze. Bei jedem Aufruf zählen **alle** Bilder eines gewählten Datensatzes. Die lokale Probe deckt alle fünf ab. Hinzu kommen eine kurze Erklärung der Methode, ihrer physikalischen Annahmen und Fehlerfälle sowie eine Prüfung der Unsicherheit.
2. [Datenleser](../trustfill/data.py) und [Client](../challenge/scoring_client.py) verbinden lokales `<dataset>.npz` und `<dataset>_manifest.json` über die Bild-ID. Das Feld `dataset` stimmt mit dem Dateikanal überein. `mask=True` entspricht exakt den NaN-Stellen in `masked`. [Export](../trustfill/export.py) setzt H leer und gibt dem Adapter ausschließlich das sichtbare Einzelbild mit M und `original_kind`. Im lokalen Vergleich sieht der Adapter M ∪ H und den Schlüssel der Zusatzmaske H. Für echte Lücken stammt der Schlüssel aus dem gelieferten Manifest. Der Adapter bekommt keine Bild-ID.
3. Pro Bild braucht der Client `{image_id: {"mean": μ, "std": σ}}` mit zwei 256 × 256-Arrays in **Originaleinheiten**. Aus mehreren Ziehungen werden vorab Mittelwert und Standardabweichung je Pixel berechnet. Keine Einzelziehungen und keine Varianz übermitteln. Sichtbare Werte bleiben in μ unverändert, σ ist dort lokal null. Auf M müssen beide Felder nach Float32-Konvertierung endlich sein. Lokal verlangen wir σ > 0, der Client lässt auch null zu.
4. `pack_predictions` bildet je Bild die eindimensionalen Float32-Vektoren `<id>__mean` und `<id>__std` in boolescher NumPy-Maskenreihenfolge. Der Client packt diese Werte in **ein komprimiertes NPZ je Datensatz**. Die `*-full.npz` enthalten vollständige lokale Bilder, die `*-payload.npz` nur die Vektoren auf M. Der Client erwartet als Eingabe wieder das Dictionary aus vollständigen Arrays, keine gepackten Vektoren.
5. Die [Aufgabenbeschreibung](../challenge/Introduction.md#scoring) erlaubt unbegrenzt viele Prüfungen und liefert private Kennzahlen und Fehlerkarten. Für unser Team gilt [ein Aufruf je eingefrorenem Finalisten und gewähltem Datensatz](DEVELOPMENT.md#entscheidungsstand), erst nach ausdrücklicher Freigabe und nur durch einen Menschen in [#36](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/36). Keine Nachoptimierung oder neue Kombination nach Rückmeldung. Eine erfolgreiche Wertung allein belegt keine formale Einreichung. Abgabekanal und Empfangsbestätigung sind vom Menschen zu prüfen.
6. Wien, 17.12.2026 um 15 Uhr Zwischenstand und um 19 Uhr Teamziel. Die Frist 18.12.2026 um 05:59 Uhr Wien stammt aus [Teamplan](DEVELOPMENT.md#zeitbudget-und-meilensteine) und #36. In den lokalen Challenge-Unterlagen steht keine eigene Frist. Die fünf vollständigen Beispiele bleiben laut [Vertrag](EVALUATION.md#ein-datensatz-vier-rollen) für eine separate Referenz reserviert. Es liegen dafür keine quantitativen Arrays vor.

### Unbekannte oder gemischte Masken

**Keines der 122 Originale** braucht einen Ersatzschlüssel. `lookup` und `fixedweight` können direkt mit dem Paar (Datensatz, Maskenart) arbeiten. Die lokale Überlagerung M ∪ H ist kein siebter Typ. Ein zusammenhängendes Loch oder mehrere getrennte Komponenten ändern die deklarierte Art nicht.

Der aktuelle Leser weist unbekannte Schlüssel zurück. Wenn für bekannte Kanäle künftig mehrdeutige Masken zugelassen werden, empfehlen wir den ausschließlich auf Train geschätzten **Kanalvektor** und die auf Calibration ermittelte **Kanalstreuung**. Bei Lookup entspräche das der gespeicherten Kanalwahl. #39 speichert außerhalb der Rückfallzellen nicht zwingend einen eigenen Kanalfit. Für diese Fälle müsste der Fit vor dem Einfrieren explizit mitgesichert werden. Keine Maske erraten oder den ersten Zelleneintrag übernehmen. Bei unbekanntem Datensatz oder widersprüchlichem Archiv die Paketbildung anhalten. Der Notfallweg mit harmonic setzt ebenfalls gültige Eingaben voraus.

## Was vor der ersten Validierung feststand

[Zeitgestempelter Plan in #32](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/32#issuecomment-7788807422) · [Festgelegte Kalibrierarten](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/32#issuecomment-7789056289) · [Katalog](../configs/finalists.json)

| Rolle | Stand | Feste Konfiguration |
|---|---|---|
| Referenz | [axes](../trustfill/reference.py) · `7873e16` | Achseninterpolation, bei Cutoff Median |
| Kontrolle | [patch_smooth](patch.md) · `a744b2b` | Nur Glättung, 96 Schritte |
| Kandidat | [harmonic](../examples/harmonic.py) · #58 `f0fd88e` | Diskretes Laplace-Problem mit festen Messpunkten, maximales Residuum 10⁻⁶ |
| Kandidat | [wavelet](wavelet.md) · #63 `eb2c6f7` | Harmonischer Start, sym4, zwei Ebenen, Endschwelle 0,03 |
| Kandidat | [fixedweight](fixedweight.md) · #66 `38a387d` | Je Rotation die bereitgestellten Simplexgewichte aus #39, ausschließlich auf Train angepasst |

Die Abhängigkeit von #66 enthält den OOF-Leser aus #61 (`36c8431`), biharmonic aus #54 (`6ef4aa5`) und TV aus #57 (`e88ffee`). Die Kandidaten sind unverändert. Die Verfahren nutzen die räumliche Kontinuität zwischen Messungen, können dabei aber feine Kanten verschmieren. Wavelets reduzieren kleine Detailkoeffizienten bei fester Messwertprojektion. Die Mischung kombiniert räumliche, nichtlokale und auf STEM periodische Schätzungen. Ein Scanabbruch hat nur einseitige Stützung.

**Noch offen.** Für #69 ist nur der primäre Eintrag `finalmix` B vorgesehen. Jans #11, #12 und #13 sowie Philipps #43 und #49 stehen unter `pending`. Diese Einträge lösen weder Training noch eine automatische Aufnahme aus. Für eine Ergänzung die eingefrorene Variante mit Commit und Konfiguration nach `methods` übernehmen, ihre Ressourcen in `sources` nennen und bei trainierten Verfahren das Checkpoint-Muster samt Quick- und fünf Full-Prüfsummen hinterlegen. Die Trainingsrollen und den Auftrag vor dem zusätzlichen Vergleich prüfen. Das Mittel der #39-Gewichte ist nur für diese lineare Mischung implementiert. Die Ergebnisse von #32 decken einen Teil von #29 ab. Die eigenständige Aufgabe wurde hier nicht übernommen.

### Wie die Streuung ausgewählt wurde

- Die [fünf Rotationen](EVALUATION.md#einmal-gruppieren-dann-maskieren) teilen 94 operative Herkunftsgruppen. Für Validation k dient (k + 1) mod 5 als Calibration, die übrigen drei Folds sind Train. Rotation 1 bedeutet Fold 0. Die Zusammenstellung hat für alle 15 Modell-Fold-Paare die ursprünglichen `constant`-Zustände aus den Rohvorhersagen auf Calibration exakt wiederhergestellt.
- Jede der drei Arten aus [Calibrator](../trustfill/calibration.py) schätzt den relativen RMSE. `constant` unterscheidet den Kanal, `mask` zusätzlich die Lückenart und `distance` außerdem die euklidische Distanz zur nächsten Messung mit Grenzen 2, 4, 8, 16 und 32 Pixel. Die Umrechnung in Messeinheiten verwendet die Spannweite der noch sichtbaren Werte. Unter zwei Gruppen fällt eine Distanzklasse auf den Maskenwert, eine Maskenart auf den Kanalwert zurück.
- Innerhalb von Calibration je eine ganze Herkunftsgruppe auslassen, nur auf den übrigen Gruppen des Kanals schätzen und den CRPS auf der ausgelassenen Gruppe berechnen. KPFM hat nur ein Paar je Fold, also keine verbleibende Gruppe. In der inneren Wahl bleiben 24 Zellen und je 660 Fälle, in Rotation 4 sind es 720. KPFM bleibt vollständig in der äußeren Wertung enthalten.
- In höchstens 0,1 % relativer Nähe zum niedrigsten inneren CRPS zuerst `constant`, dann `mask`, dann `distance` bevorzugen. Danach alle drei Kalibratoren mit der gesamten Calibration-Gruppe schätzen. Am 17.12.2026 um 00:21 Uhr Wien war die Wahl in allen 15 Vergleichen **distance**. SHA-256 der lokalen Entscheidungsdatei inklusive Zeitstempel `39cc4c5323887a5b59436e7c368908b6de3dbc557dacdc48498f4c00d94baefd`. Die äußere Validation wurde für den Vergleich verwendet. Es gab keine Nachwahl. Im inneren Vergleich senkte `distance` den CRPS gegenüber `mask` bei harmonic um 0,56–2,72 %, bei wavelet um 0,57–2,82 % und bei fixedweight um 0,69–3,00 %. Damit lag der Abstand jedes Mal über der 0,1-%-Schwelle.

## Vergleich auf denselben Fällen

Jedes Fehlerpaar zeigt **NRMSE / normierten Gauß-CRPS**, kleiner ist besser. Die Kontrollen `axes` und `patch_smooth` verwenden `constant`. Die drei Kandidaten verwenden die im jeweiligen Calibration-Fold gewählte Streuung. Die [Kalibriervergleiche](#wie-viel-ändert-eine-andere-streuung) trennen den Beitrag der Streuung vom Beitrag der Rekonstruktion.

### Alle 30 Zellen

| Fold | Fälle | axes | patch_smooth | harmonic | wavelet | fixedweight |
|---|---:|---:|---:|---:|---:|---:|
| 0 | 720 | 0,071539 / 0,047561 | 0,066786 / 0,044577 | 0,059568 / 0,035713 | 0,058764 / 0,035245 | 0,059428 / 0,035641 |
| 1 | 720 | 0,066604 / 0,041742 | 0,062341 / 0,039236 | 0,060851 / 0,035336 | 0,060136 / 0,034943 | 0,058061 / 0,033469 |
| 2 | 720 | 0,062139 / 0,040065 | 0,058252 / 0,037716 | 0,057926 / 0,034576 | 0,057135 / 0,034194 | 0,054335 / 0,032718 |
| 3 | 720 | 0,072279 / 0,045182 | 0,067707 / 0,042462 | 0,065361 / 0,038564 | 0,064425 / 0,038123 | 0,062479 / 0,036971 |
| 4 | 780 | 0,062456 / 0,041630 | 0,058911 / 0,039587 | 0,057751 / 0,035375 | 0,057113 / 0,035001 | 0,054524 / 0,033827 |
| **Full** | 3.660 | 0,066813 / 0,043166 | 0,062635 / 0,040655 | 0,060021 / 0,035791 | 0,059252 / 0,035382 | 0,057541 / 0,034431 |

<details>
<summary>Vergleich nach Fold ohne STEM, ohne Cutoff und nur für STEM-Cutoff</summary>

### Ohne STEM

| Fold | Fälle | axes | patch_smooth | harmonic | wavelet | fixedweight |
|---|---:|---:|---:|---:|---:|---:|
| 0 | 600 | 0,063318 / 0,039632 | 0,059493 / 0,037384 | 0,059178 / 0,034016 | 0,058293 / 0,033507 | 0,056134 / 0,032274 |
| 1 | 600 | 0,055309 / 0,035686 | 0,051949 / 0,033766 | 0,050527 / 0,029323 | 0,049861 / 0,028960 | 0,047891 / 0,027550 |
| 2 | 630 | 0,050249 / 0,033260 | 0,047483 / 0,031493 | 0,047239 / 0,028216 | 0,046458 / 0,027857 | 0,043809 / 0,026524 |
| 3 | 600 | 0,062611 / 0,038880 | 0,058859 / 0,036732 | 0,057707 / 0,033638 | 0,056758 / 0,033222 | 0,054880 / 0,032060 |
| 4 | 660 | 0,053839 / 0,034112 | 0,051214 / 0,032499 | 0,049900 / 0,029232 | 0,049337 / 0,028909 | 0,047516 / 0,027823 |
| **Full** | 3.090 | 0,056866 / 0,036178 | 0,053626 / 0,034253 | 0,052715 / 0,030785 | 0,051956 / 0,030395 | 0,049868 / 0,029153 |

### Ohne Cutoff

| Fold | Fälle | axes | patch_smooth | harmonic | wavelet | fixedweight |
|---|---:|---:|---:|---:|---:|---:|
| 0 | 600 | 0,049659 / 0,033431 | 0,045710 / 0,031265 | 0,045535 / 0,027766 | 0,044578 / 0,027211 | 0,042819 / 0,025993 |
| 1 | 600 | 0,053579 / 0,034095 | 0,049562 / 0,031896 | 0,049375 / 0,028828 | 0,048523 / 0,028363 | 0,046195 / 0,026749 |
| 2 | 600 | 0,050687 / 0,034466 | 0,046941 / 0,032259 | 0,046892 / 0,028444 | 0,045949 / 0,027991 | 0,043047 / 0,026467 |
| 3 | 600 | 0,056562 / 0,035612 | 0,052267 / 0,033282 | 0,052141 / 0,031123 | 0,051026 / 0,030603 | 0,048475 / 0,029231 |
| 4 | 650 | 0,052596 / 0,036876 | 0,049130 / 0,034960 | 0,048956 / 0,029829 | 0,048195 / 0,029384 | 0,045248 / 0,027531 |
| **Full** | 3.050 | 0,052334 / 0,034753 | 0,048473 / 0,032605 | 0,048329 / 0,029091 | 0,047413 / 0,028607 | 0,044923 / 0,027092 |

### Nur STEM-Cutoff

| Fold | Fälle | axes | patch_smooth | harmonic | wavelet | fixedweight |
|---|---:|---:|---:|---:|---:|---:|
| 0 | 20 | 0,407477 / 0,301285 | 0,385442 / 0,280119 | 0,177198 / 0,106767 | 0,177196 / 0,106754 | 0,245426 / 0,152028 |
| 1 | 20 | 0,144370 / 0,086008 | 0,140633 / 0,083353 | 0,128846 / 0,073839 | 0,128831 / 0,073824 | 0,129371 / 0,073874 |
| 2 | 15 | 0,148754 / 0,084033 | 0,144989 / 0,081148 | 0,140832 / 0,088119 | 0,140804 / 0,088096 | 0,136407 / 0,086407 |
| 3 | 20 | 0,219161 / 0,156054 | 0,212807 / 0,149123 | 0,170926 / 0,107973 | 0,170884 / 0,107941 | 0,171995 / 0,110210 |
| 4 | 20 | 0,107954 / 0,074791 | 0,106495 / 0,072939 | 0,103414 / 0,088543 | 0,103352 / 0,088508 | 0,099875 / 0,101873 |
| **Full** | 95 | 0,208532 / 0,143403 | 0,200867 / 0,136083 | 0,144423 / 0,093308 | 0,144393 / 0,093284 | 0,157678 / 0,105851 |

</details>

<details>
<summary>CRPS je Teilmenge und Fold bei einheitlicher Kalibrierart</summary>

Die drei Kandidatenspalten zeigen je `constant` / `mask` / `distance`. Die Kontrollspalten verwenden `constant`. NRMSE und Fallzahlen entsprechen den obigen Fold-Tabellen.

| Teilmenge | Fold | axes | patch_smooth | harmonic | wavelet | fixedweight |
|---|---:|---:|---:|---:|---:|---:|
| Ohne STEM | 0 | 0,039632 | 0,037384 | 0,036950 / 0,034295 / 0,034016 | 0,036653 / 0,033811 / 0,033507 | 0,035615 / 0,032645 / 0,032274 |
| Ohne STEM | 1 | 0,035686 | 0,033766 | 0,032828 / 0,029752 / 0,029323 | 0,032569 / 0,029396 / 0,028960 | 0,031434 / 0,028063 / 0,027550 |
| Ohne STEM | 2 | 0,033260 | 0,031493 | 0,031018 / 0,028595 / 0,028216 | 0,030753 / 0,028241 / 0,027857 | 0,029620 / 0,026935 / 0,026524 |
| Ohne STEM | 3 | 0,038880 | 0,036732 | 0,035881 / 0,033876 / 0,033638 | 0,035558 / 0,033471 / 0,033222 | 0,034674 / 0,032345 / 0,032060 |
| Ohne STEM | 4 | 0,034112 | 0,032499 | 0,031799 / 0,029462 / 0,029232 | 0,031588 / 0,029154 / 0,028909 | 0,030703 / 0,028110 / 0,027823 |
| Ohne STEM | **Full** | 0,036178 | 0,034253 | 0,033574 / 0,031092 / 0,030785 | 0,033306 / 0,030715 / 0,030395 | 0,032291 / 0,029523 / 0,029153 |
| Ohne Cutoff | 0 | 0,033431 | 0,031265 | 0,030742 / 0,027991 / 0,027766 | 0,030399 / 0,027457 / 0,027211 | 0,029483 / 0,026307 / 0,025993 |
| Ohne Cutoff | 1 | 0,034095 | 0,031896 | 0,031844 / 0,029100 / 0,028828 | 0,031476 / 0,028639 / 0,028363 | 0,030086 / 0,027101 / 0,026749 |
| Ohne Cutoff | 2 | 0,034466 | 0,032259 | 0,031310 / 0,028700 / 0,028444 | 0,030954 / 0,028250 / 0,027991 | 0,029689 / 0,026751 / 0,026467 |
| Ohne Cutoff | 3 | 0,035612 | 0,033282 | 0,032842 / 0,031280 / 0,031123 | 0,032412 / 0,030768 / 0,030603 | 0,031309 / 0,029421 / 0,029231 |
| Ohne Cutoff | 4 | 0,036876 | 0,034960 | 0,032363 / 0,029984 / 0,029829 | 0,032065 / 0,029549 / 0,029384 | 0,031781 / 0,027731 / 0,027531 |
| Ohne Cutoff | **Full** | 0,034753 | 0,032605 | 0,031696 / 0,029302 / 0,029091 | 0,031339 / 0,028828 / 0,028607 | 0,030361 / 0,027359 / 0,027092 |
| STEM-Cutoff | 0 | 0,301285 | 0,280119 | 0,108159 / 0,106820 / 0,106767 | 0,108200 / 0,106816 / 0,106754 | 0,158368 / 0,153539 / 0,152028 |
| STEM-Cutoff | 1 | 0,086008 | 0,083353 | 0,073817 / 0,073952 / 0,073839 | 0,073829 / 0,073940 / 0,073824 | 0,074779 / 0,074204 / 0,073874 |
| STEM-Cutoff | 2 | 0,084033 | 0,081148 | 0,081411 / 0,091141 / 0,088119 | 0,081394 / 0,091128 / 0,088096 | 0,078580 / 0,089067 / 0,086407 |
| STEM-Cutoff | 3 | 0,156054 | 0,149123 | 0,109340 / 0,108051 / 0,107973 | 0,109414 / 0,108027 / 0,107941 | 0,111861 / 0,110409 / 0,110210 |
| STEM-Cutoff | 4 | 0,074791 | 0,072939 | 0,062038 / 0,097227 / 0,088543 | 0,061998 / 0,097212 / 0,088508 | 0,063874 / 0,112940 / 0,101873 |
| STEM-Cutoff | **Full** | 0,143403 | 0,136083 | 0,087244 / 0,095664 / 0,093308 | 0,087260 / 0,095651 / 0,093284 | 0,098488 / 0,109030 / 0,105851 |

</details>

### Was erklärt den Unterschied?

- **Rekonstruktion.** Bei gleicher Kalibrierart `constant` liegt fixedweight mit 0,057541 / 0,037128 vor wavelet mit 0,059252 / 0,037683 und harmonic mit 0,060021 / 0,037980. Glättung allein erreicht 0,062635 / 0,040655. Gegenüber harmonic beträgt der NRMSE-Vorteil 4,13 %. Ohne STEM bleiben 5,40 % auf 3.090 Fällen. In dieser Teilmenge liegt fixedweight in allen Folds vor harmonic und wavelet.
- **Mitglieder und Gewichte.** Die [Kontrollen aus #39](fixedweight.md#woher-kommt-der-gewinn) zeigen bei `constant`, wie viel bereits die Auswahl der aktiven Mitglieder erklärt. Ihr gleichgewichtetes Mittel erzielt 75,6 % des NRMSE- und 88,1 % des CRPS-Gewinns gegenüber dem Mittel aller Mitglieder. Für die gelernten Gewichte selbst bleiben 0,000639 / 0,000213. Diese Zahlen sind keine Messung der Gleichgewichtung mit `distance`.
- **Scanabbrüche.** Auf den 95 STEM-Cutoffs erreicht fixedweight 0,157678 / 0,105851, harmonic 0,144423 / 0,093308. Besonders groß ist der Abstand in Fold 0. Die gesamte NRMSE von Fold 0 ist bei wavelet am niedrigsten. Über alle Folds liegt fixedweight vor wavelet, auch nach jedem einzelnen Gruppenausschluss. Die Differenz von 0,001711 liegt über der Spannweite von 0,000270. Für die bisher geprüften Kandidaten greift die vorgeschlagene Vereinfachungsregel hier nicht.

### Empfindlichkeit gegenüber einzelnen Herkunftsgruppen

Positive Differenzen bedeuten niedrigere Fehler beim zweiten Verfahren. Die Spanne beruht auf der gepaarten Differenz nach Weglassen je einer ganzen Herkunftsgruppe bei eingefrorenen Vorhersagen. Die Spalte „Breite“ zeigt max−min für die NRMSE. Die CRPS-Differenz nutzt jeweils die vorher gewählte Kalibrierung.

| Vergleich | Gruppen | Δ NRMSE | min … max | Breite | Δ CRPS |
|---|---:|---:|---:|---:|---:|
| harmonic − fixedweight | 94 | 0,002480 | 0,002385 … 0,002663 | 0,000278 | 0,001360 |
| harmonic − fixedweight ohne STEM | 75 | 0,002847 | 0,002744 … 0,002921 | 0,000177 | 0,001632 |
| harmonic − wavelet | 94 | 0,000769 | 0,000733 … 0,000792 | 0,000059 | 0,000408 |
| harmonic − wavelet ohne STEM | 75 | 0,000759 | 0,000715 … 0,000788 | 0,000073 | 0,000389 |
| wavelet − fixedweight | 94 | 0,001711 | 0,001620 … 0,001890 | 0,000270 | 0,000952 |
| wavelet − fixedweight ohne STEM | 75 | 0,002088 | 0,002025 … 0,002138 | 0,000114 | 0,001242 |

## Wie viel ändert eine andere Streuung?

Alle Mittelwerte bleiben je Verfahren und Fall bitgleich. Für jeden der drei Kandidaten wurden alle Kalibratoren auf denselben Calibration-Eingaben angepasst. Die 90-%-Abdeckung soll nahe 90 % liegen. Der Kalibrierfehler mittelt je Fall die absoluten Abweichungen für 50 %, 80 %, 90 % und 95 %. Eine gute mittlere Abdeckung allein schließt große Fehler bei einzelnen Bildern oder Tiefen nicht aus.

| Verfahren | Streuung | NRMSE | CRPS | Abdeckung 90 % | Kalibrierfehler | σ-Fehler-Korr. | SSIM |
|---|---:|---:|---:|---:|---:|---:|---:|
| axes | constant | 0,066813 | 0,043166 | 91,18 % | 0,163801 | 0,0000 | 0,6552 |
| patch_smooth | constant | 0,062635 | 0,040655 | 91,38 % | 0,162975 | 0,0000 | 0,6705 |
| harmonic | constant | 0,060021 | 0,037980 | 91,54 % | 0,157032 | 0,0000 | 0,6756 |
| harmonic | mask | 0,060021 | 0,036117 | 88,77 % | 0,151907 | 0,0000 | 0,6756 |
| harmonic | distance | 0,060021 | 0,035791 | 88,41 % | 0,153212 | 0,1331 | 0,6756 |
| wavelet | constant | 0,059252 | 0,037683 | 91,55 % | 0,158267 | 0,0000 | 0,6795 |
| wavelet | mask | 0,059252 | 0,035719 | 88,82 % | 0,153710 | 0,0000 | 0,6795 |
| wavelet | distance | 0,059252 | 0,035382 | 88,47 % | 0,155110 | 0,1317 | 0,6795 |
| fixedweight | constant | 0,057541 | 0,037128 | 91,71 % | 0,161755 | 0,0000 | 0,6922 |
| fixedweight | mask | 0,057541 | 0,034834 | 88,92 % | 0,155248 | 0,0000 | 0,6922 |
| fixedweight | distance | 0,057541 | 0,034431 | 88,55 % | 0,157023 | 0,1412 | 0,6922 |

**Der niedrigere CRPS geht mit einer geringeren Gesamtdeckung einher.** Bei fixedweight sinkt der CRPS durch `distance` gegenüber `constant` um 7,26 % bei gleichem Mittelwert. Die Abdeckung fällt von 91,71 % auf 88,55 %. Für alle drei Verfahren liefert `mask` den kleinsten mittleren Kalibrierfehler. `distance` liefert jeweils den kleinsten Full-CRPS und unterscheidet innerhalb eines Bildes zwischen gut und schlecht gestützten Pixeln. Die vorab getroffene Wahl bleibt unverändert.

<details>
<summary>CRPS / 90-%-Abdeckung / Kalibrierfehler je Fold</summary>

| Verfahren | Fold | constant | mask | distance |
|---|---:|---:|---:|---:|
| harmonic | 0 | 0,038448 / 90,81 % / 0,165809 | 0,035946 / 87,57 % / 0,160957 | 0,035713 / 86,37 % / 0,165414 |
| harmonic | 1 | 0,038191 / 89,42 % / 0,155297 | 0,035682 / 89,19 % / 0,138758 | 0,035336 / 89,15 % / 0,140050 |
| harmonic | 2 | 0,036916 / 94,06 % / 0,149676 | 0,034983 / 93,20 % / 0,139950 | 0,034576 / 93,25 % / 0,137289 |
| harmonic | 3 | 0,040435 / 88,23 % / 0,163848 | 0,038762 / 87,21 % / 0,151633 | 0,038564 / 86,93 % / 0,154659 |
| harmonic | 4 | 0,036640 / 94,73 % / 0,149596 | 0,035842 / 86,29 % / 0,168089 | 0,035375 / 85,87 % / 0,168560 |
| wavelet | 0 | 0,038163 / 90,82 % / 0,167454 | 0,035499 / 87,97 % / 0,162023 | 0,035245 / 86,85 % / 0,166839 |
| wavelet | 1 | 0,037885 / 89,45 % / 0,156246 | 0,035295 / 89,23 % / 0,139763 | 0,034943 / 89,19 % / 0,141049 |
| wavelet | 2 | 0,036618 / 94,08 % / 0,150820 | 0,034606 / 93,27 % / 0,142277 | 0,034194 / 93,32 % / 0,139800 |
| wavelet | 3 | 0,040076 / 88,28 % / 0,165236 | 0,038331 / 87,29 % / 0,154709 | 0,038123 / 87,05 % / 0,157781 |
| wavelet | 4 | 0,036392 / 94,71 % / 0,150710 | 0,035479 / 86,02 % / 0,169639 | 0,035001 / 85,56 % / 0,170051 |
| fixedweight | 0 | 0,038949 / 90,54 % / 0,171597 | 0,036001 / 87,32 % / 0,168261 | 0,035641 / 86,05 % / 0,172840 |
| fixedweight | 1 | 0,036654 / 89,52 % / 0,157770 | 0,033889 / 89,23 % / 0,138447 | 0,033469 / 89,23 % / 0,139272 |
| fixedweight | 2 | 0,035295 / 94,35 % / 0,153965 | 0,033138 / 93,52 % / 0,144883 | 0,032718 / 93,60 % / 0,142918 |
| fixedweight | 3 | 0,039142 / 88,77 % / 0,163822 | 0,037209 / 87,56 % / 0,156114 | 0,036971 / 87,33 % / 0,159447 |
| fixedweight | 4 | 0,036146 / 95,01 % / 0,160447 | 0,034412 / 86,63 % / 0,168406 | 0,033827 / 86,14 % / 0,170622 |

</details>

### Abdeckung nach Tiefe der Scanlücke

Für 484 der 610 Cutoff-Fälle liegen in allen fünf Tiefenbereichen Messwerte vor, davon 410 ohne STEM. Die Tabelle vergleicht dieselben Fälle in jeder Spalte. Beginn ist die erste Zeile mit Zielwerten H. Übersprungene Zeilen zählen zur Tiefe. Die euklidische Distanz zur nächsten Messung kann davon abweichen. Die übrigen Abbrüche bleiben in Full und in der separaten Auswertung aller jeweils verfügbaren Fälle enthalten.

| Verfahren | Streuung | 1–4 | 5–8 | 9–16 | 17–32 | ab 33 | CRPS ab 33 | Kalibrierfehler ab 33 | Abdeckung ab 33 ohne STEM |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| axes | constant | 71,12 % | 71,14 % | 71,61 % | 71,11 % | 70,35 % | 0,087206 | 0,200141 | 70,42 % |
| harmonic | constant | 91,29 % | 81,35 % | 75,75 % | 71,44 % | 68,25 % | 0,079504 | 0,216812 | 66,89 % |
| harmonic | mask | 96,01 % | 91,47 % | 88,25 % | 85,23 % | 82,87 % | 0,078674 | 0,137830 | 83,22 % |
| harmonic | distance | 89,33 % | 86,27 % | 85,64 % | 85,02 % | 84,57 % | 0,079978 | 0,139110 | 85,08 % |
| wavelet | constant | 91,49 % | 81,18 % | 75,54 % | 71,24 % | 68,04 % | 0,079556 | 0,218545 | 66,68 % |
| wavelet | mask | 96,06 % | 91,41 % | 88,19 % | 85,18 % | 82,81 % | 0,078684 | 0,138337 | 83,15 % |
| wavelet | distance | 89,39 % | 86,18 % | 85,60 % | 84,97 % | 84,52 % | 0,079989 | 0,139604 | 85,01 % |
| fixedweight | constant | 91,43 % | 80,70 % | 74,78 % | 70,67 % | 67,73 % | 0,082100 | 0,220868 | 67,19 % |
| fixedweight | mask | 95,83 % | 90,53 % | 87,81 % | 84,93 % | 82,33 % | 0,081640 | 0,139882 | 83,44 % |
| fixedweight | distance | 89,42 % | 86,04 % | 85,80 % | 84,97 % | 84,08 % | 0,083033 | 0,140308 | 85,20 % |

Ab Zeile 33 gewinnt fixedweight mit `distance` gegenüber `constant` 16,35 Prozentpunkte Abdeckung, ohne STEM sind es 18,01. Der tiefe CRPS steigt zugleich von 0,082100 auf 0,083033. Bei allen drei Methoden ist in diesem Bereich der CRPS mit `mask` am niedrigsten. Die bessere Abdeckung reicht daher nicht als Beleg für bessere tiefe Vorhersagen. Die fünf Tiefenbereiche enthalten vor dem Abgleich 610, 606, 609, 610 und 488 Fälle.

### Rückfälle und Sonderpfade

Je Pfad sind die Fälle oder bei Distanzrückfällen die betreffenden Zielpixel genau mit `axes` gepaart. Ein Fall mit mehreren Distanzklassen kann in zwei Zeilen vorkommen. Die Gewichtsentscheidung gilt für ein ganzes Bild je Lückenart. Pfade einzelner aktiver Mitglieder überlappen sich. NRMSE und CRPS beziehen sich dabei auf die gesamte Mischung.

| Verfahren | Pfad | Fälle | H-Pixel | NRMSE / CRPS | axes |
|---|---:|---:|---:|---:|---:|
| fixedweight | cell | 2.790 | 30.373.039 | 0,045330 / 0,026484 | 0,052998 / 0,034948 |
| fixedweight | fallback_channel | 870 | 9.460.948 | 0,075857 / 0,046351 | 0,087536 / 0,055493 |
| harmonic | solved | 3.660 | 39.833.987 | 0,060021 / 0,035791 | 0,066813 / 0,043166 |
| wavelet | limit | 3.654 | 39.733.650 | 0,059281 / 0,035427 | 0,066807 / 0,043158 |
| wavelet | tolerance | 6 | 100.337 | 0,111696 / 0,060295 | 0,160861 / 0,102367 |

Bei fixedweight betrifft der trainierte Kanalrückfall sämtliche KPFM- und STEM-Fälle. Das sind 870 von 3.660 Fällen mit bekannter Maskenart. Der hypothetische Rückfall bei unbekannter Originalmaske ist davon unabhängig. Wavelet beendet sechs Fälle nach Erreichen der Toleranz, die übrigen am Iterationslimit. Es gab keinen Ausfall des harmonischen Lösers.

Die Streuung greift bei KPFM in allen 300 Fällen auf den Kanalwert zurück. Für 25.767 zusätzliche Zielpixel in 79 Fällen reicht die Unterstützung einer Distanzklasse nur für den Wert der Maskenart. Ohne Suffix bezeichnet der Verfahrensname in der folgenden Detailtabelle die Kontrolle `constant`. Die Zeilen für die einzelnen Mitglieder der Mischung verwenden die vorab festgelegte Streuung `distance`.

<details>
<summary>Stützung der Streuung und weitere Pfade der Mischung</summary>

| Verfahren | Effektive Streuung bzw. Mitglied | Fälle | H-Pixel | NRMSE / CRPS | axes |
|---|---:|---:|---:|---:|---:|
| fixedweight | channel | 3.660 | 39.833.987 | 0,057541 / 0,037128 | 0,066813 / 0,043166 |
| fixedweight\_distance | channel | 300 | 3.371.011 | 0,063483 / 0,037159 | 0,068470 / 0,039870 |
| fixedweight\_distance | distance | 3.360 | 36.437.209 | 0,056031 / 0,033741 | 0,066371 / 0,043982 |
| fixedweight\_distance | mask | 79 | 25.767 | 0,047694 / 0,032315 | 0,059345 / 0,041635 |
| fixedweight\_mask | channel | 300 | 3.371.011 | 0,063483 / 0,037159 | 0,068470 / 0,039870 |
| fixedweight\_mask | mask | 3.360 | 36.462.976 | 0,056056 / 0,034253 | 0,066399 / 0,043990 |
| fixedweight (distance) | biharmonic/depth | 1.681 | 17.665.249 | 0,049341 / 0,028373 | 0,056113 / 0,035513 |
| fixedweight (distance) | biharmonic/excursion | 37 | 528.608 | 0,071855 / 0,041346 | 0,074956 / 0,045717 |
| fixedweight (distance) | biharmonic/excursion+depth | 5 | 17.621 | 0,079699 / 0,046628 | 0,084746 / 0,048071 |
| fixedweight (distance) | biharmonic/solved | 1.322 | 14.838.849 | 0,032398 / 0,020043 | 0,038868 / 0,026805 |
| fixedweight (distance) | fourier/collinear | 36 | 364.041 | 0,045199 / 0,030139 | 0,071436 / 0,053698 |
| fixedweight (distance) | fourier/lattice | 339 | 3.632.847 | 0,110134 / 0,067446 | 0,126242 / 0,077751 |
| fixedweight (distance) | fourier/weak_peaks | 195 | 2.093.049 | 0,068106 / 0,045912 | 0,096477 / 0,076836 |
| fixedweight (distance) | harmonic/solved | 2.675 | 30.947.643 | 0,057759 / 0,034615 | 0,067089 / 0,043167 |
| fixedweight (distance) | tv/converged | 398 | 4.258.285 | 0,070296 / 0,040985 | 0,084251 / 0,051531 |
| fixedweight (distance) | tv/limit | 132 | 1.964.327 | 0,060370 / 0,035870 | 0,070100 / 0,046480 |
| harmonic | channel | 3.660 | 39.833.987 | 0,060021 / 0,037980 | 0,066813 / 0,043166 |
| harmonic\_distance | channel | 300 | 3.371.011 | 0,065727 / 0,038459 | 0,068470 / 0,039870 |
| harmonic\_distance | distance | 3.360 | 36.437.209 | 0,058569 / 0,035115 | 0,066371 / 0,043982 |
| harmonic\_distance | mask | 79 | 25.767 | 0,051453 / 0,035832 | 0,059345 / 0,041635 |
| harmonic\_mask | channel | 300 | 3.371.011 | 0,065727 / 0,038459 | 0,068470 / 0,039870 |
| harmonic\_mask | mask | 3.360 | 36.462.976 | 0,058595 / 0,035531 | 0,066399 / 0,043990 |
| wavelet | channel | 3.660 | 39.833.987 | 0,059252 / 0,037683 | 0,066813 / 0,043166 |
| wavelet\_distance | channel | 300 | 3.371.011 | 0,065008 / 0,038123 | 0,068470 / 0,039870 |
| wavelet\_distance | distance | 3.360 | 36.437.209 | 0,057786 / 0,034688 | 0,066371 / 0,043982 |
| wavelet\_distance | mask | 79 | 25.767 | 0,052090 / 0,036248 | 0,059345 / 0,041635 |
| wavelet\_mask | channel | 300 | 3.371.011 | 0,065008 / 0,038123 | 0,068470 / 0,039870 |
| wavelet\_mask | mask | 3.360 | 36.462.976 | 0,057813 / 0,035118 | 0,066399 / 0,043990 |

</details>

Der [Pfadbericht zu #39](fixedweight_paths.md) dokumentiert zusätzlich die Pixelpfade der unveränderten Basismethoden für die konstante Kontrolle. Die archivierten Metadaten der Mischung enthalten für NLM und PatchMatch nur die Prüfsummen der internen Rückfallkarten. Aus einer übereinstimmenden Vorhersage lässt sich kein konkreter Pixelpfad ableiten.

## Vorschlag für die Entscheidung

Die Challenge mittelt je Datensatz erst über Bilder einer Maskenart und dann über die sechs Arten. Sie nennt neun Kennzahlen, aber **keinen verbindlichen Gesamtscore**. Die weitere Gleichgewichtung der fünf Datensätze ist eine Teamregel. NRMSE prüft die Rekonstruktion, normierter Gauß-CRPS bewertet die Kombination aus Mittelwert und Standardabweichung. Die Entscheidung sollte deshalb beide Fehler und die Abdeckung berücksichtigen. Die [lokalen Ranggewichte](../configs/ranking.json) sind eine ergänzende Ansicht.

1. Nur vollständige, reproduzierbare Kandidaten mit denselben 3.660 Fällen vergleichen. Pro Fall nur H werten, über die Wiederholungen eines Bildes je Art, dann über Bilder je Zelle und zuletzt gleich über die 30 Zellen mitteln. Alle Bilder der fünf Rotationen fließen vor der Zellmittelung ein. Ein ungewichtetes Mittel der fünf Fold-Zahlen wäre anders.
2. Ausgangspunkt ist die kleinste Full-NRMSE. Für jedes einfachere Verfahren auf denselben Fällen die NRMSE-Differenz bilden. Jeweils eine der 94 Herkunftsgruppen mit allen Bildern und Replikaten entfernen, den Vergleich bei unveränderten Modellen und Kalibrierungen neu mitteln. Ist der Vorteil höchstens so groß wie die Spannweite max−min dieser Differenzen oder wechselt das Vorzeichen, das einfachere Verfahren bevorzugen. Reihenfolge für die vorliegenden Ansätze ist harmonic, wavelet, fixedweight, danach gegebenenfalls finalmix B. Die Spannweite ist eine Empfindlichkeitsprüfung und kein Konfidenzintervall.
3. Bei gleicher Komplexität zuerst kleinerer CRPS, dann kleinere Abweichung von 90 % Abdeckung. Bei Widersprüchen Kalibrierfehler, SSIM, Scanabbrüche und Laufzeit vor der Entscheidung besprechen. Starke Verschlechterungen auf einem Kanal offenlegen. Keine nachträgliche Auswahl einzelner Zellen. Die Regel ist ein Vorschlag. Das Team entscheidet und dokumentiert Einwände vor der Freigabe.
4. Über viele Versuche auf denselben Bildern ist selbst die beste Full-Zahl optimistisch. Die Basisergebnisse auf Fold 0 und 1 waren bereits bekannt. Folds 2–4 enthalten Bilder der Parameterwahl und sind beschreibend. Fold 0 ist untypisch für STEM. Die 19 Kacheln stammen aus nur zwei Frames ohne Einzelzuordnung. Eine unabhängige Dreiteilung nach Frame ist unmöglich. Weitere Abhängigkeiten über AFM/PFM-Gruppen hinweg sind möglich. Auf M fehlen lokale Zielwerte, der lokale Nenner für die Fehler ist die Spannweite vor der Zusatzmaske. Die PSNR-Obergrenze bleibt 100 dB.

### Endgewichte und Streuung

**Vorschlag für eine lineare Mischung ist das arithmetische Mittel der fünf eingefrorenen Gewichtssätze.** Je Kanal und Maskenart die Kandidatennamen zur Deckung bringen, fehlende Anteile als null behandeln und jeden Vektor mit 1/5 gewichten. Vor dem Einsatz Nichtnegativität und Summe eins prüfen. Beispielsweise fehlt TV bei #39 in vier der fünf Modelle. Bei gleichem Eingang und denselben Vorhersagen der Einzelverfahren ist das vor dem Float32-Runden äquivalent zum Mittel der fünf Mischungen. Nichtlineare Nachbearbeitung lässt sich so nicht zusammenfassen.

Ein vollständiger Neufit würde mehr Gruppen je Optimierung nutzen, erfordert aber eine neue, vorab festgelegte Wahl der Regularisierung und Mitgliedschaft. Das Mittel bleibt an die geprüften Modelle gebunden und reduziert die Abhängigkeit von einem Fold. Jedes Bild lag bei drei der fünf Gewichtsschätzungen im Train. Nur die jeweiligen Fold-Modelle sind gruppenfremd ausgewertet. Für die spätere gemittelte Mischung gibt es keine eigene unabhängige Messung. Für harmonic und wavelet gibt es keine zu mittelnden Gewichte.

**Streuung aus gruppenfremden Fehlern** · Pro Verfahren das jeweils fertig auf Train angepasste Modell von Fold k auf der Calibration-Gruppe (k + 1) mod 5 einsetzen. Genau ein solcher Satz pro Bild, insgesamt 3.660 Fälle. Die [Auswahlhilfe](../research/finalists_calibration.py) legt die daraus gemeinsam geschätzten Kalibrierstände unter `pooled_calibration` ab. Pro Bild entsteht der Fehler auf H ohne Gewichtsanpassung an diese Gruppe. Die Auswahl der Kalibrierart für den Vorschlag folgt den fünf inneren Stimmen, bei Gleichstand der einfacheren Art. Die äußeren Validation-Werte dürfen die Wahl nicht ändern. Die gemeinsame Streuung ist eine Näherung für den Endstand. Die Vorhersagen der Fold-Modelle sind korreliert. σ nicht durch √5 teilen.

### Grenzen der Übertragung

Die neun Challenge-Metriken sind NRMSE, NMAE, PSNR, SSIM, Pearson-Korrelation, normierter CRPS, Kalibrierfehler, 90-%-Abdeckung und Korrelation von Streuung und absolutem Fehler. Die Vergleichstabelle zeigt die entscheidungsrelevanten Werte. Alle neun sind im lokalen Bericht enthalten. Der Server normiert Fehler mit der Spannweite des vollständigen wahren Bildes. Auf H ist nur die Spannweite vor der Zusatzmaske bekannt. Die Entwicklung verwendet dieselben Bilder mit zusätzlichen Lücken. Daraus folgt keine garantierte Rangfolge für die Originalmasken.

## Nachweis und Rechenaufwand

Der Hash der Fallmenge verwendet die lexikographisch sortierten UTF-8-IDs mit jeweils einem Zeilenumbruch LF, auch nach der letzten ID.

| Gegenstand | SHA-256 |
|---|---|
| Manifest | `a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615` |
| Ranking, kanonisches JSON | `56fde15c66391453e99a9ba8da0ba481fc4385d41d31956d2fd1c4dc03c515dd` |
| Quick, 30 IDs | `0ca354ffdd83ba5145fc040dfb8d48bdf216834ea19b6cb6ded49cf6ec602261` |
| Standard, 720 IDs | `dc6e5098b5c0c4c7c49ae03f8f6a31af147a282cbaf52049b0a4679fa46808bf` |
| Full, 3.660 IDs | `2cfd5b3a51930dcbab93ed0fc7c5111ddf8386996f7f9aa517d486805471dc9f` |

Quick und Standard liefen auf `908dbe5`. Der Full-Abgleich auf `5891ef6` verwendet die bereits vorliegenden, unveränderten Full-Mittelwerte. Jeder Prüfpunkt für Fold 0 stimmt mit dem frischen Standard-Lauf in Mittelwert, Streuung und allen neun Kennzahlen überein. Alle 7.920 Standard-Vorhersagen bleiben lokal erhalten. Full umfasst je Kombination 3.660 Fälle einschließlich Standard. Die drei Verweise auf die vorher ausgewählten Kalibrierarten zählen dabei nicht als zusätzliche Verfahren.

| Schritt | Umfang | Wandzeit (s) | Spitzen-RSS (MiB) |
|---|---|---:|---:|
| Datenprüfung und Vorbereitung | v3 | 23,82 | 166,5 |
| Innere Wahl und gemeinsame Streuung | 3 × 5 Entscheidungen | 433,41 | 888,7 |
| Quick | 330 Ergebnisse, 0 Fehler | 51,03 | 525,5 |
| Standard | 7.920 Ergebnisse, 0 Fehler | 756,29 | 558,0 |
| Full-Abgleich und Bericht | 40.260 Ergebnisse, 0 Fehler | 407,19 | 684,4 |

Die Inferenzzeiten summieren ausschließlich die gespeicherten Zeiten für das jeweilige Mittel auf den Validation-Fällen. Die Full-Zeiten stammen aus den früheren Läufen. Das Einlesen der Vorhersagen, die Kalibrierung und der Bericht sind getrennt ausgewiesen. Werte bei paralleler Rechnernutzung können verzerrt sein. Für #32 liefen die Schritte nacheinander mit einem CPU-Worker ohne GPU. Der eigene Laufordner belegt rund 6,4 GiB.

| Verfahren | Quick NRMSE / CRPS | Quick (s) | Standard (s) | Full (s) | Full (ms/Bild) | Ursprünglicher Full-Commit |
|---|---:|---:|---:|---:|---:|---|
| axes | 0,053956 / 0,035899 | 0,10 | 2,72 | 14,05 | 3,84 | `3774ee1` |
| patch_smooth | 0,050900 / 0,034354 | 1,15 | 28,03 | 132,77 | 36,28 | `3e68612` |
| harmonic | 0,048625 / 0,029556 | 0,61 | 24,34 | 102,79 | 28,09 | `f0fd88e` |
| wavelet | 0,047936 / 0,029156 | 4,32 | 110,46 | 621,69 | 169,86 | `f3a9ec4` |
| fixedweight | 0,048585 / 0,029216 | 7,01 | 178,46 | 1.414,85 | 386,57 | `3774ee1` |

### Paketprüfung auf den Originalen

Pro Verfahren liefen der unveränderte Export für Fold 0 und die anschließende Prüfung in einem eigenen Prozess. Die Referenz verwendet `constant`, die übrigen Verfahren `distance`. Je Probe wurden alle 122 Bilder, zehn Archive, alle Schlüssel und 1.655.409 fehlende Pixel überprüft. Die Prüfroutine vergleicht die Float32-Messwerte, die auf die sichtbare Spannweite zurückgerechnete Streuung und die gepackten Vektoren auf M nach dem erneuten Laden. Alle Werte sind endlich, die Streuung ist auf M positiv und sonst null.

| Standard-Probe | Export (s) | ms/Bild inkl. Packen | Prüfung (s) | Spitzen-RSS (MiB) |
|---|---:|---:|---:|---:|
| axes | 3,49 | 28,64 | 0,41 | 471,7 |
| harmonic | 5,30 | 43,47 | 0,67 | 501,4 |
| wavelet | 19,59 | 160,58 | 0,68 | 503,0 |
| fixedweight | 28,29 | 231,87 | 0,68 | 549,0 |

Zusätzlich liegen zwei getrennte Vorschauen mit je einer über alle Folds geschätzten Streuung vor. Die harmonic-Vorschau verwendet das geprüfte Mittel erneut. Die fixedweight-Vorschau berechnet alle Bilder aus dem Mittel der fünf Gewichtsvektoren neu und speichert dessen `model.pt` neben `training.json`. Dieses Modell enthält die Vereinigung der Trainingsgruppen und ist für keine äußere Validation zulässig. Die Laufzeit umfasst hier auch das Prüfen des Ausgangsexports.

| Vorschau | Zeit (s) | Spitzen-RSS (MiB) | Paket-ID, Anfang |
|---|---:|---:|---|
| harmonic | 5,68 | 496,8 | `b6408aa8cca8c0ad` |
| fixedweight | 71,07 | 530,5 | `fce06cd01a07676a` |

Die vollständigen Prüfwerte stehen in der lokalen `CHECKLISTE.md`. Es gibt keine Serverwerte und keine Freigabe zur Einreichung.

Eine separate Aggregation aus den Einzelwerten hat 1.344 Kennzahlen für die vier Teilmengen und die Folds bestätigt und 56 Full-Werte mit `rank/overall.csv` abgeglichen. Die Fall-IDs und Mittelwert-Hashes stimmen überein. Pro Variante sind 39.833.987 Zielpixel den ausgewiesenen Streuungspfaden zugeordnet. Die Erweiterung für den Generator aus #69 und die Paketprüfungen liefen auf `325d35f`. Die vorab festgelegten Parameter und die geprüften Verfahren bleiben unverändert.

Unter Python 3.14.4 liefen 352 Tests erfolgreich. Ruff prüft die sieben neuen Python-Dateien einschließlich Formatierung fehlerfrei. Im gesamten Branch bleiben zwei Befunde aus den vorgegebenen Abhängigkeiten, `BLE001` in `examples/biharmonic.py` und `RUF059` in `tests/test_harmonic.py`. Die betreffenden Dateien blieben unverändert. Wie im zugrunde liegenden Wavelet-Lauf meldet die installierte PyWavelets-Distribution 1.10.0, das Modul selbst über `pywt.__version__` dagegen 1.8.0. Der bitgleiche Abgleich auf Fold 0 schließt dort eine Abweichung der Ergebnisse aus.

## Lokal reproduzieren

Die Ordner sind Platzhalter. Für `W` die [geprüften Checkpoints von #39](fixedweight.md#reproduktion) mit `fixedweight/{quick,full}/<fold>/model.pt` neben `training.json` verwenden. Die Auswertung verarbeitet ausschließlich lokale Daten. Benötigte Pakete vorab bereitstellen. Im Beispiel ist `R` ein neuer, eigener Ordner. Auf dem Messrechner lagen die zusätzlichen Pakete in einer eigenen Umgebung und wurden dem vorhandenen Python per `PYTHONPATH` bereitgestellt. Für eine neue Installation reicht eine gemeinsame isolierte Umgebung.

```bash
set -eo pipefail
D='<lokale Challenge-Daten>'
R='<eigener Laufordner>'
W='<Laufordner von #39>'
export OPENBLAS_NUM_THREADS=1 MKL_NUM_THREADS=1 OMP_NUM_THREADS=1
export NUMEXPR_NUM_THREADS=1 CUDA_VISIBLE_DEVICES=""
python3 -m venv "$R/venv"
. "$R/venv/bin/activate"
python -m pip install -r requirements-eval.txt -r configs/finalists-requirements.txt
python -m pytest -q
mkdir -p "$R/fixedweight"
cp -R "$W/fixedweight/quick" "$W/fixedweight/full" "$R/fixedweight/"
LOCAL=(--root "$R" --source "$D")
python -m trustfill prepare "${LOCAL[@]}"
test "$(cat "$R/dataset/manifest.sha256")" = a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615
```

[Der Katalog](../configs/finalists.json) verweist auf die jeweiligen Methodenkonfigurationen. [Das Hilfsskript](../research/finalists.py) erzeugt daraus Runner-JSON und prüft das Inventar. `quick` verwendet den eigenen Checkpoint für Replikat 0. Standard und Full verwenden denselben Checkpoint für Fold 0. Das Inventar enthält alle Fall-IDs, Modell- und Lauf-Commit, Parameter, Quelldateien, Checkpoint- und Kalibrierprüfsummen, Laufzeit je Eingabe, Rangkonfiguration und Spitzen-RSS des Laufs. Checkpoints und alle lokalen JSON-Dateien mit Pfaden bleiben privat.

### Gemessener Weg mit vorhandenen Full-Ausgaben

Die vier Full-Verzeichnisse aus den [Läufen von #39](fixedweight.md#läufe-und-nachweis), [#15](wavelet.md), harmonic und [#37](lookup.md) müssen mitsamt `run.json`, `splits.json`, `results.json`, den Kalibrierungen, NPZs und der ursprünglichen Cache-Struktur vorliegen. Die Modelle aus #39 müssen unter den im Lauf gespeicherten Pfaden erreichbar sein. Den Ordner mit den ursprünglichen Masken und dem Manifest immer als `D` verwenden. Der Lesezugriff verändert keine fremden Läufe.

```bash
FULL=("$W/full-089437ade7a93e20" '<#15>/full-4a27ab215751148f' \
      '<harmonic>/full-b39ae599e4d11d88' '<#37>/full-93368b7091a348a9')
python -m research.finalists_calibration "${LOCAL[@]}" --runs "${FULL[@]}" \
  | tee "$R/selection.log"
C=$(tail -n 1 "$R/selection.log")
for MODE in quick standard; do
  python -m research.finalists "${LOCAL[@]}" --config "$MODE"
  python -m trustfill run "${LOCAL[@]}" --mode "$MODE" --workers 1 --no-plots \
    --config "$R/finalists-$MODE.json" | tee "$R/$MODE.log"
  S=$(sed -n 's/ a0640ec1[0-9a-f]*$//p' "$R/$MODE.log")
  python -m research.finalists "${LOCAL[@]}" --record "$S"
done
python -m research.finalists_report "${LOCAL[@]}" --standard "$S" --choice "$C" \
  --runs "${FULL[@]}"
```

`S` zeigt nach der Schleife auf Standard. Der vollständige Bericht liegt unter `$R/comparison/`. `summary.json` enthält `study` für Teilmengen und Rotationen, `depth` für Cutoff, `common_depth` für den tiefengleichen Vergleich, `paths` für die gepaarten Pfade, `sensitivity` für das Auslassen einer Herkunftsgruppe und `models` für die Herkunft der Mittelwerte. `cases.json` enthält die Einzelmetriken. `rank/` enthält die zentralen Tabellen. `_selected` bezeichnet die vorab bestimmte Kalibrierart je Rotation und ist keine weitere Rekonstruktion.

**Alternative ohne vorhandene Full-Vorhersagen.** Die gleiche Konfiguration lässt sich aus einem eigenen Full-Lauf lesen. Dafür zusätzlich Platz für alle NPZs und den Rohcache einplanen, bei elf Kombinationen deutlich über 15 GiB. Dieser Weg setzt einen separaten Speicherrahmen voraus. Den folgenden Block anstelle der Belegung von `FULL` oben verwenden. Vor der Berechnung die Regel festhalten, die äußeren Metriken des Generierungslaufs nicht für Entscheidungen auslesen. Die Auswahlhilfe öffnet ausschließlich Laufmetadaten und die vorgesehenen Calibration-Vorhersagen.

```bash
python -m research.finalists "${LOCAL[@]}" --config full
python -m trustfill run "${LOCAL[@]}" --mode full --workers 1 --no-plots \
  --config "$R/finalists-full.json" > "$R/generate.log"
FULL=("$(sed -n 's/ a0640ec1[0-9a-f]*$//p' "$R/generate.log")")
```

### Lokale Paketprobe

Die [Standard-Probe](../research/finalists_export.py) ruft den unveränderten [Framework-Export](../trustfill/export.py) auf. Ein frischer Prozess je Methode ermöglicht die getrennte RSS-Messung. Die zweite Probe erzeugt den [Vorschlag mit gemeinsamer Kalibrierung](../research/finalists_preview.py). Sie lässt alle ausgewerteten Fold-Verzeichnisse unangetastet.

```bash
for M in harmonic fixedweight axes wavelet; do
  CHECK=$(python -m research.finalists_export "$S" --method "$M" --choice "$C")
  if [ "$M" = harmonic ] || [ "$M" = fixedweight ]; then
    P=$(python -m research.finalists_preview pack "$CHECK" --method "$M" --choice "$C")
    python -m research.finalists_preview verify "$P"
  fi
done
```

`verify` kontrolliert ein bereits erzeugtes Paket ohne erneute Inferenz. Die Proben stehen unter `$S/exports/` bzw. `$R/previews/<Methode>/<Hash>/`. Die Kennzeichnung `local-preview` dokumentiert den Zweck. Eine Vorschau ist keine Freigabe und hat keine eigene Validation-Zahl.

### Wie #69 nach einer Übergabe dazukommt

Die [vorläufige Übergabe](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/69#issuecomment-7789201585) enthält den Code für den primären Kandidaten B. Sein [Generator](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/blob/a322eccd204364200b1be4d7d95cbbf214a947d7/research/finalmix_fit.py#L137-L151) ergänzt die Konfiguration um die Mitglieder und Ressourcen von #39. Ein lokaler Schnittstellentest mit diesem Commit ergab für Quick, Standard und Full genau denselben ursprünglichen Methodeneintrag mit 11 möglichen Mitgliedern. Die Vergleichskonfiguration ergänzt Ressourcen und zwei Kalibrierarten. Der Test umfasst weder Training noch eine Messung für #69.

Für einen **getrennt beauftragten** Zusatzvergleich den unveränderten Stand von #32 erhalten und in einer eigenen Arbeitskopie mit den freigegebenen Abhängigkeiten arbeiten. Nach Prüfung des Übergabe-Commits das Feld `pending.finalmix` entfernen, den folgenden Eintrag unter `methods.finalmix` einsetzen und alle sechs Platzhalter für die vollständigen Modellprüfsummen aus der bestätigten Übergabe befüllen. Standard nutzt Full 0. Bereits ausgewertete Verfahren brauchen keine neue Wahl. Für einen isolierten Vergleich nur `axes` und `finalmix` in `methods` und nur `axes` in `controls` belassen. Die fertigen Vergleiche erst nach Abgleich der Fall-IDs, Rollen, Rahmenversionen und der gepaarten Referenz zusammenführen.

```json
{
  "commit": "a322eccd204364200b1be4d7d95cbbf214a947d7",
  "config": "configs/finalmix.json",
  "experiment": "research.finalmix_fit:experiment",
  "checkpoint": "finalmix/{stage}/{fold}/model.pt",
  "quick": ["<Quick 0>"],
  "full": ["<Full 0>", "<Full 1>", "<Full 2>", "<Full 3>", "<Full 4>"]
}
```

Der Eintrag liest ausschließlich `finalmix`. Die Reduktion auf vier Mitglieder und die Nachbearbeitung bleiben außer Betracht. Nur mit vollständigen Modellen, Trainingsprotokollen und den Calibration-Vorhersagen genau dieses Stands weiterarbeiten. Bei geändertem Katalog entstehen andere Prüfsummen. Getrennte Ausgabeordner verhindern ein Überschreiben des bisherigen Vergleichs.

## Checkliste bis 19 Uhr Wien am 17.12.2026

Alle Rollen bleiben offen. Die Zeitfenster sind Planwerte. Bei Abweichungen die technische Prüfung beibehalten und die Zahl der noch zu vergleichenden Verfahren vor der Freigabe reduzieren.

| Zeit Wien | Dauer | Wer | Schritt und erwartetes Ergebnis |
|---|---:|---|---|
| Bis 15:00 | 10 min | ___ | Lokale Tabelle für den Zwischenstand prüfen. Keine Aussagen über die unbekannten Originalwerte. |
| 15:00–15:30 | 30 min | ___ | Einwände aus #32, unabhängige Prüfung und neue Übergaben aus #69, #11–13, #43 und #49 sichten. Fehlende Full-Nachweise kenntlich machen. |
| 15:30–16:30 | bis 60 min | ___ | Nur rechtzeitig übergebene, vorab festgelegte Zusatzkandidaten auf gleichen Fällen prüfen. Geräte, RAM, Laufzeit und lokale Verfügbarkeit der Gewichte festhalten. Bei nicht ausreichender Zeit den geprüften Bestand verwenden. |
| 16:30–17:00 | 30 min | ___ | Team entscheidet über Finalisten, Endgewichte, Kalibrierung, Datensätze, Auswahlregel und Umgang mit Strukturfehlern. Vor Serverkontakt in #32 dokumentieren. |
| 17:00–17:30 | 30 min | ___ | Je freigegebenem Kandidaten das passende lokale Paket, die Quellen, Checkpoints, Rangkonfiguration und Prüfsummen abgleichen. Methodentext, Grenzen und Einheiten gegenlesen. |
| 17:30–18:00 | 30 min | ___ | Zweite Person prüft Dateihashes, vollständige Bildlisten und positive Streuung. Bei Problemen vor der ersten Wertung nur den bestätigten harmonic-Weg nutzen. |
| 18:00–18:40 | 40 min Puffer | ___ | Nur ein ausdrücklich freigegebener Mensch übernimmt #36. Vor jedem Versuch Protokoll auf vorhandene Wertung des Paars prüfen. Jeden eingefrorenen Finalisten höchstens einmal je vereinbartem Datensatz prüfen. Bei unklarem Empfang zuerst den Status klären. |
| 18:40–19:00 | 20 min | ___ | Lokale und offizielle Zahlen getrennt festhalten. Unter unveränderten Ansätzen nach der vereinbarten Regel auswählen. Methodenerklärung und Unsicherheitsprüfung beilegen, formale Einreichung und Empfang mit Zeitpunkt nachweisen. |

### Befehle nach der Teamentscheidung

Die Variablen `R`, `S` und `C` stehen für Laufordner, Standard-Verzeichnis und Entscheidungsdatei aus der [Reproduktion](#lokal-reproduzieren). `P` verweist auf die genau zu diesem Kandidaten geprüfte Vorschau. Die folgenden Befehle bleiben offline.

```bash
set -eo pipefail
git rev-parse HEAD
git status --short
cat "$R/dataset/manifest.sha256"
sha256sum "$C" "$S/run.json" "$S/results.json" "$S/splits.json"
P='<geprüfter Vorschauordner des freigegebenen Verfahrens>'
python -m research.finalists_preview verify "$P"
sha256sum "$P/proposal.json" "$P"/*-payload.npz
```

Die Ausgabe und den genauen Ordnernamen mit dem lokal festgehaltenen, freigegebenen Stand vergleichen. Die Paket-ID ist der Hash des kanonischen JSON-Inhalts. `sha256sum` über die JSON-Datei berücksichtigt zusätzlich den abschließenden Zeilenumbruch. Pro Paar aus Verfahren und Datensatz Eintrag mit Paket-ID, verantwortlicher Person, Freigabe, Zeitpunkt und Ergebnis führen. Keine lokalen Dateien, privaten Pfade oder Fehlerkarten in GitHub einfügen.

**Notfallweg nur mit harmonic.** Vor dem ersten offiziellen Aufruf den separat geprüften harmonic-Vorschlag mit seiner eigenen Kalibrierung auswählen und gegen die dokumentierten Hashes prüfen. Bei Bedarf ausschließlich die beiden lokalen Paketbefehle für `M=harmonic` erneut ausführen. Für die lokale Neuerstellung wurden einschließlich beider Prüfungen rund 13 Sekunden gemessen. Die Messwerte stammen weiter aus den unveränderten Originalen. Scheitert auch diese Prüfung, keine Wertung starten. Kein Wechsel aufgrund von Serverscores oder Fehlerkarten.

### Vollständige Arrays für die Übergabe lesen

Ein Mensch kann nach der Freigabe den geprüften vollständigen Datensatz lokal in die erwartete Dictionary-Form bringen. Das Beispiel prüft nur das Einlesen. Die eigentliche Wertung in #36 ist absichtlich kein Teil der Befehle.

```python
from pathlib import Path
import numpy as np

folder = Path("<geprüfter Vorschauordner>")
channel = "<Datensatz>"
with np.load(folder / f"{channel}-full.npz", allow_pickle=False) as archive:
    ids = {key.removesuffix("__mean") for key in archive.files if key.endswith("__mean")}
    predictions = {
        sid: {field: archive[f"{sid}__{field}"] for field in ("mean", "std")}
        for sid in sorted(ids)
    }
    assert set(archive.files) == {
        f"{sid}__{field}" for sid in predictions for field in ("mean", "std")
    }
```
