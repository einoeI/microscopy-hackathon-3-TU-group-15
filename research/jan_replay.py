"""Full, grouped replay of local #32 variants on the six v3 mask families.

A specialist changes the mean only on its own mask. Each rotation recalibrates
all six masks from its own raw calibration means. A second experiment learns one
convex GP coefficient on Train only, then uses the same Calibration split.
The local std archive references an existing raw mean when no new mean is made.
"""

import argparse
import time
from pathlib import Path

import numpy as np

from examples.regionweight_probes import identity
from research import jan_blend
from research.finalists_calibration import raw_folder
from research.jan_pairs import (
    HISTORY,
    MANIFEST,
    SEED,
    logged,
    parent,
    read,
    validate_info,
)
from research.jan_prove import value_hash
from trustfill import data, runner
from trustfill.adapters import checked_array, checked_prediction, make_input
from trustfill.calibration import Calibrator
from trustfill.metrics import evaluate
from trustfill.storage import (
    atomic,
    checksum,
    digest,
    environment,
    load_prediction,
    save_json,
)

TRIALS = {
    "rts": {"scan_lines": "kalman_rts"},
    "ar": {"cutoff": "ar"},
    "damped": {"cutoff": "damped"},
    "ar_rts": {"cutoff": "ar", "scan_lines": "kalman_rts"},
    "damped_rts": {"cutoff": "damped", "scan_lines": "kalman_rts"},
    "gp": {},
    "ar_rts_gp": {"cutoff": "ar", "scan_lines": "kalman_rts"},
}
SOURCE = {"cutoff": "panel-cut-full", "scan_lines": "panel-lines-full"}


class Source:
    def __init__(self, path, name, cases):
        self.name, self.run = name, path
        info = validate_info(path, "full")
        self.config = info["config"]
        self.paths = [raw_folder(path, info, name, k) for k in range(5)]
        self.origin = {
            f: checksum(path / f) for f in ("run.json", "splits.json", "results.json")
        }
        split = read(path / "splits.json")
        for fold in range(5):
            roles = runner.split(cases, self.config, fold)
            if any(
                [c.case_id for c in rows] != split[str(fold)][role]["cases"]
                for role, rows in roles.items()
            ):
                raise ValueError(f"{path}: split differs from v3")
        rows = [r for r in read(path / "results.json") if r["method"] == name]
        keys = {k for s in split.values() for k in s["validation"]["cases"]}
        if (
            len(rows) != len(keys)
            or {r["case_id"] for r in rows} != keys
            or any(r["status"] != "ok" for r in rows)
        ):
            raise ValueError(f"Missing or failed source {name}")
        self.nr = {r["case_id"]: r["nrmse"] for r in rows}

    def raw(self, fold, c, x):
        path = self.paths[fold] / f"{c.case_id}.npz"
        pred, seconds = load_prediction(path)
        if (
            pred.mean.dtype != np.float32
            or not np.isfinite(pred.mean).all()
            or not np.array_equal(pred.mean[~x.mask], x.image[~x.mask])
        ):
            raise ValueError(f"Invalid cached mean for {self.name} {c.case_id}")
        return pred, seconds, path


