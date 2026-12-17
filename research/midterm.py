"""Issue #31. Read frozen Full runs, then draw four local figures without refitting."""

import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np
from matplotlib import colormaps, rc_context
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.colors import ListedColormap
from matplotlib.figure import Figure
from matplotlib.patches import Rectangle

from research.equal_train import case_hash
from research.lookup_oof import dataset, identity, mean_hash, read, settings
from research.nlm_paths import _aggregate
from trustfill import runner
from trustfill.adapters import checked_array, make_input
from trustfill.api import DATASETS, MASKS, Prediction
from trustfill.calibration import Calibrator
from trustfill.metrics import evaluate
from trustfill.outputs import _framework
from trustfill.report import _finite
from trustfill.storage import checksum, digest, save_json

FIELDS = ("nrmse", "crps", "coverage_90")
FOLDS = range(5)
BANDS = (1, 5, 9, 17, 33)
FOCUS = "strongweight"


def checked_rows(rows, name, expected, calibration, *, kind="constant"):
    """Match every validation pair. Native runs also carry the per-fold calibration ID."""
    pairs = {}
    for row in rows:
        if row["method"] != name:
            continue
        key = row["case_id"]
        if (
            key not in expected
            or key in pairs
            or any(row[k] != v for k, v in expected[key].items())
            or row["status"] != "ok"
            or row["mode"] != "full"
            or row["calibration"] != kind
            or (kind == "constant" and row["calibration_id"] != calibration[row["fold"]])
            or any(not _finite(row.get(k)) for k in FIELDS)
            or min(row["nrmse"], row["crps"]) < 0
            or not 0 <= row["coverage_90"] <= 1
        ):
            raise ValueError(f"{name}: invalid or duplicate result for {key}")
        pairs[key] = row
    if pairs.keys() != expected.keys():
        raise ValueError(f"{name}: incomplete Full run")
    return pairs


def collect(cases, methods, roots):
    """Check portable run metadata without importing the adapters that made it."""
    spec = settings()
    expected = {c.case_id: dict(identity(c, spec["seed"]), n_holdout=int(c.holdout.sum())) for c in cases}
    runs, scores, sources = {}, {}, {}
    framework = None
    for folder in dict.fromkeys(m["run"] for m in methods.values()):
        found = {(root / folder).resolve() for root in roots if (root / folder / "run.json").is_file()}
        if len(found) != 1:
            raise ValueError(f"Expected exactly one directory for {folder}")
        run = found.pop()
        info, splits = read(run / "run.json"), read(run / "splits.json")
        cfg = info["config"]
        fingerprint = digest({k: info[k] for k in ("manifest", "config", "models", "software", "folds")})
        signature = _framework(info)
        if (
            info["manifest"] != spec["manifest"]
            or info["folds"] != list(FOLDS)
            or cfg["mode"] != "full"
            or cfg["seed"] != spec["seed"]
            or run.name != "full-" + fingerprint[:16]
            or (framework is not None and signature != framework)
        ):
            raise ValueError(f"{folder}: incompatible run")
        framework = signature
        for k in FOLDS:
            for role, part in runner.split(cases, cfg, k).items():
                if splits[str(k)][role] != {
                    "groups": sorted({c.group_id for c in part}),
                    "cases": [c.case_id for c in part],
                }:
                    raise ValueError(f"{folder}: incompatible {role} split")
        rows = read(run / "results.json")
        sources[folder] = {
            "commit": info["environment"]["commit"],
            "results_sha256": checksum(run / "results.json"),
        }
        for name, m in methods.items():
            if m["run"] != folder:
                continue
            if (
                m["kind"] not in ("single", "stem", "ensemble")
                or cfg["methods"][name]["calibration"] != "constant"
            ):
                raise ValueError(f"Invalid method or calibration for {name}")
            calibration = {}
            for k in FOLDS:
                state = read(run / name / str(k) / "calibration.json")
                if (
                    state["kind"] != "constant"
                    or state["failed_channels"]
                    or state["cases"] != len(splits[str(k)]["calibration"]["cases"])
                ):
                    raise ValueError(f"{name}: incomplete calibration")
                calibration[k] = digest(state)
            scope = {i: v for i, v in expected.items() if m["kind"] != "stem" or v["dataset"] == "stem"}
            scores[name] = checked_rows(rows, name, scope, calibration)
            runs[name] = run
    return runs, scores, sources


