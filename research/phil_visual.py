"""Visual control of the 38-case paired pilot or its follow-up; private, offline files."""

import argparse
import re
from pathlib import Path

import numpy as np
from research.stem_gallery import export, js
from research.stem_raw import cases_at, read

from research.phil_archives import EXPECTED
from trustfill.adapters import checked_array, checked_prediction, make_input
from trustfill.api import Prediction
from trustfill.calibration import Calibrator
from trustfill.metrics import evaluate

PILOT = {
    "regionprobe": "Regionprobe #93",
    "regionprobe_lama": "#93 mit LaMa",
    "regionprobe_all": "#93 mit drei Netzen",
    "lama": "LaMa",
    "px_mix": "Pixel · Mischung",
    "grad_mix": "Struktur · Mischung",
    "two_scale": "Zwei Skalen",
    "grad_hard": "Struktur · Einzelwahl",
    "px_hard": "Pixel · Einzelwahl",
    "regionweight": "Regionweight #76",
    "regionweight_lama": "#76 mit LaMa",
    "regionweight_all": "#76 mit drei Netzen",
    "regionprobe_unet": "#93 mit U-Net",
    "regionprobe_diffusion": "#93 mit Diffusion",
    "janbase_v31_diag": "Janbase v3.1 · Diagnose",
    "fourier": "Fourier #9",
    "ddim_fourier": "Fourier + Diffusion #42",
    "unet": "Residual U-Net",
    "diffusion": "Diffusion 8 × 50",
}
REPEAT = {
    n: PILOT[n]
    for n in (
        "regionprobe",
        "regionprobe_lama",
        "lama",
        "regionweight",
        "regionweight_lama",
    )
}


def run(src, root, kind):
    cases = cases_at(src)
    pilot = kind == "pilot"
    target = root / ("proben" if pilot else "lama-vergleich")
    target.mkdir(exist_ok=True)
    names = PILOT if pilot else REPEAT
    source = root / "vergleich"
    first = "0" if pilot else "2"
    explanation = (
        "Replikat 0. Die Methoden verwenden dieselben sichtbaren Eingabedaten. Die zusätzlichen Netzprognosen wurden auf jeder inneren Prüfmaske neu berechnet. Die Kalibrierung verwendet nur die entsprechende Replik der getrennten Kalibrierbilder. Janbase v3.1 bleibt wegen der früheren servergestützten Variantenwahl von der Auswahl ausgeschlossen."
        if pilot
        else "Je Kachel und Maske gibt es fünf Replikate. Die erste Prüfung verwendete Replikat 0. Mit Replikaten 1 bis 4 prüfen wir, ob sich der Befund unter anderen Masken auf denselben Kacheln hält. Keine neuen unabhängigen Bilder."
    )
    note = (
        "Die Mischung berücksichtigt vier innere Prüfungen. Janbase dient nur der Diagnose."
        if pilot
        else "Mit LaMa gibt es sechs Mitglieder. Die bisherigen Regeln und inneren Prüfungen von #76 und #93 bleiben gleich."
    )
    page = (
        (source / "index.html")
        .read_text()
        .replace(
            "STEM im Vergleich", "Innere Prüfungen" if pilot else "LaMa im Ensemble"
        )
    )
    page = re.sub(r"<p>DLBlend Ø .*?</p>", "<p>" + explanation + "</p>", page)
    page = re.sub(
        r'<p class="annotation">DLBlend Ø .*?</p>',
        '<p class="annotation">' + note + "</p>",
        page,
    )
    if not pilot:
        page = re.sub(r"<p>Die Kaskaden .*?</p>", "", page)
    (target / "index.html").write_text(page)
    (target / "gallery.js").write_text(
        (source / "gallery.js")
        .read_text()
        .replace("stem/stem_0012/cutoff/2", "stem/stem_0012/cutoff/" + first)
    )
    (target / "styles.css").write_text((source / "styles.css").read_text())
    catalog = dict(
        cases=[], methods=[dict(id=n, label=label) for n, label in names.items()]
    )
    for f in range(5):
        dirs = ["pilot-self", "pilot-jan"] if pilot else ["repeat"]
        stats = {}
        cal = {}
        for d in dirs:
            record = read(root / d / f"fold{f}.json")
            assert record["manifest"] == EXPECTED
            for n in names:
                if n not in record["states"]:
                    continue
                if d == "pilot-jan" and n != "janbase_v31_diag":
                    continue
                cal[n] = Calibrator.from_state(record["states"][n])
                for r in record["rows"]:
                    if r["method"] == n:
                        stats[(r["case_id"], n)] = {
                            k: v for k, v in r.items() if k != "metadata"
                        }
        for c in cases:
            if (
                c.fold != f
                or c.mask_kind not in ("lakes", "cutoff")
                or (pilot and c.replicate != 0)
            ):
                continue
            x = make_input(c, {}, 152026)
            means, sds, table = {}, {}, {}
            for d in dirs:
                with np.load(
                    root / d / "means" / (c.case_id + ".npz"), allow_pickle=False
                ) as z:
                    for n in names:
                        if n not in z or n in means:
                            continue
                        a = x.image.copy()
                        a[x.mask] = z[n]
                        p = checked_prediction(x, Prediction(a))
                        sd = checked_array(cal[n].predict(x, p), x, "std", sigma=True)
                        score = stats[(c.case_id, n)]
                        actual = evaluate(c.truth, c.holdout, p.mean, sd)
                        assert all(
                            abs(score[m] - actual[m]) < 1e-8
                            for m in ("nrmse", "crps", "coverage_90")
                        )
                        means[n], sds[n], table[n] = p.mean, sd, score
            assert set(means) == set(names)
            dest = target / "data" / (c.case_id.replace("/", "_") + ".js")
            export(dest, c, x, means, sds, table, names)
            catalog["cases"].append(
                dict(
                    id=c.case_id,
                    tile=c.image_id,
                    mask=c.mask_kind,
                    rep=c.replicate,
                    file=str(dest.relative_to(target)),
                )
            )
        print(f, len(catalog["cases"]), flush=True)
    catalog["cases"].sort(key=lambda row: (row["tile"], row["mask"], row["rep"]))
    assert len(catalog["cases"]) == (38 if pilot else 190)
    js(target / "catalog.js", "STEM_CATALOG", catalog)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("src", type=Path)
    p.add_argument("root", type=Path)
    p.add_argument("kind", choices=["pilot", "repeat"])
    args = p.parse_args()
    run(**vars(args))
