"""Paired validation with the unchanged #42 starts. Audit #117's weight transfer separately."""

import argparse
import hashlib
import io
import json
import subprocess
import time
import zipfile
from pathlib import Path

import numpy as np
from research.fd42_metrics import structure
from research.stem_analysis import metrics
from research.stem_gallery import export, js

from research.phil_archives import EXPECTED
from research.phil_panel import get, group, selected
from research.phil_run import setup
from trustfill import data
from trustfill.adapters import checked_array, checked_prediction
from trustfill.api import Prediction
from trustfill.calibration import Calibrator
from trustfill.storage import checksum, digest, save_json

MEMBERS = ("lama", "unet", "diffusion", "strongweight")
LABELS = {
    "regionprobe": "Regionprobe #93",
    "lama": "LaMa",
    "blend_phi": "DLBlend Ø · Diagnose",
    "R93_DL_half": "½ Regionprobe + ½ Netze",
    "fourier": "Fourier #9",
    "ddim_fourier": "Fourier + Diffusion #42",
    "diffusion": "Diffusion 8 × 50",
    "unet": "Residual U-Net",
    "DL_equal": "Drei Netze zu gleichen Teilen",
    "strongweight": "Strongweight #61",
    "regionweight": "Regionweight #76",
    "R76_DL_half": "½ Regionweight + ½ Netze",
    "harmonic": "Harmonisch",
    "axes": "Achsen",
    "ddim_harmonic": "Harmonisch + Diffusion",
    "ddim_axes": "Achsen + Diffusion",
    "ddim_noise": "Diffusion 4 × 10",
    "flat": "Sichtbarer Median",
}
CODES = ("fourier", "harmonic", "axes", "noise")


def read(p):
    return json.loads(Path(p).read_text())


def preview(root, exact=None):
    if exact:
        d = read(exact)
        assert tuple(d["members"]) == MEMBERS
        weights = {
            f: {
                m: np.asarray(d["weights"][str(f)]["je Maske"][m], float)[0]
                for m in ["cutoff", "lakes"]
            }
            for f in range(5)
        }
        for f in range(5):
            for m in ["cutoff", "lakes"]:
                z = np.asarray(d["weights"][str(f)]["je Maske"][m])
                assert z.shape == (3, 4) and np.allclose(z, z[0])
        return weights, checksum(exact)
    raw = subprocess.check_output(
        [
            "git",
            "show",
            "e8b52612604ba9231963ed221124d1ac33966784:submission/dlblend-paket.zip",
        ]
    )
    assert (
        hashlib.sha256(raw).hexdigest()
        == read(root / "review/package-check.json")["file_sha256"]
    )
    with zipfile.ZipFile(io.BytesIO(raw)) as z:
        j = next(f for f in z.infolist() if f.filename.endswith("/proposal.json"))
        assert j.file_size < 50000
        d = json.loads(z.read(j))
    assert (
        d["status"] == "local-preview"
        and d["manifest"] == EXPECTED
        and tuple(d["members"]) == MEMBERS
    )
    assert "averaged" in d["mean"]
    return {
        f: {m: np.asarray(d["weights"][m], float) for m in ["cutoff", "lakes"]}
        for f in range(5)
    }, digest(d["weights"])


def extended(args, c, f, role, tokens, w):
    x, p = get(args.src, args.root, args.lab, c, f, role, tokens)
    with np.load(
        args.fort / "raw" / str(f) / (c.case_id + ".npz"), allow_pickle=False
    ) as z:
        ident = json.loads(str(z["identity"]))
        assert (
            ident["case_id"] == c.case_id
            and ident["seed"] == x.seed
            and ident["role"] == role
        )
        for start in CODES:
            a = x.image.copy()
            a[x.mask] = z[start]
            p["ddim_" + start] = checked_prediction(x, Prediction(a))
    weights = w[f][c.mask_kind]
    assert (
        weights.shape == (4,)
        and (weights >= 0).all()
        and abs(weights.sum() - 1) < 1e-10
    )
    mean = np.einsum("m,mhw->hw", weights, np.stack([p[n].mean for n in MEMBERS]))
    p["blend_phi"] = checked_prediction(x, Prediction(mean))
    assert set(p) == set(LABELS)
    return x, p


