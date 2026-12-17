#!/bin/bash
# Second runner (C7, C7b, C9c, C4q). Waits until the main runner has the v3.1 baseline for all datasets,
# so the two runners never compute the same model parts at once; then runs like run_queue.sh.
cd "$(dirname "$0")"
LOG=adaptive_runs_b/run.log
mkdir -p adaptive_runs_b
PY=/opt/sw/sci/2026.10/bin/python
echo "=== waiting for the main baseline $(date +%H:%M)" >> $LOG
until $PY - <<'PY'
import json, pathlib, sys
base = json.loads(pathlib.Path("base.json").read_text())
done = {p.parent.name.rsplit("_", 1)[0] for p in pathlib.Path("adaptive_runs/cache").glob("*/rows.csv")
        if json.loads((p.parent / "config.json").read_text()) == base}
sys.exit(0 if len(done) >= 5 else 1)
PY
do sleep 60; done
echo "=== main baseline ready, starting $(date +%H:%M)" >> $LOG
[ -f adaptive_runs_b/state.json ] || $PY adaptive_queue.py init --settings runner_settings_b.json >> $LOG 2>&1
for i in 1 2 3; do
  OMP_NUM_THREADS=4 $PY adaptive_queue.py run --settings runner_settings_b.json >> $LOG 2>&1 && { date > adaptive_runs_b/DONE; exit 0; }
  echo "run exited with error, retry $i" >> $LOG; sleep 30
done
