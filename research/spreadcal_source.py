"""Read-only adapter for the training-free #61 archive. No scores during selection."""

import argparse
from pathlib import Path

import numpy as np

from examples import selfweight, strongweight
from research import finalists, finalists_calibration
from research import lookup_oof as oof
from research import strongweight_oof as bank
from research.finalists_add import strongweight_spec
from research.lookup_fit import id_hash
from trustfill import data
from trustfill.adapters import make_input
from trustfill.storage import checksum, digest, load_prediction, save_json

SEED = 152026
MANIFEST = "a0640ec1005c69fac91b12fd00832fe853f8c73673457a9ff65e99d44c8b3615"
RUNS = {
    "quick": "quick-1a75c1ff27a5e49d",
    "standard": "standard-b17925b40fdc9bf7",
    "full": "full-58d8efdf085e8c1f",
}
CASE_IDS = {
    "quick": "0ca354ffdd83ba5145fc040dfb8d48bdf216834ea19b6cb6ded49cf6ec602261",
    "standard": "dc6e5098b5c0c4c7c49ae03f8f6a31af147a282cbaf52049b0a4679fa46808bf",
    "full": "2cfd5b3a51930dcbab93ed0fc7c5111ddf8386996f7f9aa517d486805471dc9f",
}
# #32 Calibration-only fingerprints in outer rotation order, never outer losses.
CALIBRATION_MEANS = (
    "8410eafdec7af8f392643e411e703cb54c674a82f9dc8fcdaca19d44754bb82a",
    "bd524fbceaf6b0573533b80178d4507c567db7a22ea7424904a6b73989e38f94",
    "3f63f90d81356716aadb7867af482a19844bd4235c30bf333dd50d51db15a0a7",
    "1ab0586447fbbe1522824304fbff30606f51fea0aade48339d19c0b1407430db",
    "c84024a7ed2d7537c7c648aa8839409a49aa2743dc547612bbb0a3c230a94a58",
)
PARAMS = {"panel": 3, "rule": "mix", "checks": 2, "ridge": 0.02}
REFERENCES = ("axes", "patch_smooth")


def check_mixture(x, p, members):
    """Match the sorted #34 accumulation on the final mask, down to Float32 bits."""
    names = strongweight.candidates(PARAMS["panel"], x.dataset == "stem")
    meta = p.metadata
    weights = meta["weights"]
    values = np.asarray([weights[n] for n in names])
    active = {n for n in names if weights[n] > 0}
    gram = np.asarray(meta["gram"])
    if (
        members.keys() != names.keys()
        or weights.keys() != names.keys()
        or active != meta["candidates"].keys()
        or len(meta["checks"]) != PARAMS["checks"]
        or gram.shape != (len(names), len(names))
        or not np.isfinite(gram).all()
        or np.any(values < 0)
        or not np.allclose(
            values, selfweight.weights(gram, "mix", PARAMS["ridge"]), rtol=0, atol=1e-10
        )
    ):
        raise ValueError("Invalid final weights or probe metadata")
    rebuilt = sum(weights[n] * members[n].astype(float) for n in names if n in active)
    rebuilt[~x.mask] = x.image[~x.mask]
    if rebuilt.astype(np.float32).tobytes() != p.mean.tobytes():
        raise ValueError("Members and weights do not reproduce the frozen mean")


