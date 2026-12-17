# Trust the Fill methods and local evaluation

Microscopy Hackathon 3 · TU Wien Group 15

## Summary

We reconstructed missing microscopy measurements and estimated a standard deviation for each missing pixel. On our 3,660-case local benchmark, **DLBlend** had the lowest reported reconstruction error, with a normalized root mean square error (NRMSE) of **0.05368**. It combines three neural models with a classical ensemble. The corresponding normalized continuous ranked probability score (CRPS) was **0.03217**. With the same kind of uncertainty calibration, axis interpolation scored 0.066813 and 0.040400, respectively.

**Regionprobe** is a classical alternative that uses the visible part of each image to decide how to blend five methods at different depths in its gaps. It scored **0.055503 NRMSE** and **0.033162 CRPS**. An experimental image-specific uncertainty factor reduced its CRPS to **0.031678** with identical reconstructed means. The average coverage of its nominal 90% intervals rose from 88.55% to 92.54%.

The hardest cases were large gaps and interrupted scans. Interpolation can draw on measurements around an interior gap. After a scan stops, the missing rows have support from only one side. Our structure checks found that a reconstruction could improve the pixel score while losing real contrast or putting a plausible pattern in the wrong place.

## Local evaluation

The benchmark uses 122 partially observed images across five channels or datasets. These are AFM height, PFM amplitude, topography, KPFM and high-angle annular dark-field STEM. Each image supplies five reproducible realizations of six added masks. These represent randomly dropped pixels, small blobs, larger irregular holes called lakes, randomly oriented lines, missing scan rows and premature scan cutoff. The cutoff realizations hide roughly 10% to 50% of the measured prefix.

For each case, the reconstructor receives a single image with both the original gaps and the extra mask hidden. It can use the remaining measurements, the combined missing-pixel mask, the channel and the added mask type. We score only the artificially hidden pixels that were originally measured. The final arrays preserve every visible measurement exactly. Fine-tuning and ensemble fitting use the roles specified for their respective experiments. Inner tests at prediction time temporarily hide more of the visible pixels and reveal those inner targets only to estimate weights or uncertainty. The outer targets always stay hidden from the reconstructor.

We assign the 94 operational source groups to five folds. In each rotation, three folds supply training images, one supplies calibration images and one supplies validation images. The first rotation has 74 training, 24 calibration and 24 validation images, with 720 validation cases. The full comparison collects predictions from each image's validation rotation. We average repetitions within each image and mask type, then images within each channel and mask combination, then give the 30 combinations equal weight. The benchmark seed is `152026` and the manifest SHA-256 is `a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615`.

**NRMSE** describes error in the predicted mean. **CRPS** scores the predicted Gaussian distribution, accounting for both the mean and the width of the uncertainty interval. Both are normalized using the observed intensity range before the added mask. Lower is better for both. We also inspect structural similarity (SSIM) where a complete 7×7 reference window is available, empirical interval coverage and structure measurements on held-out pixels. Under our Gaussian model, a nominal 90% interval is the predicted mean plus or minus 1.645 predicted standard deviations. The calibration error averages absolute coverage deviations at nominal levels of 50%, 80%, 90% and 95% within cases.

Repeated masks on one image are correlated. The 19 STEM tiles come from two acquisition frames, and the tile-to-frame assignment is unavailable. Related tiles can therefore appear in different roles in a rotation. We grouped suspected related AFM/PFM images and KPFM pairs conservatively, and further relationships may remain. KPFM can have only one calibration group per rotation. Many alternatives were compared on the same images, and some classical configurations were fixed on the first rotation's training images before the other rotations were examined. The full results are development estimates. In paired sensitivity checks we removed one operational source group at a time and recomputed the average difference using fixed predictions. These checks show how much results depend on any one group. Generalization to independent acquisitions remains open.

## Classical reconstruction

The table gives results from the full local evaluation where available. Constant uncertainty uses one relative standard deviation per channel and rotation. Distance calibration also uses the mask type and the distance to the closest observation. Statistical specialists evaluated on fewer cases are described separately below.

