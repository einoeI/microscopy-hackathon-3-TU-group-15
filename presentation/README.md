# Presentation · Trust the Fill (#110)

Three-minute HTML deck in English, 16:9, TU Wien blue. Open `index.html` in a browser, no server or network needed.

| Key | Action |
|---|---|
| → / Space / PageDown, click right half | next slide |
| ← / PageUp, click left half | previous slide |
| Home / End | first / last slide |
| N | speaker notes with timing |
| F | fullscreen |

`index.html#4` opens slide 4 directly.

## Slides

1. Title
2. Problem and why it matters (mask types from `challenge/assets/mask_types.png`)
3. Overview of all tested approaches
4. Ensemble architecture (regionweight)
5. Example result: masked input · members with weights → mix · true values
6. Uncertainty: how σ is calibrated
7. Numbers and takeaways

The numbers on slides 6 and 7 come from `docs/finalists.md`, `docs/regionweight.md` and `docs/audit_tables.md` (Full, 3,660 local cases, manifest `a0640ec1…`). If the team picks a different finalist, update the bar data in `index.html` and the texts on slides 4, 6 and 7.

## Result images from #109

Images stay local and are not committed (`presentation/figures/` is gitignored). Until they exist, slides 5 and 6 show hatched placeholders. #109 writes `presentation/figures/figures.js`:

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
