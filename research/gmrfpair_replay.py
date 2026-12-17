"""Replay the frozen means. Recalibrate each final prediction on the next fold."""

import json
from hashlib import sha256
from pathlib import Path
from time import perf_counter

import numpy as np

from examples import finalmix_gmrf, strongweight
from research import finalists_calibration, finalmix_generate, finalmix_oof
from research import gmrfpair as pair
from research import gmrfpair_fit as fit
from research import gmrfpair_inputs as inputs
from research import lookup_oof as oof
from research import strongweight_oof as bank
from research.gmrfpair import FIT, SW, G
from research.lookup_fit import id_hash
from trustfill import data
from trustfill.adapters import checked_prediction, make_input
from trustfill.api import Prediction
from trustfill.calibration import Calibrator
from trustfill.storage import checksum, digest, save_json

KINDS = ("constant", "distance")
ADDITIONS = (*pair.PARTNERS, *pair.FIXED)
METHODS = (*inputs.SINGLES, SW, *ADDITIONS)
STAGES = (("quick", 0), *(("full", k) for k in range(data.FOLDS)))


def arguments(description):
    parser = inputs.arguments(description)
    parser.add_argument("--quick", type=Path, required=True)
    parser.add_argument("--freeze", required=True)
    return parser


def mixtures(c, model, means):
    for name in ADDITIONS:
        t = pair.contribution(model, name, c.dataset, c.mask_kind)
        partner = pair.PARTNERS.get(name, G)
        means[name] = pair.combine(t, means.__getitem__, partner)
        if not pair.eligible(c.dataset, c.mask_kind) and means[name] is not means[SW]:
            raise ValueError(f"{c.case_id}: changed excluded mean")


def live_check(case, means, path):
    """Include the skipped endpoint member in the parity test, outside inference."""
    with np.load(path, allow_pickle=False) as z:
        meta = json.loads(str(z["metadata"]))
        if not np.array_equal(z["mean"], means[FIT]):
            raise ValueError(f"{case.case_id}: live mixture differs")
    t = meta["t"]
    wanted = {SW} if t == 0 else {G} if t == 1 else {SW, G}
    if set(meta["members"]) != wanted:
        raise ValueError("Unexpected active adapters")
    for name in (SW, G):
        if name in wanted:
            actual = meta["members"][name]
        else:
            if name == SW:
                params = pair.SW_PARAMS
                predict = strongweight.build(params)
            else:
                params = finalmix_generate.method(G)["params"]
                predict = finalmix_gmrf.predict
            x = make_input(case, params, inputs.SEED)
            actual = sha256(
                checked_prediction(x, predict(x)).mean.tobytes()
            ).hexdigest()
        if sha256(means[name].tobytes()).hexdigest() != actual:
            raise ValueError(f"{case.case_id}: live {name} differs")


class Replay:
    def __init__(self, args):
        self.args = args
        self.cases = inputs.cases_for(args)
        self.hashes = inputs.verified(args)
        self.models = fit.frozen(args.root, self.cases, args.freeze)
        self.runs = inputs.sources(args, self.cases)
        info, rows = oof.checked_run(
            args.quick, fit.experiment(args.root, "quick"), self.cases
        )
        self.quick = {
            n: (args.quick, info, {k: v[n] for k, v in rows.items()})
            for n in ("axes", FIT)
        }

    def rows(self, mode, fold, role):
        """Stateless means may cross rotations. Trained controls may never do so."""
        args = self.args
        cal = role == "calibration"
        raw = {}
        if mode == "full":
            for name in inputs.EXTERNAL:
                run, info, _ = self.runs[name]
                raw[name] = finalists_calibration.raw_folder(run, info, name, fold)
        seen = set()
        for c, members in finalmix_oof.evaluation_rows(
            args.bank, self.cases, mode, fold, role
        ):
            key = c.case_id
            if key in seen or c.fold != (fold + int(cal)) % data.FOLDS:
                raise ValueError(f"Wrong {role} case {key}")
            seen.add(key)
            x = make_input(c, {}, inputs.SEED)
            means, records, times = {}, {}, {}
            for name in inputs.SINGLES:
                m = members[name]
                means[name] = bank.load_mean(args.bank, m)
                if not cal:
                    with np.load(args.bank / m["path"], allow_pickle=False) as z:
                        records[name] = json.loads(str(z["metadata"]))
                        times[name] = float(z["inference_s"])
            with np.load(inputs.sw_path(args.sw, c), allow_pickle=False) as z:
                means[SW] = inputs.checked_mean(c, z["mean"], self.hashes[key])
                if not cal:
                    records[SW] = json.loads(str(z["metadata"]))
            mixtures(c, self.models[fold], means)
            for name, folder in raw.items():
                with np.load(folder / f"{key}.npz", allow_pickle=False) as z:
                    mu = z["mean"]
                if (
                    mu.shape != c.truth.shape
                    or mu.dtype != np.float32
                    or not np.isfinite(mu).all()
                    or not np.array_equal(
                        mu[~x.mask], x.image[~x.mask].astype(np.float32)
                    )
                ):
                    raise ValueError(f"{name}: invalid raw prediction for {key}")
                means[name] = mu
            if not cal:
                for name in ("axes", SW, *raw):
                    times[name] = self.runs[name][2][key]["inference_s"]
                if mode == "quick":
                    live_check(c, means, args.quick / FIT / "0" / f"{key}.npz")
            yield c, x, means, records, times
        if seen != {c.case_id for c in data.select(self.cases, mode, fold, role)}:
            raise ValueError(f"Incomplete {role} split")


def calibrate(replay):
    start = perf_counter()
    pooled = Calibrator("distance")
    states = {}
    for mode, fold in STAGES:
        names = METHODS if mode == "quick" else (*METHODS, *inputs.EXTERNAL)
        models = {n: {kind: Calibrator(kind) for kind in KINDS} for n in names}
        keys = []
        for c, x, means, _, _ in replay.rows(mode, fold, "calibration"):
            keys.append(c.case_id)
            for n in names:
                finalists_calibration.update(models[n], c, x, Prediction(means[n]))
            if mode == "full":
                pooled.update(
                    x,
                    Prediction(means[FIT]),
                    c.truth,
                    c.holdout,
                    c.image_id,
                    c.group_id,
                )
        saved = {
            n: {
                kind: dict(cal.state(), failed_channels={})
                for kind, cal in group.items()
            }
            for n, group in models.items()
        }
        original = replay.quick if mode == "quick" else replay.runs
        for n, (run, _, _) in original.items():
            state = oof.read(run / n / str(fold) / "calibration.json")
            if saved[n]["constant"] != state:
                raise ValueError(f"{mode}/{fold}/{n}: changed constant calibration")
        states[f"{mode}/{fold}"] = {"cases": id_hash(keys), "models": saved}
        print(
            mode,
            fold,
            len(keys),
            "Calibration",
            round(perf_counter() - start, 2),
            flush=True,
        )
    result = {
        "freeze": replay.args.freeze,
        "states": states,
        "pooled": pooled.state(),
        "quick": checksum(replay.args.quick / "results.json"),
        "seconds": perf_counter() - start,
    }
    target = replay.args.root / "calibration.json"
    save_json(target, result)
    print("Calibration SHA-256", checksum(target), "pooled", digest(result["pooled"]))


if __name__ == "__main__":
    calibrate(Replay(arguments(__doc__).parse_args()))
