"""The demo's simulated world, driven by the budgets in MySQL (the datagen and scheduler services).

The world is rebuilt from its seed on every call and replayed with the budgets recorded in
budget_history. Its random draws are fixed by the seed, so a replay reproduces exactly what was
already written to the lake; the only state is the lake and MySQL.
"""

from collections.abc import Sequence
from datetime import date, timedelta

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


def make_world(settings: Settings) -> World:
    return World(SimConfig(seed=settings.sim_seed, n_days=settings.sim_horizon_days))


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


def init(session: Session, settings: Settings, presets: Sequence[Preset]) -> bool:
    """Seed MySQL and write the first `sim_history_days` days, unless the lake has data already."""
    root = settings.lake_root
    if store.latest_date(root) is not None:
        return False
    world = make_world(settings)
    seed(session, world, presets)
    days = settings.sim_history_days
    _play(session, world, days)
    store.write(root, "costrev", reporting.costrev(world, days))
    store.write(root, "revenue_revisions", reporting.revenue_revisions(world, days))
    store.write(root, "trends", reporting.trends(world, days))
    store.write(root, "_truth", reporting.truth(world))
    return True


def tick(session: Session, settings: Settings) -> date:
    """Play the next day with today's MySQL budgets; returns the new load date (the run's as_of)."""
    root = settings.lake_root
    latest = store.latest_date(root)
    if latest is None:
        raise RuntimeError("the lake is empty: run `campopt sim init` first")
    world = make_world(settings)
    day = (latest - world.cfg.start_date).days + 1  # the day to play
    if day >= world.cfg.n_days:
        raise RuntimeError(f"the simulated world ends after {world.cfg.n_days} days")
    _play(session, world, day + 1)

    as_of = day + 1
    load_date = world.cfg.start_date + timedelta(days=as_of)
    revised_from = world.cfg.start_date + timedelta(days=day - world.cfg.maturity_full_age)
    costrev = reporting.costrev(world, as_of)
    store.write(root, "costrev", costrev[costrev["date"] >= revised_from])  # revenue still moving
    revisions = reporting.revenue_revisions(world, as_of, world.cfg.maturity_full_age + 1)
    store.write(root, "revenue_revisions", revisions[revisions["load_date"] == load_date])
    store.write(root, "trends", reporting.trends(world, as_of))  # rescaled to 0-100, like Trends
    truth = reporting.truth(world)
    store.write(root, "_truth", truth[truth["date"] == load_date - timedelta(days=1)])
    return load_date