| Method | Reconstruction | Full NRMSE | Full CRPS and calibration |
| --- | --- | ---: | --- |
| Axis interpolation | Averages linear interpolation along supported rows and columns. Uses a median where neither axis has support and for scan cutoff. | 0.066813 | 0.040400 distance |
| Column interpolation | Uses linear interpolation down each column, extending the nearest measured value at either end. Uses the visible median in an entirely missing column. | 0.081666 | 0.050209 constant |
| Visible median | Uses a single median of the observed values throughout the gap. | 0.133443 | 0.077906 constant |
| Harmonic interpolation | Solves a discrete Laplace equation inside the gap with observed values fixed. Produces a smooth continuation from the boundary. Strong across mask types, especially as a low-cost starting point. | 0.060021 | 0.035791 distance |
| Biharmonic interpolation | Penalizes curvature to continue slopes smoothly near the boundary. The tested implementation switches to the axis baseline beyond eight pixels from a measurement. The switch can leave a seam. | 0.064528 | 0.042003 constant |
| Total variation | Fills the gap by penalizing absolute image gradients while preserving measurements. It can preserve sharp edges, but the tested isotropic solver often reached its iteration limit and offered little aggregate gain. | 0.066029 | 0.041488 constant |
| Masked Non-Local Means | Estimates each missing value from weighted matches to similar visible neighborhoods in the same image. It uses the axis baseline where it finds no match, which often means a median fill after a scan cutoff. | 0.064021 | 0.041456 constant |
| PatchMatch | Searches for similar patches using their available pixels and combines votes from donor patches. A smoothing control explained about 82% of its gain over axis interpolation on the 720 standard cases. | 0.062294 | 0.039975 constant |
| Anisotropic Gaussian Markov random field (GMRF) | Models local pixel dependencies with distinct horizontal and vertical coupling. It adds a useful directional prediction to the ensembles. This mean was also compared with isotropic and native-variance versions. | 0.063281 | 0.041407 constant |
| Stationary wavelets | Starts from harmonic interpolation, then shrinks multiscale wavelet coefficients while repeatedly restoring the observations. Lowers harmonic NRMSE by 1.28% overall. | 0.059252 | 0.035382 distance |

PatchMatch was compared with smoothing the axis fill without patch search (0.062635 NRMSE over all cases) and with applying smoothing only where valid patch votes were available (0.067027 on 720 standard cases). Starting the same wavelet refinement from axis interpolation gave 0.064099 on all cases, compared with 0.059252 from the harmonic start.

**STEM Fourier model.** The model finds candidate lattice frequencies with a Fourier transform and fits their amplitudes and phases on visible pixels. It extends the periodic component with distance damping and estimates the remaining low-frequency signal by smoothing. If the peak checks reject the lattice, it uses multiscale Gaussian smoothing. It accepted the lattice on 339 of 570 STEM cases. Its NRMSE was 0.088119, compared with 0.091740 for multiscale Gaussian smoothing, 0.089245 for harmonic interpolation and 0.106601 for axis interpolation on the same STEM cases. In the first rotation the nine accepted fits all lost to the smoothing control. In the next rotation 84 of 90 accepted fits beat it. Repeating patterns can give useful support for an interior hole. Long extrapolation is sensitive to phase, drift and defects.

**Compressed sensing.** We fitted a sparse set of global discrete cosine transform coefficients to the visible measurements, starting from the axis fill. On 720 standard cases it reached 0.072590 NRMSE, compared with 0.071539 for axis interpolation. Across all 570 STEM cases, it reached 0.102577, compared with 0.106601 for axis interpolation and 0.088437 for wavelets. A global frequency basis offered weak support for the tested scan-line patterns.

**Local Gaussian process (GP).** This approach fits a Matérn covariance with separate horizontal and vertical length scales from observed measurements and predicts each missing block conditional on a local neighborhood. Its native uncertainty can describe the latent surface or include the noise of a new measurement. On 720 standard cases the standalone GP reached 0.06090 NRMSE, compared with 0.05957 for harmonic and 0.05583 for Regionprobe on the same cases. A different exploratory GP–Kalman fusion used precision weighting and a disagreement term to combine the spatial GP with scan-direction estimates. Its v3.1 variant used a rotated covariance for STEM and up to six within-image hides to scale uncertainty, with an additional local activity factor outside STEM. Some fusion settings were selected with earlier challenge feedback, so we treat the 38-case local check as a diagnostic. In that check the fusion scored 0.08057 NRMSE on lakes and 0.16018 on cutoffs, compared with 0.07277 and 0.14847 for Regionprobe on the same cases.

