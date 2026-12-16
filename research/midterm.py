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
from research.lookup_oof import dataset, identity, read, settings
from research.nlm_paths import _aggregate
from trustfill import runner
from trustfill.api import DATASETS, MASKS, Prediction
from trustfill.metrics import evaluate
from trustfill.outputs import _framework
from trustfill.report import _finite
from trustfill.storage import checksum, digest, save_json

FIELDS = ("nrmse", "crps", "coverage_90")
FOLDS = range(5)
BANDS = (1, 5, 9, 17, 33)


def checked_rows(rows, name, expected, calibration):
    """Match every validation pair, including its fold, seed, H and calibration."""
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
            or row["calibration"] != "constant"
            or row["calibration_id"] != calibration[row["fold"]]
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


def diagnostics(cases, run, pairs):
    """Use only the two preselected examples and Cutoff cases with all five bands."""
    chosen = examples(cases)
    ids = [c.case_id for c in chosen]
    bands, maps, ncut = defaultdict(list), {}, 0
    excluded = {"short": 0, "missing_band": 0}
    for c in cases:
        key, h = c.case_id, c.holdout
        row = pairs[key]
        if key not in ids and c.mask_kind != "cutoff":
            continue
        with np.load(run / "wavelet" / str(c.fold) / f"{key}.npz", allow_pickle=False) as z:
            mean, std = z["mean"], z["std"]
            if json.loads(str(z["row"])) != row:
                raise ValueError(f"Unpaired prediction for {key}")
        span = row["data_range"]
        if not (np.isfinite(std[h]).all() and (std[h] > 0).all() and np.ptp(std[h]) == 0):
            raise ValueError(f"Expected constant positive sigma for {key}")
        if key in ids:
            metrics = evaluate(c.truth, h, mean, std)
            if any(metrics[k] != row[k] for k in (*FIELDS, "data_range")):
                raise ValueError(f"Example metrics differ for {key}")
            maps[c.mask_kind] = (c.truth, h, mean, std)
        if c.mask_kind == "cutoff":
            ncut += 1
            if runner.cutoff_profile(c, Prediction(mean), std, span) != row["cutoff"]:
                raise ValueError(f"Inconsistent cutoff profile for {key}")
            if tuple(b["first"] for b in row["cutoff"]) != BANDS:
                # Even a long cutoff can skip a whole band due to the original mask.
                excluded["short" if row["cutoff"][-1]["last"] < BANDS[-1] else "missing_band"] += 1
                continue
            sigma = max(float(std[h][0]) / span, 1e-6)
            for b in row["cutoff"]:
                bands[b["first"]].append((c, b["n"], [b["nrmse"], sigma, b["coverage_90"]]))
    curves = {}
    for scope in ("all", "no_stem"):
        curves[scope] = []
        for k in BANDS:
            rows = [x for x in bands[k] if scope == "all" or x[0].dataset != "stem"]
            values = summarize(rows, ("nrmse", "sigma", "coverage_90"))
            curves[scope].append(dict(values, first=k))
    detail = [{k: pairs[i][k] for k in ("case_id", "n_holdout", *FIELDS)} for i in ids]
    profile = {"examples": detail, "cutoff_cases": ncut, "excluded": excluded, "depth": curves}
    return profile, [maps[c.mask_kind] for c in chosen]


