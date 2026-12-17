"""Export each paired validation mean with the join keys of the offline reports."""

import argparse
import csv
import json
from pathlib import Path

from trustfill.storage import atomic


def export(report):
    result = json.loads(report.read_text())
    ids = result["ids"]
    keys = {
        (int(fold), case) for fold, roles in ids.items() for case in roles["validation"]
    }
    rows = []
    observed = set()
    for r in result["records"]:
        key = (r["fold"], r["case"], r["name"])
        if key in observed or key[:2] not in keys:
            raise ValueError(f"Unpaired prediction {key}")
        observed.add(key)
        rows.append(
            {
                "manifest": result["config"]["manifest"],
                "fold": r["fold"],
                "case_id": r["case"],
                "mask_kind": r["mask"],
                "method": r["name"],
                "seed": r["seed"],
                "calibration": result["config"]["calibration"],
                "fourier_fallback": r["fallback"],
                "harmonic_ok": r["harmonic_ok"],
                **r["metrics"],
            }
        )
    methods = set(result["summary"]["lakes"])
    if observed != {(fold, case, name) for fold, case in keys for name in methods}:
        raise ValueError("Incomplete panel")
    path = report.with_name(report.name.removesuffix("-report.json") + "-cases.csv")
    with atomic(path) as tmp, tmp.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print(path, len(rows))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("reports", type=Path, nargs="+")
    for report in p.parse_args().reports:
        export(report)