### Scan-direction specialists

A forward Kalman filter propagates a state along the scan and updates it with available measurements. On the 30-case integration check it reached 0.132330 NRMSE against 0.048625 for harmonic interpolation. The Rauch–Tung–Striebel (RTS) smoother adds a backward pass to use rows on both sides of an internal gap. That extra evidence is available for missing scan lines. Autoregression (AR) predicts a new row from earlier rows. Damped continuation extends the recent trend with decreasing strength, while dynamic mode decomposition (DMD) extrapolates fitted spatial modes along the scan. The AR and damped-continuation parameters were selected on the training groups of each rotation.

| Specialist | Local comparison | Standalone NRMSE | Relevant comparison on those cases |
| --- | --- | ---: | --- |
| AR | 610 scan cutoffs, five rotations | 0.119243 | Regionprobe 0.117101, Regionprobe with AR 0.114927 |
| Damped continuation | 610 scan cutoffs, five rotations | 0.123932 | Regionprobe with damped continuation 0.116015 |
| RTS | 610 scan-line cases, five rotations | 0.046074 | Regionprobe 0.041995, Regionprobe with RTS 0.041857 |
| DMD | 120 standard scan cutoffs | 0.147136 | Harmonic 0.129732. Adding DMD gave inconsistent results across regional ensembles. |

AR's largest contribution was on AFM height cutoffs, where the Regionprobe blend improved from 0.094588 to 0.084518. Its STEM cutoff NRMSE rose from 0.144023 to 0.144704. RTS provided a much smaller improvement on missing rows and can encounter singular covariance for vertically constant input. The combined AR and RTS experiment used AR only at cutoff and RTS only for missing scan lines. Over all 3,660 cases, it lowered Regionprobe NRMSE to 0.055118. Excluding STEM, the reduction was from 0.048429 to 0.047919.

## Neural reconstruction

We prepared four external sources for microscopy pretraining. The scanning probe microscopy sources were MoS₂ and BaSnO₃. The STEM sources were simulated graphene and Warwick experimental crops. Artificial masks provided reconstruction targets during pretraining. Each architecture uses separate networks for scanning probe microscopy and STEM. The models were fine-tuned separately for each benchmark rotation using only that rotation's training images. The training loss used only the additional masked measurements with known targets. The original gaps remained unlabeled.

| Method | Architecture and inputs | Selected fine-tuning steps | Full NRMSE | Full CRPS with distance calibration |
| --- | --- | ---: | ---: | ---: |
| LaMa | A Big-LaMa generator with fast Fourier convolutions to share context over large distances. Starts from Places2 photo weights and then receives microscopy pretraining. The normalized grayscale measurement is supplied in three channels alongside the mask. The output channels are averaged. | 4,000 | 0.05597 | 0.03326 |
| Residual U-Net | An ImageNet-initialized ResNet-34 encoder and a decoder that predicts a correction to axis interpolation. Input consists of the axis fill, the mask and log distance to the nearest observation. | 1,000 | 0.05785 | 0.03441 |
| Conditional diffusion | A small U-Net learns to reverse noising conditioned on the visible image and mask. It pretrains from scratch on microscopy. The main run averages eight samples produced with 50 DDIM steps per sample. | 5,000 | 0.05937 | 0.03566 |

LaMa had the lowest NRMSE among the individual models in the full comparison. With 1,000 fine-tuning steps it reached 0.05613 NRMSE, close to the 4,000-step result. The Residual U-Net reached 0.05809 and 0.05806 at 4,000 and 10,000 steps. The first-rotation pretraining control held the U-Net's 4,000 fine-tuning steps and ImageNet initialization fixed. Adding microscopy pretraining lowered standard-case NRMSE from 0.06430 to 0.05828 and CRPS from 0.03829 to 0.03515. That control covers 720 cases in one rotation. A matched control without microscopy pretraining was unavailable for LaMa and diffusion.