def summarize(rows, fields=FIELDS):
    cells, n, pixels, *values = _aggregate(rows)
    return dict(cells=cells, n=n, pixels=pixels, **dict(zip(fields, values, strict=True)))


def compare(cases, pairs):
    groups = defaultdict(list)
    for c in cases:
        if c.case_id not in pairs:  # STEM specialist
            continue
        r = pairs[c.case_id]
        item = c, r["n_holdout"], [r[k] for k in FIELDS]
        groups[f"{c.dataset}/{c.mask_kind}"].append(item)
        for fold in ("full", str(c.fold)):
            groups[fold].append(item)
            if c.dataset != "stem":
                groups[fold + "/no_stem"].append(item)
            groups[fold + ("/cutoff" if c.mask_kind == "cutoff" else "/no_cutoff")].append(item)
            if c.mask_kind == "cutoff" and c.dataset == "stem":
                groups[fold + "/stem_cutoff"].append(item)
    return {key: summarize(group) for key, group in groups.items()}


def paired_distance(rows, name, original):
    """The #32 comparison reuses the Full means and only replaces sigma."""
    identity_keys = ("fold", "dataset", "image_id", "group_id", "mask_kind", "replicate")
    same = (*identity_keys, "n_holdout", "data_range", "nrmse")
    expected = {key: {k: row[k] for k in same} for key, row in original.items()}
    return checked_rows(rows, name + "_distance", expected, None, kind="distance")


def distance_results(folder, cases, methods, runs, scores):
    choices = {checksum(p): p for p in folder.glob("calibration-*.json")}
    stats, sources, focus = {}, {}, None
    for sub in dict.fromkeys(m["distance"] for m in methods.values() if "distance" in m):
        path = folder / sub
        report = read(path / "summary.json")
        if report["choice_sha256"] not in choices:
            raise ValueError(f"{sub}: missing matching calibration file")
        choice = read(choices[report["choice_sha256"]])
        if (
            report["manifest"] != settings()["manifest"]
            or choice["manifest"] != report["manifest"]
            or report["case_ids_sha256"] != case_hash(cases)
        ):
            raise ValueError(f"{sub}: different manifest or cases")
        rows = read(path / "cases.json")
        sources[sub] = {
            "choice_sha256": report["choice_sha256"],
            "cases_sha256": checksum(path / "cases.json"),
        }
        for name, cfg in methods.items():
            if cfg.get("distance") != sub:
                continue
            model, selected = report["models"][name], choice["methods"][name]
            if (
                model["run_sha256"] != checksum(runs[name] / "run.json")
                or selected["run_sha256"] != model["run_sha256"]
                or model["results_sha256"] != checksum(runs[name] / "results.json")
            ):
                raise ValueError(f"{name}: different Full source")
            for fold in FOLDS:
                record = selected["folds"][str(fold)]
                if (
                    record["calibration_fold"] != (fold + 1) % 5
                    or record["selected"] != "distance"
                    or record["states"]["distance"]["kind"] != "distance"
                    or record["states"]["constant"]
                    != read(runs[name] / name / str(fold) / "calibration.json")
                ):
                    raise ValueError(f"{name}: incompatible calibration for fold {fold}")
            pairs = paired_distance(rows, name, scores[name])
            stats[name] = compare(cases, pairs)
            reference = report["study"]["all/all"][name + "_distance"]
            if any(abs(stats[name]["full"][k] - reference[k]) > 1e-14 for k in FIELDS):
                raise ValueError(f"{name}: inconsistent distance scores")
            if name == FOCUS:
                focus = (pairs, selected["folds"], report)
    if focus is None:
        raise ValueError(f"Missing distance comparison for {FOCUS}")
    return stats, sources, focus


