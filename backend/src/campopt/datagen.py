"""The demo's simulated world, driven by the budgets in MySQL (the datagen and scheduler services).

The world is rebuilt from its seed on every call and replayed with the budgets recorded in
budget_history. Its random draws are fixed by the seed, so a replay reproduces exactly what was
already written to the lake; the only state is the lake and MySQL.

The demo runs in real time: init writes `sim_history_days` of history ending the day before
yesterday, and each tick plays the days up to yesterday, then the scheduler queues today's run.
Init records day 0 in the lake (START_FILE); ticks read it back.
"""

from collections.abc import Sequence
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

import numpy as np
from sqlalchemy import select
from sqlalchemy.orm import Session

from campopt.config import Settings
from campopt.db import models
from campopt.db.seed import seed
from campopt.lake import store
from campopt.policy.presets import Preset
from campopt.sim import reporting
from campopt.sim.config import SimConfig
from campopt.sim.world import Floats, World

START_FILE = "start_date"  # in the lake root: day 0 of the demo world, written by init


def utc_today() -> date:
    """The demo's calendar day: new days start at midnight UTC."""
    return datetime.now(UTC).date()


def make_world(settings: Settings, start: date) -> World:
    cfg = SimConfig(seed=settings.sim_seed, n_days=settings.sim_horizon_days, start_date=start)
    return World(cfg)


def budget_matrix(session: Session, world: World, days: int) -> Floats:
    """Budget in force per campaign (rows) and day (columns) for the first `days` days."""
    index = {cid: i for i, cid in enumerate(world.ids)}
    out = np.zeros((len(world.ids), days))
    rows = session.execute(
        select(
            models.BudgetHistory.campaign_id,
            models.BudgetHistory.effective_date,
            models.BudgetHistory.budget,
        ).order_by(models.BudgetHistory.effective_date, models.BudgetHistory.id)
    )
    for cid, effective, budget in rows:  # later entries overwrite from their date on
        out[index[cid], max((effective - world.cfg.start_date).days, 0) :] = budget
    return out


def _play(session: Session, world: World, days: int) -> None:
    budgets = budget_matrix(session, world, days)
    for day in range(days):
        world.step(budgets[:, day])


def init(
    session: Session, settings: Settings, presets: Sequence[Preset], today: date | None = None
) -> bool:
    """Seed MySQL and write `sim_history_days` days, unless the lake has data.

    The history ends the day before yesterday, so the first tick plays yesterday and queues
    today's run.
    """
    root = settings.lake_root
    if store.latest_date(root) is not None:
        return False
    days = settings.sim_history_days
    start = (today or utc_today()) - timedelta(days=days + 1)
    world = make_world(settings, start)
    seed(session, world, presets, auto_apply=settings.auto_apply)
    _play(session, world, days)
    store.write(root, "costrev", reporting.costrev(world, days))
    store.write(root, "revenue_revisions", reporting.revenue_revisions(world, days))
    store.write(root, "trends", reporting.trends(world, days))
    store.write(root, "_truth", reporting.truth(world))
    (root / START_FILE).write_text(start.isoformat())
    return True


def start_date(root: Path) -> date | None:
    """Day 0 of the demo world, as recorded by init."""
    path = root / START_FILE
    return date.fromisoformat(path.read_text().strip()) if path.exists() else None


def tick(session: Session, settings: Settings, today: date | None = None) -> date | None:
    """Play every day up to yesterday with the MySQL budgets.

    Returns the new load date (the run's as_of, which is today), or None if the lake already
    has yesterday. After downtime it catches up on all the missed days at once.
    """
    root = settings.lake_root
    start, latest = start_date(root), store.latest_date(root)
    if start is None or latest is None:
        raise RuntimeError("the lake is empty: run `campopt sim init` first")
    load_date = today or utc_today()
    if latest >= load_date - timedelta(days=1):
        return None
    world = make_world(settings, start)
    first = (latest - start).days + 1  # the first day to play
    as_of = (load_date - start).days  # data covers the days before the load date
    if as_of > world.cfg.n_days:
        raise RuntimeError(f"the simulated world ends after {world.cfg.n_days} days")
    _play(session, world, as_of)

    first_date = start + timedelta(days=first)
    full_age = world.cfg.maturity_full_age
    costrev = reporting.costrev(world, as_of)
    revised_from = first_date - timedelta(days=full_age)  # revenue for these days is still moving
    store.write(root, "costrev", costrev[costrev["date"] >= revised_from])
    revisions = reporting.revenue_revisions(world, as_of, as_of - first + full_age + 1)
    store.write(root, "revenue_revisions", revisions[revisions["load_date"] > first_date])
    store.write(root, "trends", reporting.trends(world, as_of))  # rescaled to 0-100, like Trends
    truth = reporting.truth(world)
    store.write(root, "_truth", truth[truth["date"] >= first_date])
    return load_date
