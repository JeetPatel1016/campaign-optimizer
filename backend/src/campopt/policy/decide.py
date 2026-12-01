"""Turn each campaign's ROAS posterior into an action, a new budget and a reason.

Checked top to bottom, first match wins:
  0 a hard rule fires                          -> pause
  1 weighted spend < min_spend                 -> hold: not enough data
  2 budget changed less than cooldown days ago -> hold: waiting for new data
  3 P(ROAS < 0.85) >= p_pause                  -> pause
  4 P(ROAS > target * (1 + margin)) >= p_up    -> scale up by min(max_up, q10 / target - 1)
  5 P(ROAS < target) >= p_down                 -> scale down by min(max_down, 1 - q90 / target)
  6 otherwise                                  -> hold, uncertain
Steps are at least 5%; budgets stay within [$10, 8 x launch budget].
"""

from collections.abc import Sequence

import numpy as np
import pandas as pd
from scipy.stats import norm

from campopt.policy.presets import Preset
from campopt.policy.rules import DEFAULT_RULES, HardRule, first_fired

PAUSE_ROAS = 0.85
BUDGET_FLOOR = 10.0
BUDGET_CAP_MULT = 8.0
MIN_STEP = 0.05
ACTIONS = ["pause", "hold", "hold", "pause", "scale_up", "scale_down", "hold"]


def decide(
    est: pd.DataFrame,
    preset: Preset,
    target: float = 1.2,
    rules: Sequence[HardRule] = DEFAULT_RULES,
) -> pd.DataFrame:
    """`est` is estimate() output plus `budget` and `launch_budget` columns."""
    mean = est["mean_log"].to_numpy()
    sd = np.sqrt(est["var_log"].to_numpy())

    def p_above(x: float) -> "np.typing.NDArray[np.float64]":
        out: np.typing.NDArray[np.float64] = norm.sf((np.log(x) - mean) / sd)
        return out

    q10, q90 = np.exp(mean + sd * norm.ppf(0.1)), np.exp(mean + sd * norm.ppf(0.9))
    up_bar = target * (1 + preset.margin)
    p_up, p_target, p_low = p_above(up_bar), p_above(target), 1 - p_above(PAUSE_ROAS)
    rule = first_fired(rules, est).to_numpy()

    case = np.select(
        [
            rule != "",
            est["weighted_spend"].to_numpy() < preset.min_spend,
            est["days_since_budget_change"].to_numpy() < preset.cooldown,
            p_low >= preset.p_pause,
            p_up >= preset.p_up,
            1 - p_target >= preset.p_down,
        ],
        range(6),
        default=6,
    )
    budget = est["budget"].to_numpy(np.float64)
    cap = BUDGET_CAP_MULT * est["launch_budget"].to_numpy(np.float64)
    up_step = np.clip(q10 / target - 1, MIN_STEP, preset.max_up)
    down_step = np.clip(1 - q90 / target, MIN_STEP, preset.max_down)
    up = np.minimum(budget * (1 + up_step), cap)
    down = np.maximum(budget * (1 - down_step), BUDGET_FLOOR)
    new_budget = np.select([case == 4, case == 5, np.isin(case, (0, 3))], [up, down, 0.0], budget)
    stuck = np.isin(case, (4, 5)) & (new_budget == budget)  # already at the cap or floor
    action = np.where(stuck, "hold", np.array(ACTIONS)[case])

    ws, since = est["weighted_spend"].to_numpy(), est["days_since_budget_change"].to_numpy()
    reasons = []
    for i, c in enumerate(case):
        reasons.append(
            [
                f"hard rule: {rule[i]}",
                f"not enough data: ${ws[i]:.0f} weighted spend < ${preset.min_spend:.0f}",
                f"waiting for new data: budget changed {since[i]:.0f} day(s) ago",
                f"P(ROAS < {PAUSE_ROAS:.2f}) = {p_low[i]:.0%}",
                f"P(ROAS > {up_bar:.2f}) = {p_up[i]:.0%}, q10 {q10[i]:.2f}",
                f"P(ROAS < {target:.2f}) = {1 - p_target[i]:.0%}, q90 {q90[i]:.2f}",
                f"uncertain: P(ROAS > {target:.2f}) = {p_target[i]:.0%}",
            ][c]
            + (" (budget at its limit)" if stuck[i] else "")
        )

    return pd.DataFrame(
        {
            "campaign_id": est["campaign_id"].to_numpy(),
            "action": action,
            "budget": budget,
            "new_budget": new_budget,
            "roas": np.exp(mean + sd**2 / 2),
            "q10": q10,
            "q90": q90,
            "p_above_target": p_target,
            "shifted": est["shifted"].to_numpy(),
            "uncertain": case == 6,
            "hard_rule": rule,
            "reason": reasons,
        }
    )