def leaders(stats, methods, cell):
    ranking = sorted(
        (stats[name][cell]["nrmse"], name)
        for name, m in methods.items()
        if m["kind"] != "ensemble" and cell in stats[name]
    )
    (a, first), (b, second) = ranking[:2]
    return {"first": first, "second": second, "nrmse": a, "gap": b - a, "close": b <= 1.01 * a}


def examples(cases):
    pool = [c for c in cases if c.dataset == "pfm_amplitude" and c.fold == 1 and c.replicate == 0]
    image = min(pool, key=lambda c: (np.isnan(c.truth).sum(), c.image_id)).image_id
    return [
        next(c for c in pool if c.image_id == image and c.mask_kind == mask)
        for mask in ("scan_lines", "cutoff")
    ]


def diagnostics(cases, run, pairs, adaptive, folds):
    """Replay the two frozen calibrations on a single mean in each paired case."""
    chosen = examples(cases)
    ids = [c.case_id for c in chosen]
    models = {int(k): Calibrator.from_state(r["states"]["distance"]) for k, r in folds.items()}
    seed = settings()["seed"]
    bands, maps, hashes, ncut = defaultdict(list), {}, {}, 0
    excluded = {"short": 0, "missing_band": 0}
    for c in cases:
        key, h = c.case_id, c.holdout
        row = pairs[key]
        with np.load(run / FOCUS / str(c.fold) / f"{key}.npz", allow_pickle=False) as z:
            mean = z["mean"]
            hashes[key] = mean_hash(mean)
            if key not in ids and c.mask_kind != "cutoff":
                continue
            std = z["std"]
            if json.loads(str(z["row"])) != row:
                raise ValueError(f"Unpaired prediction for {key}")
        span = row["data_range"]
        if not (np.isfinite(std[h]).all() and (std[h] > 0).all() and np.ptp(std[h]) == 0):
            raise ValueError(f"Expected constant positive sigma for {key}")
        x = make_input(c, {}, seed)
        distance = checked_array(models[c.fold].predict(x, Prediction(mean)), x, "std", sigma=True)
        if key in ids:
            for sd, ref in ((std, row), (distance, adaptive[key])):
                metrics = evaluate(c.truth, h, mean, sd)
                if any(metrics[k] != ref[k] for k in (*FIELDS, "data_range")):
                    raise ValueError(f"Example metrics differ for {key}")
            maps[c.mask_kind] = (c.truth, h, mean, std, distance)
        if c.mask_kind == "cutoff":
            ncut += 1
            if runner.cutoff_profile(c, Prediction(mean), std, span) != row["cutoff"]:
                raise ValueError(f"Inconsistent cutoff profile for {key}")
            if tuple(b["first"] for b in row["cutoff"]) != BANDS:
                # Even a long cutoff can skip a whole band due to the original mask.
                excluded["short" if row["cutoff"][-1]["last"] < BANDS[-1] else "missing_band"] += 1
                continue
            depth = np.arange(len(h))[:, None] - np.nonzero(h)[0].min() + 1
            for b in row["cutoff"]:
                zone = h & (depth >= b["first"]) & (depth <= b["last"])
                values = [b["nrmse"]]
                for sd in (std, distance):
                    metrics = evaluate(c.truth, zone, mean, sd)
                    sigma = np.maximum(sd[zone].astype(float) / span, 1e-6).mean()
                    values.extend((sigma, metrics["coverage_90"], metrics["crps"]))
                bands[b["first"]].append((c, b["n"], values))
    curves = {}
    for scope in ("all", "no_stem"):
        curves[scope] = []
        for k in BANDS:
            rows = [x for x in bands[k] if scope == "all" or x[0].dataset != "stem"]
            values = summarize(
                rows,
                (
                    "nrmse",
                    "sigma",
                    "coverage_90",
                    "crps",
                    "sigma_distance",
                    "coverage_distance",
                    "crps_distance",
                ),
            )
            curves[scope].append(dict(values, first=k))
    detail = [
        {
            **{k: pairs[i][k] for k in ("case_id", "n_holdout", *FIELDS)},
            "coverage_distance": adaptive[i]["coverage_90"],
        }
        for i in ids
    ]
    profile = {
        "examples": detail,
        "cutoff_cases": ncut,
        "excluded": excluded,
        "depth": curves,
        "strongweight_means_sha256": digest(hashes),
    }
    return profile, [maps[c.mask_kind] for c in chosen]


