"""Paired #32 local Fourier and neural input checks. Fixed pilot or two-mask report."""

import argparse
import re
import time
from pathlib import Path

import numpy as np
from research.fd42_metrics import structure
from research.stem_analysis import metrics
from research.stem_gallery import export, js
from research.stem_raw import loadraw, read

from research.phil_archives import EXPECTED
from research.phil_fourlama import key, pathof
from research.phil_panel import group, net, selected
from research.phil_run import setup
from trustfill import data
from trustfill.adapters import checked_array, checked_prediction, make_input
from trustfill.api import Prediction
from trustfill.calibration import Calibrator
from trustfill.storage import checksum, save_json

LABELS = {
    "lama": "LaMa",
    "lama_lattice": "Fourier + LaMa · Restbild",
    "half_lama_fourier": "½ Fourier + ½ LaMa",
    "fourier": "Fourier #9",
    "regionprobe": "Regionprobe #93",
    "regionprobe_lama": "#93 mit LaMa",
    "ddim_fourier": "Fourier + Diffusion #42",
    "unet": "Residual U-Net",
    "u_fourier": "Fourier + U-Net",
    "ddim_lama": "LaMa + Diffusion",
    "diffusion": "Diffusion 8 × 50",
}


def load(root, lab, fort, c, f, tokens, role, extras):
    x = make_input(c, {}, 152026)
    known, _ = loadraw(lab, c, x)
    means = {n: known[n] for n in ("fourier", "regionprobe")}
    means["lama"] = net(root, c, x, f, "lama", role, tokens["lama"])

    def fromraw(z, n):
        im = x.image.copy()
        im[x.mask] = z[n]
        return im

    with np.load(pathof(root, f, c), allow_pickle=False) as z:
        assert str(z["token"]) == key(root, tokens["lama"], role, x)
        assert str(z["case_id"]) == c.case_id and str(z["role"]) == role
        peaks = int(z["frequencies"])
        assert (peaks > 0) == (str(z["fallback"]) == "")
        for n in ("lama_lattice", "half_lama_fourier"):
            means[n] = fromraw(z, n)
        if not peaks:
            np.testing.assert_array_equal(means["lama_lattice"], means["lama"])
    with np.load(fort / "raw" / str(f) / (c.case_id + ".npz"), allow_pickle=False) as z:
        import json

        ident = json.loads(str(z["identity"]))
        assert (
            ident["role"] == role
            and ident["seed"] == x.seed
            and ident["case_id"] == c.case_id
        )
        means["ddim_fourier"] = fromraw(z, "fourier")
    if extras:
        for n in ("unet", "diffusion"):
            means[n] = net(root, c, x, f, n, role, tokens[n])
        with np.load(
            root / "nn-starts/raw" / str(f) / (c.case_id + ".npz"), allow_pickle=False
        ) as z:
            assert (
                str(z["case_id"]) == c.case_id
                and str(z["role"]) == role
                and int(z["seed"]) == x.seed
            )
            assert (
                str(z["script"]) == checksum("research/phil_nnstarts.py")
                and str(z["unet"]) == tokens["unet"]
                and str(z["diffusion"]) == tokens["diffusion"]
                and str(z["lama"]) == tokens["lama"]
            )
            for n in ("ddim_lama", "u_fourier"):
                means[n] = fromraw(z, n)
    return x, {n: checked_prediction(x, Prediction(a)) for n, a in means.items()}, peaks


def frame(gallery, root, pilot):
    source = root / "vergleich"
    gallery.mkdir(exist_ok=True, parents=True)
    (gallery / "styles.css").write_text((source / "styles.css").read_text())
    jsdata = (source / "gallery.js").read_text()
    if pilot:
        jsdata = jsdata.replace("stem/stem_0012/cutoff/2", "stem/stem_0012/cutoff/0")
    (gallery / "gallery.js").write_text(jsdata)
    page = (
        (source / "index.html")
        .read_text()
        .replace(
            "STEM im Vergleich",
            "Fourier und LaMa" if not pilot else "Startwerte der Netze",
        )
    )
    explanation = "Die Restbild-Variante zieht die zeilenweise zentrierte Gitterschätzung von den sichtbaren Messungen ab. LaMa ergänzt den Rest. Danach wird das Modellgitter addiert. Erkennt Fourier kein ausreichend stabiles Gitter, bleibt LaMa unverändert. Der feste 50/50-Vergleich mittelt die beiden fertigen Bilder."
    page = re.sub(r"<p>DLBlend Ø .*?</p>", "<p>" + explanation + "</p>", page)
    page = page.replace(
        "Der Vergleich mit gleichem Aufwand heißt Diffusion 4 × 10.",
        "Ein geändertes Startbild bedeutet keine erneute Anpassung der Netzgewichte.",
    )
    if not pilot:
        page = page.replace(
            "Die eigenständige Diffusion verwendet acht Stichproben mit jeweils 50 Schritten.",
            "",
        )
    note = (
        "Replikat 0 · Die U-Net-Füllung mit Fourier weicht von der Vorverarbeitung beim Training ab."
        if pilot
        else "Auf 19 Kacheln aus zwei Aufnahmen. Weniger Pixelfehler bedeutet noch keine richtige Gitterlage."
    )
    page = re.sub(
        r'<p class="annotation">DLBlend Ø .*?</p>',
        '<p class="annotation">' + note + "</p>",
        page,
    )
    (gallery / "index.html").write_text(page)


