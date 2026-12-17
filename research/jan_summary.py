"""Summarise runner comparisons with the same image/cell weights as #32."""

import json
from pathlib import Path
from types import SimpleNamespace

from research.fixedweight_fit import case_weights


def metrics(rows):
    if not rows or len({r["case_id"] for r in rows}) != len(rows):
        raise ValueError("Missing or duplicated case")
    if any(r.get("status", "ok") != "ok" for r in rows):
        raise ValueError("Incomplete run")
    weights = case_weights([(SimpleNamespace(**r), None) for r in rows])
    return [float(weights @ [r[k] for r in rows]) for k in ("nrmse", "crps")]


def report(p):
    rows = json.loads((p / "results.json").read_text())
    for method in sorted({r["method"] for r in rows}):
        rr = [r for r in rows if r["method"] == method]
        print(
            method,
            len(rr),
            *[
                f"{v:.6f}"
                for arr in (rr, [r for r in rr if r["dataset"] != "stem"])
                for v in metrics(arr)
            ],
        )


if __name__ == "__main__":
    import sys

    for name in sys.argv[1:]:
        print(name)
        report(Path(name))