class Trial:
    def __init__(self, root, cases, base, kind):
        self.base, self.kind = base, kind
        self.name = f"{base}_{kind}"
        self.active = TRIALS[kind]
        self.panel = Source(parent(root, base, "full"), base, cases)
        self.members = {
            mask: Source(logged(root, SOURCE[mask]), f"{base}_{name}", cases)
            for mask, name in self.active.items()
        }
        for mask, src in self.members.items():
            params = src.config["methods"][src.name]["params"]
            if (
                src.config["masks"] != [mask]
                or params["active"] != [mask]
                or params["add"] != self.active[mask]
                or params["checks"] != (2 if base == "regionweight" else 4)
            ):
                raise ValueError("Unexpected specialist input")
        proof = read(root / "checks" / "fixed-means.json")
        if (
            proof["manifest"] != MANIFEST
            or len(proof["means"]) != 3660
            or proof["sources"][base] != self.panel.origin["run.json"]
        ):
            raise ValueError("Missing parity proof for frozen self panel")
        self.proof = proof["means"]
        self.gp = None
        self.calibrations = ["distance"]
        if kind in {"gp", "ar_rts_gp"}:
            self.gp = Source(logged(root, "gpu.full"), "gp", cases)
            gp = self.gp.config["methods"]["gp"]
            if (
                gp != read(Path("configs/jan_gpu.json"))["methods"]["gp"]
                or len(set(self.gp.paths)) != 1
            ):
                raise ValueError("Expected the same training-free GP on all rotations")
            self.calibrations.append("scale")

    def get_base(self, fold, c, x):
        p, seconds, path = self.panel.raw(fold, c, x)
        if value_hash(p.mean) != self.proof[identity(x)][self.base]:
            raise ValueError("The fixed self panel changed")
        return p, seconds, path

    def fit(self, train, fold):
        if not self.gp:
            return None

        def get(c):
            x = make_input(c, {}, SEED)
            # Use only the fixed five-member panel here, including for ar_rts_gp.
            # The specialists only enter predict() in the two held-out roles.
            base, _, _ = self.get_base(c.fold, c, x)
            gp, _, _ = self.gp.raw(fold, c, x)
            return base, gp

        return jan_blend.fit_weight(train, fold, get)

    def predict(self, c, fold, weight):
        x = make_input(c, {}, SEED)
        if c.mask_kind in self.members:
            src = self.members[c.mask_kind]
            p, seconds, path = src.raw(fold, c, x)
            if (
                self.active[c.mask_kind] not in p.metadata["names"]
                or len(p.metadata["names"]) != 6
                or p.metadata["failed"]
                or p.metadata["probe_failures"]
            ):
                raise ValueError("Expected exactly six active members")
        else:
            p, seconds, path = self.get_base(fold, c, x)
        if self.gp:
            gp, extra, _ = self.gp.raw(fold, c, x)
            p = jan_blend.mix(x, p, gp, weight)
            seconds += extra
            path = None
        return x, checked_prediction(x, p), seconds, path

    def expect(self, c):
        return (
            None if self.gp else self.members.get(c.mask_kind, self.panel).nr[c.case_id]
        )

    def origins(self):
        items = [self.panel, *self.members.values()] + ([self.gp] if self.gp else [])
        return {s.name: {"run": s.run.name, "files": s.origin} for s in items}


