"""Issue #29: diagnose the frozen spreads on matched validation pixels, offline."""

import argparse
from collections import defaultdict
from pathlib import Path
from statistics import median

import numpy as np
from matplotlib import colormaps
from matplotlib.figure import Figure

from research import finalists as catalog
from research import finalists_calibration as calibration
from research import finalists_report as audit
from research import midterm
from research.equal_train import case_hash
from research.finalists_add import strongweight_spec
from research.lookup_oof import dataset, mean_hash, read, settings
from research.lookup_report import pixel_routes
from research.patch_report import _scores, _summary
from trustfill import data
from trustfill.adapters import checked_array, make_input
from trustfill.api import Prediction
from trustfill.calibration import _DISTANCE_EDGES, Calibrator, _distance_bins
from trustfill.metrics import evaluate
from trustfill.storage import checksum, digest, load_prediction, save_json

KINDS = ("constant", "mask", "distance")
METHODS = ("axes", "harmonic", "strongweight")
AXES = tuple(catalog.variant("axes", kind) for kind in KINDS)
FIELDS = ("nrmse", "crps", "calib_error", "coverage_90", "unc_err_corr")
IDENTITY = ("case_id", "fold", "dataset", "image_id", "group_id", "mask_kind", "replicate")


def frozen_inputs(cases, roots, finalists):
    """Reuse the Full archives, calibration states and per-case scores from #32."""
    config = read("configs/midterm.json")
    methods = {n: config[n] for n in METHODS}
    methods["axes"] = dict(methods["axes"], run=methods["strongweight"]["run"])
    runs, scores, sources = midterm.collect(cases, methods, roots)
    choices = {checksum(p): p for p in finalists.glob("calibration-*.json")}
    selections, expected_hashes = {}, {}
    for name, spec in (("harmonic", catalog.settings()), ("strongweight", strongweight_spec())):
        path = finalists / methods[name]["distance"]
        report = read(path / "summary.json")
        choice = choices[report["choice_sha256"]]
        selected = catalog.read_choices(choice, spec)[name]
        model = report["models"][name]
        if (
            report["manifest"] != spec["manifest"]
            or report["case_ids_sha256"] != case_hash(cases)
            or selected["run_sha256"] != model["run_sha256"]
            or model["run_sha256"] != checksum(runs[name] / "run.json")
            or model["results_sha256"] != sources[runs[name].name]["results_sha256"]
            or any(
                r["calibration_fold"] != (int(k) + 1) % data.FOLDS
                for k, r in selected["folds"].items()
            )
        ):
            raise ValueError(f"{name}: incompatible #32 comparison")
        selections[name] = selected
        expected_hashes[name] = model["means_sha256"]
        reference = report["models"]["axes"]["means_sha256"]
        if expected_hashes.setdefault("axes", reference) != reference:
            raise ValueError("The two #32 comparisons use different axes means")
        sources[path.name] = {"cases": checksum(path / "cases.json"), "choice": checksum(choice)}
        rows = read(path / "cases.json")
        same = (*IDENTITY, "n_holdout", "data_range", "nrmse")
        expected = {key: {k: row[k] for k in same} for key, row in scores[name].items()}
        for kind in ("mask", "distance"):
            label = catalog.variant(name, kind)
            scores[label] = midterm.checked_rows(rows, label, expected, None, kind=kind)
    return runs, scores, selections, expected_hashes, sources


def axes_states(cases, run, standard):
    """Only read raw axes predictions belonging to each rotation's Calibration split."""
    info = read(run / "run.json")
    states, hashes = {}, {}
    for k in range(data.FOLDS):
        folder = calibration.raw_folder(run, info, "axes", k)
        fits = {kind: Calibrator(kind) for kind in KINDS}
        for c in data.select(cases, "full", k, "calibration"):
            pred, _ = load_prediction(folder / f"{c.case_id}.npz")
            hashes[c.case_id] = mean_hash(pred.mean)
            calibration.update(fits, c, make_input(c, {}, info["config"]["seed"]), pred)
        states[k] = {kind: dict(fit.state(), failed_channels={}) for kind, fit in fits.items()}
        if states[k]["constant"] != read(run / "axes" / str(k) / "calibration.json"):
            raise ValueError(f"axes: inconsistent constant calibration in fold {k}")
    for kind, label in zip(KINDS, AXES, strict=True):
        if states[0][kind] != read(standard / label / "0/calibration.json"):
            raise ValueError(f"{label}: different Standard calibration")
    return states, digest(hashes)


def bands(mask, holdout):
    """EDT uses M union H. Each nonempty region scores H alone."""
    ids = _distance_bins(mask, holdout)
    for i in np.unique(ids):
        selected = np.zeros_like(holdout)
        selected[holdout] = ids == i
        yield int(i), selected


