"""Hard rules: simple kill switches on corrected revenue that run before the model."""

import operator
from collections.abc import Sequence
from dataclasses import dataclass
from typing import Literal

import pandas as pd

OPERATORS = {"<": operator.lt, "<=": operator.le, ">": operator.gt, ">=": operator.ge}


@dataclass(frozen=True)
class HardRule:
    name: str
    metric: Literal["roas", "revenue"]  # corrected, over the window
    window: Literal[3, 7]  # days
    op: Literal["<", "<=", ">", ">="]
    threshold: float
    min_spend: float  # over the window; the rule can't fire below it

    def fires(self, est: pd.DataFrame) -> "pd.Series[bool]":
        spend = est[f"spend_{self.window}d"]
        value = est[f"roas_{self.window}d"]
        if self.metric == "revenue":
            value = value * spend
        hit: pd.Series[bool] = OPERATORS[self.op](value.fillna(0), self.threshold)
        return (spend >= self.min_spend) & hit


DEFAULT_RULES = (
    HardRule("3-day ROAS crash", "roas", 3, "<", 0.5, 150),
    HardRule("Tracking broken", "revenue", 3, "<=", 0, 100),
    HardRule("Sustained loser", "roas", 7, "<", 0.7, 400),
)


def first_fired(rules: Sequence[HardRule], est: pd.DataFrame) -> "pd.Series[str]":
    """Name of the first rule that fires per campaign, or "" if none."""
    out = pd.Series("", index=est.index)
    for rule in reversed(rules):
        out = out.mask(rule.fires(est), rule.name)
    return out
