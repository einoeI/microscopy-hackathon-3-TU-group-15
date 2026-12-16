# microscopy-hackathon-3-TU-group-15

Project repository for TU group 15 at the 3rd Machine Learning for Microscopy Hackathon.

## Links

- **Hackathon website:** https://kaliningroup.github.io/mic_hackathon_3/
- **Miro board:** https://miro.com/app/board/uXjVH5mMH78=/
- **Hackathon GitHub repository:** https://github.com/KalininGroup/2026_ML_for_Microscopy/tree/main
- **Challenge 1.27 scoring server and dataset (Hugging Face):** https://huggingface.co/spaces/adityaraghavan98/mic-hackathon-1.27-scoring

## Our challenge: 1.27 — Trust the Fill

Uncertainty-aware inpainting of AFM, PFM, KPFM and STEM images. See [`TOPIC.md`](TOPIC.md) for the summary.

**Team handover, 16 December 2026** · [Development priorities and work packages](docs/DEVELOPMENT.md) · [Evaluation protocol](docs/EVALUATION.md) · [Pretraining shortlist and exclusions](research/Vault/Pretraining.md)

## Forschung auf Deutsch

Der [Forschungs-Vault](research/Vault/Start.md) bündelt die offenen Optionen für Challenge 1.27. In Obsidian den Ordner `research/Vault` öffnen und mit `Start.md` beginnen. Alle Notizen sind auch auf GitHub lesbar.

- [Rekonstruktionsmethoden für fünf Datensätze und sechs Maskenarten](research/Vault/Methoden.md)
- [Modellwahl, selbstüberwachte und trainierte Verfahren, parallele und serielle Ensembles](research/Vault/Pipelines.md)
- [Gemeinsame Vergleichsdaten und alle neun Metriken](research/Vault/Versuchsplan.md)
- [Externe Trainingsdaten und Lizenzangaben](research/Vault/Trainingsdaten.md)
- [Leitpaper von Reddy und Kalinin mit Lehrbeispiel](research/Vault/Reddy-Kalinin.md) und [PFM-Vorversuch](research/Vault/PFM-Probe.md)

## Starter kit

The challenge starter kit from the hackathon repo is in [`challenge/`](challenge/):

- [`Introduction.md`](challenge/Introduction.md): full description of the data, mask types and scoring
- [`inpainting_scan_prediction.ipynb`](challenge/inpainting_scan_prediction.ipynb): start here; downloads the masked data and runs a first scoring call
- [`scoring_client.py`](challenge/scoring_client.py): client for the [scoring server](https://huggingface.co/spaces/adityaraghavan98/mic-hackathon-1.27-scoring) on Hugging Face

The masked data is downloaded into `challenge/data/` and is not committed (see `.gitignore`).

## Offline benchmark

**Benchmark v3** groups similar KPFM and AFM/PFM scans and uses the scoring code’s 7×7 SSIM window. Recompute previous comparisons. If a v2 dataset already exists, add `--root runs/v3` to both `prepare` and `run` to keep previous results separate.

Use Python 3.12+ from the repository root. Place the five local archives and their manifests in `challenge/data/`. Keep the starter notebook separate because it contacts the scoring server.

```bash
python3.14 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-eval.txt
python -m trustfill prepare
python -m trustfill run --mode quick
python -m trustfill run --mode standard --workers 4
python -m pytest -q
```

[Developer guide](docs/OFFLINE.md) · [Typed adapter API](trustfill/api.py) · [Minimal method](examples/free.py) · [Experiment](configs/experiment.json) · [Ranking weights](configs/ranking.json)

The CLI prints the path to the report under `runs/`. Start with `overall.csv` and `groups.csv`. Quick checks all 30 groups. Standard uses one rotation and Full rotates all five folds. Ground truth exists locally only for additional masks on observed pixels. The 19 STEM tiles come from two frames whose assignments are unknown. Treat STEM as exploratory. Use the optional group mapping for verified relationships.

### Downloaded data (`challenge/data/`)

| dataset | name in code | images | file |
|---|---|---|---|
| AFM height | `afm_height` | 21 | `afm_height.npz` |
| PFM amplitude | `pfm_amplitude` | 21 | `pfm_amplitude.npz` |
| AFM topography | `topography` | 51 | `topography.npz` |
| KPFM | `kpfm` | 10 | `kpfm.npz` |
| HAADF-STEM | `stem` | 19 | `stem.npz` |

Each `.npz` holds `masked` (missing pixels are `NaN`) and `mask` (`True` = missing) for every image, and `<dataset>_manifest.json` lists each image's mask type and missing fraction. Local scores are development estimates. Official ground truth remains hidden.
