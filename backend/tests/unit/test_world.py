import numpy as np
import pytest

from campopt.sim.config import SimConfig
from campopt.sim.world import World


def run(seed: int, days: int = 30, mult: float = 1.0) -> World:
    w = World(SimConfig(seed=seed))
    for _ in range(days):
        w.step(w.launch_budget * mult)
    return w


def test_same_seed_is_identical_and_seeds_differ() -> None:
    a, b, c = run(1), run(1), run(2)
    np.testing.assert_array_equal(a.revenue, b.revenue)
    assert not np.array_equal(a.revenue, c.revenue)


def test_common_random_numbers_across_budgets() -> None:
    """Different budgets on the same seed see the same delivery and revenue luck."""
    a, b = run(3, mult=1.0), run(3, mult=2.0)
    live = a.spend > 0
    np.testing.assert_allclose(a.spend[live] / a.budget[live], b.spend[live] / b.budget[live])
    np.testing.assert_array_equal(a.shift, b.shift)


def test_no_spend_before_launch() -> None:
    w = run(4, days=60)
    launched = np.arange(60)[None, :] >= w.launch_day[:, None]
    assert (w.spend[:, :60][~launched] == 0).all()
    assert (w.spend[:, :60][launched] > 0).all()


def test_diminishing_returns() -> None:
    w = World(SimConfig(seed=5))
    ref = w.true_roas(10, w.launch_budget)
    np.testing.assert_allclose(w.true_roas(10, 2 * w.launch_budget), ref * 2**-w.elasticity)


def test_oracle_sets_marginal_roas_to_one() -> None:
    w = World(SimConfig(seed=6))
    b = w.oracle_budgets(30)
    interior = (b > 0) & (b < w.cfg.budget_cap_mult * w.launch_budget)
    assert interior.any()
    marginal = (1 - w.elasticity[interior]) * w.true_roas(30, b)[interior]
    np.testing.assert_allclose(marginal, 1.0)


def test_shift_rate_matches_config() -> None:
    w = World(SimConfig(seed=8))
    live = np.arange(w.cfg.n_days)[None, :] > w.launch_day[:, None]
    assert w.shift_hit[live].mean() == pytest.approx(w.cfg.shift_rate, rel=0.15)


def test_step_past_end_raises() -> None:
    w = World(SimConfig(seed=9, n_days=2))
    w.step(w.launch_budget)
    w.step(w.launch_budget)
    with pytest.raises(IndexError):
        w.step(w.launch_budget)