class Archive:
    """Bind the uncalibrated cache to its exact model, dataset and role lists."""

    def __init__(self, source, root, bank_root):
        if root.resolve() == bank_root.resolve():
            raise ValueError("Use a separate output directory")
        self.bank = bank_root
        self.cases = oof.dataset(source, root)
        self.runs = {key: bank_root / run for key, run in RUNS.items()}
        index = bank.read_index(bank_root)
        if (
            index["manifest"] != MANIFEST
            or index["seed"] != SEED
            or checksum(bank_root / bank.FOLDER / "index.json")
            != "b15a36548b865fd3bc551fe95d789c25e79e7d9275dccd7726147fd744e09ca6"
        ):
            raise ValueError("Different #61 index, manifest or seed")
        full = self.runs["full"]
        info = finalists_calibration.full_inputs(
            [full], self.cases, strongweight_spec()
        )["strongweight"][1]
        self.cache = finalists_calibration.raw_folder(full, info, "strongweight", 0)
        config = oof.read("configs/strongweight.json")
        self.inputs = {
            "manifest": MANIFEST,
            "seed": SEED,
            "index": digest(index),
            "models": digest(info["models"]),
            "runs": {},
        }
        for mode, run in self.runs.items():
            record = oof.read(run / "run.json")
            roles = finalists.checked_roles(record, run, self.cases)
            ids = [c.case_id for split in roles for c in split["validation"]]
            if (
                record["config"] != dict(config, mode=mode)
                or config["methods"]["strongweight"]["params"] != PARAMS
                or record["models"] != info["models"]
                or record["software"] != index["software"]
                or record["environment"]["commit"]
                != "9d7070843407daf39335adab960be06fed1c5d39"
                or record["environment"]["dirty"]
                or id_hash(ids) != CASE_IDS[mode]
                or len(set(ids)) != len(ids)
            ):
                raise ValueError(f"{mode}: different #61 model, environment or cases")
            self.inputs["runs"][mode] = {
                "run": checksum(run / "run.json"),
                "splits": checksum(run / "splits.json"),
                "case_ids": id_hash(ids),
                "cases": len(ids),
            }

    def raw(self, case):
        p, _ = load_prediction(self.cache / f"{case.case_id}.npz")
        if (
            p.mean.dtype != np.float32
            or p.mean.shape != case.holdout.shape
            or not np.isfinite(p.mean).all()
        ):
            raise ValueError(f"Bad cached prediction on {case.case_id}")
        return p

    def rows(self, mode, fold, role, *, controls=True):
        """One final image at a time. Never use a probe prediction or another sigma."""
        for case, refs in bank.evaluation_rows(self.bank, self.cases, mode, fold, role):
            x = make_input(case, {}, SEED)
            p = self.raw(case)
            names = strongweight.candidates(PARAMS["panel"], x.dataset == "stem")
            means = {n: bank.load_mean(self.bank, refs[n]) for n in names}
            extra = (
                {n: bank.load_mean(self.bank, refs[n]) for n in REFERENCES}
                if controls
                else {}
            )
            yield case, x, p, means, extra

    def verify(self):
        """Visit each raw prediction in its Calibration role before any scoring."""
        evidence = {}
        for k in range(data.FOLDS):
            hashes, metadata = {}, {}
            for c, x, p, members, controls in self.rows("full", k, "calibration"):
                if c.fold != (k + 1) % data.FOLDS:
                    raise ValueError("Unexpected calibration fold")
                check_mixture(x, p, members)
                visible = ~x.mask
                observed = x.image[visible].astype(np.float32)
                for mean in (*members.values(), *controls.values()):
                    if (
                        mean.shape != x.image.shape
                        or not np.isfinite(mean).all()
                        or not np.array_equal(mean[visible], observed)
                    ):
                        raise ValueError(f"Not a final-mask prediction on {c.case_id}")
                hashes[c.case_id] = oof.mean_hash(p.mean)
                metadata[c.case_id] = digest(p.metadata)
            if digest(hashes) != CALIBRATION_MEANS[k]:
                raise ValueError(f"Different Calibration means in rotation {k}")
            evidence[str(k)] = {
                "cases": len(hashes),
                "means": digest(hashes),
                "metadata": digest(metadata),
            }
            print("Verified Calibration", k, len(hashes), flush=True)
        return {"sources": self.inputs, "calibration": evidence}

    def check_refit(self, mode, fold, states):
        run = self.runs[mode]
        for name, key in (("axes", "axes"), ("strongweight", "constant")):
            old = oof.read(run / name / str(fold) / "calibration.json")
            if dict(states[key], failed_channels={}) != old:
                raise ValueError(f"{name}: different constant calibration")

    def checked(self, root):
        proof = oof.read(root / "verified.json")
        if proof["sources"] != self.inputs or any(
            proof["calibration"][str(k)]["means"] != expected
            for k, expected in enumerate(CALIBRATION_MEANS)
        ):
            raise ValueError("Changed inputs after preflight")
        return proof


def arguments(description):
    parser = argparse.ArgumentParser(description=description)
    for name in ("source", "root", "bank"):
        parser.add_argument("--" + name, type=Path, required=True)
    return parser


if __name__ == "__main__":
    args = arguments(__doc__).parse_args()
    target = args.root / "verified.json"
    if target.exists():
        raise FileExistsError(target)
    save_json(target, Archive(args.source, args.root, args.bank).verify())
