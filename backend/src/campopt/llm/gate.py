"""Which campaigns are worth an LLM second opinion, and in what order.

Only campaigns the statistics can't settle, with enough money at stake. Never paused campaigns
(hard rule or policy) and never campaigns with budget x 7 days under MIN_WEEKLY_BUDGET.
Priority = budget x 7 x uncertainty x weight, with uncertainty = 1 - |2p - 1| (1 for shifted
and cold-start campaigns).
"""

import numpy as np
import pandas as pd

MIN_WEEKLY_BUDGET = 350.0
BIG_SCALE_UP = 0.25
BIG_SCALE_UP_BUDGET = 150.0
COLD_START_BUDGET = 100.0
UNCERTAIN_BAND = (0.2, 0.8)

# trigger -> weight, checked in this order; the first match names the trigger
WEIGHTS = {"shifted": 1.5, "big_scale_up": 1.2, "uncertain": 1.0, "cold_start": 0.8}


def candidates(decisions: pd.DataFrame, est: pd.DataFrame, min_spend: float) -> pd.DataFrame:
    """Rows of `decisions` (decide() output) worth asking about, with trigger and priority.

    `est` (estimate() output) supplies topic, country, source and weighted spend.
    """
    d = decisions.merge(
        est[["campaign_id", "topic", "country", "traffic_source", "weighted_spend"]],
        on="campaign_id",
    )
    budget, p = d["budget"], d["p_above_target"]
    cold = (d["weighted_spend"] < min_spend) & (budget >= COLD_START_BUDGET)
    lo, hi = UNCERTAIN_BAND
    hits = {
        "shifted": d["shifted"] & ~cold,
        "big_scale_up": (d["action"] == "scale_up")
        & (d["new_budget"] >= budget * (1 + BIG_SCALE_UP))
        & (budget >= BIG_SCALE_UP_BUDGET),
        "uncertain": d["uncertain"] & p.between(lo, hi),  # the policy couldn't decide
        "cold_start": cold,
    }
    trigger = pd.Series("", index=d.index)
    for name in reversed(WEIGHTS):
        trigger = trigger.mask(hits[name], name)

    eligible = (trigger != "") & (d["action"] != "pause") & (budget * 7 >= MIN_WEEKLY_BUDGET)
    d = d.assign(trigger=trigger, cold_start=cold)[eligible]
    uncertainty = np.where(
        d["trigger"].isin(["shifted", "cold_start"]), 1.0, 1 - (2 * d["p_above_target"] - 1).abs()
    )
    weight = d["trigger"].map(WEIGHTS)
    return d.assign(priority=d["budget"] * 7 * uncertainty * weight).sort_values(
        "priority", ascending=False
    )
