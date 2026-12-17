"""S5. Frozen comparisons on identical cases, masks and provenance groups."""

import argparse
import json
from collections import defaultdict
from pathlib import Path

import numpy as np

from examples import fixedweight
from examples import regionweight as rw
from examples import regionweight_probes as checks
from research import finalists, finalists_add, finalists_calibration
from research import finalists_report as audit
from research import lookup_oof as oof
from research import regionweight_data as rd
from research import regionweight_diagnostics as diag
from research import regionweight_fit as fit
from research import regionweight_stats as stats
from research.lookup_fit import id_hash
from trustfill.api import DATASETS
from trustfill.calibration import Calibrator
from trustfill.metrics import METRICS
from trustfill.storage import checksum, digest, save_json

MAIN, IMAGE, LEARNED = rw.VARIANTS
STRONG = "strongweight"
FIELDS = ("nrmse", "crps", "ssim", "coverage_90")


def verify_freeze(root, full, cases):
    info = oof.read(full / "run.json")
    if info["config"] != fit.experiment(root, "full"):
        raise ValueError("Unexpected Full configuration")
    splits = finalists.checked_roles(info, full, cases)
    gate = oof.read(root / "regionweight/freeze.json")
    entry = {
        "checkpoint": True,
        "full": [gate["checkpoints"][f"full/{k}"] for k in range(5)],
    }
    for k, roles in enumerate(splits):
        finalists.check_model(info["config"]["methods"][MAIN], entry, "full", k, roles)
    return info


def calibrate(root, full, cases, method):
    """Apply #32 as written, without accessing any validation score or package."""
    info = verify_freeze(root, full, cases)
    spec = finalists.settings()
    pooled = {k: Calibrator(k) for k in spec["calibrations"]}
    records = {}
    for k in info["folds"]:
        result = finalists_calibration.rotation(
            full, info, method, k, cases, spec, pooled
        )
        records[str(k)] = result
        print(method, k, result["selected"], result["inner_crps"], flush=True)
    save_json(
        full / "regionweight_report" / f"calibration-{method}.json",
        {
            "run_sha256": checksum(full / "run.json"),
            "folds": records,
            # Keep the already computed #32 aggregate separate from every
            # rotation. Only the per-fold states can be used on Validation.
            "pooled_calibration": {kind: cal.state() for kind, cal in pooled.items()},
        },
    )


def choices(full, strong, strong_choice):
    tables = finalists.read_choices(strong_choice, finalists_add.strongweight_spec())
    for name in rw.VARIANTS:
        tables[name] = oof.read(
            full / "regionweight_report" / f"calibration-{name}.json"
        )
    for name, table in tables.items():
        path = (strong if name == STRONG else full) / "run.json"
        if table["run_sha256"] != checksum(path):
            raise ValueError("Different calibration source")
        for fold in range(5):
            item = table["folds"][str(fold)]
            if (
                item["calibration_fold"] != (fold + 1) % 5
                or item["selected"] not in item["states"]
                or item["selected"]
                != finalists_calibration.choose(
                    item["inner_crps"], finalists.settings()
                )
            ):
                raise ValueError(f"{name}/{fold}: different calibration rule")
    return tables


def external(run, method, cases, pairs):
    """Use stored metrics of fixed methods. Require the exact axes results too."""
    info = oof.read(run / "run.json")
    finalists.checked_roles(info, run, cases)
    rows = audit.indexed_rows(run, method, cases, rd.SEED)
    axes = audit.indexed_rows(run, "axes", cases, rd.SEED)
    for key, row in rows.items():
        if any(
            axes[key][k] != pairs[key]["axes"][k] for k in (*METRICS, "calibration_id")
        ):
            raise ValueError(f"{method}: unmatched axes on {key}")
        pairs[key][method] = row
    return {
        "run": run.name,
        "commit": info["environment"]["commit"],
        "results": checksum(run / "results.json"),
    }