For diffusion, calibrating its own sample standard deviation gave the same mean and a CRPS of 0.03427, with 94.08% coverage for the nominal 90% interval. Distance calibration yielded 88.53% coverage. In the reported GPU runs, the mean inference time was about 0.015 seconds per case for Residual U-Net, 0.037 for LaMa and 1.551 for diffusion. These are individual-model timings from the development runs.

## Parallel ensembles

A parallel ensemble combines candidates that each see the same visible measurements. The candidate weights are nonnegative and sum to one. The final estimate at each pixel therefore stays between the corresponding candidate estimates.

### DLBlend

The four direct members are LaMa, Residual U-Net, conditional diffusion and Strongweight. Strongweight combines harmonic and biharmonic interpolation and Non-Local Means, with the Fourier specialist added on STEM. The full blend thus includes six individual methods per image, or seven on STEM. LaMa receives the largest share for lakes and cutoffs in the averaged weights. Strongweight and diffusion together receive a larger share for dropped pixels and line gaps.

Each validation rotation uses its own weight vector per mask type. We fit the weights on that rotation's calibration images to minimize cell-averaged NRMSE, with a ridge penalty of 0.02 pulling the mask-specific vector toward the vector fitted across all masks. The distance-based uncertainty fit then uses residuals from the same calibration images. The comparison tested a global vector, mask-specific vectors and vectors varying by mask and gap depth. The selected mask-specific vectors are constant across each image. The reported full result combines held-out predictions from the five rotation-specific blends. The reported SSIM was 0.7103 and nominal 90% coverage was 88.52%. The NRMSE was lower than Regionprobe's in each rotation. Selecting fine-tuning lengths and blending variants on the same validation collection can favor the reported configuration.

The export for the original challenge masks uses a different fit. It averages each neural model's five rotation outputs, averages the five sets of mask-specific weights, and computes Strongweight directly on the original input. The export's standard deviation comes from a distance calibrator fitted to pooled validation residuals. Each residual in that pool uses the corresponding rotation's weights. The full benchmark score applies to the rotation-specific reconstructions and calibration described above. A separate local score for the exact averaged export is unavailable.

### Strongweight, Regionweight and Regionprobe

Strongweight tests its candidates on two additional artificial gaps cut from the same image's visible pixels. It fits a single convex mixture from their joint prediction errors, including the correlations between candidates. In the full comparison with constant uncertainty, uniform weights reached 0.058987 NRMSE and picking the best candidate on the probes reached 0.057093. The fitted blend reached 0.056302. The same-image checks explain much of the gain relative to harmonic interpolation, with additional gain from taking a weighted average.

Regionweight and Regionprobe use five candidates per image. They share harmonic interpolation, Non-Local Means, wavelets and anisotropic GMRF. The fifth is PatchMatch on scanning probe images and Fourier on STEM. When scoring their inner probes, we group missing pixels into three overlapping bands by distance to observations, or by rows beyond the last visible scan row for cutoff. The centers are at 1, 4 and 12 pixels for ordinary gaps and 4, 16 and 48 rows for cutoff. We fit one set of weights for each band using the probe errors, penalize departures from the whole-image weights, and blend bands smoothly across the gap. A band with insufficient probe support uses the whole-image weights. In particular, deep bands can be poorly represented even when the image contains many visible pixels.

Regionweight uses two probes and Regionprobe uses four. On the full benchmark, Regionweight's depth bands improve NRMSE from 0.055868 for the same candidates with a single image weight vector to 0.055662. Regionprobe lowers that to 0.055503. This further improvement is 0.29% and stays in the same direction when omitting any one operational source group, including in the comparison without STEM. Changing the candidate list accounts for about two-thirds of Regionweight's overall NRMSE improvement over Strongweight in the ablation that first changes candidates and then adds depth bands. On the original inputs, Regionprobe applies its fixed rule to choose weights from the current image. Its standard export uses distance calibration pooled across the five calibration folds. The full benchmark uses rotation-specific calibration. In the local uncached CPU runs on the 122 original inputs, Regionweight averaged 1.46 seconds per image and Regionprobe 2.25 seconds.