def analyze(source, root, methods, roots):
    cases = dataset(source, root)
    runs, scores, sources = collect(cases, methods, roots)
    stats = {name: compare(cases, pairs) for name, pairs in scores.items()}
    keys = [f"{d}/{m}" for d in DATASETS for m in MASKS]
    cells = {key: leaders(stats, methods, key) for key in keys}
    detail, maps = diagnostics(cases, runs["wavelet"], scores["wavelet"])
    return dict(
        manifest=settings()["manifest"],
        case_hash=case_hash(cases),
        sources=sources,
        methods=methods,
        stats=stats,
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


def page(i, topic, title, caption, note):
    f = Figure(figsize=(16, 9))
    text(f, 0.04, 0.944, f"TRUST THE FILL    /    TU 15     ·     {topic.upper()}", 14, BLUE, True)
    text(f, 0.96, 0.944, f"17.12.2026     /     {i:02}   von   04", 14, SLATE, align="right")
    text(f, 0.04, 0.866, title, 30, INK, True)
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
        f"PFM-Amplitude {image}   ·   Wavelet nach harmonischer Interpolation   ·   Farbe in % der Bildspanne   ·   90-%-Intervalle",
        "PFM-Bild mit den wenigsten ursprünglichen Fehlpixeln in Fold 1, Wiederholung 0. Fehler und Abdeckung prüfen wir nur auf H.",
    )
    signal = colormaps["viridis"].with_extremes(bad="none")
    error = colormaps["magma"].with_extremes(bad="#E6EBEE")
    mask = ListedColormap(["white", "#DF8414", INK])
    hidden = {"facecolor": "#E6EBEE", "edgecolor": "#748997", "hatch": "////"}
    headers = ("Eingabe", "Maske", "Referenz", "Mittelwert", "|Fehler|", "Streuung σ")
    w = 0.123
    for j, title in enumerate(headers):
        text(f, 0.18 + 0.131 * j + w / 2, 0.714, title, 16, INK, True, "center")
    for (t, h, mu, sd), row, y, label in zip(
        maps, data["examples"], (0.452, 0.205), ("Zeilenlücken", "Scanabbruch"), strict=True
    ):
        low, high = float(np.nanmin(t)), float(np.nanmax(t))
        scale = 100 / (high - low)
        values = (np.where(h, np.nan, t), h + 2 * np.isnan(t), t, mu, np.abs(t - mu), sd)
        for j, a in enumerate(values):
            ax = f.add_axes([0.18 + 0.131 * j, y, w, w * 16 / 9])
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
        text(f, 0.04, y + 0.186, label, 17, BLUE, True)
        text(f, 0.04, y + 0.135, f"{count(row['n_holdout'])} Pixel in H", 14, SLATE)
        text(f, 0.04, y + 0.084, "NRMSE " + dec(row["nrmse"], 4), 15)
        text(f, 0.04, y + 0.033, dec(100 * row["coverage_90"]) + " % gedeckt", 15)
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
    all_rows, reduced = data["depth"]["all"], data["depth"]["no_stem"]
    n = all_rows[0]["n"]
    f = page(
        2,
        "Scanabbruch",
        "Der Fehler steigt. Die Streuung ist je Bild fest kalibriert.",
        f"Wavelet   ·   {n} von {data['cutoff_cases']} Abbrüchen mit Prüfwerten in allen fünf Tiefenbereichen   ·   alle Folds",
        f"Alle fünf Kanäle zählen gleich. Ohne STEM ({reduced[0]['n']} Fälle) sinkt die Abdeckung von {dec(100 * reduced[0]['coverage_90'])} % auf {dec(100 * reduced[-1]['coverage_90'])} %.",
    )
    x = np.arange(len(BANDS))
    for j, title in enumerate(("Fehler und Streuung in % der Bildspanne", "Anteil im 90-%-Intervall")):
        left = 0.085 + 0.48 * j
        text(f, left, 0.682, title, 18, INK, True)
        ax = f.add_axes([left, 0.238, 0.385, 0.373])
        ax.spines[:].set_visible(False)
        ax.grid(axis="y", color=RULE)
        ax.tick_params(length=0, pad=7, colors=SLATE, labelsize=14)
        ax.set_xticks(x, ["1–4", "5–8", "9–16", "17–32", "ab 33"])
        ax.set_xlabel("Zeilen ab der ersten verdeckten Scanzeile", labelpad=11, size=14, color=INK)
        ax.set_xlim(-0.35, 4.35)
        if j == 0:
            ax.set(ylim=(0, 16), yticks=range(0, 16, 5))
            ax.axhline(100 * all_rows[0]["sigma"], color=BLUE, lw=3, ls="--")
            ax.text(
                4.27,
                6.6,
                "Mittlere Streuung σ   " + dec(100 * all_rows[0]["sigma"], 2),
                ha="right",
                va="top",
                fontsize=15,
                color=BLUE,
                weight="bold",
            )
            ax.text(4.15, 11.5, "NRMSE", ha="right", va="top", fontsize=15, color=RUST, weight="bold")
            ys = [100 * r["nrmse"] for r in all_rows]
        else:
            ax.set(
                ylim=(55, 102), yticks=range(60, 101, 10), yticklabels=[f"{t} %" for t in range(60, 101, 10)]
            )
            ax.axhline(90, color=BLUE, lw=3, ls="--")
            ax.text(
                4.27, 91.8, "Ziel   90 %", ha="right", va="bottom", fontsize=15, color=BLUE, weight="bold"
            )
            ys = [100 * r["coverage_90"] for r in all_rows]
        ax.plot(x, ys, "o-", color=RUST, lw=3.5, ms=10, markeredgecolor="white", zorder=4)
        for k, y in enumerate(ys):
            down = k == 0 and j == 0
            ax.annotate(
                dec(y) + (" %" if j else ""),
                (k, y),
                xytext=(10 if j and k == 1 else 0, -20 if down else 14),
                zorder=5,
                bbox={"facecolor": "white", "edgecolor": "none", "pad": 0.8},
                textcoords="offset points",
                ha="center",
                color=RUST,
                weight="bold",
                size=15,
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
    stats, methods = data["stats"], data["methods"]
    title = "Rekonstruktionsfehler und Qualität der Unsicherheit"
    caption = "Sortiert nach der NRMSE über alle Folds"
    note = "Fold 1 ist die zweite Rotation. Die Ergebnisse sind lokale Vergleiche auf bekannten Bildern."
    if "fixedweight" in stats and "harmonic" in stats:
        mix, base = stats["fixedweight"], stats["harmonic"]
        gain = 100 * (1 - mix["full"]["nrmse"] / base["full"]["nrmse"])
        title = f"Die feste Mischung senkt die NRMSE um {dec(gain)} %"
        caption = "Gegenüber harmonischer Interpolation über alle Folds"
        cut = mix["full/cutoff"]
        note = (
            f"Nur Scanabbrüche ({cut['n']} Fälle)   ·   NRMSE der festen Mischung {dec(cut['nrmse'], 4)}"
            f"   ·   harmonisch {dec(base['full/cutoff']['nrmse'], 4)}   ·   Fold 1 ist die zweite Rotation."
        )
    f = page(
        4, "Rangliste", title, caption + "   ·   kleiner ist besser   ·   Bestwerte je Gruppe fett", note
    )
    scopes = ("full", "full/no_stem", "1", "1/no_stem")
    w = 0.756 / len(scopes)
    for j, scope in enumerate(scopes):
        x = 0.204 + w * (j + 0.5)
        label = ("Alle Folds" if j < 2 else "Fold 1") + (" ohne STEM" if j % 2 else "")
        text(f, x, 0.721, label, 16, BLUE, True, "center")
        text(f, x, 0.678, f"{count(stats['axes'][scope]['n'])} Fälle", 14, SLATE, align="center")
        for idx, field in enumerate(("NRMSE", "CRPS")):
            text(f, x + w * (idx - 0.5) / 2, 0.63, field, 14, SLATE, True, "center")
        if j:
            rect(f, x - w / 2, 0.13, 0.0013, 0.608, RULE)

    # Break displayed ties alphabetically. Extra ensembles only add rows to this table.
    h = 0.47 / (2 + sum(m["kind"] != "stem" for m in methods.values()))
    y = 0.6 - h / 2
    for kind, title, tint, color in (
        ("single", "Einzelverfahren", MIST, BLUE),
        ("ensemble", "Ensembles und Auswahlverfahren", "#FDF0DC", RUST),
    ):
        names = sorted(
            (n for n, m in methods.items() if m["kind"] == kind),
            key=lambda n: (round(stats[n]["full"]["nrmse"], 4), methods[n]["label"]),
        )
        if not names:
            continue
        rect(f, 0.04, y - h / 2, 0.92, h, tint)
        text(f, 0.05, y, title, 15, color, True)
        y -= h
        for i, name in enumerate(names):
            text(f, 0.05, y - h * i, methods[name]["label"], 15, INK, True)
        for j, scope in enumerate(scopes):
            for idx, field in enumerate(("nrmse", "crps")):
                cx = 0.204 + w * (j + 0.25 + 0.5 * idx)
                values = [round(stats[n][scope][field], 4) for n in names]
                best = min(values)
                for i, v in enumerate(values):
                    text(f, cx, y - h * i, dec(v, 4), 15, color if v == best else INK, v == best, "center")
        y -= h * len(names)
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
    args = parser.parse_args()
    data, maps = analyze(args.source, args.root, read(args.config), args.runs)
    out = args.root / "midterm"
    save_json(out / "summary.json", data)
    draw(out, data, maps)


if __name__ == "__main__":
    main()
