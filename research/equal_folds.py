"""Run one additional Standard STEM rotation with the original equal configuration."""

import argparse
import json
from pathlib import Path

from trustfill import data, outputs, runner, storage


def run_standard(source: Path, root: Path, fold: int) -> Path:
    if fold not in range(1, 5):
        raise ValueError("Use the Standard CLI for fold 0 or choose fold 1–4")
    config = json.loads(Path("configs/equal.json").read_text())
    config["mode"] = "standard"
    # Omit only the extra distance-calibrated control. The ensemble still runs NLM.
    del config["methods"]["nlm"]
    runner.validate(config)
    manifest, cases = data.load(source, root / "dataset")
    dataset = json.loads((root / "dataset/manifest.json").read_text())
    if dataset["seed"] != config["seed"]:
        raise ValueError("Dataset seed differs from the frozen experiment")
    env = storage.environment()
    identity = {
        "manifest": manifest,
        "config": config,
        "models": {
            n: storage.fingerprint(m, [fold]) for n, m in config["methods"].items()
        },
        "software": {k: env[k] for k in ("python", "packages", "platform")},
        "folds": [fold],
    }
    run = root / f"equal-standard-fold{fold}-{storage.digest(identity)[:16]}"
    if (run / "results.json").exists():
        raise FileExistsError(f"Completed run at {run}")
    roles = runner.split(cases, config, fold)
    splits = {
        role: {
            "groups": sorted({c.group_id for c in subset}),
            "cases": [c.case_id for c in subset],
        }
        for role, subset in roles.items()
    }
    if not roles["calibration"] or not roles["validation"]:
        raise ValueError("Incomplete STEM rotation")
    storage.save_json(
        run / "run.json",
        {
            **identity,
            "environment": env,
            "source": str(source),
            "workers": 1,
            **{
                k: dataset[k]
                for k in ("limitations", "group_mapping", "grouping_assumption")
            },
        },
    )
    storage.save_json(run / "splits.json", {str(fold): splits})
    rows = []
    for name in config["methods"]:
        batch = runner.run_method((name, run, root, source, identity, cases))
        if [r["case_id"] for r in batch] != splits["validation"]["cases"] or any(
            r["status"] != "ok" for r in batch
        ):
            raise ValueError(f"Incomplete fold {fold} for {name}")
        rows.extend(batch)
    storage.save_json(run / "results.json", rows)
    outputs.rerank(run, Path("configs/ranking.json"))
    return run


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", type=Path, required=True)
    parser.add_argument("--root", type=Path, required=True)
    parser.add_argument("--fold", type=int, choices=range(1, 5), required=True)
    args = parser.parse_args()
    print(run_standard(args.source, args.root, args.fold))
