"""Dry-run tests for compare_only experiments and the optional spearman column (fake harness, simulated data).

Run: python test_compare_only.py   (or pytest)
"""
import csv
import json
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import adaptive_queue as AQ  # noqa: E402

EXPS = {"experiments": [
    {"id": "A1", "priority": 1, "title": "adopted normally (fake: crps_cal helps)", "primary": "calib_error",
     "variants": [{"name": "lam0.5", "overlay": {"selfcal": {"objective": "crps_cal", "lambda": 0.5}}}]},
    {"id": "K1", "priority": 2, "title": "compare only", "primary": "calib_error", "compare_only": True,
     "report": ["cov90_dev", "crps", "spearman"],
     "variants": [{"name": "hetero", "overlay": {"selfcal": {"sigma_model": "hetero", "features": ["loo"]}}}]},
    {"id": "K2", "priority": 3, "title": "compare only with base_overlay", "primary": "nrmse", "compare_only": True,
     "base_overlay": {"kalman": {"reversion": "column_shrunk"}},
     "eval": {"mask_kinds": ["cutoff"]},
     "variants": [{"name": "same", "overlay": {}}]},
]}


def _setup(tmp):
    tmp = Path(tmp)
    (tmp / "experiments.json").write_text(json.dumps(EXPS))
    rows = ["image_id,dataset"] + [f"{d}_{i:03d},{d}" for d, n in
                                   [("afm_height", 8), ("pfm_amplitude", 8), ("topography", 8), ("kpfm", 6), ("stem", 6)]
                                   for i in range(n)]
    (tmp / "images.csv").write_text("\n".join(rows) + "\n")
    (tmp / "base.json").write_text(json.dumps({"selfcal": {"objective": "coverage"}}))
    settings = {"harness_cmd": f"{sys.executable} {HERE / 'fake_harness.py'} --config {{config}} --images {{images}} --out {{out}}",
                "image_index": "images.csv", "base_configs": {"default": "base.json"}, "experiments": "experiments.json",
                "workdir": "runs", "seed": 2026, "bootstrap": 300, "alpha": 0.05, "max_rounds": 1}
    (tmp / "settings.json").write_text(json.dumps(settings))
    return tmp / "settings.json"


def test_compare_only_records_and_keeps_state():
    with tempfile.TemporaryDirectory() as tmp:
        s = _setup(tmp)
        r = AQ.Runner(s)
        r.cmd_init()
        r.cmd_run()
        st = json.loads(r.state_path.read_text())
        dec = {d["id"]: d for d in st["decisions"]}
        assert dec["A1"]["decision"] == "ADOPT", dec["A1"]["decision"]
        assert dec["K1"]["decision"] == "COMPARED" and dec["K2"]["decision"] == "COMPARED"
        # baseline untouched by the compare-only experiments: only A1's overlay is adopted
        assert st["global"] == {"selfcal": {"objective": "crps_cal", "lambda": 0.5}}, st["global"]
        assert st["gated"] == {} and st["adopted_ids"] == ["A1"]
        # full statistics stored, per dataset included, spearman measured
        assert "per_dataset" in dec["K1"] and "full" in dec["K1"] and not dec["K1"]["all"]["spearman"].get("missing")
        # fake hetero only raises sigma to a power (sigma ~ h^rho): a monotone map leaves the per-row Spearman
        # ranking exactly unchanged while the Pearson-based unc_err_corr moves (the premise of claim 2)
        assert abs(dec["K1"]["all"]["spearman"]["delta"]) < 1e-12
        assert dec["K1"]["all"]["unc_err_corr"]["delta"] > 0
        # base_overlay is the baseline: the empty variant equals it exactly
        assert abs(dec["K2"]["primary"]["delta"]) < 1e-12
        assert dec["K2"]["base_overlay"] == {"kalman": {"reversion": "column_shrunk"}}
        log = (r.work / "DECISIONS.md").read_text()
        assert log.count("**COMPARED**") == 2 and (r.work / "COMPARE_K1.md").exists()
        # rerun: compare-only experiments count as done
        n = len(st["decisions"])
        AQ.Runner(s).cmd_run()
        assert len(json.loads(r.state_path.read_text())["decisions"]) == n


def test_old_csv_without_spearman_loads():
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        (tmp / "ids.txt").write_text("afm_height_000\nafm_height_001\nkpfm_000\n")
        (tmp / "cfg.json").write_text("{}")
        subprocess.run([sys.executable, str(HERE / "fake_harness.py"), "--config", str(tmp / "cfg.json"),
                        "--images", str(tmp / "ids.txt"), "--out", str(tmp / "new.csv")], check=True)
        rows = list(csv.DictReader(open(tmp / "new.csv")))
        with open(tmp / "old.csv", "w", newline="") as f:
            w = csv.DictWriter(f, [k for k in rows[0] if k != "spearman"])
            w.writeheader()
            w.writerows([{k: v for k, v in r.items() if k != "spearman"} for r in rows])
        lv = [0.5, 0.8, 0.9, 0.95]
        old, new = AQ.Table.from_csv(tmp / "old.csv", lv), AQ.Table.from_csv(tmp / "new.csv", lv)
        st = AQ.paired_bootstrap(old, new, lv, 200, 0)
        assert st["spearman"].get("missing") and "ci" not in st["spearman"]
        assert abs(st["crps"]["delta"]) < 1e-12              # other metrics unaffected
        st2 = AQ.paired_bootstrap(new, new, lv, 200, 0)
        assert not st2["spearman"].get("missing") and abs(st2["spearman"]["delta"]) < 1e-12


if __name__ == "__main__":
    for name, fn in list(globals().items()):
        if name.startswith("test_"):
            fn()
            print("ok ", name)
    print("all compare_only tests passed")