def analyze(source, root, methods, roots, finalists):
    cases = dataset(source, root)
    runs, scores, sources = collect(cases, methods, roots)
    stats = {name: compare(cases, pairs) for name, pairs in scores.items()}
    keys = [f"{d}/{m}" for d in DATASETS for m in MASKS]
    cells = {key: leaders(stats, methods, key) for key in keys}
    distance, comparisons, (adaptive, folds, reference) = distance_results(
        finalists, cases, methods, runs, scores
    )
    detail, maps = diagnostics(cases, runs[FOCUS], scores[FOCUS], adaptive, folds)
    if detail["strongweight_means_sha256"] != reference["models"][FOCUS]["means_sha256"]:
        raise ValueError("Strongweight means differ from the distance comparison")
    for scope, subset in (("all", "all/all"), ("no_stem", "all/without_stem")):
        for b in detail["depth"][scope]:
            refs = reference["common_depth"][str(b["first"])][subset]
            for name, cov, crps in (
                (FOCUS, "coverage_90", "crps"),
                (FOCUS + "_distance", "coverage_distance", "crps_distance"),
            ):
                ref = refs[name]
                if b["n"] != ref["cases"] or any(
                    abs(b[k] - ref[v]) > 1e-14
                    for k, v in (("nrmse", "nrmse"), (cov, "coverage_90"), (crps, "crps"))
                ):
                    raise ValueError(f"{name}: inconsistent {scope} depth profile")
    return dict(
        manifest=settings()["manifest"],
        case_hash=case_hash(cases),
        sources=sources,
        methods=methods,
        stats=stats,
        distance=distance,
        comparisons=comparisons,
        inference_s={n: sum(r["inference_s"] for r in rows.values()) for n, rows in scores.items()},
        cells=cells,
        **detail,
    ), maps


INK, SLATE, BLUE, RUST = "#102C42", "#40586B", "#00648D", "#AB4414"
MIST, RULE = "#EBF2F6", "#C9D7DE"
CHANNELS = ("AFM-Höhe", "PFM-Amplitude", "Topografie", "KPFM", "STEM")
MASK_NAMES = ("Scanzeilen", "Streifen", "Große Lücken", "Kleine Löcher", "Einzelpixel", "Scanabbruch")


def dec(x, digits=1):
    return f"{x:.{digits}f}".replace(".", ",")


def count(n):
    return f"{n:,}".replace(",", ".")


def text(f, x, y, msg, size=15, color=INK, bold=False, align="left"):
    f.text(x, y, msg, fontsize=size, color=color, ha=align, va="center", weight="bold" if bold else "normal")


def rect(f, x, y, w, h, color):
    f.add_artist(Rectangle((x, y), w, h, transform=f.transFigure, fc=color, lw=0, zorder=-1))


def page(i, topic, title, caption, note, *, title_size=30):
    f = Figure(figsize=(16, 9))
    text(f, 0.04, 0.944, f"TRUST THE FILL    /    TU 15     ·     {topic.upper()}", 14, BLUE, True)
    text(f, 0.96, 0.944, f"17.12.2026     /     {i:02}   von   04", 14, SLATE, align="right")
    text(f, 0.04, 0.866, title, title_size, INK, True)
    text(f, 0.04, 0.795, caption, 17, SLATE)
    rect(f, 0.04, 0.102, 0.92, 0.002, RULE)
    text(f, 0.04, 0.056, note, 14, SLATE)
    return f


