"""Read-only preflight for #87. Use the pinned #69 source snapshot (see docs)."""

import argparse
import json
from importlib.metadata import version
from pathlib import Path

import numpy as np

from research import finalists, finalmix_check, finalmix_fit, finalmix_oof
from research import lookup_oof as oof
from research import strongweight_oof as bank
from research.gmrfpair import SW, G
from research.lookup_fit import id_hash
from research.selector_fit import membership
from trustfill import data
from trustfill.metrics import METRICS
from trustfill.storage import checksum, digest, save_json

SEED = 152026
MANIFEST = "a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615"
INDEX = "08f96ba32baafbcb75b32af622c7062b7aa3267c74f494a2756858e59cb9e29d"
# Aggregate of the #61 Float32 mean hashes in the #32 inventory.
SW_MEANS = "9e69f31fba26f602a10d26a11a267d5a7896b5ee469381b756f0ae246e6f469d"
IDS = {
    "quick": (30, "0ca354ffdd83ba5145fc040dfb8d48bdf216834ea19b6cb6ded49cf6ec602261"),
    "standard": (
        720,
        "dc6e5098b5c0c4c7c49ae03f8f6a31af147a282cbaf52049b0a4679fa46808bf",
    ),
    "full": (3660, "2cfd5b3a51930dcbab93ed0fc7c5111ddf8386996f7f9aa517d486805471dc9f"),
}
SINGLES = ("axes", "patch_smooth", G, "harmonic", "wavelet", "biharmonic")
EXTERNAL = ("finalmix", "finalmix4", "regionweight", "regionweight_l1")
# Run IDs bind configuration, software, file and model checksums plus the split.
RUNS = {
    "full-58d8efdf085e8c1f": "04a5c632497b2aec7ef86cd176d1118ed56acd1845ecd53fca979eb868de5288",
    "full-a1febea2fe4ce67e": "000fc29109f862466c75d98a3350d1acfc6be53b9b664d0be62aaf8cfa0e6eac",
    "full-2d5380123a07afb4": "e28b1ac5b095ee0d05f5b87fc7f33b02ad84d97f4f4561ae62b884e54cdff424",
}


def arguments(description):
    parser = argparse.ArgumentParser(description=description)
    for name in ("root", "source", "sw", "bank", "region"):
        parser.add_argument("--" + name, type=Path, required=True)
    return parser


def cases_for(args):
    cases = oof.dataset(args.source, args.root)
    manifest = oof.read(args.root / "dataset/manifest.json")
    if manifest["seed"] != SEED or oof.settings()["manifest"] != MANIFEST:
        raise ValueError("Unexpected data seed or manifest")
    for mode, expected in IDS.items():
        subset = cases if mode == "full" else data.select(cases, mode, 0, "validation")
        ids = {c.case_id for c in subset}
        if len(ids) != len(subset) or (len(ids), id_hash(ids)) != expected:
            raise ValueError(f"{mode}: duplicate, missing or different cases")
    return cases


def checked_mean(c, mean, sha):
    visible = np.isfinite(c.truth) & ~c.holdout
    if (
        mean.dtype != np.float32
        or mean.shape != c.truth.shape
        or not np.isfinite(mean).all()
        or not np.array_equal(mean[visible], c.truth[visible].astype(np.float32))
        or oof.mean_hash(mean) != sha
    ):
        raise ValueError(f"{c.case_id}: invalid or changed mean")
    return mean


def region_rows(run, info, roles, cases, snapshot):
    """#76 has a separate source tree and an explicitly indexed probe resource."""
    probe = run.parent.resolve() / "regionweight/probes/index.json"
    states = {}
    for name in ("axes", "regionweight", "regionweight_l1"):
        model = info["models"][name]
        method = info["config"]["methods"][name]
        for file, sha in model["files"].items():
            path = Path(file)
            if path.is_absolute() or ".." in path.parts:
                if not path.as_posix().endswith(
                    "/regionweight/probes/index.json"
                ) or method["params"]["probe_index"] != str(probe):
                    raise ValueError("Unexpected #76 resource")
                path = probe
            else:
                path = snapshot / path
            if checksum(path) != sha:
                raise ValueError(f"#76 source hash mismatch: {path.name}")
        for k, split in enumerate(roles):
            state = oof.read(run / name / str(k) / "calibration.json")
            if (
                state["kind"] != "constant"
                or state["cases"] != len(split["calibration"])
                or state["failed_channels"]
            ):
                raise ValueError(f"#76: incomplete calibration for {name}/{k}")
            states[name, k] = digest(state)
            if name != "axes":
                path = Path(method["checkpoint"].format(fold=k))
                log = oof.read(path.with_name("training.json"))
                train = [(c, None) for c in split["train"]]
                if (
                    path != run.parent.resolve() / f"regionweight/full/{k}/model.pt"
                    or checksum(path) != model["checkpoints"][str(path)]
                    or log["sha256"] != checksum(path)
                    or log["probe_sha256"] != checksum(probe)
                    or log["bank_sha256"] != INDEX
                    or (log["manifest"], log["seed"], log["outer_fold"])
                    != (MANIFEST, SEED, k)
                    or any(
                        log["train_" + key] != v for key, v in membership(train).items()
                    )
                    or log["train_images"] != sorted({c.image_id for c, _ in train})
                ):
                    raise ValueError(f"#76: incompatible model for {name}/{k}")
    rows = {c.case_id: {} for c in cases}
    for r in oof.read(run / "results.json"):
        key, name = r["case_id"], r["method"]
        if name == "regionweight_learned":
            continue
        if (
            key not in rows
            or name in rows[key]
            or r["status"] != "ok"
            or r["mode"] != "full"
            or r["calibration"] != "constant"
            or r["calibration_id"] != states[name, r["fold"]]
        ):
            raise ValueError(f"#76: invalid result for {key}")
        rows[key][name] = r
    return rows


