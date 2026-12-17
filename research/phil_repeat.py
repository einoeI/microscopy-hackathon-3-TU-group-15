"""Paired LaMa extension with no changes to the self-weight rules of #76 and #93."""

import argparse
import time
from pathlib import Path

import numpy as np
from research.fd42_metrics import structure
from research.stem_analysis import metrics
from research.stem_raw import NAMES, base_sources, loadraw, read

from examples import nearprobe_masks, regionprobe
from research.phil_archives import EXPECTED
from research.phil_inner import pathof, trace
from research.phil_panel import group, net, selected
from research.phil_run import setup
from research.phil_self import uniform
from trustfill import data
from trustfill.adapters import checked_array, checked_prediction, make_input
from trustfill.api import Prediction
from trustfill.calibration import Calibrator
from trustfill.storage import atomic, checksum, save_json


def apply(root, lab, c, f, role, token, memo):
    x = make_input(c, {}, 152026)
    original, _ = loadraw(lab, c, x)
    lama = net(root, c, x, f, "lama", role, token)
    p = {"lama": checked_prediction(x, Prediction(lama))}
    masks = nearprobe_masks.random_masks(x, 4)
    means, failed, arrays, records = memo.inputs(x, NAMES, 4)
    assert not failed
    file = pathof(root, "lama", f, c)
    with np.load(file, allow_pickle=False) as z:
        assert (
            str(z["token"]) == trace(x, "lama", token, role)
            and str(z["case_id"]) == c.case_id
            and str(z["role"]) == role
        )
        for i in range(4):
            arrays[f"{i}_lama"] = z[f"{i}_lama"]
    means["lama"] = lama
    for checks, anchor in ((2, "regionweight"), (4, "regionprobe")):
        for addition in ([], ["lama"]):
            names = NAMES + addition
            packet = (means, failed, arrays, records[:checks])
            out = checked_prediction(
                x, regionprobe.mix(x, names, uniform(names), 3, masks[:checks], packet)
            )
            assert (
                out.metadata["names"] == names
                and not out.metadata["probe_failures"]
                and np.array_equal(out.mean[~x.mask], x.image[~x.mask])
            )
            if not addition:
                np.testing.assert_array_equal(out.mean, original[anchor])
            p[anchor + ("_lama" if addition else "")] = out
    if role == "validation" and c.replicate == 0:
        with np.load(
            root / "pilot-self/means" / (c.case_id + ".npz"), allow_pickle=False
        ) as z:
            for n, v in p.items():
                np.testing.assert_array_equal(z[n], v.mean[x.mask])
    return x, p


def run(src, root, lab):
    manifest, cases = data.load(src / "challenge/data", src / "runs/issue-93/dataset")
    assert manifest == EXPECTED and len(cases) == 3660
    params = read(base_sources(src)["regionprobe"] / "run.json")["config"]["methods"][
        "regionprobe"
    ]["params"]
    memo = regionprobe.Memo(params["memo"], params["candidates"])
    out = root / "repeat"
    begin = time.monotonic()
    rows = []
    for f in range(5):
        _, _, token, sha = setup(root, "lama", f)
        dest = out / f"fold{f}.json"
        if dest.exists():
            keep = read(dest)
            assert (
                keep["source"] == checksum(__file__)
                and keep["sha"] == sha
                and keep["token"] == token
            )
            rows.extend(keep["rows"])
            continue
        roles = {
            role: selected(cases, "focus", f, role)
            for role in ("calibration", "validation")
        }
        assert not {c.group_id for c in roles["validation"]} & {
            c.group_id for c in roles["calibration"]
        }
        cal = {}
        for role, subset in roles.items():
            for c in subset:
                x, preds = apply(root, lab, c, f, role, token, memo)
                assert len(preds) == 5
                if role == "calibration":
                    for n, p in preds.items():
                        cal.setdefault(n, Calibrator("distance")).update(
                            x, p, c.truth, c.holdout, c.image_id, c.group_id
                        )
                    continue
                assert c.fold == f and set(cal) == set(preds)
                ref = {
                    r["method"]: r
                    for r in read(
                        root / "focus/avg-audit/cases" / (c.case_id + ".json")
                    )["rows"]
                }
                for n, p in preds.items():
                    sd = checked_array(cal[n].predict(x, p), x, "std", sigma=True)
                    m = metrics(c, p.mean, sd)
                    m.update(structure(c.truth, c.holdout, p.mean))
                    if n in ref:
                        for k in ("nrmse", "ssim", "crps", "grad4_error", "mid_error"):
                            assert m[k] == ref[n][k] or abs(m[k] - ref[n][k]) < 1e-8
                    rows.append(
                        dict(
                            method=n,
                            fold=f,
                            case_id=c.case_id,
                            mask_kind=c.mask_kind,
                            image_id=c.image_id,
                            dataset=c.dataset,
                            metadata=p.metadata,
                            rep=c.replicate,
                            **m,
                        )
                    )
                with atomic(out / "means" / (c.case_id + ".npz")) as tmp:
                    np.savez(tmp, **{n: p.mean[x.mask] for n, p in preds.items()})
        save_json(
            dest,
            dict(
                manifest=manifest,
                token=token,
                sha=sha,
                source=checksum(__file__),
                states={n: v.state() for n, v in cal.items()},
                rows=[r for r in rows if r["fold"] == f],
            ),
        )
        print("fold", f, len(rows), round(time.monotonic() - begin, 1), flush=True)
    assert len(rows) == len({(r["method"], r["case_id"]) for r in rows}) == 950
    ans = {}
    for role, cut in [("repeat", 1), ("all", 0)]:
        ans[role] = {}
        for mask in ("lakes", "cutoff"):
            sub = group([r for r in rows if r["mask_kind"] == mask and r["rep"] >= cut])
            assert all(
                v["n"] == 19 * (5 - cut) and v["images"] == 19 for v in sub.values()
            )
            ans[role][mask] = sub
            for name, v in sub.items():
                print(
                    role,
                    mask,
                    name,
                    *[
                        round(v[k], 5) if v[k] is not None else "-"
                        for k in (
                            "nrmse",
                            "grad4_error",
                            "mid_error",
                            "ssim",
                            "crps",
                            "coverage_90",
                        )
                    ],
                )
    save_json(out / "summary.json", ans)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    for arg in ("src", "root", "lab"):
        parser.add_argument(arg, type=Path)
    run(**vars(parser.parse_args()))
