# Presentation · Trust the Fill (#110)

Short HTML deck (about 3:20 min) in English, 16:9, TU Wien blue. Open `index.html` in a browser, no server or network needed.

| Key | Action |
|---|---|
| → / Space / PageDown, click right half | next slide |
| ← / PageUp, click left half | previous slide |
| Home / End | first / last slide |
| N | speaker notes with timing |
| F | fullscreen |

`index.html#4` opens slide 4 directly.

## Slides

1. Problem (mask types from `challenge/assets/mask_types.png`)
2. Why an ensemble: large and thin gaps need different models
3. Ensemble diagram and list of methods
4. The four models on one STEM cut-off example, with weights
5. Architecture of the classical mix
6. Its self-test, weights and blend for the same image
7. Results: input, blend, truth, NRMSE, coverage and limits

The deck loads `figures/figures-second.js` (STEM cut-off example).

Numbers for the final blend and the best classical ensemble come from Philipp's summary (17.12.2026, 3,660 local cases, 5 folds); single methods from `docs/audit_tables.md`. Example weights and coverage come from `figures/summary.json`.

## Result images from #109

Images stay local and are not committed (`presentation/figures/` is gitignored). Until they exist, slides 4, 6 and 7 show hatched placeholders. #109 writes `presentation/figures/figures.js`:

```js
window.TRUSTFILL_FIGURES = {
  result: {
    title: "PFM amplitude · lakes",            // slide 5 heading
    caption: "…",                              // optional, replaces the caption
    input: "figures/result/input.png",
    truth: "figures/result/truth.png",
    mix:   "figures/result/mix.png",
    members: [                                 // order as shown, weights sum to 1
      { name: "Harmonic", weight: 0.31, src: "figures/result/harmonic.png" }
      // …
    ]
  },
  uncertainty: {
    sigma: "figures/uncertainty/sigma.png",
    ratio: "figures/uncertainty/ratio.png"     // |error| / σ
  }
};
```

Square PNGs of at least 440 px, same colour scale for input, members, mix and truth.

## Layout check

`index.html?check` runs `check.js` over every slide and shows a report. It flags text outside the safe area or in the footer, fonts below 26 px, overlapping text, text over figures, hidden overflow, broken images, crossing diagram wires, wires through boxes and diagram text leaving its box. Headless run:

```bash
chrome --headless=new --window-size=1920,1080 --virtual-time-budget=4000 \
  --dump-dom "file://$PWD/presentation/index.html?check" | grep -A3 check-report
```

The report must say `"problems": []`. Also look at every slide at least once at full size.
