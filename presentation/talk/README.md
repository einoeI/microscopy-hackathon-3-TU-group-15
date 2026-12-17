# Talk deck · Trust the Fill (#110)

Short English talk following the team discussion of 17.12.2026: 4 main slides, a Thank-you slide, then 8 backup slides for questions. 16:9, TU Wien blue. Open `index.html` in a browser, no server or network needed.

| Slide | Content |
|---|---|
| Title | team, challenge |
| 1 · Problem | six gap types, five kinds of images, why fill, why σ |
| 2 · Why it is hard | no single winner (thin vs. large gaps), no ground truth (we hide pixels ourselves), only 122 images (external pretraining) |
| 3 · Our ensemble | animated: masked input → four members → weights per gap type → mean + σ; PFM lakes, then STEM cut-off |
| 4 · Results | NRMSE / CRPS / coverage table, blend weights per gap type |
| Thank you | links to all backup slides |
| B1–B8 | evaluation, metrics, classical methods, deep learning, pretraining data, ensembles tried, uncertainty, limits |

| Key | Action |
|---|---|
| → / Space / PageDown | next step or slide (slide 3 has 4 steps) |
| ← / PageUp | back |
| T / Esc | jump to the Thank-you slide (from any backup) |
| N | speaker notes with timing (~3 min in total) |
| F | fullscreen |

`index.html#4.3` opens slide 4 (the ensemble) at step 3. The buttons on that slide replay either example.

## Local images

The example images are predictions and stay local (`figures/` is gitignored). Copy the #109 figures folder so that these files exist:

```
figures/result/{input,classical-mix,diffusion,residual-u-net,lama,mix}.png      PFM amplitude · lakes
figures/uncertainty/sigma.png
figures/second/result/{…same names…}.png                                        STEM · cut-off
figures/second/uncertainty/{sigma,ratio}.png
```

Without them, hatched placeholders appear. The mask illustration comes from `challenge/assets/mask_types.png`.

## Sources of the numbers

All local, 3,660 Full cases, five rotations, `distance` calibration, not server scores.

- Final blend, weights per mask type, NRMSE per mask type: `docs/dlblend.md`, `docs/submission.md` (PR #117)
- LaMa, Residual U-Net, diffusion: `docs/lama.md` (#113), `docs/resunet.md` (#114), `docs/diffusion.md` (#115)
- Axes, harmonic, strongweight, fixedweight: `docs/audit_tables.md`, `docs/finalists_tables.md`
- regionweight / regionprobe: `docs/regionweight.md`, `docs/regionprobe.md`
- Pretraining data: `pretraining/README.md` (#112); Kalman: PR #111
- Example weights and coverage: `figures/summary.json` from #109 (fold 1, replicate 0)

## Layout check

`index.html?check` checks every slide (fonts ≥ 24 px, safe area, footer, overlapping text, text over figures, clipping, broken images) and sets the title to `CHECK OK` or `CHECK FAIL n`.
