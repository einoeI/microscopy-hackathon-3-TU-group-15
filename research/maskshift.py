"""#104: Abdeckung lokal nach Originalmaske M und Spannweitenfaktor beim Export.

Liest einen fertigen (oder teilweise gerechneten) Lauf, ändert kein σ und
schreibt nur in das angegebene Ausgabeverzeichnis. Leichte M lassen lokal fast
nur H fehlen und ähneln damit der offiziellen Lage, in der nur M fehlt.

Gewichtung wie im Projekt: Wiederholungen je Bild und H-Art mitteln, dann
Bilder je Zelle (Kanal × H-Art), dann Zellen gleich. Eine H-Zeile mittelt ihre
vertretenen Kanalzellen, „all“ alle vertretenen Zellen der Teilmenge.
"""

import argparse
import csv
import json
import time
from collections import defaultdict
from pathlib import Path
from statistics import mean, median

import numpy as np
from scipy.special import erf

from trustfill.api import MASKS
from trustfill.metrics import _LEVELS, _QUANTILES

LIGHT = ("blobs", "lakes", "random_lines")
HEAVY = ("scan_lines", "dropped_pixels", "cutoff")
SPLITS = ("light", "heavy", "all")
METHODS = ("strongweight_distance", "strongweight_constant")
CHECKED = ("coverage_50", "coverage_80", "coverage_90", "coverage_95", "crps",
           "calib_error", "nrmse")
FIELDS = CHECKED + ("rms_ratio", "z_rms")
SCALED = ("coverage_50", "coverage_80", "coverage_90", "coverage_95", "crps",
          "calib_error", "rms_ratio")


def split_of(original_kind):
    if original_kind in LIGHT:
        return "light"
    if original_kind in HEAVY:
        return "heavy"
    raise ValueError(f"unknown original mask kind: {original_kind}")


def _span(values):
    return (float(np.ptp(values)) or 1.0) if values.size else 1.0


def range_ratio(truth, holdout):
    """Visible range with only M hidden over the range with M ∪ H hidden (≥ 1)."""
    known = ~np.isnan(truth)
    return _span(truth[known]) / _span(truth[known & ~holdout])


def case_stats(truth, holdout, mean_, std, factor=1.0):
    """Metrics on H as in trustfill.metrics.evaluate, with σ multiplied by factor."""
    truth = np.asarray(truth, dtype=np.float64)
    known = ~np.isnan(truth)
    data_range = _span(truth[known])
    prediction = np.asarray(mean_)[holdout].astype(np.float32).astype(np.float64)
    sigma = np.asarray(std)[holdout].astype(np.float32).astype(np.float64) * factor
    sigma = np.maximum(sigma, 1e-6 * data_range)
    error = np.abs(prediction - truth[holdout])
    normalized = error / data_range
    z = error / sigma
    crps = normalized * erf(z / np.sqrt(2.0)) + sigma / data_range * (
        np.sqrt(2 / np.pi) * np.exp(-0.5 * z**2) - 1 / np.sqrt(np.pi)
    )
    coverage = np.array([np.mean(z <= q) for q in _QUANTILES])
    return {
        "coverage_50": float(coverage[0]),
        "coverage_80": float(coverage[1]),
        "coverage_90": float(np.mean(z <= 1.645)),
        "coverage_95": float(coverage[3]),
        "crps": float(crps.mean()),
        "calib_error": float(np.mean(np.abs(coverage - _LEVELS))),
        "nrmse": float(np.sqrt(np.mean(normalized**2))),
        "rms_ratio": float(np.sqrt(np.mean(error**2)) / np.sqrt(np.mean(sigma**2))),
        "z_rms": float(np.sqrt(np.mean(z**2))),
    }


def aggregate(records, field, hkind=None):
    """Replicates → images → cells (dataset × H kind) → equal cell mean."""
    images = defaultdict(list)
    for r in records:
        if hkind is None or r["mask_kind"] == hkind:
            images[r["dataset"], r["mask_kind"], r["image_id"]].append(r[field])
    cells = defaultdict(list)
    for (dataset, kind, _), values in images.items():
        cells[dataset, kind].append(mean(values))
    if not cells:
        return None, 0, 0, 0
    value = mean(mean(v) for v in cells.values())
    n_cases = sum(len(v) for v in images.values())
    n_images = len({(d, i) for d, _, i in images})
    return value, n_cases, n_images, len(cells)


def summarize(records, fields):
    """Rows per split × (H kind, all)."""
    rows = []
    for split in SPLITS:
        chosen = [r for r in records if split == "all" or r["split"] == split]
        for hkind in MASKS + (None,):
            row = {"split": split, "mask_kind": hkind or "all"}
            for field in fields:
                value, n_cases, n_images, n_cells = aggregate(chosen, field, hkind)
                row[field] = value
            row.update(n_cases=n_cases, n_images=n_images, n_cells=n_cells)
            rows.append(row)
    return rows


def run_rows(run, method):
    """Ok rows of one method from results.json or, while running, from the npz files."""
    results = run / "results.json"
    if results.exists():
        rows = [r for r in json.loads(results.read_text()) if r["method"] == method]
        complete = True
    else:
        rows = []
        for path in sorted((run / method).glob("*/*/*/*/*.npz")):
            try:
                with np.load(path, allow_pickle=False) as z:
                    rows.append(json.loads(str(z["row"])))
            except (OSError, KeyError, ValueError, EOFError):
                continue  # incomplete write of a still running job
        complete = False
    return [r for r in rows if r.get("status") == "ok"], complete