def replay(root, cases, trial, *, without_stem=False):
    start = time.perf_counter()
    code = [
        Path(__file__),
        Path(jan_blend.__file__),
        Path("research/jan_prove.py"),
        Path("research/jan_pairs.py"),
        Path("research/fixedweight_fit.py"),
        Path("trustfill/metrics.py"),
        Path("trustfill/calibration.py"),
        Path("trustfill/adapters.py"),
        Path("trustfill/runner.py"),
    ]
    scope = dict(trial.panel.config)
    if without_stem:
        if not trial.gp:
            raise ValueError("Only GP has a shared cross-dataset parameter here")
        scope["datasets"] = [s for s in scope["datasets"] if s != "stem"]
        trial.name += "_nostem"
    spec = {
        "datasets": scope["datasets"],
        "name": trial.name,
        "manifest": MANIFEST,
        "seed": SEED,
        "sources": trial.origins(),
        "masks": trial.active,
        "calibration": trial.calibrations,
        "files": {p.name: checksum(p) for p in code},
        "means": checksum(root / "checks/fixed-means.json"),
    }
    folder = root / "replay" / f"{trial.name}-{digest(spec)[:12]}"
    if (folder / "results.json").exists():
        raise FileExistsError(f"Already completed {folder}")
    save_json(folder / "run.json", dict(spec, environment=environment()))
    print("Replaying", folder.name, flush=True)
    records, splits = [], {}
    for fold in range(5):
        roles = runner.split(cases, scope, fold)
        splits[fold] = {
            r: {
                "cases": [c.case_id for c in subset],
                "groups": sorted({c.group_id for c in subset}),
            }
            for r, subset in roles.items()
        }
        weight = trial.fit(roles["train"], fold)
        calibrators = {k: Calibrator(k) for k in trial.calibrations}
        for c in roles["calibration"]:
            x, p, _, _ = trial.predict(c, fold, weight)
            for cal in calibrators.values():
                cal.update(x, p, c.truth, c.holdout, c.image_id, c.group_id)
        states = {k: cal.state() for k, cal in calibrators.items()}
        if any(s["cases"] != len(roles["calibration"]) for s in states.values()):
            raise ValueError("Incomplete calibration")
        ids = {k: digest(v) for k, v in states.items()}
        save_json(
            folder / str(fold) / "fit.json",
            {
                "manifest": MANIFEST,
                "fold": fold,
                "gp_weight": weight,
                "splits_sha": digest(splits[fold]),
                "calibration": states,
                "calibration_id": ids,
            },
        )
        for c in roles["validation"]:
            x, pred, seconds, origin = trial.predict(c, fold, weight)
            dest = folder / str(fold) / f"{c.case_id}.npz"
            arrays = {"mean_sha256": value_hash(pred.mean)}
            if origin is not None:
                arrays["mean_path"] = str(origin)
            else:
                arrays["mean"] = pred.mean
            for kind, cal in calibrators.items():
                std = checked_array(cal.predict(x, pred), x, "std", sigma=True)
                scores = evaluate(c.truth, c.holdout, pred.mean, std)
                expected = trial.expect(c)
                if expected is not None and scores["nrmse"] != expected:
                    raise ValueError(f"{c.case_id}: mean differs from its source")
                suffix = "" if kind == "distance" else "_" + kind
                arrays["std" + suffix] = std
                records.append(
                    dict(
                        method=trial.name + suffix,
                        case_id=c.case_id,
                        group_id=c.group_id,
                        image_id=c.image_id,
                        mask_kind=c.mask_kind,
                        dataset=c.dataset,
                        replicate=c.replicate,
                        fold=fold,
                        seed=x.seed,
                        mode="full",
                        status="ok",
                        calibration=kind,
                        calibration_id=ids[kind],
                        prediction=str(dest),
                        std_key="std" + suffix,
                        source_inference_s=seconds,
                        **scores,
                    )
                )
            with atomic(dest) as tmp:
                np.savez_compressed(tmp, **arrays)
        print(
            fold,
            len(roles["validation"]),
            "GP",
            weight,
            round(time.perf_counter() - start, 1),
            flush=True,
        )
    expected = 3090 if without_stem else 3660
    if len(records) != expected * len(trial.calibrations):
        raise ValueError("Missing validation cases")
    save_json(folder / "splits.json", splits)
    save_json(folder / "results.json", records)
    save_json(folder / "timing.json", {"seconds": time.perf_counter() - start})
    save_json(
        root / "checks" / f"{trial.name}-replay.json",
        {
            "folder": folder.name,
            "run": checksum(folder / "run.json"),
            "results": checksum(folder / "results.json"),
            "splits": checksum(folder / "splits.json"),
        },
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("root", type=Path)
    p.add_argument("base", choices=HISTORY)
    p.add_argument("kind", choices=TRIALS)
    p.add_argument(
        "--without-stem",
        action="store_true",
        help="Exclude STEM from Train, Calibration and Validation (GP only).",
    )
    a = p.parse_args()
    manifest, cases = data.load(a.source, a.root / "dataset")
    if manifest != MANIFEST or len(cases) != 3660:
        raise ValueError("Unexpected data")
    replay(
        a.root, cases, Trial(a.root, cases, a.base, a.kind), without_stem=a.without_stem
    )
