"""Request and response bodies."""

from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field


class Out(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class CM(Out):
    id: int
    name: str


class Strategy(BaseModel):
    preset: str
    target_roas: float
    auto_apply: bool  # apply recommendations without a click


class StrategyIn(BaseModel):
    preset: str
    target_roas: float = Field(gt=0.5, le=5)
    auto_apply: bool | None = None  # left out: keep the stored value


class Me(CM):
    strategy: Strategy


class PresetOut(Out):
    name: str
    margin: float
    max_up: float
    max_down: float
    p_up: float
    p_down: float
    p_pause: float
    half_life: float
    cooldown: int
    min_spend: float


class RuleIn(BaseModel):
    name: str = Field(min_length=1, max_length=64)
    metric: Literal["roas", "revenue"]
    window_days: Literal[3, 7]
    op: Literal["<", "<=", ">", ">="]
    threshold: float
    min_spend: float = Field(ge=0)
    enabled: bool = True


class RulePatch(BaseModel):
    name: str | None = Field(None, min_length=1, max_length=64)
    metric: Literal["roas", "revenue"] | None = None
    window_days: Literal[3, 7] | None = None
    op: Literal["<", "<=", ">", ">="] | None = None
    threshold: float | None = None
    min_spend: float | None = Field(None, ge=0)
    enabled: bool | None = None


class RuleOut(RuleIn, Out):
    id: int


class RunIn(BaseModel):
    as_of: date | None = None  # default: the day after the newest data in the lake


class RunOut(Out):
    id: int
    as_of: date
    status: str
    started_at: datetime
    finished_at: datetime | None
    campaigns: int
    action_counts: dict[str, Any]
    llm_calls: int
    llm_cost: float
    llm_stats: dict[str, Any]


class RecommendationOut(Out):
    id: int
    run_id: int
    campaign_id: str
    campaign_name: str
    topic: str
    country: str
    owner_id: int
    action: str
    budget: float
    new_budget: float
    roas: float
    q10: float
    q90: float
    p_above_target: float
    shifted: bool
    uncertain: bool
    hard_rule: str
    reason: str
    llm_note: str
    decision: str
    decided_at: datetime | None


class DecisionIn(BaseModel):
    decision: Literal["accepted", "rejected"]


class ResumeIn(BaseModel):
    budget: float | None = Field(None, ge=10)  # default: the launch budget


class CampaignOut(Out):
    id: str
    name: str
    vertical: str
    topic: str
    country: str
    traffic_source: str
    owner_id: int
    launch_date: date
    launch_budget: float
    status: str
    resumed_on: date | None


class BudgetPoint(Out):
    effective_date: date
    budget: float
    source: str


class DailyPoint(BaseModel):
    date: date
    spend: float
    revenue: float  # as reported so far
    roas: float | None
    mature: bool  # revenue fully reported (age >= 10 days)


class EstimatePoint(BaseModel):
    as_of: date
    roas: float
    q10: float
    q90: float
    action: str
    shifted: bool


class CampaignDetail(BaseModel):
    campaign: CampaignOut
    budgets: list[BudgetPoint]
    daily: list[DailyPoint]
    estimates: list[EstimatePoint]


class AssessmentOut(Out):
    id: int
    run_id: int | None
    as_of: date
    topic: str
    countries: list[str]
    reply: dict[str, Any]
    tokens_in: int
    tokens_out: int
    cost: float
    mode: str


class LLMRunStats(BaseModel):
    run_id: int
    as_of: date
    candidates: int = 0
    cache_hits: int = 0
    flat: int = 0
    calls: int = 0
    skipped_budget: int = 0
    cost: float = 0.0
