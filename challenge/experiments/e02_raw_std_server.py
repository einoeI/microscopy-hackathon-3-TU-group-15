"""E2: server score of the raw GP std (gp_v1 std divided by its per-kind scale)."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import harness as H
import common as C

out = {}
for ds in C.DATASETS:
    cal = json.load(open(f"{C.DEFAULT_OUT_DIR}/gp/gp_v1/calibration_{ds}.json"))["alphas"]
    preds = C.load_predictions(f"{C.DEFAULT_OUT_DIR}/gp/gp_v1/predictions_{ds}.npz")
    kind = {s.id: s.kind for s in H.samples(ds)}
    for sid, p in preds.items():
        p["std"] = p["std"] / cal[kind[sid]]
    out[ds] = H.server(preds, ds, "gp", "e02_raw_std")["overall"]
json.dump(out, open(os.path.join(H.LOG_DIR, "e02_raw_std_server.json"), "w"), indent=1)
