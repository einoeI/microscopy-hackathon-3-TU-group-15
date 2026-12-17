
### afm_height

| mask kind | chosen | dev CRPS chosen / gp | nested-LOO ΔCRPS vs gp | lockbox ΔNRMSE / ΔCRPS vs gp (n) |
|---|---|---|---|---|
| scan_lines | gp_rowmed | 0.0011 / 0.0014 | -0.0003 | -0.0002 / -0.0002 (1) |
| random_lines | biharmonic | 0.0077 / 0.0081 | -0.0001 | -0.0006 / -0.0002 (1) |
| lakes | fuse(gp,biharmonic) | 0.0151 / 0.0166 | +0.0006 | +0.0010 / -0.0003 (1) |
| blobs | fuse(gp,kalman) | 0.0028 / 0.0030 | -0.0001 | -0.0000 / -0.0000 (1) |
| dropped_pixels | fuse(gp,kalman) | 0.0006 / 0.0007 | -0.0000 | -0.0002 / -0.0001 (1) |
| cutoff | kalman | 0.0866 / 0.0978 | +0.0614 | +0.0215 / -0.0018 (1) |

LOCKBOX OVERALL: **router+selfcal** nrmse 0.0254 crps 0.0131 calerr 0.0693 cov90 0.887 · **gp+selfcal** nrmse 0.0219 crps 0.0135 calerr 0.0685 cov90 0.882 · **gp+kindcal (baseline)** nrmse 0.0219 crps 0.0135 calerr 0.0784 cov90 0.882

candidates: biharmonic, gp, gp_rowmed, kalman, utk_m01, fuse(gp,kalman), fuse(gp,utk_m01), fuse(kalman,utk_m01), fuse(gp,biharmonic)

### pfm_amplitude

| mask kind | chosen | dev CRPS chosen / gp | nested-LOO ΔCRPS vs gp | lockbox ΔNRMSE / ΔCRPS vs gp (n) |
|---|---|---|---|---|
| scan_lines | fuse(gp,biharmonic) | 0.0152 / 0.0156 | -0.0002 | -0.0006 / -0.0003 (1) |
| random_lines | fuse(gp,biharmonic) | 0.0306 / 0.0313 | -0.0007 | +0.0000 / -0.0002 (1) |
| lakes | fuse(gp,kalman) | 0.0371 / 0.0377 | -0.0006 | -0.0015 / -0.0008 (1) |
| blobs | fuse(gp,kalman) | 0.0182 / 0.0202 | -0.0010 | -0.0005 / -0.0010 (1) |
| dropped_pixels | biharmonic | 0.0103 / 0.0106 | -0.0002 | -0.0001 / -0.0004 (1) |
| cutoff | gp_rowmed | 0.0620 / 0.0632 | -0.0012 | +0.0005 / +0.0007 (1) |

LOCKBOX OVERALL: **router+selfcal** nrmse 0.0596 crps 0.0318 calerr 0.0561 cov90 0.859 · **gp+selfcal** nrmse 0.0600 crps 0.0321 calerr 0.0490 cov90 0.865 · **gp+kindcal (baseline)** nrmse 0.0600 crps 0.0323 calerr 0.0628 cov90 0.897

candidates: biharmonic, gp, gp_rowmed, kalman, utk_m01, fuse(gp,kalman), fuse(gp,utk_m01), fuse(kalman,utk_m01), fuse(gp,biharmonic)

### topography

| mask kind | chosen | dev CRPS chosen / gp | nested-LOO ΔCRPS vs gp | lockbox ΔNRMSE / ΔCRPS vs gp (n) |
|---|---|---|---|---|
| scan_lines | fuse(gp,biharmonic) | 0.0184 / 0.0187 | -0.0001 | -0.0002 / -0.0003 (2) |
| random_lines | fuse(gp,kalman) | 0.0058 / 0.0060 | -0.0002 | -0.0000 / -0.0001 (2) |
| lakes | gp | 0.0285 / 0.0285 | +0.0020 | +0.0000 / +0.0000 (2) |
| blobs | fuse(gp,kalman) | 0.0082 / 0.0082 | +0.0002 | +0.0003 / -0.0000 (2) |
| dropped_pixels | fuse(gp,kalman) | 0.0052 / 0.0053 | -0.0001 | -0.0002 / -0.0002 (2) |
| cutoff | gp_rowmed | 0.0731 / 0.0732 | +0.0001 | -0.0011 / -0.0012 (2) |

