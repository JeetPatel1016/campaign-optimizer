"""One hand-built campaign per row of the decision table (target 1.2, balanced unless noted)."""

from typing import Any

import numpy as np
import pandas as pd
import pytest
from scipy.stats import norm

from campopt.policy.decide import decide
from campopt.policy.presets import PRESETS

Z90 = norm.ppf(0.9)  # q10 = exp(mean - Z90 * sd), q90 = exp(mean + Z90 * sd)


def campaign(**overrides: Any) -> pd.DataFrame:
    row = {
        "campaign_id": "c",
        "mean_log": np.log(1.2),
        "var_log": 0.01,
        "shifted": False,
        "weighted_spend": 500.0,
        "days_since_budget_change": np.inf,
        "spend_3d": 300.0,
        "roas_3d": 1.2,
        "spend_7d": 700.0,
        "roas_7d": 1.2,
        "budget": 100.0,
        "launch_budget": 100.0,
    }
    row.update(overrides)
    if "roas" in overrides:  # posterior centred on this ROAS
        row["mean_log"] = np.log(row.pop("roas"))
    return pd.DataFrame([row])


CASES = [
    # name, overrides, preset, action, new budget, reason contains
    ("hard rule beats a great posterior", {"roas": 2.0, "roas_3d": 0.4}, "balanced",
     "pause", 0.0, "3-day ROAS crash"),
    ("tracking broken", {"roas_3d": 0.0, "spend_3d": 120.0}, "balanced",
     "pause", 0.0, "Tracking broken"),
    ("sustained loser", {"roas_7d": 0.6, "spend_7d": 500.0}, "balanced",
     "pause", 0.0, "Sustained loser"),
    ("rule below its spend floor", {"roas": 2.0, "roas_3d": 0.4, "spend_3d": 100.0}, "balanced",
     "scale_up", 125.0, "P(ROAS > 1.26)"),
    ("not enough data", {"roas": 2.0, "weighted_spend": 50.0}, "balanced",
     "hold", 100.0, "not enough data"),
    ("cooldown holds even a likely loser", {"roas": 0.6, "days_since_budget_change": 1},
     "balanced", "hold", 100.0, "waiting for new data"),
    ("policy pause", {"roas": 0.6}, "balanced",
     "pause", 0.0, "P(ROAS < 0.85)"),
    ("scale up by q10 / target - 1", {"roas": 1.6}, "balanced",
     "scale_up", 100 * 1.6 * np.exp(-0.1 * Z90) / 1.2, "q10"),
    ("scale up capped at max_up", {"roas": 2.5}, "balanced",
     "scale_up", 125.0, "q10"),
    ("scale up at least 5%", {"roas": 1.23, "var_log": 0.0001}, "aggressive",
     "scale_up", 105.0, "q10"),
    ("scale down by 1 - q90 / target", {"roas": 1.0}, "balanced",
     "scale_down", 100 * np.exp(0.1 * Z90) / 1.2, "q90"),
    ("scale down capped at max_down", {"roas": 0.87, "var_log": 0.0001}, "conservative",
     "scale_down", 75.0, "q90"),
    ("otherwise hold, uncertain", {}, "balanced",
     "hold", 100.0, "uncertain"),
    ("scale up stopped at 8x launch", {"roas": 2.0, "budget": 800.0}, "balanced",
     "hold", 800.0, "budget at its limit"),
    ("scale down stopped at $10", {"roas": 1.0, "budget": 10.0}, "balanced",
     "hold", 10.0, "budget at its limit"),
]  # fmt: skip


@pytest.mark.parametrize(
    ("overrides", "preset", "action", "new_budget", "reason"),
    [c[1:] for c in CASES],
    ids=[c[0] for c in CASES],
)
def test_decision_table(
    overrides: dict[str, Any], preset: str, action: str, new_budget: float, reason: str
) -> None:
    out = decide(campaign(**overrides), PRESETS[preset]).iloc[0]
    assert out["action"] == action
    assert out["new_budget"] == pytest.approx(new_budget, rel=1e-6)
    assert reason in out["reason"]


def test_only_the_fallthrough_row_is_uncertain() -> None:
    out = decide(pd.concat([campaign(), campaign(roas=2.0)]), PRESETS["balanced"])
    assert out["uncertain"].tolist() == [True, False]