### Ensemble controls and variants

All rows below use 3,660 local cases unless a smaller comparison is named. We give the calibration alongside each CRPS so its contribution is visible.

| Control or variant | Rule and result | NRMSE | CRPS and calibration |
| --- | --- | ---: | --- |
| Equal harmonic and NLM | The simple 50:50 blend slightly beat harmonic on NRMSE and had a higher CRPS under the same constant calibration scheme. A harmonic and PatchMatch half blend scored 0.060626 NRMSE. | 0.059842 | 0.038406 constant |
| Lookup | Selects one method per channel and mask category using training results. Its gain over channel-only routing was small and changed sign across rotations. | 0.060350 | 0.038550 constant |
| Image selector | Uses visible image and mask features to predict each candidate's error and choose one candidate for the entire image. It narrowly beat Lookup overall, with most of that gap attributable to STEM. | 0.060022 | 0.038364 constant |
| Fixedweight | Learns weights from training images and shares them across cases in a channel and mask category, shrinking estimates toward broader groups when appropriate. | 0.057541 | 0.034431 distance |
| Finalmix | Extends the fixed blend with wavelets and GMRF. A cheaper variant capped the active members at four, reached 0.057128 NRMSE and saved 25.85% of measured inference time. | 0.057076 | 0.034197 distance |
| Pixel weighting network | Learns a separate blend at each pixel from the image, mask and candidate estimates. The spatial convolution used local neighborhoods and improved over averaging its weights across each image. Fixedweight retained the lower full NRMSE. | 0.058245 | 0.037034 constant |
| Nearweight | Gives more importance to inner probe pixels close to the actual gap. The improvement over Strongweight was small. | 0.056288 | 0.033615 distance |
| Nearprobe | Four random probes helped relative to Strongweight. With a probe positioned in a ring near the hole and random padding as needed, NRMSE rose to 0.056210. | 0.056157 | 0.033533 distance |
| GMRF pair | Adds a training-fitted share of anisotropic GMRF to Strongweight, outside STEM and cutoff. Its result improves on the 0.056193 NRMSE of a fixed 50:50 addition. | 0.056017 | 0.033475 distance |
| Holeweight | Estimates weights by groups of holes as well as by depth. The full NRMSE improved by less than two millionths over Regionprobe, with no stable improvement outside STEM. | 0.055501 | 0.033160 distance |

On the 570 STEM cases, equal weights for Fourier and Non-Local Means reached 0.090744 NRMSE. The self-weighted version used synthetic probes on each image and reached 0.087536, close to Fourier alone at 0.088119. On the 720 standard cases across all channels, self-weighting axis interpolation and Non-Local Means improved NRMSE from 0.067928 for the equal mixture to 0.067294. Both variants had difficulty at cutoffs when the two candidates shared the same fallback.

### Full results with distance calibration

| Method | NRMSE | CRPS |
| --- | ---: | ---: |
| DLBlend, rotation-specific evaluation | 0.05368 | 0.03217 |
| Regionprobe with AR at cutoff and RTS on scan lines | 0.055118 | 0.032956 |
| Regionprobe with AR at cutoff | 0.055141 | 0.032963 |
| Regionprobe | 0.055503 | 0.033162 |
| Regionweight | 0.055662 | 0.033260 |
| LaMa | 0.05597 | 0.03326 |
| Strongweight | 0.056302 | 0.033620 |
| Harmonic interpolation | 0.060021 | 0.035791 |
| Axis interpolation | 0.066813 | 0.040400 |

Relative to Regionprobe, the rotation-specific DLBlend result represents a 3.3% reduction in NRMSE and a 3.0% reduction in CRPS. The AR and RTS results describe extensions evaluated separately from the fixed Regionprobe design.

## Sequential reconstruction experiments

A sequential method takes an initial estimate and refines it. The two successful refinements in our full comparison used a simple start as a strong constraint. A Residual U-Net trained to correct the axis fill reduced its NRMSE from 0.06681 to 0.05785. Stationary wavelets lowered the harmonic start from 0.060021 to 0.059252. Long gaps and cutoff remained difficult for both.