def calc(args):
    manifest, cases = data.load(
        args.src / "challenge/data", args.src / "runs/issue-93/dataset"
    )
    assert manifest == EXPECTED and len(cases) == 3660
    w, whash = preview(args.root, args.exact)
    fd = read(args.fort / "target-report.json")
    assert fd["config"]["manifest"] == manifest
    match = {(r["case"], r["name"]): r for r in fd["records"]}
    assert len(match) == 1710
    tag = "foldweights" if args.exact else "avg-audit"
    out = args.root / "focus" / tag
    names = dict(LABELS)
    if args.exact:
        names["blend_phi"] = "DLBlend je Rotation"
    gallery = args.root / ("vergleich" if not args.exact else "vergleich-folds")
    catalog = dict(
        cases=[], methods=[dict(id=n, label=label) for n, label in names.items()]
    )
    key = digest(
        [
            whash,
            checksum(__file__),
            checksum(args.fort / "target-report.json"),
            checksum(args.root / "verified.json"),
            checksum(Path("research/phil_panel.py")),
        ]
    )
    start = time.monotonic()
    allrows = []
    for f in range(5):
        tokens = {n: setup(args.root, n, f)[2] for n in MEMBERS[:3]}
        labels = ("calibration", "validation")
        roles = {r: selected(cases, "focus", f, r) for r in labels}
        for role in labels:
            assert set(fd["ids"][str(f)][role]) == {c.case_id for c in roles[role]}
        assert (
            fd["checkpoints"][str(f)]["checkpoint"]
            == setup(args.root, "diffusion", f)[3]
        )
        cal = {n: Calibrator("distance") for n in names}
        for c in roles["calibration"]:
            x, preds = extended(args, c, f, "calibration", tokens, w)
            for name, p in preds.items():
                cal[name].update(x, p, c.truth, c.holdout, c.image_id, c.group_id)
        states = {name: c.state() for name, c in cal.items()}
        save_json(out / f"states-{f}.json", states)
        for c in roles["validation"]:
            assert c.fold == f
            loc = out / "cases" / (c.case_id + ".json")
            archive = gallery / "data" / (c.case_id.replace("/", "_") + ".js")
            catalog["cases"].append(
                dict(
                    id=c.case_id,
                    tile=c.image_id,
                    mask=c.mask_kind,
                    rep=c.replicate,
                    file=str(archive.relative_to(gallery)),
                )
            )
            if loc.exists() and archive.exists():
                entry = read(loc)
                if entry["key"] != key:
                    raise ValueError("Run inputs changed")
                allrows.extend(entry["rows"])
                continue
            x, preds = extended(args, c, f, "validation", tokens, w)
            means, sigmas, table, rows = {}, {}, {}, []
            for name, p in preds.items():
                sd = checked_array(cal[name].predict(x, p), x, "std", sigma=True)
                m = metrics(c, p.mean, sd)
                if (c.case_id, name) in match:
                    ref = match[c.case_id, name]["metrics"]
                    for metric in (
                        "nrmse",
                        "ssim",
                        "crps",
                        "grad4_error",
                        "grad16_error",
                        "coverage_90",
                    ):
                        if m[metric] is None:
                            assert ref[metric] is None
                        else:
                            assert abs(m[metric] - ref[metric]) < 1e-8, (
                                metric,
                                c.case_id,
                                name,
                                m[metric],
                                ref[metric],
                            )
                    m.update(
                        {
                            k: v
                            for k, v in ref.items()
                            if k.startswith(("peak_", "mid_"))
                        }
                    )
                else:
                    m.update(structure(c.truth, c.holdout, p.mean))
                means[name], sigmas[name], table[name] = p.mean, sd, m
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
            export(archive, c, x, means, sigmas, table, names)
            save_json(loc, dict(key=key, rows=rows))
            allrows.extend(rows)
            if len(allrows) % (10 * len(names)) == 0:
                print(
                    f,
                    c.case_id,
                    len(allrows) // len(names),
                    round(time.monotonic() - start, 1),
                    flush=True,
                )
        print("fold", f, len(allrows), flush=True)
    assert len(catalog["cases"]) == len({r["case_id"] for r in allrows}) == 190 and len(
        allrows
    ) == 190 * len(names)
    catalog["cases"].sort(key=lambda row: (row["tile"], row["mask"], row["rep"]))
    js(gallery / "catalog.js", "STEM_CATALOG", catalog)
    result = {
        k: group([r for r in allrows if r["mask_kind"] == k])
        for k in ("lakes", "cutoff")
    }
    save_json(
        out / "summary.json",
        dict(manifest=manifest, source=tag, key=key, summary=result),
    )
    for k, named in result.items():
        for name, v in named.items():
            print(
                k,
                name,
                v["n"],
                *[
                    round(v[m], 5) if v.get(m) is not None else "-"
                    for m in (
                        "nrmse",
                        "crps",
                        "ssim",
                        "grad4_error",
                        "mid_error",
                        "coverage_90",
                    )
                ],
            )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for arg in ("src", "root", "lab", "fort"):
        p.add_argument(arg, type=Path)
    p.add_argument("--exact", type=Path)
    calc(p.parse_args())
