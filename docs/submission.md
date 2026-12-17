# dlblend: method summary (draft)

TU Group 15 · Authors: [NAME], [NAME], [NAME]

All numbers are from our local offline benchmark: 3,660 synthetic test cases, five rotations, `distance` calibration. They are not server results.

## Method

dlblend averages four reconstructions pixel by pixel. The measured pixels are kept unchanged.

- **LaMa:** an inpainting generator with Fourier convolutions. It starts from big-lama weights trained on photos (Places2).
- **Residual U-Net:** an ImageNet-pretrained ResNet-34 encoder. It learns a correction to a simple interpolation along the scan axes.
- **Conditional diffusion model:** a small network trained from scratch. It draws eight samples per image, and we use their mean.
- **strongweight:** a training-free mix of harmonic and biharmonic interpolation and non-local means, plus Fourier on STEM. It picks its weights per image by hiding extra measured pixels.

We then pretrained all three networks on external data without any challenge images: MoS2 and BaSnO3 scans from Zenodo, simulated graphene, and Warwick STEM images. Finally, we fine-tuned them on the challenge training images.

The blend has one set of weights per mask type. Each weight set is fitted on calibration images only, separately for every rotation. The table shows the mean weights over five rotations (LaMa / U-Net / diffusion / strongweight):

| Mask | Weights | Local NRMSE |
| --- | --- | ---: |
| scan_lines | 0.14 / 0.14 / 0.22 / 0.50 | 0.0422 |
| random_lines | 0.15 / 0.07 / 0.29 / 0.50 | 0.0363 |
| lakes | 0.74 / 0.06 / 0.09 / 0.11 | 0.0620 |
| blobs | 0.32 / 0.08 / 0.27 / 0.33 | 0.0413 |
| dropped_pixels | 0.02 / 0.06 / 0.31 / 0.61 | 0.0291 |
| cutoff | 0.62 / 0.07 / 0.09 / 0.22 | 0.1112 |

Overall, the local NRMSE is 0.0537 and the CRPS 0.0322. The axis-interpolation reference reaches 0.0668 and 0.0404.

## Why it may be physically reasonable

Thin gaps such as lines and single pixels have measured values close by. It seems reasonable that these neighbours carry most of the information, and the fitted weights give strongweight half or more of the weight there. Large gaps such as lakes and cutoff are far from any measurement. There, the blend relies mostly on LaMa, whose Fourier convolutions combine information from the whole image. The networks compute normalization and prefill only from visible pixels. Locally, the blend is more accurate than its best single member (LaMa, NRMSE 0.0560). This suggests that the members fail in different places. These are plausible reasons, not proofs.

## Where it fails

Cutoff is clearly the hardest mask (local NRMSE 0.1112), followed by lakes (0.0620). Both leave large regions without nearby measurements. STEM results are exploratory only, because our 19 STEM tiles come from just two frames, and we do not know which tile belongs to which frame.

## Uncertainty check

The standard deviation comes from a calibration that depends on the channel, the mask type and the distance to the nearest measured pixel. We fitted it on calibration images. Locally, the 90 % intervals cover 88.5 % of the true values, slightly below the target. Coverage is not even across images. For `pfm_amplitude_0001` with lakes, the 90 % interval covers only 41 %.

## Limitations

- We compared the training steps and the weight variants on the same validation cases that we report, so the numbers may be optimistic.
- The submitted package averages the weights and network predictions over the five rotations. We have no separate local measurement for this averaged package.
- The pretraining depends on photo weights (Places2 for LaMa, ImageNet for the U-Net) and on the external data listed above.
