"""trustfill: baseline pipeline for challenge 1.27 (Trust the Fill).

The pipeline has three swappable parts:

1. fill        methods.py    best guess for the missing pixels (the mean)
2. raw sigma   methods.py    a per-pixel number that is larger where the fill is worse
3. calibration calibrate.py  rescales the raw sigma until intervals cover at the stated rate

masks.py hides extra *visible* pixels so we have a local ground truth, and
metrics.py reimplements the server's metrics on those pixels.
Run everything with:  python -m trustfill.baseline
"""
