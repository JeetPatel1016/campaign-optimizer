"""Command line: campopt sim generate | calibrate, campopt model accuracy."""

import argparse
from pathlib import Path

from campopt.evaluation.accuracy import accuracy
from campopt.lake import store
from campopt.sim import reporting
from campopt.sim.calibrate import TARGETS, calibration, simulate_static
from campopt.sim.config import SimConfig


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(prog="campopt")
    commands = parser.add_subparsers(dest="command", required=True)
    sim = commands.add_parser("sim", help="simulated world").add_subparsers(
        dest="action", required=True
    )
    model = commands.add_parser("model", help="statistical model").add_subparsers(
        dest="action", required=True
    )
    generate = sim.add_parser("generate", help="simulate at launch budgets and write the lake")
    check = sim.add_parser("calibrate", help="print calibration checks")
    acc = model.add_parser("accuracy", help="estimator vs raw 7-day ROAS against the truth")
    for p in (generate, check, acc):
        p.add_argument("--seed", type=int, default=7)
        p.add_argument("--days", type=int, default=120)
    generate.add_argument("--out", type=Path, default=Path("lake"))
    args = parser.parse_args(argv)

    world = simulate_static(SimConfig(seed=args.seed, n_days=args.days))
    if args.action == "generate":
        tables = {
            "costrev": reporting.costrev(world, args.days),
            "revenue_revisions": reporting.revenue_revisions(world, args.days),
            "trends": reporting.trends(world, args.days),
            "_truth": reporting.truth(world),
        }
        for name, df in tables.items():
            store.write(args.out, name, df)
            print(f"{name}: {len(df):,} rows")
    elif args.action == "accuracy":
        for name, value in accuracy(world, args.days).items():
            print(f"{name:12s} {value:8.3f}")
    else:
        for name, value in calibration(world).items():
            lo, hi = TARGETS[name]
            status = "ok" if lo <= value <= hi else "OUT OF RANGE"
            print(f"{name:32s} {value:8.2f}   target {lo}-{hi}   {status}")


if __name__ == "__main__":
    main()
