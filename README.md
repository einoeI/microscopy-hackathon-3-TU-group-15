# microscopy-hackathon-3-TU-group-15

Project repository for TU group 15 at the 3rd Machine Learning for Microscopy Hackathon.

## Links

- **Hackathon website:** https://kaliningroup.github.io/mic_hackathon_3/
- **Miro board:** https://miro.com/app/board/uXjVH5mMH78=/
- **Hackathon GitHub repository:** https://github.com/KalininGroup/2026_ML_for_Microscopy/tree/main

## Our challenge: 1.27 — Trust the Fill

Uncertainty-aware inpainting of AFM, PFM, KPFM and STEM images. See [`TOPIC.md`](TOPIC.md) for the summary.

The challenge starter kit from the hackathon repo is in [`challenge/`](challenge/):

- [`Introduction.md`](challenge/Introduction.md): full description of the data, mask types and scoring
- [`inpainting_scan_prediction.ipynb`](challenge/inpainting_scan_prediction.ipynb): start here; downloads the masked data and runs a first scoring call
- [`scoring_client.py`](challenge/scoring_client.py): client for the [scoring server](https://huggingface.co/spaces/adityaraghavan98/mic-hackathon-1.27-scoring) on Hugging Face

The masked data is downloaded into `data/` and is not committed (see `.gitignore`).
