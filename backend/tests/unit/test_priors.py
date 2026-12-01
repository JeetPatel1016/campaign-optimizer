import numpy as np
import pytest

from campopt.model.priors import MIN_PRIOR_VAR, fit_priors


def make(seed: int = 0, n: int = 2000) -> dict[str, np.ndarray]:
    """Campaigns with known vertical, topic and country effects plus campaign noise."""
    rng = np.random.default_rng(seed)
    vertical_of_topic = np.repeat(np.arange(5), 4)  # 5 verticals x 4 topics
    topic = rng.integers(20, size=n)
    country = rng.choice(10, size=n, p=np.r_[0.5, np.full(9, 0.5 / 9)])
    v_eff, t_eff, c_eff = rng.normal(0, 0.15, 5), rng.normal(0, 0.1, 20), rng.normal(0, 0.1, 10)
    true = 0.2 + v_eff[vertical_of_topic[topic]] + t_eff[topic] + c_eff[country]
    m = true + rng.normal(0, 0.2, n)
    return {
        "m": m,
        "v": np.full(n, 0.001),
        "vertical": vertical_of_topic[topic],
        "topic": topic,
        "country": country,
        "true": true,
    }


def test_prior_recovers_group_effects() -> None:
    d = make()
    prior = fit_priors(d["m"], d["v"], d["vertical"], d["topic"], d["country"])
    err = prior.mean - d["true"]
    assert np.sqrt(np.mean(err**2)) < 0.03
    assert prior.var == pytest.approx(0.2**2, rel=0.15)  # campaign spread left over


def test_country_effect_beats_topic_only() -> None:
    d = make(seed=1)
    full = fit_priors(d["m"], d["v"], d["vertical"], d["topic"], d["country"])
    no_country = fit_priors(d["m"], d["v"], d["vertical"], d["topic"], np.zeros(2000, np.int64))
    rmse = [np.sqrt(np.mean((p.mean - d["true"]) ** 2)) for p in (full, no_country)]
    assert rmse[0] < rmse[1] / 2


def test_small_group_shrinks_toward_parent() -> None:
    d = make(seed=2, n=400)
    one = np.flatnonzero(d["topic"] == 0)[0]
    lonely = d["topic"].copy()
    lonely[one] = 20  # a topic with a single, very lucky campaign
    m = d["m"].copy()
    m[one] += 1.0
    prior = fit_priors(m, d["v"], d["vertical"], lonely, d["country"])
    assert prior.mean[one] - d["true"][one] < 0.2  # nowhere near the +1.0 luck


def test_uncertain_campaigns_do_not_shape_priors_and_var_has_floor() -> None:
    d = make(seed=3, n=300)
    v = d["v"].copy()
    v[:50] = 1.0  # brand-new campaigns
    m = d["m"].copy()
    m[:50] = 5.0  # wild early readings
    prior = fit_priors(m, v, d["vertical"], d["topic"], d["country"])
    assert abs(np.mean(prior.mean) - np.mean(d["true"])) < 0.05
    tight = fit_priors(d["true"], d["v"], d["vertical"], d["topic"], d["country"])
    assert tight.var == MIN_PRIOR_VAR
