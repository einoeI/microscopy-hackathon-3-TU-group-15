"""Combine the Full comparisons on identical case IDs, never fit from this table."""

import argparse
from pathlib import Path
from types import SimpleNamespace

from research.jan_pairs import (
    HISTORY,
    ID,
    MANIFEST,
    METRICS,
    index,
    logged,
    parent,
    read,
    summarize,
)
from research.jan_replay import TRIALS
from research.regionweight_stats import paired, stable_without_stem, wins
from trustfill import data
from trustfill.storage import checksum, save_json


def refs(root, cases):
    path = root.parent / "comparison"
    meta = read(path / "summary.json")
    keys = {c.case_id for c in cases}
    if meta["manifest"] != MANIFEST or sorted(keys) != sorted(meta["case_ids"]):
        raise ValueError("Historical reference table is not on v3")
    result = {"axes": {}, "harmonic": {}}
    for r in read(path / "cases.json"):
        if r["method"] in ("axes", "harmonic_distance"):
            method = "axes" if r["method"] == "axes" else "harmonic"
            if r["case_id"] in result[method] or r["status"] != "ok":
                raise ValueError("Missing or repeated reference")
            result[method][r["case_id"]] = r
    old = parent(root, "regionprobe", "full") / "regionprobe_report/case_scores.json"
    values = read(old)
    if set(values) != keys:
        raise ValueError("Unpaired regionprobe control set")
    for base in HISTORY:
        result[base] = {}
        for case_id in keys:
            v = values[case_id]
            for ref in ("axes", "harmonic"):
                if v[ref]["nrmse"] != result[ref][case_id]["nrmse"]:
                    raise ValueError(f"{case_id} different {ref} mean")
            result[base][case_id] = dict(
                result["axes"][case_id],
                method=base,
                calibration="distance",
                **v[base + "_distance"],
            )
    files = {
        f.name: checksum(f) for f in (path / "cases.json", path / "summary.json", old)
    }
    return result, files


def load_replay(root, base, kind, bank, sources):
    is_gp = kind.removesuffix("_nostem") in ("gp", "ar_rts_gp")
    name = f"{base}_{kind}"
    ref = read(root / "checks" / f"{name}-replay.json")
    folder = root / "replay" / ref["folder"]
    for field in ("run", "splits", "results"):
        if checksum(folder / f"{field}.json") != ref[field]:
            raise ValueError("Changed replay")
    spec = read(folder / "run.json")
    if spec["name"] != name or spec["manifest"] != MANIFEST:
        raise ValueError("Wrong replay source")
    sources[name] = ref
    seen = set()
    for r in read(folder / "results.json"):
        k, method = r["case_id"], r["method"]
        if (
            method not in {name, name + "_scale"}
            or r["status"] != "ok"
            or any(r[t] != bank["axes"][k][t] for t in ID if t != "seed")
            or k in bank.setdefault(method, {})
        ):
            raise ValueError(f"Incompatible replay {name} {k}")
        if (
            not is_gp
            and r["mask_kind"] not in TRIALS[kind]
            and r["nrmse"] != bank[base][k]["nrmse"]
        ):
            raise ValueError("Mean changed outside specialist mask")
        bank[method][k] = r
        seen.add(method)
    expected = {name, name + "_scale"} if is_gp else {name}
    if seen != expected:
        raise ValueError("Incomplete trial")


def pair_extra(bank, left, right, summary):
    rows = [
        (
            SimpleNamespace(**r),
            [r["nrmse"], r["crps"], bank[right][k]["nrmse"], bank[right][k]["crps"]],
        )
        for k, r in sorted(bank[left].items())
    ]
    stats = summary["comparisons"].setdefault(left + "-" + right, {})
    for key, subset in [
        ("all", rows),
        ("without_stem", [(c, v) for c, v in rows if c.dataset != "stem"]),
    ]:
        comp = paired(subset)
        stats[key] = dict(
            comp, passes=bool(wins(comp) if key == "all" else stable_without_stem(comp))
        )


