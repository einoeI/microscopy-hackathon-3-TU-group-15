"""Run from the repository root with python -m trustfill."""

import argparse
import json
import time
from pathlib import Path

from . import data
from .outputs import plot, rerank
from .runner import MODES, run_experiment
from .storage import read_json


def main():
    parser = argparse.ArgumentParser(description="Trust the Fill · offline evaluation")
    commands = parser.add_subparsers(dest="action", required=True)
    prepare = commands.add_parser("prepare", help="generate or verify immutable masks")
    prepare.add_argument(
        "--mapping", type=Path, help="local group and fold assignments (JSON)"
    )
    run = commands.add_parser("run", help="resume an experiment and report")
    run.add_argument("--mode", choices=MODES)
    run.add_argument(
        "--workers", type=int, default=1, help="parallel methods (use 1 on GPU)"
    )
    run.add_argument("--no-plots", action="store_true")
    rank = commands.add_parser("rank", help="recalculate rankings from saved results")
    charts = commands.add_parser(
        "plot", help="draw predictions from a finished experiment"
    )
    charts.add_argument("--case", help="case_id from cases.csv")
    for p in (prepare, run):
        p.add_argument("--config", type=Path, default=Path("configs/experiment.json"))
        p.add_argument("--source", type=Path, default=Path("challenge/data"))
        p.add_argument("--root", type=Path, default=Path("runs"))
    for p in (run, rank):
        p.add_argument("--ranking", type=Path, default=Path("configs/ranking.json"))
    for p in (rank, charts):
        p.add_argument("run", type=Path)
    rank.add_argument("others", type=Path, nargs="*", help="other compatible runs")
    original = commands.add_parser(
        "export", help="pack original images locally, no upload"
    )
    original.add_argument("run", type=Path)
    original.add_argument("--method", required=True)
    original.add_argument("--fold", type=int, choices=range(5), required=True)
    args = parser.parse_args()
    start = time.perf_counter()
    if args.action == "rank":
        rerank(args.run, args.ranking, args.others)
    elif args.action == "export":
        from .export import export

        print(export(args.run, args.method, args.fold))
    elif args.action == "plot":
        plot(args.run, args.case)
    else:
        config = json.loads(read_json(args.config))
        if args.action == "prepare":
            print(
                data.prepare(
                    args.source,
                    args.root / "dataset",
                    config.get("dataset_seed", config["seed"]),
                    args.mapping,
                )
            )
        else:
            if args.mode:
                config["mode"] = args.mode
            directory, stats = run_experiment(
                config, args.source, args.root, args.workers
            )
            rerank(directory, args.ranking)
            if not args.no_plots:
                plot(directory)
            if stats["failures"]:
                raise SystemExit("Incomplete run. See cases.csv and incomplete.csv.")
    print(f"Total {time.perf_counter() - start:.2f} s")


if __name__ == "__main__":
    main()
