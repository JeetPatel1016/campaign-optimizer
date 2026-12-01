"""Lake tables as a real ETL would see them on a load date.

`as_of` is a load date as a day index: data covers days before it, and yesterday has age 0.
"""

from datetime import date, timedelta
from functools import lru_cache
from typing import Any

import numpy as np
import numpy.typing as npt
import pandas as pd

from campopt.sim.world import Floats, Ints, World


def reported_share(world: World, days: Ints, ages: Ints) -> Floats:
    """Share of final revenue reported by each age, per campaign (campaigns x days)."""
    cfg = world.cfg
    base = 1 - np.exp(-(ages + 1) / world.tau[:, None])
    share = base ** world.maturity_jitter[:, days]
    out: Floats = np.where(ages >= cfg.maturity_full_age, 1.0, share)
    return out


@lru_cache(maxsize=8)
def _calendar(start: date, first: int, last: int) -> npt.NDArray[np.object_]:
    """Dates for day indexes first..last-1, built once and indexed into."""
    return np.array([start + timedelta(days=d) for d in range(first, last)], dtype=object)


def _dates(world: World, days: Ints) -> npt.NDArray[np.object_]:
    cfg = world.cfg
    return _calendar(cfg.start_date, -cfg.history_days, cfg.n_days)[days + cfg.history_days]


def _campaign_rows(world: World, days: Ints, **cols: npt.NDArray[Any]) -> pd.DataFrame:
    """Flatten campaigns x days arrays into rows, keeping days the campaign spent money."""
    cfg = world.cfg
    c, d = np.nonzero(world.spend[:, days] > 0)
    verticals = list(cfg.verticals)
    out = pd.DataFrame(
        {
            "date": _dates(world, days[d]),
            "campaign_id": np.array(world.ids)[c],
            "traffic_source": np.array(cfg.sources)[world.source[c]],
            "vertical": np.array(verticals)[world.topic_vertical[world.topic[c]]],
            "topic": np.array(world.topics)[world.topic[c]],
            "country": np.array(list(cfg.countries))[world.country[c]],
        }
    )
    for name, values in cols.items():
        out[name] = values[c, d]
    return out


def costrev(world: World, as_of: int) -> pd.DataFrame:
    """Cost and revenue per campaign-day, with revenue as reported so far."""
    days = np.arange(min(as_of, world.day))
    ages = as_of - days - 1
    revenue = world.revenue[:, days] * reported_share(world, days, ages[None, :])
    out = _campaign_rows(
        world,
        days,
        budget=world.budget[:, days],
        spend=world.spend[:, days],
        clicks=world.clicks[:, days],
        revenue=revenue,
    )
    out["load_date"] = world.cfg.start_date + timedelta(days=as_of)
    return out


def revenue_revisions(world: World, as_of: int, window: int | None = None) -> pd.DataFrame:
    """Revenue for each campaign-day as reported on each load date, up to full maturity.

    With `window`, only days in the last `window` days before `as_of`.
    """
    first = 0 if window is None else max(as_of - window, 0)
    frames = []
    for age in range(world.cfg.maturity_full_age + 1):
        days = np.arange(first, min(as_of - age, world.day))
        if days.size == 0:
            continue
        ages = np.full(days.size, age)
        revenue = world.revenue[:, days] * reported_share(world, days, ages[None, :])
        rows = _campaign_rows(world, days, revenue=revenue)
        rows["age_days"] = age
        rows["load_date"] = rows["date"] + timedelta(days=age + 1)
        frames.append(rows)
    cols = ["date", "campaign_id", "traffic_source", "age_days", "revenue", "load_date"]
    return pd.concat(frames, ignore_index=True)[cols]


def _interest(world: World, as_of: int) -> Floats:
    """Search interest (topics x countries x days), scaled 0-100 over the history to date."""
    interest = np.exp(world.log_demand[..., : world.cfg.history_days + as_of])
    out: Floats = np.round(100 * interest / interest.max(axis=-1, keepdims=True))
    return out


def trends_wide(world: World, as_of: int) -> pd.DataFrame:
    """The trends table as dates x (topic, country) columns."""
    cfg = world.cfg
    interest = _interest(world, as_of)
    n_t, n_k, n = interest.shape
    return pd.DataFrame(
        interest.reshape(n_t * n_k, n).T,
        index=_dates(world, np.arange(n) - cfg.history_days),
        columns=pd.MultiIndex.from_product([world.topics, list(cfg.countries)]),
    )


def trends(world: World, as_of: int) -> pd.DataFrame:
    """Search interest per topic x country x day, scaled 0-100 over the history to date."""
    cfg = world.cfg
    interest = _interest(world, as_of)
    t, k, d = np.indices(interest.shape).reshape(3, -1)
    verticals = list(cfg.verticals)
    return pd.DataFrame(
        {
            "date": _dates(world, d - cfg.history_days),
            "vertical": np.array(verticals)[world.topic_vertical[t]],
            "topic": np.array(world.topics)[t],
            "country": np.array(list(cfg.countries))[k],
            "interest": interest.reshape(-1).astype(np.int64),
        }
    )


def truth(world: World) -> pd.DataFrame:
    """Hidden ground truth per campaign-day. Only evaluation code may read it."""
    days = np.arange(world.day)
    return _campaign_rows(
        world,
        days,
        true_roas_at_budget=world.true_roas_at_budget[:, days],
        true_roas_at_ref=world.true_roas_at_ref[:, days],
        elasticity=np.broadcast_to(world.elasticity[:, None], (len(world.ids), days.size)),
        shift_event=world.shift_hit[:, days],
        final_revenue=world.revenue[:, days],
    )
