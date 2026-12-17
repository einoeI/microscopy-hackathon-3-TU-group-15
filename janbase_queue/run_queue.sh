#!/bin/bash
# Resumable queue loop: reruns `run` until it exits cleanly (cached results are reused).
cd "$(dirname "$0")"
for i in 1 2 3; do
  OMP_NUM_THREADS=4 /opt/sw/sci/2026.10/bin/python adaptive_queue.py run --settings runner_settings.json >> adaptive_runs/run.log 2>&1 && { date > adaptive_runs/DONE; exit 0; }
  echo "run exited with error, retry $i" >> adaptive_runs/run.log; sleep 30
done
