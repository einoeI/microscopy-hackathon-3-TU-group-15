# Eingefrorene Pakete bewerten · #36

**Erst nach Freigabe in #32 senden.** Die [Challenge](../challenge/Introduction.md#scoring) erlaubt unbegrenzt viele Prüfungen. Im [Team](../AGENTS.md) gilt derzeit eine Wertung je eingefrorenem Paket und Datensatz. Beauftragte Agents dürfen sie ausführen. Scores und Fehlerkarten dienen weder zum Nachoptimieren noch zum nachträglichen Kombinieren der besten Gruppen.

## Vier Befehle ab Projektstamm

In einer eigenen Umgebung [Offline-Pakete](../requirements-eval.txt) und [Gradio](../configs/official-requirements.txt) installieren. `P` ist der freigegebene Paketordner, `D` der lokale Datenordner, `L` der Laufordner von #32 und `R` der **gemeinsame** Laufordner von #36 über `official/`. Für `DS` einen Datensatz oder `all` einsetzen. `ID8` von der abgeglichenen Paket-ID übernehmen.

```bash
python -m research.official check "$P" --source "$D"
python -m research.official report --root "$R" --local "$L"
```

**Vor dem Senden anhalten.** Paket-ID, Prüfsummen, Ziel und bisherige Versuche prüfen. Nur offene Paare senden. `all` prüft alle fünf vorab und stoppt beim ersten Fehler. `send` wiederholt `check` und übergibt die vollständigen Bilder an den [Client](../challenge/scoring_client.py). Nur Werte auf den echten Lücken gehen an den Server. Karten bleiben aus. `--maps` speichert sie privat ohne Anzeige.

```bash
python -m research.official send "$P" --source "$D" --root "$R" --dataset "$DS" --confirm "$ID8"
python -m research.official report --root "$R" --local "$L"
```

**Bei Fehler oder Abbruch** in `official/log.jsonl` nachsehen. Die Rohantwort wird vor der Prüfung mit Prüfsumme als `received` protokolliert. `started` oder `received` ohne Abschluss und `unclear` sperren das Paar. Erst den Empfang klären. Keine automatische Wiederholung. Nur nach erneuter Absprache den einzelnen Datensatz mit `--again "konkreter Grund"` freigeben. Mit `--dataset all` ist das gesperrt. Alle Antworten bleiben erhalten. Der Bericht verwendet den ersten erfolgreichen Versuch.

## Bericht lesen

`by_group` mittelt Bilder je Maskenart. `overall` ist das gleich gewichtete Mittel der sechs Arten je Datensatz. Das Team mittelt alle 30 Gruppen gleich. Δ bedeutet offiziell minus lokal (Full mit `distance`, andere Zielpixel). Die [Auswahlregel](finalists.md#wer-gewinnt-nach-der-vorgeschlagenen-regel) gilt nur für vollständig bewertete Pakete. Die 94 Auslassungen sind nur lokal möglich. Das offizielle NRMSE-Minimum steht separat.

Nach [Clientdefinition](../challenge/scoring_client.py) sind NRMSE, NMAE und Gauß-CRPS durch die Bildspannweite geteilt. Kleinere Fehler sind besser, höhere PSNR (dB), SSIM, Pearson- und σ/Absolutfehler-Korrelation ebenfalls. `calib_error` mittelt absolute Deckungsfehler bei 50/80/90/95 %. `coverage_90` misst den Anteil innerhalb ±1,645σ, Ziel 0,90.

Das Werkzeug ersetzt in der lokalen #32-Checkliste das manuelle Laden in §5 und das technische Versuchsprotokoll. §1–4, Gegenprüfung und Freigabe bleiben bestehen. **Wertung und formale Abgabe sind getrennt.** Methodentext, Abgabeweg, Zeitpunkt und Empfang gesondert sichern. Ergebnisse, Protokoll und Karten bleiben privat.