def check_rows(root, run, cases, mode):
    info, rows = oof.checked_run(run, fit.experiment(root, mode), cases)
    if any(
        v["psnr"] > 100 or not np.isfinite([v["nrmse"], v["crps"]]).all()
        for pair in rows.values()
        for v in pair.values()
    ):
        raise ValueError("Invalid native rows")
    summary = audit.summaries([r for pair in rows.values() for r in pair.values()])
    return rows, {
        "run": run.name,
        "commit": info["environment"]["commit"],
        "cases": len(rows),
        "ids_sha256": id_hash(rows),
        "summary": summary["all/all"],
        "inference_s": {
            n: sum(r[n]["inference_s"] for r in rows.values())
            for n in info["config"]["methods"]
        },
    }


def weight_map(folder, case, x, names, field, pi):
    """One reproducible, local example per dataset. No error map or target."""
    from matplotlib.figure import Figure

    folder.mkdir(parents=True, exist_ok=True)
    cube = np.full((len(names), *x.mask.shape), np.nan, dtype=np.float32)
    cube[:, x.mask] = field
    np.savez(
        folder / f"{case.dataset}.npz",
        names=names,
        weights=cube,
        membership=pi,
        case_id=case.case_id,
    )
    fig = Figure(figsize=(13, 3.2), layout="constrained")
    axes = fig.subplots(1, len(names))
    for ax, name, plane in zip(axes, names, cube, strict=True):
        ax.set_facecolor("#e6eaed")
        image = ax.imshow(
            plane, cmap="viridis", vmin=0, vmax=1, interpolation="nearest"
        )
        ax.set_title(name)
        ax.set_xticks([])
        ax.set_yticks([])
    fig.colorbar(image, ax=axes, shrink=0.75, label="Gewicht")
    fig.suptitle(f"{case.dataset} · Lakes · gemessene Pixel grau")
    fig.savefig(folder / f"{case.dataset}.png", dpi=150)


def check_fold(
    root, full, standard, bank, strong, strong_standard, strong_choice, cases, fold
):
    folder = full / "regionweight_report"
    verify_freeze(root, full, cases)
    selection = choices(full, strong, strong_choice)
    _, pairs = oof.checked_run(full, fit.experiment(root, "full"), cases)
    external(strong, STRONG, cases, pairs)
    model = oof.read(fit.folder(root, "full", fold) / "model.pt")
    memo = checks.Memo(
        root / "regionweight/probes/index.json", fit.settings()["candidates"]
    )
    states, selected, models = {}, {}, {}
    for name in (*rw.VARIANTS, "axes", STRONG):
        run = strong if name == STRONG else full
        states[name], selected[name] = audit.load_states(run, name, selection, fold)
        for k, state in states[name].items():
            models[name, k] = Calibrator.from_state(state)
    mapped, values = set(), {}
    for c, members in rd.rows_for(bank, cases, "full", fold, "validation"):
        d, key = c.dataset, c.case_id
        names = model["panels"][d]
        x, outer = rd.outer(bank, c, members, names)
        raw = memo(x)
        rows = pairs[key]
        arrays, meta, metrics = {}, {}, {}
        cell = model["cells"][d][c.mask_kind]
        source_meta = {}
        for n in names:
            with np.load(bank / members[n]["path"], allow_pickle=False) as archive:
                source_meta[n] = json.loads(str(archive["metadata"]))
        for name in (*rw.VARIANTS, "axes", STRONG):
            run = strong if name == STRONG else full
            target = strong_standard if name == STRONG else standard
            payload = audit.load_arrays(
                run, c, x, name, rows[name], states[name]["constant"]
            )
            mu, sd, info = payload
            arrays[name], meta[name] = (mu, sd), info
            if name in rw.VARIANTS:
                policy = rw.policy_for(model["choice"], name)
                failures = info["failed"]
                if not failures.keys() <= set(names):
                    raise ValueError(f"{name}: unknown member failure")
                available = {n: v for n, v in outer.items() if n not in failures}
                p, field = rw.predict_from(x, names, cell, policy, available, raw)
                expected = {
                    n: fixedweight.path_metadata(source_meta[n])
                    for n in p.metadata["names"]
                }
                if (
                    not np.array_equal(p.mean.astype(np.float32), mu)
                    or info != dict(p.metadata, candidates=expected, failed=failures)
                    or np.min(field) < 0
                    or np.max(np.abs(field.sum(axis=0) - 1)) > 1e-12
                ):
                    raise ValueError(f"{name}: different replay on {key}")
                if name == MAIN:
                    weights = field
                if fold == 0:
                    with np.load(
                        target / name / "0" / f"{key}.npz", allow_pickle=False
                    ) as prev:
                        if json.loads(str(prev["metadata"])) != info:
                            raise ValueError("Different Standard metadata")
            if name == "axes" and oof.mean_hash(mu) != members["axes"]["sha256"]:
                raise ValueError("Different reference")
            for label, kind, state, calibrated, result in audit.score_variants(
                c,
                x,
                name,
                rows[name],
                payload,
                models,
                states[name],
                target,
                native=True,
            ):
                metrics[label] = {m: result[m] for m in FIELDS}
                if kind == selected[name] and name != "axes":
                    metrics[name + "_chosen"] = metrics[label]
                    if name == MAIN:
                        chosen = (state, (mu, calibrated), result)
        pi = rw.membership(x.mask_kind, 3, rw.depth(x, x.mask))
        if (
            fold == 0
            and c.mask_kind == "lakes"
            and c.replicate == 0
            and d not in mapped
        ):
            weight_map(folder / "maps", c, x, meta[MAIN]["names"], weights, pi)
            mapped.add(d)
        pi_h = pi[:, c.holdout[x.mask]]
        paths = list(
            diag.paths(c, arrays, rows, meta, source_meta, pi_h, model["choice"])
        )
        paths.extend(diag.controls(c, rows, meta))
        state, candidate, result = chosen
        sigma = defaultdict(list)
        audit.paired_paths(
            sigma,
            c,
            x,
            state,
            "chosen",
            candidate,
            arrays["axes"],
            [r[m] for r in (result, rows["axes"]) for m in ("nrmse", "crps")],
            (),
        )
        paths.extend((k, n, s) for k, entries in sigma.items() for _, n, s in entries)
        values[key] = {
            "paths": paths,
            "regions": list(diag.region_errors(c, arrays, pi_h)),
            "edges": diag.boundaries(
                c,
                x,
                {n: a[0] for n, a in arrays.items()},
                pi,
                weights,
                [outer[n] for n in meta[MAIN]["names"]],
            ),
            "probe_s": sum(sum(t["seconds"][n] for n in names) for t in raw[1]),
            "weights": diag.aligned_weights(meta[MAIN], names),
            "scores": metrics,
        }
        if len(values) % 100 == 0:
            print(fold, len(values), flush=True)
    if fold == 0 and mapped != set(DATASETS):
        raise ValueError("Missing weight map")
    save_json(folder / f"checked-{fold}.json", values)


