"""Paired local diagnostic. Compare fixed combinations, never tune using validation."""

import argparse
from pathlib import Path

import numpy as np
from research.stem_analysis import metrics
from research.stem_raw import archive, base_sources, loadraw

from research.dlblend_compare import cell_average
from research.phil_archives import EXPECTED
from research.phil_run import setup, target
from trustfill import data
from trustfill.adapters import checked_array, checked_prediction, make_input
from trustfill.api import Prediction
from trustfill.calibration import Calibrator
from trustfill.reference import axes
from trustfill.storage import save_json


def net(root, c, x, fold, name, role, token):
    with np.load(target(root, name, fold, c), allow_pickle=False) as z:
        if (
            str(z["token"]) != token
            or str(z["case_id"]) != c.case_id
            or str(z["role"]) != role
            or int(z["seed"]) != x.seed
        ):
            raise ValueError(f"Raw data mismatch for {name} {c.case_id}")
        im = x.image.copy()
        im[x.mask] = z["mean"]
        if not np.isfinite(im).all():
            raise ValueError("Bad checkpoint output")
    return im


def selected(cases, scope, fold, role):
    if scope == "quick":
        return data.select(cases, "quick", fold, role)
    rows = data.select(cases, "full", fold, role)
    if scope == "full":
        return rows
    if scope == "quickspm":
        return [
            c for c in rows if c.replicate == 0 and c.mask_kind in ("lakes", "cutoff")
        ]
    return [
        c
        for c in rows
        if c.dataset == "stem"
        and (
            scope == "stem"
            or c.mask_kind == scope
            or (scope == "focus" and c.mask_kind in ("lakes", "cutoff"))
        )
    ]


def get(src, root, lab, c, fold, role, tokens):
    x = make_input(c, {}, 152026)
    mu = {
        name: net(root, c, x, fold, name, role, token) for name, token in tokens.items()
    }
    if c.dataset == "stem":
        bases, _meta = loadraw(lab, c, x)
        mu.update(
            {
                n: bases[n]
                for n in (
                    "harmonic",
                    "fourier",
                    "strongweight",
                    "regionweight",
                    "regionprobe",
                )
            }
        )
    else:
        mu.update({n: archive(p, n, c) for n, p in base_sources(src).items()})
    mu["axes"] = checked_prediction(x, axes(x)).mean
    mu["flat"] = np.where(x.mask, np.median(x.image[~x.mask]), x.image)
    mu["DL_equal"] = np.mean([mu[n] for n in tokens], axis=0, dtype=np.float64).astype(
        np.float32
    )
    mu["R93_DL_half"] = (
        (mu["DL_equal"].astype(float) + mu["regionprobe"]) * 0.5
    ).astype(np.float32)
    mu["R76_DL_half"] = (
        (mu["DL_equal"].astype(float) + mu["regionweight"]) * 0.5
    ).astype(np.float32)
    return x, {n: checked_prediction(x, Prediction(a)) for n, a in mu.items()}


def group(rows):
    by = {}
    for r in rows:
        by.setdefault(r["method"], []).append(r)
    result = {}
    for name, values in by.items():
        out = dict(n=len(values), images=len({r["image_id"] for r in values}))
        for key in (
            "nrmse",
            "nmae",
            "psnr",
            "ssim",
            "pearson",
            "crps",
            "calib_error",
            "coverage_90",
            "unc_err_corr",
            "grad_ratio",
            "grad_error",
            "grad4_error",
            "grad16_error",
            "mid_ratio",
            "mid_cos",
            "mid_error",
            "bias_mse",
            "contrast",
        ):
            items = [
                (r["dataset"], r["mask_kind"], r["image_id"], r[key])
                for r in values
                if r.get(key) is not None
            ]
            out[key] = cell_average(items) if items else None
            if key in {"ssim", "mid_error"}:
                out[key + "_n"] = len(items)
        result[name] = out
    return result


def run(src, root, lab, scope, duo):
    manifest, cases = data.load(src / "challenge/data", src / "runs/issue-93/dataset")
    assert manifest == EXPECTED and len(cases) == 3660
    nets = ["lama", "unet"] if duo else ["lama", "unet", "diffusion"]
    tag = scope + ("-two" if duo else "-three")
    allrows = []
    for f in range(1 if scope == "quick" else 5):
        tokens = {n: setup(root, n, f)[2] for n in nets}
        cal = {}
        calib = selected(cases, scope, f, "calibration")
        val = selected(cases, scope, f, "validation")
        assert not {c.group_id for c in calib} & {c.group_id for c in val}
        for c in calib:
            x, preds = get(src, root, lab, c, f, "calibration", tokens)
            for name, p in preds.items():
                cal.setdefault(name, Calibrator("distance")).update(
                    x, p, c.truth, c.holdout, c.image_id, c.group_id
                )
        states = {k: v.state() for k, v in cal.items()}
        rows = []
        for c in val:
            assert f == c.fold
            x, preds = get(src, root, lab, c, f, "validation", tokens)
            for name, p in preds.items():
                sd = checked_array(cal[name].predict(x, p), x, "std", sigma=True)
                m = metrics(c, p.mean, sd)
                rows.append(
                    dict(
                        case_id=c.case_id,
                        fold=f,
                        mask_kind=c.mask_kind,
                        dataset=c.dataset,
                        image_id=c.image_id,
                        group=c.group_id,
                        method=name,
                        **m,
                    )
                )
        save_json(
            root / "panel" / tag / f"fold{f}.json",
            dict(
                manifest=manifest,
                roles=dict(
                    calibration=[c.case_id for c in calib],
                    validation=[c.case_id for c in val],
                ),
                tokens=tokens,
                states=states,
                rows=rows,
            ),
        )
        print(tag, f, len(calib), len(val), flush=True)
        allrows.extend(rows)
    summary = group(allrows)
    save_json(root / "panel" / tag / "summary.json", summary)
    print(
        "method n nrmse crps ssim grad1 ratio grad4_error grad16_error mid_error mid_ratio c90"
    )
    for name, v in summary.items():
        print(
            name,
            v["n"],
            *[
                round(v[k], 6) if v[k] is not None else "-"
                for k in (
                    "nrmse",
                    "crps",
                    "ssim",
                    "grad_ratio",
                    "grad4_error",
                    "grad16_error",
                    "mid_error",
                    "mid_ratio",
                    "coverage_90",
                )
            ],
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for key in ("src", "root", "lab"):
        p.add_argument(key, type=Path)
    p.add_argument(
        "scope",
        choices=["quick", "lakes", "cutoff", "stem", "focus", "quickspm", "full"],
    )
    p.add_argument("--duo", action="store_true")
    run(**vars(p.parse_args()))
