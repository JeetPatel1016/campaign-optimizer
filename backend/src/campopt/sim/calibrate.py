"""Checks that a simulated world looks believable before we trust it."""

import numpy as np

from campopt.sim.config import SimConfig
from campopt.sim.reporting import reported_share
from campopt.sim.world import World

# metric -> (low, high) acceptable range
TARGETS = {
    "losers_at_launch": (0.15, 0.35),  # share of campaigns with true ROAS < 1 on launch day
    "reported_next_morning": (0.40, 0.60),  # share of yesterday's revenue reported today
    "reported_next_morning_taboola": (0.25, 0.40),
    "median_daily_clicks": (100, 400),
}


def simulate_static(cfg: SimConfig) -> World:
    """Run the whole simulation with every campaign at its launch budget."""
    world = World(cfg)
    for _ in range(cfg.n_days):
        world.step(world.launch_budget)
    return world


def calibration(world: World) -> dict[str, float]:
    n = len(world.ids)
    ref = np.array([world.log_roas_ref(d) for d in range(int(world.launch_day.max()) + 1)])
    days = np.arange(world.day)
    final = world.revenue[:, days]
    next_morning = final * reported_share(world, days, np.zeros((1, days.size), dtype=np.int64))
    taboola = world.source == world.cfg.sources.index("taboola")
    return {
        "losers_at_launch": float(np.mean(ref[world.launch_day, np.arange(n)] < 0)),
        "reported_next_morning": float(next_morning.sum() / final.sum()),
        "reported_next_morning_taboola": float(next_morning[taboola].sum() / final[taboola].sum()),
        "median_daily_clicks": float(np.median(world.clicks[:, days][world.spend[:, days] > 0])),
    }
