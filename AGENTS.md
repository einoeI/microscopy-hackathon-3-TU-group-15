# Microscopy Hackathon 3 – TU Group 15

## Automatischer Einstieg

1. Bei jedem Auftrag vom Repository-Stamm aus selbst nach lokalen Ergänzungen
   unter `.agents/private/` suchen. Falls vorhanden, zuerst
   `.agents/private/AGENTS.md`, dann weitere `.agents/private/*/AGENTS.md`
   in alphabetischer Reihenfolge lesen. Bei fehlendem Ordner oder fehlenden
   Dateien ohne Rückfrage fortfahren. Keine manuellen Pfadangaben im Prompt nötig.
2. [Entwicklungsplan](docs/DEVELOPMENT.md) lesen. Für Daten, Rekonstruktion,
   Kalibrierung und Auswertung zusätzlich den [Vertrag](docs/EVALUATION.md)
   lesen. [Challenge](challenge/Introduction.md) und
   [Forschungsnotizen](research/Vault/Start.md) nach Bedarf heranziehen.
3. Nur den erteilten Auftrag ausführen. Bei Delegation jedem Agenten zuerst
   diesen Einstieg, den relevanten Vertrag, seine Zuständigkeit und die
   Abnahmekriterien mitgeben. Private Dateien in anderen Worktrees können
   fehlen. Keine privaten Inhalte in Aufgaben, Commits oder Logs kopieren.

## Einstieg für Methoden und Coding Agents

- [Offline-Anleitung](docs/OFFLINE.md) lesen. Im Stamm mit Python 3.12+ und
  `python -m pip install -r requirements-eval.txt` starten. `python -m trustfill prepare`
  prüft oder erzeugt die lokalen Fälle, `python -m trustfill run --mode quick`
  testet alle 30 Gruppen. Für den Umstieg von v2 bei beiden Befehlen
  `--root runs/v3` ergänzen und neu rechnen. [Gruppen](configs/groups.json)
  gelten für alle Challenge-Methoden. Zum Prüfen `python -m pytest -q` ausführen.
- [Vorlage](examples/free.py) und [Experiment](configs/experiment.json) unter
  eigenem Namen kopieren. `predict(x: Input) -> Prediction` gemäß
  [API](trustfill/api.py) eintragen. Im Adapter nur sichtbare Werte verwenden.
  `axes` für gepaarte Ranglisten mitlaufen lassen. Änderungen am zentralen
  Auswerter sind für neue Methoden nicht nötig.
- Nur Train für Anpassung, Calibration für die Streuung und Validation für
  den Vergleich verwenden. Externe Daten ausschließlich zum Vortraining.
  Die fünf Rotationen sind operativ. Die 19 STEM-Kacheln stammen aus zwei
  Frames mit fehlender Einzelzuordnung. Weitere AFM/PFM-Abhängigkeiten sind
  möglich. Nur belegte Gruppenzuordnungen via `prepare --mapping` ergänzen.

## Gemeinsame Grenzen

Nur diese `/AGENTS.md` ist gemeinsam. Persönliche Anweisungen gehören in
`.agents/private/`. Agentenkonfigurationen, Umgebungsdateien, Rohdaten,
Masken, Vorhersagen, Fehlerkarten und Gewichte bleiben lokal. Vor dem Commit
die Dateiliste prüfen. Die lokale Pipeline muss offline funktionieren.
Erst am Ende jeden eingefrorenen Finalisten einmal pro gewähltem Datensatz
offiziell bewerten. Die Ergebnisse dürfen der Auswahl unter diesen fertigen
Ansätzen dienen. Keine Nachoptimierung mit Scores oder Fehlerkarten.

## Projektvorgabe

Für das gesamte Repository einschließlich aller Unterverzeichnisse gilt
`projects-baseline` nicht. Quelle ist die ausdrückliche Entscheidung von
Tobias im Projektchat am 15.12.2026.

## Zusammenarbeit über GitHub-Issues und Branches

