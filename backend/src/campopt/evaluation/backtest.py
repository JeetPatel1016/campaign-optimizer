"""Closed-loop backtests: each morning a policy sees the lake as of that day, sets budgets, and
the simulator plays the day out with them.

Policies get a View, never the World, so they can't see the truth. The oracle is the one
exception: it is built from the World on purpose, as an upper bound.
"""

from collections.abc import Callable
from dataclasses import dataclass
from datetime import date, timedelta

import numpy as np
import pandas as pd

from campopt.llm.layer import LLMLayer
from campopt.llm.trends import SyntheticTrends, TrendsProvider
from campopt.model.estimator import estimate
from campopt.model.maturity import fit_maturity
from campopt.model.noise import NoiseModel, fit_drift, fit_noise_by_source
from campopt.policy.decide import decide
from campopt.policy.presets import Preset
from campopt.sim import reporting
from campopt.sim.config import SimConfig
from campopt.sim.world import Floats, World

START_DAY = 21  # enough revision history to fit maturity
WINDOW_DAYS = 90
REFIT_EVERY = 7  # days between maturity / noise refits


@dataclass(frozen=True)
class View:
    """What an optimizer may know on the morning of `day`: the lake and its own app state."""

    day: int
    as_of: date  # the load date: data covers the days before it
    costrev: pd.DataFrame  # last WINDOW_DAYS days
    revisions: Callable[[], pd.DataFrame]  # loaded only when a policy refits
    trends: Callable[[], TrendsProvider]  # loaded only when the LLM layer needs it
    ids: list[str]
    budget: Floats  # current budgets, by campaign index
    launch_budget: Floats


Policy = Callable[[View], Floats]


def static_policy(world: World) -> Policy:
    return lambda view: view.budget


def oracle_policy(world: World) -> Policy:
    return lambda view: world.oracle_budgets(view.day)


def naive_policy(world: World) -> Policy:
    """Raw 7-day ROAS on revenue as reported: < 0.8 pause, < 1.1 cut 20%, > 1.4 add 20%;
    needs $100 spend in 7 days and 2 days since the last change."""
    last_change = np.full(len(world.ids), -99)

    def policy(view: View) -> Floats:
        week = view.costrev[view.costrev["date"] >= view.costrev["load_date"] - timedelta(days=7)]
        sums = week.groupby("campaign_id")[["revenue", "spend"]].sum()
        idx = sums.index.map({c: i for i, c in enumerate(view.ids)}).to_numpy()
        roas, spend = (sums["revenue"] / sums["spend"]).to_numpy(), sums["spend"].to_numpy()
        act = (spend >= 100) & (view.day - last_change[idx] >= 2)
        factor = np.select([roas < 0.8, roas < 1.1, roas > 1.4], [0.0, 0.8, 1.2], 1.0)
        factor = np.where(act, factor, 1.0)
        out = view.budget.copy()
        out[idx] = view.budget[idx] * factor
        last_change[idx[factor != 1.0]] = view.day
        return out

    return policy


class ModelPolicy:
    """The optimizer: fits maturity, noise and drift weekly; estimates and decides daily."""

    def __init__(self, preset: Preset, target: float = 1.2, llm: LLMLayer | None = None) -> None:
        self.preset, self.target, self.llm = preset, target, llm
        self.fit_day = -REFIT_EVERY
        self.maturity: dict[str, Floats] = {}
        self.noise: dict[str, NoiseModel] = {}
        self.drift = 0.0

    def __call__(self, view: View) -> Floats:
        if view.day - self.fit_day >= REFIT_EVERY:
            self.maturity = fit_maturity(view.revisions())
            self.noise = fit_noise_by_source(view.costrev)
            self.drift = fit_drift(view.costrev, self.noise)
            self.fit_day = view.day
        est = estimate(view.costrev, self.maturity, self.noise, self.preset.half_life, self.drift)
        index = {c: i for i, c in enumerate(view.ids)}
        idx = est["campaign_id"].map(index).to_numpy()
        est["budget"], est["launch_budget"] = view.budget[idx], view.launch_budget[idx]
        decisions = decide(est, self.preset, self.target)
        if self.llm is not None:
            decisions = self.llm.run(
                view.as_of, est, decisions, view.trends(), self.preset, self.target
            )
        out = view.budget.copy()
        out[decisions["campaign_id"].map(index).to_numpy()] = decisions["new_budget"].to_numpy()
        return out


def model_policy(
    preset: Preset, target: float = 1.2, llm: Callable[[], LLMLayer] | None = None
) -> Callable[[World], Policy]:
    """`llm` makes a fresh LLM layer per run (each run needs its own cache)."""
    return lambda world: ModelPolicy(preset, target, llm() if llm else None)


def morning_view(world: World, day: int, budget: Floats) -> View:
    """What the optimizer sees on the morning of `day`, given the budgets it has set."""
    cfg = world.cfg
    cr = reporting.costrev(world, day)
    return View(
        day=day,
        as_of=cfg.start_date + timedelta(days=day),
        costrev=cr[cr["date"] >= cfg.start_date + timedelta(days=day - WINDOW_DAYS)],
        revisions=lambda: reporting.revenue_revisions(world, day, WINDOW_DAYS),
        trends=lambda: SyntheticTrends(reporting.trends_wide(world, day)),
        ids=world.ids,
        budget=budget.copy(),
        launch_budget=world.launch_budget.copy(),
    )


def run(cfg: SimConfig, make_policy: Callable[[World], Policy]) -> World:
    """Play out cfg.n_days days; the policy acts from START_DAY. Paused campaigns stay paused."""
    world = World(cfg)
    policy = make_policy(world)
    budget = world.launch_budget.copy()
    paused = np.zeros(len(world.ids), dtype=bool)
    for day in range(cfg.n_days):
        if day >= START_DAY:
            new = policy(morning_view(world, day, budget))
            paused |= (new <= 0) & (day >= world.launch_day)
            budget = np.where(paused, 0.0, new)
        world.step(budget)
    return world
