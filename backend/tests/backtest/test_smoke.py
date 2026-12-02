"""Backtest smoke test: the tuned model still earns most of what the oracle earns.

One holdout seed over the full 120 days (about 15 seconds). Every draw is seeded, so the result
is exact; the floors leave room for small changes but catch a real regression. On this code,
seed 7 gives balanced-tuned 89.8% of oracle and the naive 7-day rules 73.2%.
"""

from campopt.evaluation.compare import compare

SEED = 7
FLOOR = 85.0  # % of oracle profit
LEAD_OVER_NAIVE = 10.0  # points


def test_tuned_model_keeps_its_share_of_oracle_profit() -> None:
    results = compare(["balanced-tuned", "naive"], [SEED], days=120)
    model, naive = results["balanced-tuned"]["pct_of_oracle"], results["naive"]["pct_of_oracle"]
    assert model >= FLOOR, f"balanced-tuned earned {model:.1f}% of oracle, floor {FLOOR}%"
    assert model - naive >= LEAD_OVER_NAIVE, f"only {model - naive:.1f} points ahead of naive"
