"""Append one frozen candidate to #32 without modifying the previous comparisons."""

import argparse
from pathlib import Path

from research import finalists as catalog
from research import finalists_calibration as calibration
from research import finalists_report as audit
from research import fixedweight_metrics as diagnostics
from research import lookup_oof as oof
from research.lookup_fit import id_hash
from research.patch_report import _summary
from trustfill.metrics import METRICS
from trustfill.storage import checksum, digest, save_json

STRONGWEIGHT = "d1302d39d28c9eb20fcea524b30235fa0b3a3f9e"


def candidate(name, entry):
    """Keep the original catalog intact: its digest is bound into existing exports."""
    spec = catalog.settings()
    return dict(
        spec,
        methods={"axes": spec["methods"]["axes"], name: entry},
        controls=["axes"],
        pending={},
    )


def strongweight_spec():
    return candidate(
        "strongweight", {"commit": STRONGWEIGHT, "config": "configs/strongweight.json"}
    )


def finalmix_spec(root, commit):
    """Use only the six predeclared B checkpoints, never the sparse/refined variants."""
    # Hash prefixes published before the first Validation of #69.
    expected = {
        "quick": ["f81f86ea8d48575a"],
        "full": [
            "bd4fb302c21df9f9",
            "dfced2e684e69f0a",
            "078dbd1872619590",
            "8a9c9fd293d28534",
            "fd08f8fae268764e",
        ],
    }
    entry = {
        "commit": commit,
        "config": "configs/finalmix.json",
        "experiment": "research.finalmix_fit:experiment",
        "checkpoint": "finalmix/{stage}/{fold}/model.pt",
    }
    for stage, prefixes in expected.items():
        entry[stage] = []
        for k, prefix in enumerate(prefixes):
            path = root / entry["checkpoint"].format(stage=stage, fold=k)
            sha = checksum(path)
            if not sha.startswith(prefix):
                raise ValueError(f"{stage}/{k}: different frozen #69 model")
            entry[stage].append(sha)
    return candidate("finalmix", entry)


def checked_native(run, mode, name, spec, cases):
    """Verify Quick and Standard in place, including the pairing and Train log."""
    if name == "strongweight":
        expected = dict(oof.read(spec["methods"][name]["config"]), mode=mode)
    else:
        expected = catalog.resolve(spec["methods"][name]["experiment"])(
            run.parent, mode
        )
    info, rows = oof.checked_run(run, expected, cases)
    roles = catalog.checked_roles(info, run, cases)[0]
    model = expected["methods"][name]
    check = catalog.check_model(model, spec["methods"][name], mode, 0, roles)
    hashes = {}
    for method in ("axes", name):
        hashes[method] = digest(
            {
                c.case_id: oof.member_record(c, run, rows[c.case_id][method])["sha256"]
                for c in roles["validation"]
            }
        )
    return {
        "mode": mode,
        "case_ids_sha256": id_hash(rows),
        "cases": len(rows),
        "checkpoint": check,
        "means": hashes,
        "files": {
            p: checksum(run / p) for p in ("results.json", "run.json", "splits.json")
        },
        "metrics": audit.summaries(
            [v[m] for v in rows.values() for m in ("axes", name)]
        )["all/all"],
        "inference_s": {
            m: sum(r[m]["inference_s"] for r in rows.values()) for m in ("axes", name)
        },
        "run_peak_rss_bytes": catalog.timing(run),
    }


def indexed(rows, methods):
    """Do not let a missing case or duplicate slip into a paired sensitivity."""
    values = {name: {} for name in methods}
    for r in rows:
        key, name = r["case_id"], r["method"]
        if name in values:
            if key in values[name] or r["status"] != "ok":
                raise ValueError(f"{name}: duplicate or invalid case {key}")
            values[name][key] = r
    return values


def paired(rows, baseline, cases, name, candidates):
    """Matched delta is the addition minus each incumbent, before rounding."""
    old = indexed(baseline, ["axes", *[n + "_selected" for n in candidates]])
    new = indexed(rows, ["axes", name + "_selected"])
    ids = {c.case_id for c in cases}
    if any(v.keys() != ids for v in [*old.values(), *new.values()]):
        raise ValueError("Incomplete paired comparison")
    for c in cases:
        key = c.case_id
        for v in [*old.values(), *new.values()]:
            row = v[key]
            if row["n_holdout"] != old["axes"][key]["n_holdout"] or any(
                row[k] != getattr(c, k)
                for k in (
                    "dataset",
                    "mask_kind",
                    "group_id",
                    "image_id",
                    "fold",
                    "replicate",
                )
            ):
                raise ValueError(f"Different roles or case metadata on {key}")
        if any(old["axes"][key][m] != new["axes"][key][m] for m in METRICS):
            raise ValueError(f"Different axes scores on {key}")

    result = {}
    for other in candidates:
        a, b = new[name + "_selected"], old[other + "_selected"]
        values = [
            (
                c,
                a[c.case_id]["n_holdout"],
                [a[c.case_id][k] - b[c.case_id][k] for k in ("nrmse", "crps")],
            )
            for c in cases
        ]
        comparison = {}
        for scope, folds in [
            ("all", range(5)),
            ("folds/01", (0, 1)),
            *((f"fold/{k}", (k,)) for k in range(5)),
        ]:
            subset = [v for v in values if v[0].fold in folds]
            limits = diagnostics.leave_one_out(subset) if len(folds) > 1 else {}
            for part in ("all", "without_stem"):
                part_rows = [
                    v for v in subset if part == "all" or v[0].dataset != "stem"
                ]
                stats = _summary(part_rows, ("delta",))
                if part in limits:
                    stats["leave_one_out"] = limits[part]
                comparison[f"{scope}/{part}"] = stats
        result[f"{name}-{other}"] = comparison
    return result