def prediction_path(run, method, row):
    return run / method / str(row["fold"]) / f"{row['case_id']}.npz"


def load_cases(source, dataset):
    from trustfill.data import load

    digest, cases = load(source, dataset)
    manifest = json.loads((dataset / "manifest.json").read_text())
    originals = {(r["dataset"], r["image_id"]): r["original_mask_kind"]
                 for r in manifest["images"]}
    return digest, {c.case_id: c for c in cases}, originals


def range_records(cases, originals):
    out = []
    for c in cases.values():
        kind = originals[c.dataset, c.image_id]
        out.append({
            "case_id": c.case_id, "dataset": c.dataset, "image_id": c.image_id,
            "mask_kind": c.mask_kind, "replicate": c.replicate,
            "original_kind": kind, "split": split_of(kind),
            "range_ratio": range_ratio(c.truth, c.holdout),
        })
    return out


def range_summary(records):
    rows = summarize(records, ("range_ratio",))
    for row in rows:
        values = [r["range_ratio"] for r in records
                  if (row["split"] == "all" or r["split"] == row["split"])
                  and row["mask_kind"] in ("all", r["mask_kind"])]
        row["median"] = median(values) if values else None
        row["p90"] = float(np.quantile(values, 0.9)) if values else None
        row["max"] = max(values) if values else None
        row["share_above_1"] = float(np.mean(np.array(values) > 1)) if values else None
    return rows


def method_records(run, method, cases, originals, ratios):
    rows, complete = run_rows(run, method)
    records, worst = [], 0.0
    for row in rows:
        c = cases[row["case_id"]]
        with np.load(prediction_path(run, method, row), allow_pickle=False) as z:
            m, s = z["mean"], z["std"]
        base = case_stats(c.truth, c.holdout, m, s)
        worst = max([worst] + [abs(base[k] - row[k]) for k in CHECKED])
        r = ratios[c.case_id]
        scaled = case_stats(c.truth, c.holdout, m, s, factor=r)
        kind = originals[c.dataset, c.image_id]
        record = {
            "method": method, "case_id": c.case_id, "fold": row["fold"],
            "dataset": c.dataset, "image_id": c.image_id, "mask_kind": c.mask_kind,
            "replicate": c.replicate, "original_kind": kind, "split": split_of(kind),
            "range_ratio": r, **base,
        }
        record.update({f"scaled_{k}": scaled[k] for k in SCALED})
        records.append(record)
    return records, complete, worst


def verdict(table):
    """Overall coverage shift, read off the strongweight_distance rows."""
    get = {(r["split"], r["mask_kind"]): r for r in table}
    light, heavy, both = get["light", "all"], get["heavy", "all"], get["all", "all"]
    return {
        "coverage_90": {"light": light["coverage_90"], "heavy": heavy["coverage_90"],
                        "all": both["coverage_90"]},
        "coverage_50": {"light": light["coverage_50"], "heavy": heavy["coverage_50"],
                        "all": both["coverage_50"]},
        "official_proxy_coverage_90": light["scaled_coverage_90"],
        "official_proxy_coverage_50": light["scaled_coverage_50"],
        "official_proxy_crps": light["scaled_crps"],
        "local_crps_all": both["crps"],
        "shift_coverage_90_light_minus_all": light["coverage_90"] - both["coverage_90"],
        "shift_coverage_90_proxy_minus_all": light["scaled_coverage_90"]
        - both["coverage_90"],
        "direction": "too_wide" if light["scaled_coverage_90"] > 0.9 else "too_narrow",
    }


def write_csv(path, rows):
    with path.open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--run", type=Path, required=True, help="Laufverzeichnis")
    parser.add_argument("--dataset", type=Path, help="Standard: <run>/../dataset")
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--methods", nargs="+", default=list(METHODS))
    args = parser.parse_args(argv)
    run = args.run.resolve()
    out = args.out.resolve()
    if out == run or run in out.parents:
        raise ValueError("output must lie outside the run directory")
    out.mkdir(parents=True, exist_ok=True)
    start = time.perf_counter()

    digest, cases, originals = load_cases(args.source, args.dataset or run.parent / "dataset")
    ranges = range_records(cases, originals)
    ratios = {r["case_id"]: r["range_ratio"] for r in ranges}
    result = {
        "run": run.name, "manifest": digest, "light": LIGHT, "heavy": HEAVY,
        "weighting": "replicates -> images -> cells (dataset x H kind) -> equal cells",
        "range_ratio": range_summary(ranges), "methods": {},
    }
    write_csv(out / "range_ratio.csv", result["range_ratio"])
    for method in args.methods:
        records, complete, worst = method_records(run, method, cases, originals, ratios)
        if not records:
            result["methods"][method] = {"n_cases": 0, "complete": complete}
            continue
        table = summarize(records, FIELDS + tuple(f"scaled_{k}" for k in SCALED))
        result["methods"][method] = {
            "n_cases": len(records), "complete": complete,
            "max_abs_diff_to_results": worst, "table": table,
            "verdict": verdict(table),
        }
        write_csv(out / f"{method}_cases.csv", records)
        write_csv(out / f"{method}_table.csv", table)
    result["seconds"] = time.perf_counter() - start
    (out / "maskshift.json").write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps({m: v.get("verdict") for m, v in result["methods"].items()},
                     indent=2))
    return result


if __name__ == "__main__":
    main()
