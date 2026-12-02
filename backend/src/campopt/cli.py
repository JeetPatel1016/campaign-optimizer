"""Command line: campopt sim | model | backtest | tune | llm | db."""

import argparse
import json
import urllib.request
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from campopt import datagen
from campopt.config import REPO_ROOT, Settings
from campopt.db import models
from campopt.db import seed as db_seed
from campopt.db.session import make_engine, make_sessions
from campopt.evaluation import tune
from campopt.evaluation.accuracy import accuracy
from campopt.evaluation.backtest import ModelPolicy, morning_view
from campopt.evaluation.compare import TUNED_PATH, compare
from campopt.lake import store
from campopt.llm.advisor import OpenAIAdvisor
from campopt.llm.layer import LLMLayer
from campopt.pipeline import run_daily
from campopt.policy.presets import PRESETS
from campopt.sim import reporting
from campopt.sim.calibrate import TARGETS, calibration, simulate_static
from campopt.sim.config import SimConfig
from campopt.sim.world import World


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
    sim.add_parser("init", help="seed MySQL and write the first days of history (demo stack)")
    tick = sim.add_parser("tick", help="play the next day with the budgets in MySQL (demo stack)")
    tick.add_argument("--post-run", metavar="URL", help="then queue a run, e.g. http://api:8000")
    when = tick.add_mutually_exclusive_group()
    when.add_argument(
        "--date", type=date.fromisoformat, help="load date to play up to (default: today, UTC)"
    )
    when.add_argument("--next-day", action="store_true", help="play one more day (tests)")

    bt = commands.add_parser("backtest", help="compare policies on closed-loop backtests")
    bt.add_argument("--seeds", type=int, nargs="+", default=list(tune.HOLDOUT_SEEDS))
    bt.add_argument("--days", type=int, default=120)
    bt.add_argument(
        "--policies",
        nargs="+",
        default=["static", "naive", "conservative", "balanced", "aggressive"],
        help="static, naive, oracle, <preset> or <preset>-tuned",
    )
    bt.add_argument("--out", type=Path, default=Settings().backtest_path)
    tn = commands.add_parser("tune", help="tune presets on the tuning seeds")
    tn.add_argument("--presets", nargs="+", default=list(PRESETS))
    tn.add_argument("--days", type=int, default=120)
    llm = commands.add_parser("llm", help="LLM layer").add_subparsers(dest="action", required=True)
    sample = llm.add_parser("sample", help="make one real OpenAI call and save it as a fixture")
    sample.add_argument("--seed", type=int, default=1)
    sample.add_argument("--day", type=int, default=60)
    sample.add_argument("--out", type=Path, default=Path("tests/fixtures/openai_reply.json"))
    db = commands.add_parser("db", help="MySQL").add_subparsers(dest="action", required=True)
    db.add_parser("upgrade", help="apply migrations")
    db_seed_cmd = db.add_parser("seed", help="add demo CMs, campaigns, presets and rules")
    db_seed_cmd.add_argument("--seed", type=int, default=7, help="simulator seed for campaigns")
    run_cmd = commands.add_parser("run", help="one daily optimizer run against MySQL and the lake")
    run_cmd.add_argument("--as-of", type=date.fromisoformat, required=True, help="load date")
    schema = commands.add_parser("api-schema", help="write the API's OpenAPI schema (web client)")
    schema.add_argument(
        "--out", type=Path, default=REPO_ROOT / "web" / "src" / "api" / "openapi.json"
    )
    args = parser.parse_args(argv)

    if args.command == "api-schema":
        from campopt.api.main import app

        args.out.write_text(json.dumps(app.openapi(), indent=2) + "\n", encoding="utf-8")
        print(f"wrote {args.out}")
        return
    if args.command == "run":
        with make_sessions(make_engine())() as session:
            run_id = run_daily(session, args.as_of)
            run = session.get(models.Run, run_id)
            assert run is not None
            print(f"run {run_id}: {run.campaigns} campaigns, actions {run.action_counts}")
            print(f"LLM: {run.llm_calls} calls, ${run.llm_cost:.4f}, gate {run.llm_stats}")
        return
    if args.command == "db":
        settings = Settings()
        url = settings.sqlalchemy_url
        if args.action == "upgrade":
            db_seed.upgrade(url)
        else:
            presets = tune.load(TUNED_PATH)
            with make_sessions(make_engine(url))() as session:
                world = World(SimConfig(seed=args.seed))
                db_seed.seed(session, world, list(presets.values()), auto_apply=settings.auto_apply)
        return
    if args.command == "llm":
        record_openai_sample(args.seed, args.day, args.out)
        return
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

    if args.action in ("init", "tick"):
        settings = Settings()
        with make_sessions(make_engine(settings.sqlalchemy_url))() as session:
            if args.action == "init":
                wrote = datagen.init(session, settings, list(tune.load(TUNED_PATH).values()))
                print("wrote history" if wrote else "lake already has data; nothing to do")
            else:
                today = args.date
                if args.next_day:  # tests: one more day than the lake has
                    latest = store.latest_date(settings.lake_root)
                    today = latest + timedelta(days=2) if latest else None
                load_date = datagen.tick(session, settings, today)
                if load_date is not None:
                    print(f"played up to {load_date - timedelta(days=1)}")
                as_of = load_date or today or datagen.utc_today()
                # queue today's run if there isn't one yet, so a failed POST is retried next tick
                if args.post_run and not has_run(args.post_run, as_of):
                    queue_run(args.post_run, as_of)
                elif load_date is None:
                    print("the lake already has yesterday; nothing to do")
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


