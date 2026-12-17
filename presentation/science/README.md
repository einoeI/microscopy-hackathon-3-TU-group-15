# Science deck · Trust the Fill, inside the models (#110)

A companion to the three-minute deck in `presentation/`, written for learning rather than presenting. It explains what each method assumes, how we evaluate it, where the error and the uncertainty come from, and what limits our numbers. English, 16:9, TU Wien blue. Open `index.html` in a browser. It needs no server or network.

## Two modes

- **Slides**: 27 slides on a 1920 × 1080 stage that scales to the window.
- **One page**: all slides as one reflowing page with a section bar at the top and folded data tables under the charts. Switch with **P** or the button, or open `index.html?page`.

| Key | Action |
|---|---|
| → / Space / PageDown / Enter | next slide |
| ← / PageUp / Backspace | previous slide |
| Home / End | first / last slide |
| P | toggle slides / one page |

`index.html#12` opens slide 12. Hover a chart mark to see its exact value.

## Contents

0 Title and contents · 1 Problem (formal task, 30 cells) · 2 Metrics (NRMSE, CRPS, coverage, averaging; computed CRPS and coverage curves) · 3 Protocol (grouped five-fold rotation, anti-leakage rules) · 4 Single methods (priors and equations, Full comparison, residual error per cell) · 5 Combining (ladder of combinations, strongweight, regionweight, gain decomposition, negative results) · 6 Uncertainty (calibration kinds, coverage by distance and cutoff depth, disagreement) · 7 Final blend (members and their training, blend weights per mask type, σ, results and coverage per case, local example images) · 8 Insights and limitations · 9 Glossary

## Sources

Every slide names its sources in the footer. Measured numbers come from `docs/*.md` (mainly `audit_tables.md`, `finalists.md`, `finalists_tables.md`, `strongweight.md`, `regionweight.md`, `spread.md`, `spreadcal.md`, `provenance.md`), and definitions come from `trustfill/metrics.py`, `trustfill/calibration.py`, `trustfill/reference.py` and `examples/*.py`. The curves on the "CRPS is forgiving" slide are computed from the Gaussian CRPS formula and are not measurements. Pixel and membership schematics are labelled as such.

Section 7 uses the team's corrections of 17.12.2026 and the frozen, not yet merged PRs #113–#117 (`docs/dlblend.md`, `docs/submission.md`, `docs/lama.md`, `docs/resunet.md`, `docs/diffusion.md`). The coverage spread per case comes from a local evaluation of the blend that is not yet in the repository.

## Local images

The deck loads the mask illustration from `challenge/assets/mask_types.png`. The example reconstructions on slide 24 come from the local, gitignored `presentation/figures/` folder through `../figures/figures.js`, the same file the team deck uses. Hatched placeholders appear when that folder is missing.

## Layout check

Open `index.html?check` (slides) or `index.html?page&check` (one page). `check.js` writes a JSON report into the page and sets the title to `CHECK OK` or `CHECK FAIL n`. In slide mode it checks every slide for:

- text outside the safe area or running into the footer
- fonts below 24 px, with SVG text measured in stage pixels
- overlapping or nearly touching text, labels that wrap, and text over figures
- hidden overflow and broken images
- inside SVGs: overlapping labels, labels over data marks, crossing wires, wires through boxes or text, and text that leaves its box

In page mode it checks for horizontal overflow, elements wider than the viewport, overlapping text, HTML fonts below 17 px and SVG text below 12 px.

Headless example:

```sh
chrome --headless=new --no-sandbox --disable-gpu --window-size=1280,800 \
  --virtual-time-budget=8000 --dump-dom "file://$PWD/index.html?check" | grep -A3 check-report
```

Checked with zero problems at 1920 × 1080, 1280 × 800 and 1024 × 768 (slides), and at 1280, 1110, 900 and 600 px width (one page).