def sources(args, cases):
    """Validate metadata independently of the new fit. Never pass scores to it."""
    if digest(finalmix_oof.read_index(args.bank)) != INDEX:
        raise ValueError("Wrong #69 index")
    result = {}
    for run, names in (
        (args.sw, ("axes", SW)),
        (args.bank / "full-a1febea2fe4ce67e", EXTERNAL[:2]),
        (args.region, EXTERNAL[2:]),
    ):
        info = oof.read(run / "run.json")
        identity = {
            k: info[k] for k in ("manifest", "config", "models", "software", "folds")
        }
        if (
            run.name != "full-" + digest(identity)[:16]
            or checksum(run / "results.json") != RUNS[run.name]
            or info["config"]["mode"] != "full"
            or info["environment"]["dirty"]
        ):
            raise ValueError(f"{run.name}: wrong frozen run or changed results")
        for pkg in (
            "numpy",
            "scipy",
            "scikit-image",
            *(["PyWavelets"] if run != args.sw else []),
        ):
            if info["software"]["packages"][pkg] != version(pkg):
                raise ValueError(f"Incompatible {pkg}")
        roles = finalists.checked_roles(info, run, cases)
        if run == args.region:
            rows = region_rows(run, info, roles, cases, args.root / "stage76")
        else:
            if run == args.sw:
                cfg = dict(oof.read("configs/strongweight.json"), mode="full")
            else:
                cfg = finalmix_fit.experiment(args.bank, "full")
                for k in info["folds"]:
                    finalmix_check.checked_model(args.bank, cases, "full", k)
            _, rows = oof.checked_run(run, cfg, cases)
        for c in cases:
            key = c.case_id
            for name in {"axes", *names}:
                r = rows[key][name]
                if (
                    any(r[k] != v for k, v in oof.identity(c, SEED).items())
                    or r["n_holdout"] != int(c.holdout.sum())
                    or not np.isfinite(
                        [r[k] for k in ("nrmse", "crps", "coverage_90", "inference_s")]
                    ).all()
                ):
                    raise ValueError(f"{name}: mismatched case {key}")
            if result and any(
                rows[key]["axes"][m] != result["axes"][2][key][m] for m in METRICS
            ):
                raise ValueError(f"Different axes scores on {key}")
        for name in names:
            result[name] = (run, info, {key: pair[name] for key, pair in rows.items()})
    return result


def sw_path(run, case):
    return run / SW / str(case.fold) / f"{case.case_id}.npz"


def preflight(args):
    cases = cases_for(args)
    runs = sources(args, cases)
    hashes = {}
    for c in cases:
        key = c.case_id
        with np.load(sw_path(args.sw, c), allow_pickle=False) as z:
            if json.loads(str(z["row"])) != runs[SW][2][key]:
                raise ValueError(f"SW: unpaired archive for {key}")
            mean = z["mean"]
            hashes[key] = oof.mean_hash(mean)
            checked_mean(c, mean, hashes[key])
    if digest(hashes) != SW_MEANS:
        raise ValueError("Different #61 means")
    # Traverse each partition once, through the Train reader. Check means only.
    seen = set()
    for k in range(data.FOLDS):
        for c, members in finalmix_oof.inner_rows(args.bank, cases, "full", k):
            if c.case_id in seen:
                continue
            for name in SINGLES:
                m = members[name]
                checked_mean(c, bank.load_mean(args.bank, m), m["sha256"])
            seen.add(c.case_id)
        print(f"Verified {len(seen)} unique inputs through Train {k}", flush=True)
    if seen != hashes.keys():
        raise ValueError("Incomplete #69 mean coverage")
    save_json(
        args.root / "verified.json",
        {
            "manifest": MANIFEST,
            "seed": SEED,
            "bank": INDEX,
            "sw": hashes,
            "runs": {
                run.name: checksum(run / "run.json") for run, _, _ in runs.values()
            },
        },
    )


def verified(args):
    proof = oof.read(args.root / "verified.json")
    if (
        (proof["manifest"], proof["seed"], proof["bank"]) != (MANIFEST, SEED, INDEX)
        or digest(proof["sw"]) != SW_MEANS
        or digest(finalmix_oof.read_index(args.bank)) != INDEX
        or args.sw.name != "full-58d8efdf085e8c1f"
    ):
        raise ValueError("Changed preflight")
    for run in (args.sw, args.bank / "full-a1febea2fe4ce67e", args.region):
        if checksum(run / "run.json") != proof["runs"][run.name]:
            raise ValueError(f"Changed input {run.name}")
    return proof["sw"]


if __name__ == "__main__":
    preflight(arguments(__doc__).parse_args())