LOCKBOX OVERALL: **router+selfcal** nrmse 0.0478 crps 0.0251 calerr 0.0481 cov90 0.879 · **gp+selfcal** nrmse 0.0480 crps 0.0254 calerr 0.0512 cov90 0.878 · **gp+kindcal (baseline)** nrmse 0.0480 crps 0.0254 calerr 0.0494 cov90 0.886

candidates: biharmonic, gp, gp_rowmed, kalman, utk_m01, fuse(gp,kalman), fuse(gp,utk_m01), fuse(kalman,utk_m01), fuse(gp,biharmonic)

### kpfm

| mask kind | chosen | dev CRPS chosen / gp | nested-LOO ΔCRPS vs gp | lockbox ΔNRMSE / ΔCRPS vs gp (n) |
|---|---|---|---|---|
| scan_lines | biharmonic | 0.0194 / 0.0218 | -0.0024 | +0.0065 / +0.0024 (1) |
| random_lines | kalman | 0.0200 / 0.0215 | -0.0015 | -0.0004 / -0.0002 (1) |
| lakes | fuse(gp,kalman) | 0.0462 / 0.0467 | -0.0005 | -0.0026 / -0.0016 (1) |
| blobs | fuse(gp,kalman) | 0.0206 / 0.0215 | -0.0009 | -0.0021 / -0.0011 (1) |
| dropped_pixels | kalman | 0.0185 / 0.0219 | -0.0034 | – |
| cutoff | gp | 0.0706 / 0.0706 | +0.0000 | – |

LOCKBOX OVERALL: **router+selfcal** nrmse 0.0578 crps 0.0310 calerr 0.0373 cov90 0.903 · **gp+selfcal** nrmse 0.0575 crps 0.0312 calerr 0.0285 cov90 0.900 · **gp+kindcal (baseline)** nrmse 0.0575 crps 0.0312 calerr 0.0290 cov90 0.915

candidates: biharmonic, gp, gp_rowmed, kalman, utk_m01, fuse(gp,kalman), fuse(gp,utk_m01), fuse(kalman,utk_m01), fuse(gp,biharmonic)

### stem

| mask kind | chosen | dev CRPS chosen / gp | nested-LOO ΔCRPS vs gp | lockbox ΔNRMSE / ΔCRPS vs gp (n) |
|---|---|---|---|---|
| scan_lines | gp | 0.0365 / 0.0365 | +0.0000 | +0.0000 / +0.0000 (1) |
| random_lines | fuse(gp,kalman) | 0.0256 / 0.0258 | -0.0003 | +0.0001 / +0.0001 (1) |
| lakes | fuse(gp,kalman) | 0.0197 / 0.0204 | +0.0000 | -0.0001 / -0.0001 (1) |
| blobs | lattice | 0.0632 / 0.0662 | -0.0030 | -0.0034 / -0.0017 (1) |
| dropped_pixels | gp | 0.0583 / 0.0583 | +0.0140 | +0.0000 / +0.0000 (1) |
| cutoff | fuse(gp,biharmonic) | 0.0886 / 0.1390 | -0.0505 | +0.0015 / +0.0014 (1) |

LOCKBOX OVERALL: **router+selfcal** nrmse 0.0956 crps 0.0541 calerr 0.0094 cov90 0.895 · **gp+selfcal** nrmse 0.0959 crps 0.0542 calerr 0.0151 cov90 0.907 · **gp+kindcal (baseline)** nrmse 0.0959 crps 0.0542 calerr 0.0224 cov90 0.916

candidates: biharmonic, gp, kalman, lattice, utk_m01, fuse(gp,kalman), fuse(gp,utk_m01), fuse(kalman,utk_m01), fuse(gp,biharmonic)