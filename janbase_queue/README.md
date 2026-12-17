# janbase_queue: adaptive C1–C9 queue for the janbase GP–Kalman model

Offline experiment runner from the plan "Next experiments for final_v3.1" (16.12.2026), wired to trustfill cases.

| File | Purpose |
|---|---|
| `adaptive_queue.py` | Runner: `init`, `run`, `status`, `compare`, `confirm` (paired image bootstrap, Holm, automatic decisions) |
| `experiments.json` | Queue C1–C9 |
| `runner_settings.json` | Harness command, split, guardrails, budget |
| `harness.py` | Runs a config on trustfill cases and writes the CSV contract; `--precheck d1` |
| `calib_ext.py`, `test_calib_ext.py` | Maths per switch and 10 self-tests (`python -m pytest -q tests/test_janbase_queue.py`) |
| `split.json`, `images.csv` | Selection = rotation-1 train + calibration images (98), confirmation = rotation-1 validation images (24) |

Run from this folder with `/opt/sw/sci/2026.10/bin/python`:

    python adaptive_queue.py init --settings runner_settings.json
    python adaptive_queue.py run  --settings runner_settings.json     # resumable; decisions in adaptive_runs/DECISIONS.md
    python adaptive_queue.py confirm --settings runner_settings.json  # once, at the end

Cases: trustfill manifest `a0640ec1…b3615`, replicate 0, all six mask kinds (588 selection cases). Each case is predicted
exactly as `examples/janbase.py` with `selfcal: 6` (checked: identical mean, std within 2e-7 relative). Model parts
(experts, hide predictions) are cached per case in `adaptive_runs/parts/`, so uncertainty-only switches reuse them.
Metrics follow `trustfill.metrics.evaluate` (data-range units, Gaussian CRPS, levels 0.5/0.8/0.9/0.95) on holdout
pixels. The std is the adapter's per-image self-calibrated `std_raw`; trustfill's own calibration step is not applied.

Deviations from the plan
- Fixed split from trustfill instead of a random 20 % confirmation set (`fixed_split`).
- Dependencies (`after`) on disabled experiments are ignored.
- C1: λ multiplies CalErr against CRPS in each image's normalised units; γ grid = v3.1's (0, .25, .5, 1, 2).
- C3: without the LOO feature (not implemented); features activity, disagreement, z.
- C4, C5, C6, C9 disabled: they need new model heads or experts (`disabled_reason` in `experiments.json`).
- C7: column reversion applied to cutoff cases only (the targeted slice); other mask kinds keep the baseline Kalman.
- C8: α pooled over the other images' cutoff cases within the same harness call (same dataset, selection images only).

Provenance: the plan's motivation uses earlier server scores; every decision here uses offline trustfill cases only.
No server calls; predictions stay local in `adaptive_runs/` (git-ignored).
- C9c / C4q (quilting screens, added later): quilted ensembles (`examples/janbase_quilting.py`, copy of E43's
  `quilting.py`, 32 realisations, guided by the v3.1 fused mean/std, feather = GP row length) on cutoff cases only;
  the cutoff hide band is quilted the same way so α and the pooling weight w are fitted per image. C9c needs the
  oracle-fusion pre-check (rel_gain ≥ 2 %, error correlation < 0.9).