def run(src, root, lab, fort, scope):
    start = time.monotonic()
    manifest, cases = data.load(src / "challenge/data", src / "runs/issue-93/dataset")
    assert manifest == EXPECTED and len(cases) == 3660
    pilot = scope == "starts"
    out = root / ("nn-starts" if pilot else "fourlama")
    gallery = out / "galerie"
    frame(gallery, root, pilot)
    names = dict(list(LABELS.items())[: (11 if pilot else 7)])
    if pilot:
        names.pop("regionprobe_lama")
    catalog = dict(
        cases=[], methods=[dict(id=n, label=label) for n, label in names.items()]
    )
    rows = []
    for f in range(5):
        tokens = {n: setup(root, n, f)[2] for n in ("lama", "diffusion", "unet")}
        cal = {}
        extra = read(root / "repeat" / f"fold{f}.json")
        for role in ("calibration", "validation"):
            for c in selected(cases, "focus", f, role):
                if pilot and c.replicate != 0:
                    continue
                x, preds, peaks = load(root, lab, fort, c, f, tokens, role, pilot)
                if role == "calibration":
                    for n, p in preds.items():
                        cal.setdefault(n, Calibrator("distance")).update(
                            x, p, c.truth, c.holdout, c.image_id, c.group_id
                        )
                    continue
                assert c.fold == f and set(preds) == set(cal)
                if not pilot:
                    n = "regionprobe_lama"
                    with np.load(
                        root / "repeat/means" / (c.case_id + ".npz"), allow_pickle=False
                    ) as z:
                        im = x.image.copy()
                        im[x.mask] = z[n]
                    preds[n] = checked_prediction(x, Prediction(im))
                    cal[n] = Calibrator.from_state(extra["states"][n])
                assert set(preds) == set(names)
                if pilot:
                    refs = read(root / "pilot-self" / f"fold{f}.json")["rows"]
                else:
                    refs = (
                        read(root / "focus/avg-audit/cases" / (c.case_id + ".json"))[
                            "rows"
                        ]
                        + extra["rows"]
                    )
                ref = {r["method"]: r for r in refs if r["case_id"] == c.case_id}
                means, sds, table = {}, {}, {}
                for n, p in preds.items():
                    sd = checked_array(cal[n].predict(x, p), x, "std", sigma=True)
                    m = metrics(c, p.mean, sd)
                    m.update(structure(c.truth, c.holdout, p.mean))
                    if n in ref:
                        for k in ("nrmse", "ssim", "crps", "grad4_error", "mid_error"):
                            assert m[k] == ref[n][k] or abs(m[k] - ref[n][k]) < 1e-8, (
                                n,
                                k,
                                c.case_id,
                            )
                    rows.append(
                        dict(
                            method=n,
                            fold=f,
                            case_id=c.case_id,
                            mask_kind=c.mask_kind,
                            image_id=c.image_id,
                            dataset=c.dataset,
                            rep=c.replicate,
                            peaks=peaks,
                            **m,
                        )
                    )
                    means[n], sds[n], table[n] = p.mean, sd, m
                dest = gallery / "data" / (c.case_id.replace("/", "_") + ".js")
                export(dest, c, x, means, sds, table, names)
                catalog["cases"].append(
                    dict(
                        id=c.case_id,
                        tile=c.image_id,
                        mask=c.mask_kind,
                        rep=c.replicate,
                        file=str(dest.relative_to(gallery)),
                    )
                )
                cal.pop("regionprobe_lama", None)
        save_json(
            out / f"fold{f}.json",
            dict(
                manifest=manifest,
                source=checksum(__file__),
                tokens=tokens,
                states={n: v.state() for n, v in cal.items()},
                rows=[r for r in rows if r["fold"] == f],
            ),
        )
        print("fold", f, len(rows), round(time.monotonic() - start, 1), flush=True)
    assert (
        len(rows)
        == len({(r["method"], r["case_id"]) for r in rows})
        == len(names) * (38 if pilot else 190)
    )
    catalog["cases"].sort(key=lambda row: (row["tile"], row["mask"], row["rep"]))
    js(gallery / "catalog.js", "STEM_CATALOG", catalog)
    result = {}
    for mask in ("lakes", "cutoff"):
        result[mask] = {}
        for tag in ("all", "fit", "fallback"):
            selected_rows = [
                r
                for r in rows
                if r["mask_kind"] == mask
                and (tag == "all" or (tag == "fit") == bool(r["peaks"]))
            ]
            result[mask][tag] = sub = group(selected_rows)
            for name, v in sub.items():
                print(
                    mask,
                    tag,
                    name,
                    v["n"],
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
    save_json(out / "summary.json", result)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for arg in ("src", "root", "lab", "fort"):
        p.add_argument(arg, type=Path)
    p.add_argument("scope", choices=["grid", "starts"])
    run(**vars(p.parse_args()))
