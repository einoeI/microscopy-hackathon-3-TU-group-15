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

## Setup

Requires Python 3.10+ (tested with 3.12). From the repo root:

```bash
# 1. Create and activate a virtual environment
python3 -m venv .venv
source .venv/bin/activate

# 2. Install the packages
pip install -r requirements.txt

# 3. Download the masked images of all five datasets into challenge/data/
cd challenge
python -c "
import scoring_client as ch
for d in ['afm_height', 'pfm_amplitude', 'topography', 'kpfm', 'stem']:
    ch.get_data(d)
"

# 4. Open the starter notebook (run Jupyter from inside challenge/)
jupyter lab inpainting_scan_prediction.ipynb
```

In VS Code, open the notebook and select `.venv` as the kernel instead of step 4.

Step 3 is optional: the notebook downloads the dataset you choose by itself. Downloads are skipped when the files are already in `challenge/data/`.

To run the whole notebook from the command line without opening it:

```bash
cd challenge
jupyter nbconvert --to notebook --execute inpainting_scan_prediction.ipynb --output /tmp/executed.ipynb
```

### Downloaded data (`challenge/data/`)

| dataset | name in code | images | file |
|---|---|---|---|
| AFM height | `afm_height` | 21 | `afm_height.npz` |
| PFM amplitude | `pfm_amplitude` | 21 | `pfm_amplitude.npz` |
| AFM topography | `topography` | 51 | `topography.npz` |
| KPFM | `kpfm` | 10 | `kpfm.npz` |
| HAADF-STEM | `stem` | 19 | `stem.npz` |

Each `.npz` holds `masked` (missing pixels are `NaN`) and `mask` (`True` = missing) for every image, and `<dataset>_manifest.json` lists each image's mask type and missing fraction. Load them with `data, manifest = ch.load_data("<dataset>")`. The ground truth stays on the scoring server, so scores come only from `ch.check(predictions, "<dataset>")`.
