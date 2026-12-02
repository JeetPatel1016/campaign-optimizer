from datetime import date, timedelta
from typing import Any

import numpy as np
import pandas as pd
import pytest

from campopt.llm.advisor import Reply, TopicContext
from campopt.llm.gate import candidates
from campopt.llm.layer import LLMLayer, match_country
from campopt.llm.schema import CountryAssessment, TopicAssessment
from campopt.llm.trends import HISTORY_DAYS, SyntheticTrends, features, is_flat, weekly_means
from campopt.policy.decide import decide
from campopt.policy.presets import PRESETS

PRESET = PRESETS["balanced"]
AS_OF = date(2026, 3, 1)


# --- trend features ---------------------------------------------------------------------------


def test_features_of_flat_series() -> None:
    feats = features(np.full(HISTORY_DAYS, 50.0))
    assert all(v == pytest.approx(0) for v in feats.values())
    assert is_flat(feats)


def test_features_detect_each_movement() -> None:
    s = np.full(HISTORY_DAYS, 50.0)
    s[-7:] = 100  # last week doubled
    assert features(s)["momentum_7v28"] == pytest.approx(1.0)

    s = np.full(HISTORY_DAYS, 50.0)
    s[-392:-364] = 25  # a year ago was half
    assert features(s)["yoy"] == pytest.approx(1.0)

    s = np.full(HISTORY_DAYS, 50.0)
    s[-364:-350] = 75  # last year, the next two weeks rose 50%
    assert features(s)["seasonal_outlook_14d"] == pytest.approx(0.5)

    s = 50 * np.exp(np.arange(HISTORY_DAYS) * np.log(1.2) / 28)  # +20% every 28 days
    assert features(s)["slope_28d"] == pytest.approx(0.2)
    assert len(weekly_means(s)) == 16


def test_synthetic_trends_returns_days_before_end() -> None:
    dates = [AS_OF - timedelta(days=d) for d in range(5, 0, -1)] + [AS_OF]
    long = pd.DataFrame({"date": dates, "topic": "t", "country": "US", "interest": range(6)})
    assert SyntheticTrends.from_long(long).interest("t", "US", AS_OF, 3).tolist() == [2, 3, 4]


# --- gate -------------------------------------------------------------------------------------