def case_figure(data, maps):
    image = data["examples"][0]["case_id"].split("/")[1].split("_")[-1]
    f = page(
        1,
        "Bildvergleich",
        "Wie weit tragen die letzten Messzeilen?",
        f"PFM-Amplitude {image}   ·   Strongweight   ·   derselbe Mittelwert für beide Streuungen   ·   Farbe in % der Bildspanne",
        "PFM-Bild mit den wenigsten ursprünglichen Fehlpixeln in Fold 1, Wiederholung 0. Fehler und Abdeckung prüfen wir nur auf H.",
    )
    signal = colormaps["viridis"].with_extremes(bad="none")
    error = colormaps["magma"].with_extremes(bad="#E6EBEE")
    mask = ListedColormap(["white", "#DF8414", INK])
    hidden = {"facecolor": "#E6EBEE", "edgecolor": "#748997", "hatch": "////"}
    headers = ("Eingabe", "Maske", "Referenz", "Mittelwert", "|Fehler|", "σ fest", "σ nach Abstand")
    w, step = 0.104, 0.112
    for j, title in enumerate(headers):
        text(f, 0.184 + step * j + w / 2, 0.704, title, 15, {5: RUST, 6: BLUE}.get(j, INK), True, "center")
    for (t, h, mu, sd, distance), row, y, label in zip(
        maps, data["examples"], (0.482, 0.23), ("Zeilenlücken", "Scanabbruch"), strict=True
    ):
        low, high = float(np.nanmin(t)), float(np.nanmax(t))
        scale = 100 / (high - low)
        values = (np.where(h, np.nan, t), h + 2 * np.isnan(t), t, mu, np.abs(t - mu), sd, distance)
        for j, a in enumerate(values):
            ax = f.add_axes([0.184 + step * j, y, w, w * 16 / 9])
            ax.set_axis_off()
            if j == 1:
                ax.imshow(a, cmap=mask, vmin=0, vmax=2, interpolation="nearest")
                ax.add_patch(Rectangle((0, 0), 1, 1, transform=ax.transAxes, fc="none", ec=SLATE, lw=1))
            elif j < 4:
                ax.add_patch(Rectangle((0, 0), 1, 1, transform=ax.transAxes, **hidden, lw=0, zorder=-1))
                im = ax.imshow((a - low) * scale, cmap=signal, vmin=0, vmax=100, interpolation="nearest")
            else:
                err = ax.imshow(
                    np.where(h, a * scale, np.nan), cmap=error, vmin=0, vmax=30, interpolation="nearest"
                )
        text(f, 0.04, y + 0.15, label, 17, BLUE, True)
        text(f, 0.04, y + 0.094, f"{count(row['n_holdout'])} Pixel in H", 14, SLATE)
        text(f, 0.04, y + 0.038, "NRMSE " + dec(row["nrmse"], 4), 15)
        text(f, 0.734, y - 0.027, "Anteil im 90-%-Intervall", 14, SLATE, align="right")
        for j, key, color in ((5, "coverage_90", RUST), (6, "coverage_distance", BLUE)):
            text(
                f, 0.184 + step * j + w / 2, y - 0.027, dec(100 * row[key]) + " %", 15, color, True, "center"
            )
    text(f, 0.13, 0.15, "Maske", 13, INK, True)
    for x, style, label in (
        (0.04, hidden, "verdeckt"),
        (0.183, {"fc": "white", "ec": SLATE}, "sichtbar"),
        (0.26, {"fc": INK}, "M fehlt"),
        (0.33, {"fc": "#DF8414"}, "H geprüft"),
    ):
        f.add_artist(Rectangle((x, 0.139), 0.013, 0.023, transform=f.transFigure, **style))
        text(f, x + 0.018, 0.15, label, 13)
    for x, a, label, ticks in ((0.485, im, "Signal", (0, 50, 100)), (0.787, err, "|Fehler|, σ", (0, 15, 30))):
        text(f, x - 0.018, 0.155, label, 13, align="right")
        cb = f.colorbar(a, cax=f.add_axes([x, 0.153, 0.16, 0.018]), orientation="horizontal", ticks=ticks)
        cb.outline.set_visible(False)
        cb.ax.set_xticklabels(["0 %", f"{ticks[1]} %", ("≥" if a is err else "") + f"{ticks[2]} %"])
        cb.ax.tick_params(labelsize=12, colors=INK, length=0, pad=2)
    return f


