"""Read-only, input-addressed acceleration. No scores, fit labels or sigmas."""

import json
from pathlib import Path

from examples import nearweight
from examples import regionweight_probes as probes
from research import strongweight_oof as bank


def combine(x, source, supplement):
    """Reuse the completed #76 predictions and add the missing #61 column."""
    arrays, checks = source
    extra, records = supplement
    if arrays.keys() & extra.keys():
        raise ValueError("Duplicate probe column")
    panel = set(nearweight.panel(x))
    combined = []
    for left, right in zip(checks, records, strict=True):
        if left["input"] != right["input"]:
            raise ValueError("Different probe inputs")
        if left["members"].keys() & right["members"].keys() or not panel <= (
            left["members"].keys() | right["members"].keys()
        ):
            raise ValueError("Incorrect probe panel")
        combined.append(
            {
                "input": left["input"],
                "members": left["members"] | right["members"],
                "failed": left["failed"] | right["failed"],
                "seconds": left["seconds"] | right["seconds"],
            }
        )
    # nearweight.fits verifies the regenerated children, shapes, panel and values.
    return arrays | extra, combined


class Memo:
    """Both indices refer only to training-free member predictions."""

    def __init__(self, index):
        self.folder = Path(index).parent
        info = json.loads(Path(index).read_text())
        self.parent = Path(info["parent"])
        self.hashes = info["files"]
        self.outer = info.get("outer", {})
        self.bank = Path(info["bank"])

    def raw(self, x):
        original, extra = self.hashes[probes.identity(x)]
        return combine(
            x,
            probes.read_probes(self.parent, x, original),
            probes.read_probes(self.folder / "biharmonic", x, extra),
        )

    def __call__(self, x):
        members = self.outer[probes.identity(x)]
        return self.raw(x), {
            n: bank.load_mean(self.bank, members[n]) for n in nearweight.panel(x)
        }
