"""E4: row-median prior on top of the GP (levelled datasets)."""
import json, os
import harness as H, common as C
from rowmedian import RowMedian

DS = ["afm_height", "pfm_amplitude", "topography", "kpfm"]
gp = H.GP()
base = H.run("gp", gp, DS, n_draws=2)
new = H.run("gp_rowmed", RowMedian(gp), DS, n_draws=2)
out = {}
lines = []
for ds in DS + ["ALL"]:
    a = H.concat(base, None if ds == "ALL" else [ds])
    b = H.concat(new, None if ds == "ALL" else [ds])
    a, b = H.calibrate(a, "kind_loo"), H.calibrate(b, "kind_loo")
    res, pk = H.compare(a, b)
    out[ds] = {"overall": res, "per_kind": pk}
    lines += [f"\n#### {ds}\n", H.fmt_compare(res, "gp", "gp+rowmed"),
              "\nper kind Δnrmse: " + ", ".join(f"{k} {v['nrmse']:+.4f}" for k, v in pk.items())]
txt = "\n".join(lines)
print(txt)
json.dump(out, open(os.path.join(H.LOG_DIR, "e04_rowmedian.json"), "w"), indent=1)
open(os.path.join(H.LOG_DIR, "e04_rowmedian.md"), "w").write(txt)