def has_run(api: str, as_of: date) -> bool:
    """Whether a run for `as_of` was already queued (whatever its status)."""
    with urllib.request.urlopen(f"{api.rstrip('/')}/api/runs?limit=5", timeout=30) as response:
        return any(run["as_of"] == as_of.isoformat() for run in json.load(response))


def queue_run(api: str, as_of: date) -> None:
    """POST /api/runs for `as_of` (the scheduler does this after each tick)."""
    request = urllib.request.Request(
        f"{api.rstrip('/')}/api/runs",
        data=json.dumps({"as_of": as_of.isoformat()}).encode(),
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=30) as response:
        print(f"queued run {json.load(response)['id']} for {as_of}")


def record_openai_sample(seed: int, day: int, out: Path) -> None:
    """Run the optimizer on one simulated morning with a real OpenAI advisor (one call)."""
    settings = Settings()
    if settings.openai_api_key is None:
        raise SystemExit("OPENAI_API_KEY is not set: copy .env.example to .env and fill it in")
    from openai import OpenAI

    client = OpenAI(api_key=settings.openai_api_key.get_secret_value())
    recorded: list[dict[str, Any]] = []

    class Recorder:  # passes calls through to OpenAI and keeps what was sent and received
        responses = None

        def parse(self, **kwargs: Any) -> Any:
            response = client.responses.parse(**kwargs)
            recorded.append(
                {
                    "model": response.model,
                    "prompt": kwargs["input"][1]["content"],
                    "output_text": response.output_text,
                    "usage": response.usage.model_dump() if response.usage else None,
                }
            )
            return response

    recorder = Recorder()
    recorder.responses = recorder  # type: ignore[assignment]
    advisor = OpenAIAdvisor(
        settings.openai_model,
        settings.openai_price_in,
        settings.openai_price_out,
        settings.openai_web_search,
        client=recorder,
    )
    world = simulate_static(SimConfig(seed=seed, n_days=day))
    layer = LLMLayer(advisor, mode="shadow", max_calls_per_day=1)
    ModelPolicy(tune.load(TUNED_PATH)["balanced"], llm=layer)(
        morning_view(world, day, world.launch_budget)
    )
    if not recorded:
        raise SystemExit("no campaign passed the gate on that morning; try another --day")
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(recorded[0], indent=2) + "\n")
    call = layer.calls[0]
    print(
        f"{call['topic']}: {call['tokens_in']} in / {call['tokens_out']} out, ${call['cost']:.5f}"
    )
    print(f"saved {out}")


if __name__ == "__main__":
    main()
