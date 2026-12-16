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
  testet alle 30 Gruppen. Zum Prüfen `python -m pytest -q` ausführen.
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
