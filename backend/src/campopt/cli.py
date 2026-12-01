"""Command line: campopt sim generate | calibrate, model accuracy, backtest, tune."""

import argparse
import json
from pathlib import Path

from campopt.evaluation import tune
from campopt.evaluation.accuracy import accuracy
from campopt.evaluation.compare import TUNED_PATH, compare
from campopt.lake import store
from campopt.policy.presets import PRESETS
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

    bt = commands.add_parser("backtest", help="compare policies on closed-loop backtests")
    bt.add_argument("--seeds", type=int, nargs="+", default=list(tune.HOLDOUT_SEEDS))
    bt.add_argument("--days", type=int, default=120)
    bt.add_argument(
        "--policies",
        nargs="+",
        default=["static", "naive", "conservative", "balanced", "aggressive"],
        help="static, naive, oracle, <preset> or <preset>-tuned",
    )
    bt.add_argument("--out", type=Path, default=Path("backtest-results/latest.json"))
    tn = commands.add_parser("tune", help="tune presets on the tuning seeds")
    tn.add_argument("--presets", nargs="+", default=list(PRESETS))
    tn.add_argument("--days", type=int, default=120)
    args = parser.parse_args(argv)

    if args.command == "backtest":
        results = compare(args.policies, args.seeds, args.days)
        cols = ["pct_of_oracle", "profit", "spend", "false_kills", "pauses", "loss_dollars"]
        print(f"{'policy':22s}" + "".join(f"{c:>15s}" for c in cols))
        for name, r in results.items():
            print(f"{name:22s}" + "".join(f"{r[c]:>15,.1f}" for c in cols))
        args.out.parent.mkdir(parents=True, exist_ok=True)
        summary = {"seeds": args.seeds, "days": args.days, "results": results}
        args.out.write_text(json.dumps(summary, indent=2))
        return
    if args.command == "tune":
        tuned = tune.load(TUNED_PATH) if TUNED_PATH.exists() else {}
        for name in args.presets:
            tuned[name] = tune.tune(PRESETS[name], days=args.days)
            tune.save(list(tuned.values()), TUNED_PATH)
        return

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