def depth_figure(data):
    rows, reduced = data["depth"]["all"], data["depth"]["no_stem"][-1]
    deep = rows[-1]
    old, new = data["stats"][FOCUS]["full"], data["distance"][FOCUS]["full"]
    f = page(
        2,
        "Scanabbruch",
        f"Ab Zeile 33 steigt die Abdeckung von {dec(100 * deep['coverage_90'], 2)} % auf {dec(100 * deep['coverage_distance'], 2)} %",
        f"Strongweight   ·   Streuung je Bild fest vorgegeben → nach Abstand   ·   gleicher Mittelwert   ·   {deep['n']} von {data['cutoff_cases']} Abbrüchen",
        f"CRPS ab Zeile 33   {dec(deep['crps'], 6)} → {dec(deep['crps_distance'], 6)}   (schlechter)       ·       Alle {count(old['n'])} Fälle   {dec(old['crps'], 6)} → {dec(new['crps'], 6)}   (besser)",
    )
    x = np.arange(len(BANDS))
    for j, title in enumerate(("Fehler und Streuung in % der Bildspanne", "Anteil im 90-%-Intervall")):
        left = 0.079 + 0.48 * j
        text(f, left, 0.70, title, 18, INK, True)
        ax = f.add_axes([left, 0.254, 0.396, 0.342])
        ax.spines[:].set_visible(False)
        ax.set_axisbelow(True)
        ax.grid(axis="y", color=RULE)
        ax.tick_params(length=0, pad=6, colors=SLATE, labelsize=14)
        ax.set_xticks(x, ["1–4", "5–8", "9–16", "17–32", "ab 33"])
        ax.set_xlim(-0.49, 4.49)
        if j == 0:
            ax.set(ylim=(0, 16), yticks=range(0, 16, 5))
            for shift, key, color, label in (
                (-0.18, "nrmse", INK, "NRMSE"),
                (0.18, "sigma_distance", BLUE, "σ nach Abstand"),
            ):
                ys = [100 * r[key] for r in rows]
                bars = ax.bar(x + shift, ys, width=0.335, color=color, label=label)
                ax.bar_label(
                    bars, labels=[dec(y) for y in ys], padding=-15, color="white", fontsize=11, weight="bold"
                )
            sigma = 100 * deep["sigma"]
            ax.axhline(sigma, color=RUST, lw=2.8, ls="--", label="σ fest, Ø " + dec(sigma, 2))
        else:
            ax.set(ylim=(59, 98), yticks=range(60, 91, 10), yticklabels=[f"{t} %" for t in range(60, 91, 10)])
            ax.axhline(90, color=INK, lw=2, ls=":", label="Ziel 90 %")
            for key, style, color, label in (
                ("coverage_90", "s--", RUST, "σ fest"),
                ("coverage_distance", "o-", BLUE, "σ nach Abstand"),
            ):
                ys = [100 * r[key] for r in rows]
                ax.plot(x, ys, style, color=color, lw=3, ms=10, markeredgecolor="white", label=label)
                for k, y in enumerate(ys):
                    above = (k == 0) == (key == "coverage_90")
                    ax.annotate(
                        dec(y, 2) + " %",
                        (k, y),
                        xytext=(0, 7 if above else -20),
                        textcoords="offset points",
                        ha="center",
                        color=color,
                        weight="bold",
                        size=13,
                        bbox={"facecolor": "white", "edgecolor": "none", "pad": 0.3},
                    )
        ax.legend(
            loc="lower center",
            bbox_to_anchor=(0.5, 1.01),
            ncol=3,
            frameon=False,
            fontsize=13,
            columnspacing=1.1,
            handlelength=1.7,
            handletextpad=0.5,
            labelcolor=INK,
        )
    text(f, 0.51, 0.18, "Zeilen ab der ersten verdeckten Scanzeile", 15, INK, True, "center")
    text(
        f,
        0.51,
        0.135,
        f"Alle fünf Kanäle zählen gleich. Ohne STEM ({reduced['n']} Fälle) steigt die Abdeckung ab Zeile 33 von {dec(100 * reduced['coverage_90'], 2)} % auf {dec(100 * reduced['coverage_distance'], 2)} %.",
        14,
        SLATE,
        align="center",
    )
    return f