def combine(root, cases, quick, standard, full, bank, strong, finalmix, fixed, pixel):
    folder = full / "regionweight_report"
    runs = {}
    for mode, run in (("quick", quick), ("standard", standard), ("full", full)):
        pairs, runs[mode] = check_rows(root, run, cases, mode)
    references = {
        name: external(run, name, cases, pairs)
        for name, run in (
            (STRONG, strong),
            ("finalmix", finalmix),
            ("fixedweight", fixed),
            ("pixel", pixel),
        )
    }
    source = finalmix / "finalmix_report"
    proof = oof.read(source / "comparison.json")
    base = oof.read(source / "case_scores.json")
    if (
        proof["bank_sha256"] != digest(rd.index_for(bank))
        or proof["ids_sha256"] != id_hash(pairs)
        or proof["manifest"] != oof.settings()["manifest"]
        or base.keys() != pairs.keys()
    ):
        raise ValueError("Incompatible single-member reference set")
    values = {}
    for fold in range(5):
        partial = oof.read(folder / f"checked-{fold}.json")
        if partial.keys() != {c.case_id for c in cases if c.fold == fold}:
            raise ValueError("Incomplete diagnostic rows")
        values.update(partial)
    paired, table = {}, []
    for c in cases:
        key = c.case_id
        row = pairs[key]
        for n in ("axes", "finalmix", "fixedweight"):
            if any(row[n][k] != base[key][n][k] for k in FIELDS):
                raise ValueError(f"{n}: changed reference on {key}")
        for n in (
            "harmonic",
            "patch_smooth",
            "patch",
            "nlm",
            "biharmonic",
            "gmrf_aniso",
            "wavelet",
        ):
            row[n] = base[key][n]
        if c.dataset == "stem":
            row["fourier"] = base[key]["fourier"]
        row.update(values[key]["scores"])
        paired[key] = {n: {k: v[k] for k in FIELDS} for n, v in row.items()}
        for name, fields in paired[key].items():
            table.append(
                dict(
                    method=name,
                    fold=c.fold,
                    dataset=c.dataset,
                    mask_kind=c.mask_kind,
                    image_id=c.image_id,
                    **fields,
                )
            )
    summary = audit.summaries(table)
    for scope, methods in summary.items():
        if not scope.endswith(("/dataset/stem", "/stem_cutoff")):
            methods.pop("fourier", None)
    comparisons = {}
    for a, b in (
        (MAIN, IMAGE),
        (MAIN, LEARNED),
        (MAIN, STRONG),
        (MAIN + "_chosen", STRONG + "_chosen"),
        (MAIN + "_chosen", IMAGE + "_chosen"),
        (MAIN, "harmonic"),
        (MAIN, "wavelet"),
        (MAIN, "fixedweight"),
        (MAIN, "finalmix"),
    ):
        entries = [
            (c, [paired[c.case_id][n][m] for n in (a, b) for m in ("nrmse", "crps")])
            for c in cases
        ]
        comparison = {"all": stats.subsets(entries)}
        if b in (IMAGE, STRONG, LEARNED, STRONG + "_chosen", IMAGE + "_chosen"):
            comparison["folds01"] = stats.subsets(
                [(c, v) for c, v in entries if c.fold < 2]
            )
            for fold in range(5):
                comparison[str(fold)] = stats.subsets(
                    [(c, v) for c, v in entries if c.fold == fold]
                )
        comparisons[a + "-" + b] = comparison
    # No decisions about deployment can change the evaluated cases or means.
    simple = ("harmonic", "wavelet", "fixedweight", STRONG)
    rules = {n: stats.wins(comparisons[MAIN + "-" + n]["all"]["all"]) for n in simple}
    no_stem = comparisons[MAIN + "-" + STRONG]["all"]["without_stem"]
    free = [
        oof.read(fit.folder(root, "full", k) / "training.json")["unrestricted"]
        for k in range(5)
    ]
    decision = {
        "versus_simpler": rules,
        "stable_without_stem": stats.stable_without_stem(no_stem),
        "free_prefers_image_regions": all(
            p["rule"] in ("self", "both") and p["level"] > 1 for p in free
        ),
    }
    probe_time = {
        str(fold): sum(values[c.case_id]["probe_s"] for c in cases if c.fold == fold)
        for fold in range(5)
    }
    probe_time["all"] = sum(probe_time.values())
    result = {
        "decision": decision,
        "runs": runs,
        "references": references,
        "summary": summary,
        "paired": comparisons,
        "probe_time": probe_time,
        "diagnostics": diag.reduce_diagnostics(cases, values),
    }
    save_json(folder / "case_scores.json", paired)
    save_json(folder / "comparison.json", result)
    print(summary["all/all"][MAIN], comparisons[MAIN + "-" + STRONG]["all"], flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("calibrate", "check", "combine"))
    for key in (
        "root",
        "source",
        "full",
        "standard",
        "quick",
        "bank",
        "strong",
        "strong-standard",
        "strong-choice",
        "finalmix",
        "fixed",
        "pixel",
    ):
        parser.add_argument(
            "--" + key, type=Path, required=key in ("root", "source", "full")
        )
    parser.add_argument("--fold", type=int, choices=range(5))
    parser.add_argument("--method", choices=rw.VARIANTS)
    a = parser.parse_args()
    dataset = oof.dataset(a.source, a.root)
    if a.action == "calibrate":
        calibrate(a.root, a.full, dataset, a.method)
    elif a.action == "check":
        check_fold(
            a.root,
            a.full,
            a.standard,
            a.bank,
            a.strong,
            a.strong_standard,
            a.strong_choice,
            dataset,
            a.fold,
        )
    else:
        combine(
            a.root,
            dataset,
            a.quick,
            a.standard,
            a.full,
            a.bank,
            a.strong,
            a.finalmix,
            a.fixed,
            a.pixel,
        )
