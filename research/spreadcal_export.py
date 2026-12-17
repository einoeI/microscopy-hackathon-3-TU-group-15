"""Rehearse B on the 122 originals with the locked Standard calibration, locally only."""

from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from examples import equal, strongweight
from research import spreadcal as sc
from research.finalists_export import verify
from research.finalists_preview import pack_channel
from research.lookup_oof import mean_hash, read
from research.spreadcal_report import decide
from research.spreadcal_source import MANIFEST, PARAMS, SEED, Archive, arguments
from trustfill import data
from trustfill.adapters import checked_array, make_input
from trustfill.api import DATASETS, Case
from trustfill.calibration import Calibrator
from trustfill.storage import checksum, save_json

ORIGINAL_EXPORT = "1c61430937fe766ff0628ff4e0a62ccb43092e0de66d96c34f75676bfb4252f5"


class ActiveSigma:
    """Supply #32's packer and its independent readback with the same final members."""

    def __init__(self, decision):
        self.distance = Calibrator.from_state(decision["states"]["distance"])
        self.pair = decision["pairs"]["B"]
        self.spreads = {}

    def add(self, x, mean, members, weights):
        # The #32 archive retained the final mean and weights but no individual
        # members. Reconstruct only the active ones, once, without redoing probes.
        if set(members) != {n for n, w in weights.items() if w > 0}:
            raise ValueError("Expected exactly the active final members")
        rebuilt = sum(weights[n] * members[n].astype(float) for n in sorted(members))
        key = mean_hash(mean)
        if (
            key in self.spreads
            or checked_array(rebuilt, x, "mean").tobytes() != mean.tobytes()
        ):
            raise ValueError("Different or duplicate original mean")
        self.spreads[key] = sc.disagreement(x, members, weights)[x.mask]

    def predict(self, x, p):
        sigma = sc.std(self.distance, x, p)
        sigma[x.mask] = sc.combine(
            sigma[x.mask], self.spreads[mean_hash(p.mean)], self.pair
        )
        return sigma


def prepare_channel(folder, originals, base, records, decision):
    channel = originals[0].dataset
    candidates = equal.load_candidates(
        strongweight.candidates(PARAMS["panel"], channel == "stem")
    )
    cal = ActiveSigma(decision)
    calls, single = 0, 0
    with np.load(base / f"{channel}-full.npz", allow_pickle=False) as archive:
        for img in originals:
            sid = img.image_id
            case = Case(
                f"original/{channel}/{sid}",
                channel,
                sid,
                img.group_id,
                0,
                img.original_kind,
                0,
                0,
                img.truth,
                np.zeros_like(img.original_mask),
            )
            x = make_input(case, {}, SEED)
            record = records[sid]
            weights = record["metadata"]["weights"]
            if (
                x.seed != record["seed"]
                or weights.keys() != candidates.keys()
                or not np.array_equal(x.mask, img.original_mask)
            ):
                raise ValueError("Mismatched original input or candidate panel")
            active = {n: v for n, v in candidates.items() if weights[n] > 0}
            if active.keys() != record["metadata"]["candidates"].keys():
                raise ValueError("Changed final candidate list")
            members = {n: p.mean for n, p in equal.run_candidates(active, x).items()}
            cal.add(x, archive[sid + "__mean"], members, weights)
            calls += len(active)
            single += len(active) == 1
        stats = pack_channel(folder, originals, archive, records, None, cal)
        with np.load(folder / f"{channel}-full.npz", allow_pickle=False) as saved:
            for img in originals:
                key = img.image_id + "__mean"
                if saved[key].tobytes() != archive[key].tobytes():
                    raise ValueError("Original mean changed during packing")
    return stats, calls, single


def preview(archive, source, root, base):
    summary = read(root / "comparison/summary.json")
    choices = sc.locked(root / summary["selection"], archive.checked(root))
    result = decide(summary["summary"], summary["paired"])
    if result != summary["decision"] or result["proposal"] != "B":
        raise ValueError("B did not qualify")
    target = root / "preview-B-fold0"
    if target.exists():
        raise FileExistsError(target)
    if base.name != ORIGINAL_EXPORT:
        raise ValueError("Expected the frozen #32 original export")
    expected = verify(base, archive.runs["standard"], "strongweight")
    records = read(base / "export.json")["images"]
    images = list(data._images(source))
    with TemporaryDirectory(dir=root) as tmp:
        folder = Path(tmp) / "preview"
        folder.mkdir()
        channels = {}
        calls, single = 0, 0
        for channel in DATASETS:
            originals = [img for img in images if img.dataset == channel]
            stats, count, n = prepare_channel(
                folder, originals, base, records, choices["0"]
            )
            channels[channel] = stats
            calls += count
            single += n
        if expected != channels or len(images) != 122:
            raise ValueError("Different original images or masks")
        receipt = {
            "status": "local-preview-only",
            "method": "strongweight",
            "variant": "B",
            "source_export": base.name,
            "manifest": MANIFEST,
            "seed": SEED,
            "validation_fold": 0,
            "calibration_fold": 1,
            "channels": channels,
            "pair": choices["0"]["pairs"]["B"],
            "active_calls": calls,
            "single": single,
            "choice_sha256": checksum(root / summary["selection"]),
            "code": checksum(Path(__file__)),
            "files": {p.name: checksum(p) for p in folder.glob("*.npz")},
        }
        save_json(folder / "proposal.json", receipt)
        folder.rename(target)
    print(target.name, len(images), calls, single, checksum(target / "proposal.json"))


if __name__ == "__main__":
    parser = arguments(__doc__)
    parser.add_argument("--originals", type=Path, required=True)
    args = parser.parse_args()
    preview(
        Archive(args.source, args.root, args.bank),
        args.source,
        args.root,
        args.originals,
    )