def matrix_figure(data):
    cells, methods = data["cells"], data["methods"]
    ties = sum(c["close"] for c in cells.values())
    close = sum(cells[f"{d}/cutoff"]["close"] for d in DATASETS)
    f = page(
        3,
        "Einzelverfahren",
        f"Bei Scanabbruch sind {close} von 5 Vergleichen knapp",
        "Kleinste NRMSE je Zelle und absoluter Abstand Δ zu Platz 2   ·   alle Folds   ·   fünf Wiederholungen pro Bild",
        f"≈ gleichauf in {ties} von 30 Zellen (≤ 1 % vor Rundung, kein Signifikanztest). Fourier nur auf STEM, 19 Kacheln aus zwei Frames.",
    )
    w = 0.795 / 6
    for j, title in enumerate(MASK_NAMES):
        text(f, 0.165 + w * (j + 0.5), 0.70, title, 15, INK, True, "center")
    for i, d in enumerate(DATASETS):
        y = 0.608 - i * 0.105
        n = data["stats"]["axes"][d + "/" + MASKS[0]]["n"]
        text(f, 0.04, y + 0.016, CHANNELS[i], 15, INK, True)
        text(f, 0.04, y - 0.02, f"{n} Fälle je Zelle", 13, SLATE)
        for j, m in enumerate(MASKS):
            c = cells[d + "/" + m]
            x = 0.165 + w * (j + 0.5)
            label = methods[c["first"]]["label"]
            if c["close"]:
                short = {"harmonic": "Harm.", "patch_smooth": "Glätt.", "patch": "Patch"}
                label = " ≈ ".join(
                    short.get(name, methods[name]["label"]) for name in (c["first"], c["second"])
                )
            gap = "<0,0001" if 0 < c["gap"] < 1e-4 else dec(c["gap"], 4)
            rect(f, x - w / 2 + 0.002, y - 0.049, w - 0.004, 0.098, "#FDF0DC" if c["close"] else MIST)
            text(
                f, x, y + 0.018, label, 14 if c["close"] else 16, RUST if c["close"] else BLUE, True, "center"
            )
            text(f, x, y - 0.021, f"{dec(c['nrmse'], 4)}  Δ{gap}", 13, INK, align="center")
    return f