def regional_scores(c, regions, mu, sigma, full):
    """Check that the partition reproduces the full-case additive scores."""
    totals = np.zeros(3)
    for i, selected in regions:
        n = int(selected.sum())
        m = full if n == full["n_holdout"] else evaluate(c.truth, selected, mu, sigma)
        totals += n * np.array([m["nrmse"] ** 2, m["crps"], m["coverage_90"]])
        yield i, dict(n_holdout=n, **{key: m[key] for key in FIELDS})
    expected = [full["nrmse"] ** 2, full["crps"], full["coverage_90"]]
    if not np.allclose(totals / full["n_holdout"], expected, rtol=1e-12, atol=1e-14):
        raise ValueError(f"{c.case_id}: distance bands disagree with case scores")


def examples(rows):
    """Count all cases. Apply the illustration restrictions only to the median choice."""
    counts, eligible = defaultdict(lambda: {"narrow": 0, "wide": 0}), defaultdict(list)
    for r in rows:
        cov = r["coverage_90"]
        method = r["method"]
        total = counts[method]
        if cov <= 0.80 or cov >= 0.99:
            side = "narrow" if cov <= 0.80 else "wide"
            total[side] += 1
            if (
                method == "strongweight_distance"
                and r["dataset"] != "stem"
                and r["n_holdout"] >= 1024
                and r["varying"]
            ):
                eligible[side].append(r)
    chosen = {}
    for side, candidates in eligible.items():
        # For an even count both central values tie, before floating-point rounding.
        values = sorted(r["coverage_90"] for r in candidates)
        middle = {values[(len(values) - 1) // 2], values[len(values) // 2]}
        center = median(values)
        best = min(
            (r for r in candidates if r["coverage_90"] in middle), key=lambda r: r["case_id"]
        )
        chosen[side] = dict(best, eligible=len(candidates), median=center)
    return counts, chosen


def variants(c, x, name, arrays, states, models, scores, standard):
    """The axes comparison is new. For the finalists only the bands are new."""
    if name == "axes":
        for label, _, _, sd, metrics in audit.score_variants(
            c, x, name, scores[name][c.case_id], arrays, models, states, standard
        ):
            yield label, sd, metrics
        return
    mu, saved, _ = arrays
    for kind in KINDS:
        label = catalog.variant(name, kind)
        sd = (
            saved
            if kind == "constant"
            else checked_array(models[name, kind].predict(x, Prediction(mu)), x, "std", sigma=True)
        )
        yield label, sd, scores[label][c.case_id]


def axes_paths(paths, c, x, state, predictions, metrics):
    routes = list(pixel_routes(c, "axes", {}))
    routes.extend(("sigma/" + path, mask) for path, mask in audit.sigma_paths(c, x, state))
    for label, mask in routes:
        n = int(mask.sum())
        if n:
            values = metrics if n == int(c.holdout.sum()) else _scores(c, mask, predictions)
            paths[label].append((c, n, values))


def analyze(cases, runs, scores, selections, axes, standard):
    rows, by_band, paths = [], defaultdict(list), defaultdict(list)
    hashes = {name: {} for name in METHODS}
    seed = settings()["seed"]
    for fold in range(data.FOLDS):
        states = {"axes": axes[fold]}
        for name in selections:
            states[name], _ = audit.load_states(runs[name], name, selections, fold)
        models = {
            (n, k): Calibrator.from_state(s) for n, conf in states.items() for k, s in conf.items()
        }
        for c in data.select(cases, "full", fold, "validation"):
            x = make_input(c, {}, seed)
            regions = list(bands(x.mask, c.holdout))
            identity = {k: getattr(c, k) for k in IDENTITY}
            for name in METHODS:
                arrays = audit.load_arrays(
                    runs[name], c, x, name, scores[name][c.case_id], states[name]["constant"]
                )
                mu = arrays[0]
                hashes[name][c.case_id] = mean_hash(mu)
                predictions, metrics = [], []
                for label, sd, full in variants(
                    c, x, name, arrays, states[name], models, scores, standard
                ):
                    base = dict(identity, method=label)
                    rows.append(
                        dict(
                            base,
                            n_holdout=full["n_holdout"],
                            varying=bool(np.ptp(sd[c.holdout])),
                            **{k: full[k] for k in FIELDS},
                        )
                    )
                    for i, part in regional_scores(c, regions, mu, sd, full):
                        by_band[i].append(dict(base, **part))
                    if name == "axes":
                        predictions.append((mu, sd))
                        metrics.extend((full["nrmse"], full["crps"]))
                if name == "axes":
                    axes_paths(paths, c, x, states[name]["distance"], predictions, metrics)
        print(f"Fold {fold} checked, {len(rows)} paired rows so far", flush=True)
    return (
        rows,
        by_band,
        {p: _summary(v, AXES) for p, v in paths.items()},
        {n: digest(h) for n, h in hashes.items()},
    )


def draw(path, c, row, run, state, expected):
    x = make_input(c, {}, settings()["seed"])
    mu, const, _ = audit.load_arrays(run, c, x, "strongweight", row, state["constant"])
    sd = checked_array(
        Calibrator.from_state(state["distance"]).predict(x, Prediction(mu)), x, "std", sigma=True
    )
    h, span = c.holdout, row["data_range"]
    err = np.abs(c.truth.astype(float) - mu)
    width = 1.645 * np.maximum(sd.astype(float), 1e-6 * span)
    coverage = np.mean(err[h] <= width[h])
    if coverage != expected:
        raise ValueError(f"{c.case_id}: illustrated coverage differs from #32")
    title = "Zu sicher" if coverage <= 0.80 else "Zu unsicher"
    f = Figure(figsize=(14, 5.2))
    midterm.text(
        f,
        0.035,
        0.91,
        f"{title} mit distance  ·  {midterm.dec(100 * coverage)} % im 90-%-Intervall",
        22,
        bold=True,
    )
    midterm.text(
        f,
        0.035,
        0.81,
        f"Strongweight   /   {c.case_id}   /   Fold {c.fold}   /   {midterm.count(h.sum())} Prüfwerte"
        f"   /   Mit constant {midterm.dec(100 * row['coverage_90'])} %",
        13,
        midterm.SLATE,
    )
    panels = [
        ("Mittelwert", mu),
        ("Absoluter Fehler", err),
        ("Halbbreite · constant", 1.645 * np.maximum(const.astype(float), 1e-6 * span)),
        ("Halbbreite · distance", width),
    ]
    upper = 100 * max(np.percentile(a[h], 99) for _, a in panels[1:]) / span
    for i, (label, a) in enumerate(panels):
        ax = f.add_axes([0.035 + 0.235 * i, 0.16, 0.22, 0.55])
        ax.set_axis_off()
        ax.set_title(label, fontsize=14, color=midterm.INK, pad=8)
        if i == 0:
            ax.imshow(a, cmap="viridis", interpolation="nearest")
        else:
            im = ax.imshow(
                np.where(h, 100 * a / span, np.nan),
                vmin=0,
                vmax=upper,
                cmap=colormaps["magma"].with_extremes(bad=midterm.MIST),
                interpolation="nearest",
            )
    midterm.text(f, 0.035, 0.075, "Grau außerhalb der Prüfmaske", 12, midterm.SLATE)
    midterm.text(f, 0.275, 0.075, "Fehler und Halbbreiten in % der Bildspanne", 12, midterm.SLATE)
    f.colorbar(
        im, cax=f.add_axes([0.68, 0.09, 0.27, 0.025]), orientation="horizontal", extend="max"
    )
    f.savefig(path, dpi=160)


def run(source, root, roots, finalists, standard):
    cases = dataset(source, root)
    info = read(standard / "run.json")
    if info["config"] != dict(read("configs/spread.json"), mode="standard"):
        raise ValueError("Expected the three axes variants in Standard")
    catalog.checked_roles(info, standard, cases)
    runs, scores, selections, expected, sources = frozen_inputs(cases, roots, finalists)
    axes, raw_hash = axes_states(cases, runs["axes"], standard)
    if raw_hash != expected["axes"]:
        raise ValueError("Raw axes means differ from the frozen Full means")
    print("Validated sources and calibrated axes on five separate folds", flush=True)
    rows, by_band, paths, hashes = analyze(cases, runs, scores, selections, axes, standard)
    if hashes != expected:
        raise ValueError("Full means differ from #32")
    out = root / "spread"
    counts, chosen = examples(rows)
    save_json(out / "cases.json", rows)
    save_json(out / "axes.json", axes)
    save_json(out / "bands.json", by_band)
    summary = {
        "manifest": info["manifest"],
        "case_ids_sha256": case_hash(cases),
        "sources": sources,
        "means_sha256": hashes,
        "study": audit.summaries(rows),
        "paths": paths,
        "counts": counts,
        "examples": chosen,
        "distance_edges": list(_DISTANCE_EDGES),
        "bands": {},
    }
    for i, parts in sorted(by_band.items()):
        ref = [r for r in parts if r["method"] == "axes"]
        summary["bands"][i] = {
            "pixels": sum(r["n_holdout"] for r in ref),
            "singletons": sum(r["n_holdout"] == 1 for r in ref),
            "study": audit.summaries(parts),
        }
    save_json(out / "summary.json", summary)
    for side, item in chosen.items():
        c = next(c for c in cases if c.case_id == item["case_id"])
        states = selections["strongweight"]["folds"][str(c.fold)]["states"]
        draw(
            out / f"{side}.png",
            c,
            scores["strongweight"][c.case_id],
            runs["strongweight"],
            states,
            item["coverage_90"],
        )
    print(out / "summary.json")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    for key in ("source", "root", "finalists", "standard"):
        parser.add_argument("--" + key, type=Path, required=True)
    parser.add_argument("--runs", dest="roots", type=Path, nargs="+", required=True)
    run(**vars(parser.parse_args()))
