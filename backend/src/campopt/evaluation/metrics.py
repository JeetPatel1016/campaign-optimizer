"""Scores for a finished backtest, measured on final revenue from START_DAY on."""

import numpy as np

from campopt.evaluation.backtest import START_DAY
from campopt.sim.world import World

FALSE_KILL_ROAS = 1.1  # a pause is a false kill if true ROAS at launch budget averaged this
FALSE_KILL_DAYS = 14  # ... over the days after the pause
LOSER_ROAS = 0.85


def metrics(world: World) -> dict[str, float]:
    days = slice(START_DAY, world.day)
    spend, revenue = world.spend[:, days], world.revenue[:, days]
    running = spend > 0

    # pause day = first day from START_DAY with no spend after having spent
    launched = np.arange(world.day)[None, :] >= world.launch_day[:, None]
    stopped = launched & (world.budget == 0)
    stopped[:, :START_DAY] = False
    paused = stopped.any(axis=1)
    pause_day = np.argmax(stopped, axis=1)
    after = [
        world.true_roas_at_ref[c, pause_day[c] : pause_day[c] + FALSE_KILL_DAYS].mean()
        for c in np.flatnonzero(paused)
    ]
    losing = running & (world.true_roas_at_budget[:, days] < LOSER_ROAS)
    return {
        "profit": float(revenue.sum() - spend.sum()),
        "spend": float(spend.sum()),
        "pauses": float(paused.sum()),
        "false_kills": float(np.sum(np.array(after) >= FALSE_KILL_ROAS)),
        "loss_dollars": float((spend - revenue)[losing].sum()),
    }