| Sequence | Cases | NRMSE | Matched comparison |
| --- | --- | ---: | --- |
| PatchMatch, with harmonic fill where patch support is weak | 3,660 | 0.06025 | Harmonic alone 0.06002 |
| Non-Local Means, with harmonic fill where patch support is weak | 3,660 | 0.06078 | Equal NLM and harmonic blend 0.05984 |
| Finalmix followed by another wavelet stage | 3,660 | 0.05761 | Finalmix alone 0.05708 |
| AR followed by spatial smoothing | 120 standard cutoffs | 0.14124 | Equal AR and harmonic blend 0.13337 |
| RTS with harmonic correction of its measurement residuals | 120 standard scan-line cases | 0.04290 | Equal RTS and harmonic blend 0.04157 |
| Lattice trend with harmonic correction of its measurement residuals | 570 STEM cases | 0.08991 | Equal lattice trend and harmonic blend 0.08698 |
| Gaussian-smoothed trend with harmonic correction | 570 STEM cases | 0.09421 | Equal Gaussian-smoothed trend and harmonic blend 0.08972 |
| Lattice trend with GP on residuals | Six STEM cases from one tile | 0.07059 | Fourier alone 0.07067, harmonic alone 0.06216 |
| Fourier start followed by conditional diffusion | 95 STEM lakes | 0.08218 | Fourier alone 0.07999 |
| Fourier start followed by conditional diffusion | 95 STEM cutoffs | 0.16422 | Fourier alone 0.16204 |

For the Fourier-to-diffusion test, we perturbed the Fourier fill using the diffusion noise schedule and then applied ten denoising steps to four samples. The model was still conditioned on the original visible measurements. With the same sampling budget, diffusion started from harmonic, axis interpolation or noise. The harmonic start gave a better cutoff result than the Fourier start, at 0.14641 NRMSE, while harmonic directly achieved 0.14442. On lakes, the Fourier start was the strongest of the denoising starts, but the original Fourier fill still had lower pixel and signed difference errors. For cutoff, the relative strength of the four-pixel differences grew from 0.24 to 0.41 after the Fourier start was refined, while their signed error rose from 0.996 to 1.038. The added contrast poorly matched the locations and signs of the measured variation.

A 38-case STEM pilot tested LaMa as a diffusion start and Fourier as a substitute for the Residual U-Net's normal input fill. Diffusion improved LaMa's NRMSE in only two cases. The U-Net substitution had no consistent gain across masks. A separate 190-case experiment estimated a Fourier lattice component on visible pixels, asked LaMa to fill the residual image, and then added the lattice back. On cutoff and lakes its scores were close to standalone LaMa, with improvements in some signed structure diagnostics and no consistent NRMSE advantage.

## Uncertainty and structure

Distance calibration estimates relative error from separate calibration images by channel, mask type and distance bin, then scales that estimate by the input's visible range. The bins have edges at 2, 4, 8, 16 and 32 pixels. If a bin lacks enough distinct source groups, estimation falls back to the mask-level and then channel-level value. This supplies a standard deviation even for deterministic models. For unchanged reconstructions from axis interpolation, harmonic and Strongweight, the mask category accounted for 85% to 91% of the full CRPS gain between channel-only and distance calibration.

**Image-specific correction.** We reused the inner probes to estimate the reconstruction difficulty of each image. The factor compares the blend's normalized probe error with a typical error estimated on calibration images for that channel and mask category. We clip that ratio to the range 0.5–2 and raise it to a power chosen inside each calibration split. Multiplying the distance-based standard deviations by this factor leaves all means intact. It changes the interval widths across images. A single factor within an image preserves the ordering of its pixel uncertainties.

| Reconstruction | Fixed NRMSE | Distance CRPS | With image factor | Coverage of nominal 90% interval |
| --- | ---: | ---: | ---: | --- |
| Strongweight | 0.056302 | 0.033620 | 0.032160 | 88.53% → 92.51% |
| Regionweight | 0.055662 | 0.033260 | 0.031804 | 88.54% → 92.52% |
| Regionprobe | 0.055503 | 0.033162 | 0.031678 | 88.55% → 92.54% |