def ranking_figure(data):
    methods, stats, distance = data["methods"], data["stats"], data["distance"]
    base, mix = (distance[n]["full/no_stem"]["nrmse"] for n in ("harmonic", FOCUS))
    f = page(
        4,
        "Verfahrensvergleich",
        f"Ohne STEM: Strongweight {dec(100 * (1 - mix / base))} % geringere NRMSE als Harmonisch",
        "Strongweight liegt in allen fünf Folds vor harmonischer Interpolation   ·   kleinere Werte sind besser",
        "CRPS nur bei gleicher Streuungsmethode vergleichen. Bestwerte je Block fett. Fold 1 ist die zweite Rotation.",
        title_size=27.5,
    )
    scopes = ("full", "full/no_stem", "1", "1/no_stem")
    x0, w = 0.285, 0.675 / len(scopes)
    for j, scope in enumerate(scopes):
        x = x0 + w * (j + 0.5)
        label = ("Alle Folds" if j < 2 else "Fold 1") + (" ohne STEM" if j % 2 else "")
        text(f, x, 0.728, label, 15, BLUE, True, "center")
        text(f, x, 0.691, f"{count(stats['axes'][scope]['n'])} Fälle", 13, SLATE, align="center")
        for idx, field in enumerate(("NRMSE", "CRPS")):
            text(f, x + w * (idx - 0.5) / 2, 0.651, field, 13, SLATE, True, "center")
        if j:
            rect(f, x - w / 2, 0.125, 0.0013, 0.62, RULE)

    # Sort displayed ties alphabetically, never by hidden precision.
    blocks = (
        (distance, "Streuung nach Abstand zur nächsten Messung", BLUE, MIST),
        (stats, "Feste Streuung je Bild", RUST, "#FDF0DC"),
    )
    nrows = sum(methods[n]["kind"] != "stem" for block, *_ in blocks for n in block)
    h, top = 0.501 / (nrows + 2.4), 0.626
    for block, title, color, tint in blocks:
        all_names = [n for n in block if methods[n]["kind"] != "stem"]
        rect(f, 0.04, top - 1.2 * h, 0.92, 1.2 * h, tint)
        text(f, 0.05, top - 0.6 * h, title, 14, color, True)
        top -= 1.2 * h
        for kind, group in (("single", "Einzelverfahren"), ("ensemble", "Ensembles")):
            names = sorted(
                (n for n in all_names if methods[n]["kind"] == kind),
                key=lambda n: (round(block[n]["full"]["nrmse"], 4), methods[n]["label"]),
            )
            if not names:
                continue
            if "lookup" in names or "selector" in names:
                group += "\nund Auswahl"
            text(f, 0.05, top - h * len(names) / 2, group, 13, SLATE, True)
            if kind == "ensemble":
                rect(f, 0.04, top, 0.92, 0.0016, RULE)
            for i, name in enumerate(names):
                text(f, 0.16, top - h * (i + 0.5), methods[name]["label"], 14, INK, True)
            for j, scope in enumerate(scopes):
                for idx, field in enumerate(("nrmse", "crps")):
                    cx = x0 + w * (j + 0.25 + 0.5 * idx)
                    best = min(round(block[n][scope][field], 4) for n in all_names)
                    for i, name in enumerate(names):
                        v = round(block[name][scope][field], 4)
                        text(
                            f,
                            cx,
                            top - h * (i + 0.5),
                            dec(v, 4),
                            14,
                            color if v == best else INK,
                            v == best,
                            "center",
                        )
            top -= h * len(names)
    return f


def draw(out, data, maps):
    out.mkdir(parents=True, exist_ok=True)
    names = ("01-faelle", "02-scanabbruch", "03-einzelverfahren", "04-rangliste")
    with (
        rc_context({"pdf.fonttype": 42}),
        PdfPages(out / "Zwischenstand.pdf", metadata={"CreationDate": None}) as pdf,
    ):
        for name, f in zip(
            names,
            (case_figure(data, maps), depth_figure(data), matrix_figure(data), ranking_figure(data)),
            strict=True,
        ):
            f.savefig(out / f"{name}.png", dpi=200)
            f.savefig(out / f"{name}.pdf", dpi=200, metadata={"CreationDate": None})
            pdf.savefig(f, dpi=200)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--root", type=Path, required=True, help="Local prepared v3 dataset and output root")
    parser.add_argument(
        "--runs", type=Path, nargs="+", required=True, help="Parent directories of the Full runs"
    )
    parser.add_argument("--config", type=Path, default=Path("configs/midterm.json"))
    parser.add_argument(
        "--finalists", type=Path, required=True, help="Local #32 comparison and calibration files"
    )
    args = parser.parse_args()
    data, maps = analyze(args.source, args.root, read(args.config), args.runs, args.finalists)
    out = args.root / "midterm"
    save_json(out / "summary.json", data)
    draw(out, data, maps)


if __name__ == "__main__":
    main()
