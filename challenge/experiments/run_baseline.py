"""Cache the GP baseline (gp_v1 settings) on 2 hide draws of every dataset."""
import harness as H, common as C
H.run("gp", H.GP(), C.DATASETS, n_draws=2)
