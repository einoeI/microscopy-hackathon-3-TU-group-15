"""Paired reporting only; does not decide the mixture or tune parameters."""

import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

from research.phil_panel import group
from trustfill.storage import save_json


def load(d):
    rows = [
        r
        for f in range(5)
        for r in json.loads((d / f"fold{f}.json").read_text())["rows"]
    ]
    return rows


def compare(rows, a, b):
    sel = {n: {r["case_id"]: r for r in rows if r["method"] == n} for n in (a, b)}
    assert len(sel[a]) and set(sel[a]) == set(sel[b])
    out = {}
    for metric in (
        "nrmse",
        "nmae",
        "ssim",
        "crps",
        "grad_error",
        "grad4_error",
        "grad16_error",
        "grad4_corr",
        "mid_error",
        "mid_cos",
        "mid_ratio",
        "contrast",
    ):
        groups = defaultdict(list)
        sgn = -1 if metric in ("ssim", "grad4_corr", "mid_cos") else 1
        for cid, x in sel[a].items():
            y = sel[b][cid]
            if x.get(metric) is None or y.get(metric) is None:
                continue
            if metric in ("mid_ratio", "contrast"):
                delta = abs(x[metric] - 1.0) - abs(y[metric] - 1.0)
            else:
                delta = (x[metric] - y[metric]) * sgn
            groups[x["image_id"]].append(delta)
        if not groups:
            continue
        tile = np.array([np.mean(vals) for vals in groups.values()])
        xs = np.array([v for vals in groups.values() for v in vals])
        out[metric] = {
            "wins": int((xs < -1e-10).sum()),
            "tied": int((np.abs(xs) <= 1e-10).sum()),
            "losses": int((xs > 1e-10).sum()),
            "n": len(xs),
            "better_tiles": int((tile < -1e-10).sum()),
            "ties_tiles": int((np.abs(tile) <= 1e-10).sum()),
            "tiles": len(tile),
            "average_oriented_change": float(tile.mean()),
            "leave_one_tile_out": [
                float((tile.sum() - v) / (len(tile) - 1)) for v in tile
            ]
            if len(tile) > 1
            else [],
        }
    for metric in ("grad4_error", "mid_error"):
        ids = [
            t
            for t, x in sel[a].items()
            if x.get(metric) is not None and sel[b][t].get(metric) is not None
        ]
        obs = np.array(
            [
                (
                    sel[a][k]["nrmse"] - sel[b][k]["nrmse"],
                    sel[a][k][metric] - sel[b][k][metric],
                )
                for k in ids
            ]
        )
        if not len(ids):
            continue
        out[metric]["joint_wins"] = int((obs < -1e-10).all(axis=1).sum())
        out[metric]["lower_nrmse_worse_structure"] = int(
            ((obs[:, 0] < -1e-10) & (obs[:, 1] > 1e-10)).sum()
        )
        out[metric]["worse_nrmse_lower_structure"] = int(
            ((obs[:, 0] > 1e-10) & (obs[:, 1] < -1e-10)).sum()
        )
    return out


pairs = {
    "fourlama": [
        ("lama_lattice", "lama"),
        ("half_lama_fourier", "lama"),
        ("lama_lattice", "regionprobe_lama"),
        ("lama_lattice", "fourier"),
        ("ddim_fourier", "fourier"),
    ],
    "repeat": [
        ("regionprobe_lama", "regionprobe"),
        ("regionprobe_lama", "lama"),
        ("regionweight_lama", "regionweight"),
        ("regionweight_lama", "lama"),
    ],
    "nn-starts": [
        ("u_fourier", "unet"),
        ("u_fourier", "fourier"),
        ("ddim_lama", "lama"),
        ("ddim_lama", "ddim_fourier"),
    ],
    "pilot-self": [
        ("regionprobe_all", "regionprobe"),
        ("regionprobe_all", "regionprobe_lama"),
        ("grad_mix", "px_mix"),
        ("grad_hard", "px_hard"),
        ("two_scale", "px_mix"),
    ],
}
if __name__ == "__main__":
    root = Path(sys.argv[1])
    for name in sys.argv[2:]:
        rr = load(root / name)
        result = {}
        for mask in ("lakes", "cutoff"):
            sets = {"all": [r for r in rr if r["mask_kind"] == mask]}
            if name in ("fourlama", "nn-starts"):
                sets["fit"] = [r for r in sets["all"] if r["peaks"]]
            if name in ("repeat", "fourlama"):
                sets["r1to4"] = [r for r in sets["all"] if r["rep"] != 0]
            for tag, rows in sets.items():
                res = {"summary": group(rows), "pairs": {}}
                for a, b in pairs[name]:
                    d = compare(rows, a, b)
                    res["pairs"][a + "-vs-" + b] = d
                    if tag == "all" or (
                        name == "fourlama" and a == "lama_lattice" and b == "lama"
                    ):
                        print(
                            name,
                            mask,
                            tag,
                            a,
                            b,
                            *[
                                f"{d[k]['wins']}/{d[k]['tied']}/{d[k]['n']} [{d[k]['better_tiles']}/{d[k]['tiles']}]"
                                if k in d
                                else "-"
                                for k in ("nrmse", "grad4_error", "mid_error")
                            ],
                            d["grad4_error"]["joint_wins"],
                            d["grad4_error"]["lower_nrmse_worse_structure"],
                        )
                result[mask + "_" + tag] = res
        save_json(root / name / "paired.json", result)
