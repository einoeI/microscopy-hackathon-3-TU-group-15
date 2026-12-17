"""Paired, exploratory #32 probe test. All inner targets are visible in the parent."""

import argparse
import time
from pathlib import Path

import numpy as np
from research.fd42_metrics import structure
from research.stem_analysis import metrics
from research.stem_raw import NAMES, base_sources, edge_values, read
from scipy.ndimage import gaussian_filter

from examples import nearprobe_masks, regionprobe, selfweight
from research.phil_archives import EXPECTED
from research.phil_focus import MEMBERS, extended, preview
from research.phil_inner import pathof, trace
from research.phil_panel import group, selected
from research.phil_run import setup
from trustfill import data
from trustfill.adapters import checked_array, checked_prediction
from trustfill.api import Prediction
from trustfill.calibration import Calibrator
from trustfill.storage import atomic, checksum, save_json


def uniform(names):
    return {"cell": [1 / len(names)] * len(names)}


def alternatives(x, names, means, masks, arrays):
    # The hidden targets in the outer case are never passed to this function.
    px, steps = [], []
    for i, inner in enumerate(masks):
        if (inner & x.mask).any():
            raise ValueError("Hidden inner target")
        target = x.image[inner].astype(float)
        span = float(np.ptp(x.image[~(x.mask | inner)].astype(float))) or 1.0
        e = np.stack([arrays[f"{i}_{name}"].astype(float) - target for name in names])
        px.append((e / span) @ (e / span).T / target.size)
        cube = np.zeros((len(names), *x.mask.shape))
        cube[:, inner] = e
        grams = []
        for lag in (1, 4, 16):
            ref = edge_values(x.image.astype(float), inner, lag)
            den = ref @ ref
            if den > 0:
                v = edge_values(cube, inner, lag)
                grams.append(v @ v.T / den)
        if grams:
            steps.append(np.mean(grams, axis=0))
    if not px:
        raise ValueError("No probes")
    out = {}
    for loss, grams in [("px", px), ("grad", steps or px)]:
        for mode in ("mix", "hard"):
            w = selfweight.weights(np.mean(grams, axis=0), mode, 0.02)
            im = x.image.astype(float).copy()
            im[x.mask] = sum(
                b * means[n][x.mask].astype(float)
                for n, b in zip(names, w, strict=True)
            )
            out[loss + "_" + mode] = checked_prediction(
                x, Prediction(im, metadata={"weights": w.tolist(), "names": names})
            )
    # Gaussian low-pass at a fixed scale. Both mixtures agree exactly on observations.
    low = out["px_mix"].mean.astype(float)
    high = out["grad_mix"].mean.astype(float)
    fused = high + gaussian_filter(low - high, 4.0)
    out["two_scale"] = checked_prediction(x, Prediction(fused))
    return out


def bundles(root, c, x, preds, tokens, memo, f, role):
    masks = nearprobe_masks.random_masks(x, 4)
    means, failed, arrays, records = memo.inputs(x, NAMES, 4)
    if failed:
        raise ValueError("Incomplete original panel")
    for name, token in tokens.items():
        path = pathof(root, name, f, c)
        with np.load(path, allow_pickle=False) as z:
            assert (
                str(z["token"]) == trace(x, name, token, role)
                and str(z["case_id"]) == c.case_id
                and str(z["role"]) == role
            )
            for i in range(4):
                arrays[f"{i}_{name}"] = z[f"{i}_{name}"]
        means[name] = preds[name].mean
    for checks, anchor in [(2, "regionweight"), (4, "regionprobe")]:
        for extension in ([], ["lama"], ["unet"], ["diffusion"], list(tokens)):
            names = NAMES + extension
            packet = (means, failed, arrays, records[:checks])
            raw = regionprobe.mix(x, names, uniform(names), 3, masks[:checks], packet)
            candidate = checked_prediction(x, raw)
            assert (
                candidate.metadata["names"] == names
                and not candidate.metadata["probe_failures"]
            )
            if not extension:
                np.testing.assert_array_equal(candidate.mean, preds[anchor].mean)
            else:
                preds[
                    anchor + "_" + (extension[0] if len(extension) == 1 else "all")
                ] = candidate
    preds.update(alternatives(x, NAMES + list(tokens), means, masks, arrays))
    return preds


