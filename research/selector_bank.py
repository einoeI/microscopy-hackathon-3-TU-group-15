"""Recompute #37's index read-only, before any #35 model sees a training label."""

import argparse
from pathlib import Path
from tempfile import TemporaryDirectory

from research import lookup_oof as oof
from trustfill.storage import checksum, save_json


def index_dir(bank):
    return bank / "lookup" / "oof"


def checked_index(root, bank):
    """Bind the fit and the comparison to exactly the audited partitions."""
    folder = index_dir(bank)
    index = oof.read(folder / "index.json")
    if (
        index != oof.read(root / "selector" / "verified.json")
        or index["catalog"] != oof.catalog()
        or index["manifest"] != oof.settings()["manifest"]
        or any(
            checksum(folder / f"{part}.json") != expected
            for part, expected in index["parts"].items()
        )
    ):
        raise ValueError("OOF bank changed since verification")
    return index


def verify(root, bank, cases):
    if root.resolve().is_relative_to(bank.resolve()):
        raise ValueError("Use a separate output root outside the read-only bank")
    original = index_dir(bank)
    index = oof.read(original / "index.json")
    common, stem = (bank / name for name in index["runs"])
    if any(run.resolve().parent != bank.resolve() for run in (common, stem)):
        raise ValueError("Expected candidate runs directly under the bank")
    # build_bank checks both complete runs, including masks, per-case seeds,
    # visible pixels, recomputed losses on H and the duplicate axes predictions.
    with TemporaryDirectory(dir=root) as tmp:
        oof.build_bank(Path(tmp), cases, common, stem)
        verified = oof.read(index_dir(Path(tmp)) / "index.json")
        if verified != index or any(
            checksum(original / f"{k}.json") != sha
            for k, sha in verified["parts"].items()
        ):
            raise ValueError("Candidate means or targets differ from the OOF index")
        save_json(root / "selector" / "verified.json", verified)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--bank", type=Path, required=True)
    args = parser.parse_args()
    verify(args.root, args.bank, oof.dataset(args.source, args.root))
