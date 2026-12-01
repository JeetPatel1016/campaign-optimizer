"""ROAS posterior per campaign: maturity-corrected, noise-weighted, decayed, with group priors.

For each campaign-day: y = log(corrected revenue / spend) + s2 / 2 (Jensen correction), with
s2 = sigma2 / spend + floor and weight w = M * 0.5 ** (age / half_life) / (s2 + drift * age),
where drift * age is how far true ROAS may have moved since that day. The posterior on
log ROAS is Normal with precision 1 / prior_var + sum(w) and mean
(prior_mean / prior_var + sum(w * y)) / precision.
"""

from dataclasses import dataclass

import numpy as np
import pandas as pd

from campopt.model.maturity import FULL_AGE, Floats
from campopt.model.noise import NoiseModel
from campopt.model.priors import Ints, fit_priors
from campopt.model.shift import SHIFT_Z, shift_z

FLAT_HALF_LIFE = 14.0  # for the no-prior estimates that feed the group priors
SHIFT_HALF_LIFE = 3.0  # shifted campaigns forget the old regime fast

CAMPAIGN_COLS = ["campaign_id", "traffic_source", "vertical", "topic", "country"]


@dataclass(frozen=True)
class Observations:
    """costrev rows as arrays, with campaigns coded 0..n-1."""

    campaigns: pd.DataFrame  # one row per code, CAMPAIGN_COLS
    code: Ints
    age: Ints  # days before the load date; yesterday is 0
    budget: Floats
    spend: Floats
    corrected: Floats  # revenue / M
    maturity: Floats  # M at this row's age
    s2: Floats
    y: Floats  # NaN where corrected revenue is 0

    @property
    def n(self) -> int:
        return len(self.campaigns)


def observations(
    costrev: pd.DataFrame, maturity: dict[str, Floats], noise: dict[str, NoiseModel]
) -> Observations:
    code, ids = pd.factorize(costrev["campaign_id"])
    campaigns = costrev[CAMPAIGN_COLS].drop_duplicates("campaign_id").set_index("campaign_id")
    age = (pd.to_datetime(costrev["load_date"]) - pd.to_datetime(costrev["date"])).dt.days - 1
    age_arr: Ints = age.to_numpy().astype(np.int64)
    src, names = pd.factorize(costrev["traffic_source"])
    m = np.array([maturity[s] for s in names])[src, np.minimum(age_arr, FULL_AGE)]
    sigma2 = np.array([noise[s].sigma2 for s in names])[src]
    floor = np.array([noise[s].floor for s in names])[src]
    spend = costrev["spend"].to_numpy(np.float64)
    corrected = costrev["revenue"].to_numpy(np.float64) / m
    s2 = sigma2 / spend + floor
    with np.errstate(divide="ignore"):
        y = np.where(corrected > 0, np.log(corrected / spend) + s2 / 2, np.nan)
    return Observations(
        campaigns=campaigns.loc[ids].reset_index(),
        code=code.astype(np.int64),
        age=age_arr,
        budget=costrev["budget"].to_numpy(np.float64),
        spend=spend,
        corrected=corrected,
        maturity=m,
        s2=s2,
        y=y,
    )


def posterior(
    obs: Observations,
    half_life: Floats,
    prior_mean: Floats | None = None,
    prior_var: float | None = None,
    drift: float = 0.0,
) -> tuple[Floats, Floats]:
    """Mean and variance of log ROAS per campaign. Without a prior, data-less campaigns get NaN."""
    valid = np.isfinite(obs.y)
    decay = 0.5 ** (obs.age / half_life[obs.code])
    w = np.where(valid, obs.maturity * decay / (obs.s2 + drift * obs.age), 0.0)
    w_sum = np.bincount(obs.code, w, obs.n)
    wy_sum = np.bincount(obs.code, w * np.where(valid, obs.y, 0.0), obs.n)
    if prior_mean is None or prior_var is None:
        with np.errstate(divide="ignore", invalid="ignore"):
            return wy_sum / w_sum, 1 / w_sum
    precision = 1 / prior_var + w_sum
    return (prior_mean / prior_var + wy_sum) / precision, 1 / precision


def summary(obs: Observations, half_life: Floats) -> dict[str, Floats]:
    """Spend and corrected ROAS over recent windows, weighted spend, days since budget change."""
    out = {}
    for days in (3, 7):
        recent = obs.age < days
        spend = np.bincount(obs.code, obs.spend * recent, obs.n)
        revenue = np.bincount(obs.code, obs.corrected * recent, obs.n)
        out[f"spend_{days}d"] = spend
        with np.errstate(divide="ignore", invalid="ignore"):
            out[f"roas_{days}d"] = revenue / spend
    decay = obs.maturity * 0.5 ** (obs.age / half_life[obs.code])
    out["weighted_spend"] = np.bincount(obs.code, obs.spend * decay, obs.n)

    # first day at a new budget: same campaign as the previous (older) row, different budget
    order = np.lexsort((-obs.age, obs.code))
    code, age, budget = obs.code[order], obs.age[order], obs.budget[order]
    changed = np.r_[False, (code[1:] == code[:-1]) & (budget[1:] != budget[:-1])]
    since = np.full(obs.n, np.inf)
    np.minimum.at(since, code[changed], age[changed] + 1)
    out["days_since_budget_change"] = since
    return out


def estimate(
    costrev: pd.DataFrame,
    maturity: dict[str, Floats],
    noise: dict[str, NoiseModel],
    half_life: float,
    drift: float = 0.0,
) -> pd.DataFrame:
    """One row per campaign: posterior of log ROAS, prior, shift flag and summary columns."""
    obs = observations(costrev, maturity, noise)
    flat_mean, flat_var = posterior(obs, np.full(obs.n, FLAT_HALF_LIFE), drift=drift)
    groups = [pd.factorize(obs.campaigns[c])[0] for c in ("vertical", "topic", "country")]
    prior = fit_priors(flat_mean, flat_var, *groups)

    precision = np.where(np.isfinite(obs.y), obs.maturity / obs.s2, 0.0)
    z = shift_z(obs.code, obs.age, obs.y, precision, obs.n)
    shifted = np.abs(z) > SHIFT_Z
    h = np.where(shifted, SHIFT_HALF_LIFE, half_life)
    mean, var = posterior(obs, h, prior.mean, prior.var, drift)
    return obs.campaigns.assign(
        mean_log=mean,
        var_log=var,
        prior_mean=prior.mean,
        prior_var=prior.var,
        shift_z=z,
        shifted=shifted,
        **summary(obs, h),
    )
