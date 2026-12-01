from datetime import date, timedelta

import numpy as np
import pandas as pd

from campopt.evaluation.accuracy import accuracy
from campopt.model.estimator import Observations, estimate, observations, posterior, summary
from campopt.model.maturity import FULL_AGE, fit_maturity
from campopt.model.noise import NoiseModel, fit_noise_by_source
from campopt.model.shift import shift_z
from campopt.sim import reporting
from campopt.sim.calibrate import simulate_static
from campopt.sim.config import SimConfig

LOAD = date(2026, 3, 1)
MATURITY = {"google": np.ones(FULL_AGE + 1)}
NOISE = {"google": NoiseModel(sigma2=2.0, floor=0.01)}


def campaign(
    cid: str, spend: float, roas: list[float], budget: list[float] | None = None
) -> pd.DataFrame:
    """Noise-free costrev rows; roas[0] is yesterday (age 0)."""
    ages = np.arange(len(roas))
    return pd.DataFrame(
        {
            "date": [LOAD - timedelta(days=int(a) + 1) for a in ages],
            "campaign_id": cid,
            "traffic_source": "google",
            "vertical": "v",
            "topic": "t",
            "country": "US",
            "budget": budget if budget is not None else spend,
            "spend": spend,
            "revenue": spend * np.array(roas),
            "load_date": LOAD,
        }
    )


def at(obs: Observations, cid: str) -> int:
    return obs.campaigns["campaign_id"].tolist().index(cid)


def test_variance_shrinks_as_spend_grows() -> None:
    cr = pd.concat([campaign("small", 20, [1.3] * 30), campaign("big", 200, [1.3] * 30)])
    obs = observations(cr, MATURITY, NOISE)
    _, var = posterior(obs, np.full(obs.n, 7.0))
    assert var[at(obs, "big")] < var[at(obs, "small")] / 3


def test_prior_dominates_with_little_data() -> None:
    cr = pd.concat([campaign("new", 5, [3.0]), campaign("old", 200, [3.0] * 30)])
    obs = observations(cr, MATURITY, NOISE)
    mean, _ = posterior(obs, np.full(obs.n, 7.0), np.zeros(obs.n), 0.05)
    assert abs(mean[at(obs, "new")]) < 0.3 * np.log(3.0)  # mostly the prior's 0
    assert mean[at(obs, "old")] > 0.9 * np.log(3.0)  # mostly its own data


def test_shift_flags_a_crash_but_not_a_steady_campaign() -> None:
    cr = pd.concat(
        [campaign("crash", 100, [0.6] * 5 + [1.3] * 28), campaign("steady", 100, [1.3] * 33)]
    )
    obs = observations(cr, MATURITY, NOISE)
    z = shift_z(obs.code, obs.age, obs.y, obs.maturity / obs.s2, obs.n)
    assert z[at(obs, "crash")] < -3
    assert abs(z[at(obs, "steady")]) < 1e-9


def test_days_since_budget_change() -> None:
    changed = campaign("changed", 100, [1.3] * 10, budget=[120.0] * 3 + [100.0] * 7)
    cr = pd.concat([changed, campaign("same", 100, [1.3] * 10)])
    obs = observations(cr, MATURITY, NOISE)
    since = summary(obs, np.full(obs.n, 7.0))["days_since_budget_change"]
    assert since[at(obs, "changed")] == 3  # three days at the new budget
    assert since[at(obs, "same")] == np.inf


def test_estimate_runs_on_sim_data() -> None:
    world = simulate_static(SimConfig(seed=2, n_days=40))
    cr = reporting.costrev(world, 40)
    est = estimate(
        cr, fit_maturity(reporting.revenue_revisions(world, 40)), fit_noise_by_source(cr), 7.0
    )
    assert len(est) == cr["campaign_id"].nunique()
    assert np.isfinite(est["mean_log"]).all() and (est["var_log"] > 0).all()


def test_model_beats_raw_window() -> None:
    result = accuracy(simulate_static(SimConfig(seed=7, n_days=60)), 60)
    assert result["model_mae"] < 0.5 * result["raw7_mae"]
    assert abs(result["model_bias"]) < 0.05
    assert result["coverage_90"] > 0.75