def finish(root, cases, kinds, label):
    bank, sources = refs(root, cases)
    if "ar_rts_gp" in kinds and "gp" not in kinds:
        raise ValueError("Compare the three-way mix with the original GP blend")
    if "gp" in kinds:
        full = logged(root, "gpu.full")
        jan = index(full, cases, "full")
        for n in ("axes", "harmonic"):
            if any(
                any(r[m] != bank[n][k][m] for m in METRICS) for k, r in jan[n].items()
            ):
                raise ValueError(f"Different {n} controls")
        bank.update(jan)
        sources["gp_full"] = {
            k: checksum(full / k) for k in ("results.json", "run.json", "splits.json")
        }
    for kind in kinds:
        for base in HISTORY:
            load_replay(root, base, kind, bank, sources)
    for c in cases:
        for rows in bank.values():
            r = rows[c.case_id]
            if any(r[k] != getattr(c, k) for k in ID if k != "seed"):
                raise ValueError(f"Unpaired prediction {c.case_id}")
    summary = summarize(bank, refs=("regionweight", "regionprobe", "harmonic", "axes"))
    summary.update(manifest=MANIFEST, sources=sources)
    for combo in ("ar_rts", "damped_rts"):
        if combo in kinds:
            for single in combo.split("_"):
                if single in kinds:
                    for base in HISTORY:
                        pair_extra(bank, f"{base}_{combo}", f"{base}_{single}", summary)
    if "gp" in kinds:
        if "ar_rts_gp" in kinds:
            for base in HISTORY:
                for other in ("ar_rts", "gp"):
                    if other in kinds:
                        pair_extra(
                            bank, base + "_ar_rts_gp", base + "_" + other, summary
                        )
                for ending in ("", "_nostem"):
                    names = [base + "_" + kind + ending for kind in ("gp", "ar_rts_gp")]
                    roots = [
                        root
                        / "replay"
                        / read(root / "checks" / f"{n}-replay.json")["folder"]
                        for n in names
                    ]
                    for fold in range(5):
                        states = [
                            read(folder / str(fold) / "fit.json") for folder in roots
                        ]
                        for field in ("gp_weight", "splits_sha"):
                            if states[0][field] != states[1][field]:
                                raise ValueError("GP anchor changed between variants")
        limited = {
            m: {k: r for k, r in rows.items() if r["dataset"] != "stem"}
            for m, rows in bank.items()
            if m
            in {
                "axes",
                "harmonic",
                "regionprobe",
                "regionweight",
                "gp_distance",
                "regionprobe_gp",
                "regionweight_gp",
                "regionprobe_gp_scale",
                "regionweight_gp_scale",
                "regionprobe_ar_rts_gp",
                "regionweight_ar_rts_gp",
                "regionprobe_ar_rts_gp_scale",
                "regionweight_ar_rts_gp_scale",
            }
        }
        for base in HISTORY:
            load_replay(root, base, "gp_nostem", limited, sources)
            if "ar_rts_gp" in kinds:
                load_replay(root, base, "ar_rts_gp_nostem", limited, sources)
        refit = summarize(limited)
        if refit["all"]["cases"] != 3090 or refit["all"]["cells"] != 24:
            raise ValueError("Incomplete STEM ablation")
        summary["refit_without_stem"] = refit
    for kind in kinds:
        pair_extra(bank, "regionprobe_" + kind, "regionweight_" + kind, summary)
    save_json(root / "checks" / f"{label}.json", summary)
    print(summary["all"], summary["without_stem"])
    for name, result in sorted(
        summary["methods"].items(), key=lambda it: it[1]["all"]["nrmse"]
    ):
        print(
            name,
            *[
                f"{result[side][m]:.7f}"
                for side in ("all", "without_stem")
                for m in ("nrmse", "crps")
            ],
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("root", type=Path)
    p.add_argument("label")
    p.add_argument("kinds", choices=TRIALS, nargs="+")
    a = p.parse_args()
    manifest, cases = data.load(a.source, a.root / "dataset")
    if manifest != MANIFEST or len(cases) != 3660:
        raise ValueError("Unexpected data")
    finish(a.root, cases, a.kinds, a.label)
