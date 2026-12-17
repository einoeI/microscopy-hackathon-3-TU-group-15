"""Check both paths against live predictions on 30 Train-0 cases before the run."""

import argparse
from pathlib import Path
from time import perf_counter

import numpy as np

from examples import nearweight as nw
from research import finalmix_generate
from research import lookup_oof as oof
from research import nearweight_fit as fit
from research.regionweight_data import SEED
from trustfill import runner
from trustfill.adapters import checked_prediction, make_input
from trustfill.storage import checksum, digest, save_json


def check(root, source):
    cases = oof.dataset(source, root)
    fit.check(root, cases)
    config = fit.experiment(root, "standard")
    train = runner.split(cases, config, 0)["train"]
    path = root / "nearweight"
    pilot = finalmix_generate.pilot_cases(cases)
    records = []
    for name in nw.VARIANTS:
        method = config["methods"][name]
        params, _ = runner.model_config(method, train, SEED, root, 0)
        cached = nw.build(params)
        plain = dict(params)
        del plain["memo"]
        live = nw.build(plain)
        for c in pilot:
            x = make_input(c, {}, SEED)
            start = perf_counter()
            a = checked_prediction(x, live(x))
            mid = perf_counter()
            b = checked_prediction(x, cached(x))
            end = perf_counter()
            w = tuple(b.metadata["weights"].values())
            if (
                not np.array_equal(a.mean, b.mean)
                or a.metadata != b.metadata
                or min(w) < 0
                or abs(sum(w) - 1) > 1e-12
            ):
                raise ValueError(f"{name}/{c.case_id}: inconsistent memo or simplex")
            records.append(
                {
                    "method": name,
                    "id": c.case_id,
                    "live": mid - start,
                    "memo": end - mid,
                }
            )
        print(
            name,
            len(pilot),
            sum(r["live"] for r in records if r["method"] == name),
            flush=True,
        )
    save_json(
        path / "checked.json",
        {
            "freeze": checksum(path / "freeze.json"),
            "ids": digest([c.case_id for c in pilot]),
            "records": records,
        },
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--source", type=Path, required=True)
    check(**vars(parser.parse_args()))
