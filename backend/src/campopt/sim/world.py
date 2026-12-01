"""Simulated campaigns, search demand, shifts and true ROAS.

Random draws that don't depend on budgets are made up front from the seed, so two policies
on the same seed get the same noise.
"""

import numpy as np
import numpy.typing as npt
from scipy.signal import lfilter

from campopt.sim.config import SimConfig

Floats = npt.NDArray[np.float64]
Ints = npt.NDArray[np.int64]


def _events(
    rng: np.random.Generator,
    shape: tuple[int, ...],
    rate: float,
    sd: float,
    persistent_frac: float,
    half_life: float,
    active: npt.NDArray[np.bool_] | None = None,
) -> tuple[Floats, npt.NDArray[np.bool_]]:
    """Random jumps along the last axis; each persists or fades with a half-life."""
    hit = rng.random(shape) < rate
    if active is not None:
        hit &= active
    size = np.where(hit, rng.normal(0.0, sd, shape), 0.0)
    persistent = rng.random(shape) < persistent_frac
    decay = 0.5 ** (1 / half_life)
    fading = lfilter([1.0], [1.0, -decay], np.where(persistent, 0.0, size), axis=-1)
    return np.cumsum(np.where(persistent, size, 0.0), axis=-1) + fading, hit


class World:
    def __init__(self, cfg: SimConfig) -> None:
        self.cfg = cfg
        r_campaigns, r_demand, r_shifts, r_noise = (
            np.random.default_rng(s) for s in np.random.SeedSequence(cfg.seed).spawn(4)
        )
        self._init_campaigns(r_campaigns)
        self._init_demand(r_demand)
        days = np.arange(cfg.n_days)
        self.shift, self.shift_hit = _events(
            r_shifts,
            (cfg.n_campaigns, cfg.n_days),
            cfg.shift_rate,
            cfg.shift_sd,
            cfg.shift_persistent_frac,
            cfg.shift_blip_half_life,
            active=days[None, :] > self.launch_day[:, None],
        )
        shape = (cfg.n_campaigns, cfg.n_days)
        self.delivery = r_noise.uniform(*cfg.delivery_range, shape)
        self.revenue_z = r_noise.standard_normal(shape)
        self.maturity_jitter = np.exp(r_noise.normal(0, cfg.maturity_jitter_sd, shape))

        self.day = 0
        self.budget, self.spend, self.clicks, self.revenue = (np.zeros(shape) for _ in range(4))
        self.true_roas_at_budget = np.full(shape, np.nan)
        self.true_roas_at_ref = np.full(shape, np.nan)

    def _init_campaigns(self, rng: np.random.Generator) -> None:
        cfg, n = self.cfg, self.cfg.n_campaigns
        self.topics = [t for ts in cfg.verticals.values() for t in ts]
        vertical_sizes = [len(ts) for ts in cfg.verticals.values()]
        self.topic_vertical = np.repeat(np.arange(len(vertical_sizes)), vertical_sizes)

        self.topic: Ints = rng.integers(len(self.topics), size=n)
        weights = np.array(list(cfg.countries.values())) / sum(cfg.countries.values())
        self.country: Ints = rng.choice(len(cfg.countries), size=n, p=weights)
        self.source: Ints = rng.integers(len(cfg.sources), size=n)
        late = rng.random(n) < cfg.late_launch_frac
        lo, hi = cfg.late_launch_days
        self.launch_day: Ints = np.where(late, rng.integers(lo, hi + 1, size=n), 0)
        self.launch_budget = cfg.launch_budget_median * np.exp(
            rng.normal(0, cfg.launch_budget_log_sd, n)
        )
        cpc = np.array([cfg.cpc_median[s] for s in cfg.sources])
        self.cpc = cpc[self.source] * np.exp(rng.normal(0, cfg.cpc_log_sd, n))
        self.tau = np.array([cfg.maturity_tau[s] for s in cfg.sources])[self.source]
        self.elasticity = rng.uniform(*cfg.elasticity_range, n)

        self.vertical_effect = rng.normal(0, cfg.sd_vertical, len(cfg.verticals))
        self.topic_effect = self.vertical_effect[self.topic_vertical] + rng.normal(
            0, cfg.sd_topic, len(self.topics)
        )
        self.country_effect = rng.normal(0, cfg.sd_country, len(cfg.countries))
        self.source_effect = rng.normal(0, cfg.sd_source, len(cfg.sources))
        self.campaign_effect = rng.normal(0, cfg.sd_campaign, n)
        self.static_log_roas: Floats = (
            np.log(cfg.base_roas)
            + self.topic_effect[self.topic]
            + self.country_effect[self.country]
            + self.source_effect[self.source]
            + self.campaign_effect
        )
        self.ids = [f"c{i:03d}" for i in range(n)]

    def _init_demand(self, rng: np.random.Generator) -> None:
        """Log search demand per topic x country from day -history_days to the last day."""
        cfg = self.cfg
        n_v, n_t, n_k = len(cfg.verticals), len(self.topics), len(cfg.countries)
        t = np.arange(-cfg.history_days, cfg.n_days)

        def walk(sd: float, n: int) -> Floats:
            return np.cumsum(rng.normal(0, sd, (n, t.size)), axis=1)

        topic_walk = walk(cfg.rw_sd_vertical, n_v)[self.topic_vertical] + walk(cfg.rw_sd_topic, n_t)
        country_walk = walk(cfg.rw_sd_country, n_k)
        peak_day = rng.uniform(0, 365, n_t)[:, None, None]
        south = [182.5 if c in cfg.southern_hemisphere else 0.0 for c in cfg.countries]
        offset = np.array(south)[None, :, None]
        season = cfg.season_amp * np.cos(2 * np.pi * (t - peak_day - offset) / 365)
        weekly = cfg.weekly_amp * np.sin(2 * np.pi * t / 7)
        events, _ = _events(
            rng,
            (n_t, n_k, t.size),
            cfg.demand_event_rate,
            cfg.demand_event_sd,
            cfg.demand_event_persistent_frac,
            cfg.demand_event_half_life,
        )
        walks = topic_walk[:, None, :] + country_walk[None, :, :]
        self.log_demand = walks + season + weekly + events

        # D: deviation from the trailing-year mean (shorter window at the very start of history)
        cs = np.concatenate([np.zeros((n_t, n_k, 1)), np.cumsum(self.log_demand, axis=-1)], axis=-1)
        i = np.arange(t.size)
        lo = np.maximum(0, i - 364)
        self.demand_dev: Floats = self.log_demand - (cs[..., i + 1] - cs[..., lo]) / (i + 1 - lo)

    def log_roas_ref(self, day: int) -> Floats:
        """True log ROAS of every campaign on `day`, at its launch budget."""
        cfg = self.cfg
        age = np.maximum(day - self.launch_day, 0)
        demand = self.demand_dev[self.topic, self.country, cfg.history_days + day]
        out: Floats = (
            self.static_log_roas
            + self.shift[:, day]
            - cfg.fatigue_per_day * age
            + cfg.demand_beta * demand
        )
        return out

    def true_roas(self, day: int, budgets: Floats) -> Floats:
        """True ROAS at the given budgets; NaN where the budget is zero."""
        with np.errstate(divide="ignore"):
            log_b = np.log(budgets / self.launch_budget)
        out = np.exp(self.log_roas_ref(day) - self.elasticity * log_b)
        return np.where(budgets > 0, out, np.nan)

    def oracle_budgets(self, day: int) -> Floats:
        """Profit-maximising budgets with known truth: marginal ROAS = 1, capped; pause if tiny."""
        cfg, e = self.cfg, self.elasticity
        r = np.exp(self.log_roas_ref(day))
        # revenue ~ b * R_ref * (b/b_ref)^-e, so d(revenue)/db = (1-e) R(b) = 1 at the optimum
        b = self.launch_budget * (r * (1 - e)) ** (1 / e)
        b = np.minimum(b, cfg.budget_cap_mult * self.launch_budget)
        b = np.where(b < cfg.budget_floor, 0.0, b)
        return np.where(day >= self.launch_day, b, 0.0)

    def step(self, budgets: Floats) -> tuple[Floats, Floats, Floats]:
        """Play out one day with these budgets; returns spend, clicks and final revenue."""
        cfg, t = self.cfg, self.day
        if t >= cfg.n_days:
            raise IndexError(f"simulation ended after {cfg.n_days} days")
        cap = cfg.budget_cap_mult * self.launch_budget
        b = np.where(t >= self.launch_day, np.clip(budgets, 0, cap), 0.0)
        spend = b * self.delivery[:, t]
        clicks = np.round(spend / self.cpc)
        s2 = np.log1p(1 / (cfg.revenue_noise_k * np.maximum(clicks, 1)))  # lognormal, mean 1
        roas = self.true_roas(t, b)
        revenue = np.where(
            b > 0, spend * roas * np.exp(np.sqrt(s2) * self.revenue_z[:, t] - s2 / 2), 0.0
        )

        self.budget[:, t], self.spend[:, t], self.clicks[:, t] = b, spend, clicks
        self.revenue[:, t] = revenue
        self.true_roas_at_budget[:, t] = roas
        self.true_roas_at_ref[:, t] = np.exp(self.log_roas_ref(t))
        self.day += 1
        return spend, clicks, revenue