def jan(root, x, c):
    file = root / "diagnostic/116" / (c.case_id + ".npz")
    with np.load(file, allow_pickle=False) as z:
        assert (
            str(z["case_id"]) == c.case_id
            and int(z["seed"]) == x.seed
            and str(z["source"]) == "116-diagnostic-only"
        )
        im = x.image.copy()
        im[x.mask] = z["mean"]
    return checked_prediction(x, Prediction(im))


def run(args):
    manifest, cases = data.load(
        args.src / "challenge/data", args.src / "runs/issue-93/dataset"
    )
    assert manifest == EXPECTED
    mode = args.mode
    root = args.root
    params = read(base_sources(args.src)["regionprobe"] / "run.json")["config"][
        "methods"
    ]["regionprobe"]["params"]
    memo = (
        regionprobe.Memo(params["memo"], params["candidates"])
        if mode == "self"
        else None
    )
    w, whash = preview(root, args.exact)
    report = read(args.fort / "pilot-report.json")
    out = root / ("pilot-" + mode + ("-exact" if args.exact else ""))
    begin = time.monotonic()
    rows = []
    for f in range(5):
        tokens = {n: setup(root, n, f)[2] for n in MEMBERS[:3]}
        cal = {}
        for role in ("calibration", "validation"):
            subset = [c for c in selected(cases, "focus", f, role) if c.replicate == 0]
            assert {c.case_id for c in subset} == set(report["ids"][str(f)][role])
            for c in subset:
                x, preds = extended(args, c, f, role, tokens, w)
                if mode == "self":
                    preds = bundles(root, c, x, preds, tokens, memo, f, role)
                else:
                    preds["janbase_v31_diag"] = jan(root, x, c)
                if role == "calibration":
                    for name, p in preds.items():
                        cal.setdefault(name, Calibrator("distance")).update(
                            x, p, c.truth, c.holdout, c.image_id, c.group_id
                        )
                    continue
                assert f == c.fold and set(preds) == set(cal)
                for name, p in preds.items():
                    sd = checked_array(cal[name].predict(x, p), x, "std", sigma=True)
                    m = metrics(c, p.mean, sd)
                    m.update(structure(c.truth, c.holdout, p.mean))
                    rows.append(
                        dict(
                            method=name,
                            fold=f,
                            case_id=c.case_id,
                            mask_kind=c.mask_kind,
                            image_id=c.image_id,
                            dataset=c.dataset,
                            metadata=p.metadata,
                            **m,
                        )
                    )
                with atomic(out / "means" / (c.case_id + ".npz")) as tmp:
                    np.savez(tmp, **{n: p.mean[x.mask] for n, p in preds.items()})
        save_json(
            out / f"fold{f}.json",
            dict(
                manifest=EXPECTED,
                states={n: v.state() for n, v in cal.items()},
                rows=[r for r in rows if r["fold"] == f],
                checkpoint=tokens,
                script=checksum(__file__),
                weights_hash=whash,
            ),
        )
        print(f, len(rows), round(time.monotonic() - begin, 1), flush=True)
    ans = {
        mask: group([r for r in rows if r["mask_kind"] == mask])
        for mask in ("lakes", "cutoff")
    }
    assert all(
        v["n"] == 19 and v["images"] == 19 for sub in ans.values() for v in sub.values()
    )
    save_json(out / "summary.json", ans)
    for mask, sub in ans.items():
        for name, v in sub.items():
            print(
                mask,
                name,
                *[
                    round(v[k], 5) if v.get(k) is not None else "-"
                    for k in ("nrmse", "grad4_error", "mid_error", "ssim", "crps")
                ],
            )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for arg in ("src", "root", "lab", "fort"):
        p.add_argument(arg, type=Path)
    p.add_argument("mode", choices=["self", "jan"])
    p.add_argument("--exact", type=Path)
    run(p.parse_args())
