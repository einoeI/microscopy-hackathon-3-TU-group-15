# 1.27 — Trust the Fill: Uncertainty-Aware Inpainting of AFM, PFM, KPFM and STEM Images

**Microscopy Hackathon 3 — Category 1: Data Analysis & Reconstruction**

**Proposed by:** Aditya Raghavan, University of Tennessee, Knoxville (UTK)

---

## Challenge

Scanning microscopes lose data all the time: lines are skipped to scan faster, scans stop early, and tip changes or dirt leave holes.

Build a method that fills in the missing parts of real AFM, PFM, KPFM and STEM images and gives a per-pixel uncertainty that can be trusted. A good method knows where it is guessing.

## Input

- 122 single-channel 256×256 images in five datasets:
  - AFM height — 21 images
  - PFM amplitude — 21 images
  - Topography — 51 images
  - KPFM — 10 images
  - HAADF-STEM — 19 images
- Six types of missing data:
  - Scan lines
  - Random lines
  - Large regions
  - Small holes
  - Dropped pixels
  - Scans that stopped early

## Expected Output

- A mean image and a per-pixel uncertainty (standard deviation) for every masked image
- Physically plausible fills: sharp domain walls, intact grains, periodic lattice
- A short write-up of the method and where it fails

## Resources

- **GitHub:** [Challenge repo](https://github.com/KalininGroup/2026_ML_for_Microscopy/tree/main/1.%20Data%20Analysis%20%26%20Reconstruction/1.27_Trust%20the%20Fill%20-%20Uncertainty-Aware%20Inpainting%20of%20AFM%2C%20PFM%2C%20KPFM%20and%20STEM%20Images) (local copy in [`challenge/`](challenge/))
- **Scoring server and dataset:** https://huggingface.co/spaces/adityaraghavan98/mic-hackathon-1.27-scoring. The masked images are downloaded from here with `scoring_client.get_data(...)`, and predictions are scored here with `scoring_client.check(...)`. The ground truth stays on the server.

## Contact

- Aditya Raghavan — araghav@vols.utk.edu

---

*Source: Microscopy Hackathon 3 problems board — https://miro.com/app/board/uXjVH5mMH78=/*
*Claude API credits request (one per team): https://kaliningroup.github.io/mic_hackathon_3/api-credits/*
