import numpy as np
import pandas as pd
import pytest

from campopt.model.maturity import FULL_AGE, fit_maturity
from campopt.model.noise import NoiseModel, fit_drift, fit_noise, fit_noise_by_source
from campopt.sim import reporting
from campopt.sim.calibrate import simulate_static
from campopt.sim.config import SimConfig
from campopt.sim.world import World

AS_OF = 60


@pytest.fixture(scope="module")
def world() -> World:
    return simulate_static(SimConfig(seed=3, n_days=AS_OF))


def test_maturity_close_to_truth(world: World) -> None:
    curves = fit_maturity(reporting.revenue_revisions(world, AS_OF))
    ages = np.arange(FULL_AGE + 1)
    for source, tau in world.cfg.maturity_tau.items():
        m = curves[source]
        true = np.where(ages >= FULL_AGE, 1.0, 1 - np.exp(-(ages + 1) / tau))
        assert np.abs(m - true).max() < 0.08, source
        assert (np.diff(m) >= 0).all() and m[-1] == 1.0


def test_maturity_thin_source_uses_pooled_curve(world: World) -> None:
    rev = reporting.revenue_revisions(world, AS_OF)
    first_dates = sorted(rev["date"].unique())[:5]
    thin = rev[(rev["traffic_source"] != "bing") | rev["date"].isin(first_dates)]
    curves = fit_maturity(thin)
    pooled = fit_maturity(thin.assign(traffic_source="all"))["all"]
    np.testing.assert_allclose(curves["bing"], pooled)


def variance_ratio(cr: pd.DataFrame, noise: NoiseModel) -> float:
    """Mean squared change between consecutive mature days / the model's predicted variance."""
    df = cr.assign(date=pd.to_datetime(cr["date"])).sort_values(["campaign_id", "date"])
    df = df[(pd.to_datetime(df["load_date"]) - df["date"]).dt.days - 1 >= FULL_AGE]
    df["y"] = np.log(df["revenue"] / df["spend"])
    g = df.groupby("campaign_id")
    ok = g["date"].diff().dt.days == 1
    var = noise.variance(df["spend"]) + noise.variance(g["spend"].shift().to_numpy())
    return float((g["y"].diff() ** 2 / var)[ok].mean())


def test_pooled_noise_model(world: World) -> None:
    cr = reporting.costrev(world, AS_OF)
    noise = fit_noise(cr)
    # sim's revenue noise is about cpc / (k * spend), so sigma2 sits within the campaigns' cpc / k
    k = world.cfg.revenue_noise_k
    assert world.cpc.min() / k < noise.sigma2 < world.cpc.max() / k
    assert 0 <= noise.floor < 0.05
    assert variance_ratio(cr, noise) == pytest.approx(1.0, abs=0.15)


def test_noise_by_source_fits_each_source(world: World) -> None:
    cr = reporting.costrev(world, AS_OF)
    models = fit_noise_by_source(cr)
    assert set(models) == set(world.cfg.sources)
    for source, noise in models.items():
        ratio = variance_ratio(cr[cr["traffic_source"] == source], noise)
        assert ratio == pytest.approx(1.0, abs=0.15), source


def test_noise_thin_source_uses_pooled_fit(world: World) -> None:
    cr = reporting.costrev(world, AS_OF)
    first_dates = sorted(cr["date"].unique())[:5]
    thin = cr[(cr["traffic_source"] != "bing") | cr["date"].isin(first_dates)]
    assert fit_noise_by_source(thin)["bing"] == fit_noise(thin)


def test_drift_recovers_known_random_walk() -> None:
    """Log ROAS = random walk (daily variance q) + noise of known size; fit_drift finds q."""
    rng = np.random.default_rng(0)
    q, noise = 0.004, NoiseModel(sigma2=2.0, floor=0.01)
    n_campaigns, n_days, spend = 300, 60, 100.0
    level = np.cumsum(rng.normal(0, np.sqrt(q), (n_campaigns, n_days)), axis=1)
    s2 = float(noise.variance(spend))
    y = level + rng.normal(0, np.sqrt(s2), level.shape)
    dates = pd.date_range("2026-01-01", periods=n_days).date
    cr = pd.DataFrame(
        {
            "campaign_id": np.repeat(np.arange(n_campaigns), n_days).astype(str),
            "traffic_source": "google",
            "date": np.tile(dates, n_campaigns),
            "spend": spend,
            "revenue": spend * np.exp(y.ravel()),
            "load_date": dates[-1] + pd.Timedelta(days=60),
        }
    )
    assert fit_drift(cr, {"google": noise}) == pytest.approx(q, rel=0.3)


def test_drift_with_short_history_is_finite(world: World) -> None:
    """On day 21 only ~11 days are mature, so long lags have no pairs."""
    cr = reporting.costrev(world, 21)
    q = fit_drift(cr, fit_noise_by_source(cr))
    assert np.isfinite(q) and q >= 0