def compare(root, source, runs, choice, name, spec):
    cases = oof.dataset(source, root)
    selection = catalog.read_choices(choice, spec)
    sources = calibration.full_inputs([runs["full"]], cases, spec)
    checks = {
        mode: checked_native(runs[mode], mode, name, spec, cases)
        for mode in ("quick", "standard")
    }
    rows, models, _, paths, depths = audit.evaluate_full(
        cases, sources, selection, runs["standard"], spec, native=True
    )
    folder = root / ("comparison-" + name)
    summary = audit.save_comparison(
        folder,
        cases,
        spec,
        choice,
        checks["standard"]["files"],
        rows,
        models,
        paths,
        depths,
        {},
    )
    save_json(folder / "native.json", checks)
    return summary


def combine(root, name, source):
    """Use saved outer results only. The previous choice is never rerun."""
    folder = root / ("comparison-" + name)
    current = oof.read(folder / "summary.json")
    rows = oof.read(folder / "cases.json")
    cases = oof.dataset(source, root)
    inventory = {
        k: current[k]
        for k in (
            "manifest",
            "case_ids",
            "case_ids_sha256",
            "ranking",
            "ranking_sha256",
        )
    }
    inventory["models"] = {name: current["models"][name]}
    inventory["sources"] = {folder.name: checksum(folder / "summary.json")}
    baseline = []
    others = []
    sources = [("comparison", ["harmonic", "wavelet", "fixedweight"])]
    if name == "finalmix":
        sources.append(("comparison-strongweight", ["strongweight"]))
    for label, names in sources:
        prev = oof.read(root / label / "summary.json")
        if (
            any(
                prev[k] != current[k]
                for k in ("manifest", "ranking_sha256", "case_ids", "case_ids_sha256")
            )
            or prev["models"]["axes"]["means_sha256"]
            != current["models"]["axes"]["means_sha256"]
        ):
            raise ValueError(f"{label}: different cases, ranking or axes predictions")
        inventory["sources"][label] = checksum(root / label / "summary.json")
        inventory["models"].update(
            {
                k: v
                for k, v in prev["models"].items()
                if k != "axes" or label == "comparison"
            }
        )
        others.extend(names)
        wanted = {n + "_selected" for n in names}
        if label == "comparison":
            wanted.add("axes")
        baseline.extend(
            row
            for row in oof.read(root / label / "cases.json")
            if row["method"] in wanted
        )
    differences = paired(rows, baseline, cases, name, others)
    combined = audit.summaries(
        baseline + [r for r in rows if r["method"] == name + "_selected"]
    )
    save_json(folder / "inventory.json", inventory)
    save_json(folder / "paired.json", {"comparisons": differences, "study": combined})
    for key, stats in differences.items():
        print(key, stats["all/all"], stats["folds/01/without_stem"], flush=True)


def run(root, source, runs, method, commit, choice=None):
    """Lock the Calibration result on disk before opening any Validation rows."""
    folders = dict(zip(("quick", "standard", "full"), runs, strict=True))
    if len({r.parent.resolve() for r in runs}) != 1 or any(
        r.parent.resolve() == root.resolve() for r in runs
    ):
        raise ValueError(
            "Keep the three source runs together, separate from the output"
        )
    folder = root / ("comparison-" + method)
    if folder.exists():
        raise FileExistsError(f"Existing comparison: {folder}")
    if method == "strongweight":
        spec = strongweight_spec()
    else:
        if not commit:
            raise ValueError("Supply the approved finalmix commit")
        spec = finalmix_spec(folders["full"].parent, commit)
    if choice is None:
        choice = calibration.select(root, source, [folders["full"]], spec)
    catalog.read_choices(choice, spec)
    print("Locked", checksum(choice), flush=True)
    compare(root, source, folders, choice, method, spec)
    save_json(folder / "entry.json", {"choice": choice.name, "catalog": spec})
    combine(root, method, source)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("method", choices=("strongweight", "finalmix"))
    parser.add_argument("--root", required=True, type=Path)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument(
        "--runs",
        required=True,
        type=Path,
        nargs=3,
        metavar=("QUICK", "STANDARD", "FULL"),
    )
    parser.add_argument("--choice", type=Path)
    parser.add_argument("--commit")
    run(**vars(parser.parse_args()))