[Teamübersicht #3](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/3) · [Offene Aufgaben](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues?q=is%3Aissue+is%3Aopen+label%3Ateamplan) · [Freie Aufgaben](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues?q=is%3Aissue+is%3Aopen+no%3Aassignee+label%3Ateamplan+label%3Astatus%3Aready)

### Auftrag und Status

- **Eine Methode oder separat auswertbare Trainingsvariante je Einzelissue.**
  [#3](https://github.com/einoeI/microscopy-hackathon-3-TU-group-15/issues/3)
  und die Pakete #4–#7 sind Übersichten. Vor Beginn die verlinkte Unteraufgabe
  öffnen, ihre Nummer für Branch und PR verwenden und nur dort den Status
  pflegen. Neue Varianten zuerst auf Dubletten prüfen und im passenden Paket
  verlinken. Frei gebliebene Arbeit ausdrücklich als „Noch nicht zugeordnet“
  kennzeichnen und bis zur Übernahme ohne Assignee lassen.
- Eine Methode ist erst mit abgeschlossenem Einzelissue und nachprüfbarem
  Ergebnis fertig. Eine geschlossene, verworfene Variante zählt nicht als
  erfolgreicher Lauf. Eine Übersicht erst abschließen, wenn die zugehörigen
  Aufgaben erledigt oder begründet abgegrenzt sind. Zurückgestellte Versuche
  sollen die Abgabe nicht blockieren.
- GitHub ist die Quelle für Zuständigkeit und Fortschritt. Bei Arbeitsbeginn
  `gh issue list --assignee @me --state open --label teamplan` und
  `gh issue view NUMMER --comments` oder die entsprechende GitHub-Anbindung
  nutzen. Bei gemeinsam genutztem Login die ausdrücklich genannte Person
  zugrunde legen. In #3 die Abhängigkeiten und zugehörigen PRs prüfen.
- Zuerst das eigene Kernpaket. Priorität und Zuständigkeit sind getrennt.
  Freie Aufgaben haben keinen Assignee. Nur innerhalb des erteilten Auftrags
  eine davon übernehmen. Vor und nach der Selbstzuweisung Assignees, Kommentare
  und offene PRs prüfen. Bei Doppelbelegung absprechen und fremde Zuweisungen
  erhalten. Ein freies Issue ist keine automatische Beauftragung.
- Pro Aufgabe ein verantwortlicher Mensch und ein koordinierender Agent.
  Bei Übernahme Branch, Basis, Dateibereich und erwartete Übergabe im Issue
  kommentieren. Nur ein Statuslabel je offener Arbeitsaufgabe verwenden.
  `status:ready` ist startklar, `status:in-progress` aktiv, `status:blocked`
  braucht eine konkret genannte Voraussetzung, `status:review` eine Prüfung.
  `status:later` wartet auf die spätere Arbeitsphase. Bei Wechsel nur das
  vorherige Statuslabel ersetzen, sonstige Labels und fremde Beiträge erhalten.
- Bei Blockade fehlende Eingabe, zuständiges Issue und mögliche Weiterarbeit
  nennen. Bei Übergabe Zwischenstand, Commit und nächsten Schritt hinterlassen.
  Nach erfüllter Abhängigkeit Folgeissue prüfen und bei freiem Start auf
  `status:ready` setzen. Keine Statusmeldungen pro Routinebefehl.
  GitHub-Schreibaktionen nur im autorisierten Umfang. Fehlt der Zugriff,
  den vorbereiteten Status lokal mitteilen und keinen GitHub-Erfolg behaupten.

### Branches und parallele Agents

- Vor Änderungen `git fetch origin`, `git status -sb`, `git worktree list`
  und bestehende Branches/PRs zum Issue prüfen. Normalbasis ist `origin/main`.
  Solange die Offline-API dort fehlt, Methoden von
  `origin/feature/offline-evaluation` abzweigen und PRs zunächst dorthin richten.
  Nach Integration des Frameworks auf `main` die Basis prüfen und anpassen.
  Im Issue abweichende Abhängigkeiten dokumentieren.
- Ein isolierter Branch pro Issue, z. B. `issue/9-stem-fourier`.
  Beispiel für parallele Sitzungen mit eigener Arbeitskopie
  `git worktree add -b issue/9-stem-fourier ../trustfill-9 origin/feature/offline-evaluation`
  (Nummer, Name und Basis anpassen). Niemals einen fremden Checkout umschalten,
  zurücksetzen oder bereinigen. Kein direkter Push auf gemeinsame Zielbranches,
  kein Force-Push. Eigene Branches mit `git push -u origin HEAD` veröffentlichen.
- Unabhängig schreibende Subagents erhalten eigene Worktrees und Teilbranches
  wie `issue/9-stem-fourier-tests` von der vereinbarten Issue-Basis.
  Der Koordinator vergibt getrennte Pfade und integriert die geprüften
  Teilcommits in den Issue-Branch. Nur er aktualisiert Issue und gemeinsamen PR.
  Lesende Agents dürfen den Checkout teilen.
- Eigene Adapter, Tests und Konfigurationen pro Methode. Vor Änderungen an
  API, Runner, Masken, Splits, Ranking, Abhängigkeiten oder gemeinsamen Docs
  Dateizuständigkeit über die betroffenen Issues absprechen. Keine parallelen
  Änderungen am selben Vertrag. Lokale Daten, private Anweisungen und Cache
  werden in Worktrees nicht automatisch übernommen. Lokale Eingabepfade
  explizit übergeben und pro Lauf getrennte Ausgabeordner verwenden.

### RAM und GPU-Speicher bei paralleler Arbeit

- Pro Rechner zunächst mit einem Issue starten. Vor weiteren Starts und
  während großer Läufe verfügbaren RAM, Swap-Aktivität und bei GPU-Nutzung
  freien VRAM prüfen. Auf geteilten Systemen gelten zusätzlich die Limits
  der eigenen Sitzung. Bei unbekanntem Bedarf zuerst die Speicherspitzen
  eines kleinen Einzellaufs messen.
- Weitere Issues nur parallel starten, wenn die gleichzeitigen Spitzen aller
  laufenden und geplanten Jobs samt Systemreserve in RAM und VRAM passen.
  Auch Subagents, Reviews, Tests, Datenlader und Caches einrechnen. Im
  Zweifel speicherintensive Läufe nacheinander ausführen.
- Bei **jeder Delegation** RAM- und VRAM-Budget in GiB, erlaubte Parallelität
  und Verhalten bei Speicherdruck mitgeben. Jeder Agent teilt sein Budget
  zwischen eigenen Prozessen und Unteraufträgen auf und gibt die Teilgrenzen
  weiter. Dasselbe Budget nie mehrfach vergeben.
- Bei knappem Speicher oder zunehmendem Swapping keine neuen Jobs starten.
  Koordinator informieren, Parallelität, Workerzahl oder Batchgröße reduzieren
  und vor dem nächsten Start erneut messen. Keine fremden Prozesse beenden.

### Review und Abschluss

- Nur beabsichtigte Dateien vormerken und den Diff prüfen. Bei Methoden
  passende Tests, Quick und einen vergleichbaren Standard-Lauf mit `axes`
  laut `docs/OFFLINE.md` belegen. Fallauswahl, Manifest-Hash, Laufzeit,
  zentrale Kennzahlen und Grenzen angeben. Bei reinen Analyseaufgaben
  nachvollziehbare Ergebnisse und Quellen hinterlegen. Keine privaten
  Pfade, Messdaten, Checkpoints, Fehlerkarten oder Secrets veröffentlichen.
- PR mit Issue-Nummer, Zielbranch, Änderungen, Prüfungen und offenen Grenzen.
  Bei vollständiger Lieferung gegen `main` den PR mit `Closes #NUMMER`
  verbinden. Für Teillieferungen oder Zwischenbranches `Refs #NUMMER`
  verwenden. PR im Issue verlinken und auf `status:review` wechseln.
- Erst nach Prüfung der Abnahmekriterien und Integration in die vereinbarte
  gemeinsame Basis abschließen. Für reine Analyse- oder Abgabeaufgaben reicht
  der verifizierte Ergebnisnachweis. Abschlusskommentar mit Commit/PR oder
  Ergebnis, Prüfnachweis und Einschränkungen. Statuslabel entfernen und
  Schließung auf GitHub prüfen, bei Zwischenbranches nötigenfalls manuell.
  Ein negativer Versuch mit vollständigem Nachweis ist ein Ergebnis.
  Gestrichene Aufgaben als nicht geplant kennzeichnen. Keine fremden Issues
  oder die Übersicht durch einen einzelnen Methoden-PR schließen.