For Regionprobe this lowered CRPS by 4.48% and the mean calibration error from 0.1589 to 0.1219. CRPS also improved without STEM, from 0.028382 to 0.027182. The fraction of cases with at most 80% empirical coverage fell from 20.93% to 8.85%, while the fraction with at least 99% coverage fell from 33.01% to 22.27%. Randomly reassigning image factors gave 0.032886 CRPS, a much smaller improvement. A regional factor reached 0.031679. After applying the image factor, the mean empirical coverage rose above the 90% target. This experiment measured the classical ensembles listed above. DLBlend was evaluated with the standard distance calibrator.

Other calibrator experiments clarify the limitations. Adding the pixelwise disagreement of Strongweight's active members reduced CRPS from 0.033620 to 0.033572. The gain came from two rotations. Narrowing all standard deviations by a fixed factor of 0.75 lowered CRPS to 0.033041, while 90% coverage dropped to 82.74% and calibration error increased to 0.1711. Finer distance bins or a power-law extension beyond 32 pixels left coverage deep into cutoffs close to 84.5%. On the 720 standard cases of the isotropic GMRF, a single scale for its native variance gave 0.05929 CRPS and 98.1% coverage. Distance calibration of the same mean gave 0.04179 CRPS and 85.3% coverage. A better CRPS in one experiment can coexist with poor coverage at particular depths or structures.

### Diagnostics on measured structure

For AFM height and topography, we examined RMS height variation on the held-out measurements. For PFM amplitude, we inspected profiles around identifiable local minima. In the full comparison of Strongweight to harmonic interpolation, at least one structure measurement was available on 2,421 cases. Among 2,037 cases with an NRMSE improvement, 34 showed a worse structure measure, all at scan cutoff. Each of the 34 underestimated measured RMS height variation by at least five additional percentage points relative to the harmonic result. At 4,343 stable PFM amplitude minima across 130 cases, Strongweight's 90% intervals covered 63.39% under distance calibration, compared with 81.70% over all the withheld pixels of those cases.

For STEM, we compared signed intensity differences between pairs of withheld pixels at separations of 1, 4 and 16 pixels. On complete horizontal 32-pixel blocks we also checked signed frequency coefficients in the 8–32 pixel band. The signs make these measurements sensitive to the location and orientation of the variation. In a separate set of 38 controls, a synthetic texture matched the strength of the one-pixel differences but had a four-pixel signed error of 2.571, where zero is exact and a flat fill scores one. A shifted pattern also preserved one-pixel strength while increasing signed errors. The evidence supports statements about local variation and frequency content. The common full benchmark lacked the reference support for reliable atom-column localization, and the targeted peak checks covered only a subset of STEM cases.

| Targeted STEM comparison | Cases | Regionprobe NRMSE | LaMa NRMSE | Regionprobe with LaMa NRMSE |
| --- | ---: | ---: | ---: | ---: |
| Lakes | 95 | 0.07587 | 0.07185 | 0.07178 |
| Cutoffs | 95 | 0.14402 | 0.13462 | 0.13513 |

Adding LaMa as a sixth member of Regionprobe improved both NRMSE and signed four-pixel difference error on 86 of 95 lakes and 57 of 95 cutoffs compared with the same five-member ensemble. A separate pilot added all three nets to Regionprobe and Regionweight, individually and together, on 38 cases. It compared mixing by pixel error and by signed differences, as well as splitting those two mixes into low-frequency and detail components. Adding LaMa alone explained most of the NRMSE improvement of the larger panel. Weighting explicitly for structure produced mixed results across gaps and scales. Both studies reuse the same 19 tiles and address two mask types on STEM. The full DLBlend comparison uses different members and weights.

## Scope of the results

These experiments measure recovery of deliberately hidden observations, including scan rows with known reference values. The actual gaps lack local ground truth. The distribution of missing shapes, visible support and signal range can change when reconstructing those gaps. The results characterize error and uncertainty for the benchmark images and the stated masks. Claims about new microscopes, specimens and acquisition sessions require independent data at those levels.