def estimates(**campaigns: dict[str, Any]) -> pd.DataFrame:
    """One estimate() row per campaign, with budgets; defaults give an uncertain hold."""
    base = {
        "topic": "t0",
        "country": "US",
        "traffic_source": "google",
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
    rows = []
    for cid, overrides in campaigns.items():
        row = {**base, "campaign_id": cid, **overrides}
        if "roas" in row:
            row["mean_log"] = np.log(row.pop("roas"))
        rows.append(row)
    return pd.DataFrame(rows)


Rows = dict[Any, dict[Any, Any]]  # campaign_id -> column -> value


def gate(est: pd.DataFrame) -> Rows:
    got = candidates(decide(est, PRESET), est, PRESET.min_spend)
    return got.set_index("campaign_id").to_dict("index")


def test_gate_triggers_and_never_send_rules() -> None:
    est = estimates(
        shifted={"shifted": True, "roas": 2.0},
        big_up={"roas": 2.5, "budget": 200.0, "launch_budget": 200.0},
        uncertain={},
        cold={"weighted_spend": 10.0, "budget": 120.0},
        confident={"roas": 2.0},  # small scale-up: statistics already sure
        paused={"roas": 0.5, "shifted": True},
        tiny={"budget": 40.0},  # 40 x 7 < $350
    )
    got = gate(est)
    assert got["shifted"]["trigger"] == "shifted"
    assert got["big_up"]["trigger"] == "big_scale_up"
    assert got["uncertain"]["trigger"] == "uncertain"
    assert got["cold"]["trigger"] == "cold_start"
    assert not {"confident", "paused", "tiny"} & set(got)


def test_gate_priority_is_money_times_uncertainty() -> None:
    got = gate(estimates(a={"budget": 100.0}, b={"budget": 300.0, "launch_budget": 300.0}))
    assert list(got) == ["b", "a"]  # same uncertainty, more money first
    assert got["a"]["priority"] == pytest.approx(100 * 7 * 1.0, rel=0.01)  # p = 0.5


# --- layer ------------------------------------------------------------------------------------


class FixedAdvisor:
    """Answers every country with the same multiplier and confidence; counts calls."""

    def __init__(self, multiplier: float = 0.7, confidence: float = 1.0) -> None:
        self.multiplier, self.confidence, self.calls = multiplier, confidence, 0

    def assess(self, ctx: TopicContext) -> Reply:
        self.calls += 1
        countries = [
            CountryAssessment(
                country=c.country,
                demand_trend="declining",
                seasonal_outlook="down",
                fit="neutral",
                roas_multiplier=self.multiplier,
                reason="demand falling",
            )
            for c in ctx.countries
        ]
        reply = TopicAssessment(
            topic=ctx.topic,
            countries=countries,
            risk_flags=[],
            confidence=self.confidence,
            summary="",
        )
        return Reply(reply, 100, 50, 0.001)


class StubTrends:
    def __init__(self, flat: bool = False) -> None:
        self.flat = flat

    def interest(self, topic: str, country: str, end: date, days: int) -> np.ndarray:
        s = np.full(days, 50.0)
        if not self.flat:
            s[-7:] = 30  # demand dropping
        return s


def run_layer(layer: LLMLayer, est: pd.DataFrame, flat: bool = False, as_of: date = AS_OF) -> Rows:
    out = layer.run(as_of, est, decide(est, PRESET), StubTrends(flat), PRESET, 1.2)
    return out.set_index("campaign_id").to_dict("index")


def test_off_mode_gates_but_never_calls() -> None:
    advisor = FixedAdvisor()
    layer = LLMLayer(advisor, mode="off")
    out = run_layer(layer, estimates(u={}))
    assert advisor.calls == 0 and layer.daily[0]["candidates"] == 1
    assert out["u"]["action"] == "hold"


def test_on_mode_nudges_and_redecides() -> None:
    out = run_layer(LLMLayer(FixedAdvisor(0.7, 1.0), mode="on"), estimates(u={}))
    assert out["u"]["action"] == "scale_down"  # 1.2 x 0.7 is well under target
    assert out["u"]["reason"].endswith("(after demand check)")
    assert out["u"]["llm_note"] == "demand falling"


def test_shadow_mode_logs_but_keeps_the_decision() -> None:
    layer = LLMLayer(FixedAdvisor(0.7, 1.0), mode="shadow")
    out = run_layer(layer, estimates(u={}))
    assert out["u"]["action"] == "hold"
    assert layer.shadow == [{"campaign_id": "u", "action": "hold", "shadow_action": "scale_down"}]


def test_weak_opinion_barely_moves_and_multiplier_is_clipped() -> None:
    est = estimates(u={})
    weak = run_layer(LLMLayer(FixedAdvisor(0.7, 0.05), mode="on"), est)
    assert weak["u"]["action"] == "hold"
    wild = run_layer(LLMLayer(FixedAdvisor(5.0, 1.0), mode="on"), est)
    assert "q10" in wild["u"]["reason"]  # scaled up on a 1.3x nudge, not 5x
    assert wild["u"]["new_budget"] <= 125.0


def test_cold_start_gets_note_only() -> None:
    est = estimates(cold={"weighted_spend": 10.0, "budget": 120.0})
    out = run_layer(LLMLayer(FixedAdvisor(0.7, 1.0), mode="on"), est)
    assert out["cold"]["action"] == "hold" and out["cold"]["llm_note"] == "demand falling"


def test_cache_answers_within_a_week() -> None:
    advisor = FixedAdvisor()
    layer = LLMLayer(advisor, mode="on")
    run_layer(layer, estimates(u={}))
    run_layer(layer, estimates(u={}), as_of=AS_OF + timedelta(days=6))
    assert advisor.calls == 1 and layer.daily[1]["cache_hits"] == 1
    run_layer(layer, estimates(u={}), as_of=AS_OF + timedelta(days=7))
    assert advisor.calls == 2


def test_flat_demand_skips_the_call_unless_shifted() -> None:
    advisor = FixedAdvisor()
    layer = LLMLayer(advisor, mode="on")
    run_layer(layer, estimates(u={}), flat=True)
    assert advisor.calls == 0 and layer.daily[0]["flat"] == 1
    run_layer(layer, estimates(s={"shifted": True, "roas": 2.0}), flat=True)
    assert advisor.calls == 1


def test_daily_call_cap_keeps_the_top_topics() -> None:
    advisor = FixedAdvisor()
    layer = LLMLayer(advisor, mode="on", max_calls_per_day=3)
    est = estimates(**{f"c{i}": {"topic": f"t{i}", "budget": 100.0 + i} for i in range(5)})
    run_layer(layer, est)
    assert advisor.calls == 3 and layer.daily[0]["skipped_budget"] == 2
    assert {c["topic"] for c in layer.calls} == {"t4", "t3", "t2"}  # most money at stake


def test_reply_country_names_match_the_codes_asked() -> None:
    asked = {"DK", "KR", "US"}
    assert match_country("DK", asked) == "DK"
    assert match_country("Denmark (DK)", asked) == "DK"
    assert match_country("Denmark", asked) is None
    assert match_country("US or KR", asked) is None  # ambiguous
