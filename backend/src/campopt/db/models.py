"""MySQL tables the app owns. The lake (Parquet) holds cost and revenue; this holds decisions."""

from datetime import date, datetime
from typing import Any

from sqlalchemy import JSON, Enum, ForeignKey, Index, Numeric, String, func, true
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship

ACTION = Enum("scale_up", "scale_down", "hold", "pause", name="action")
BUDGET_SOURCE = Enum("optimizer", "cm", "hard_rule", name="budget_source")
RUN_STATUS = Enum("queued", "running", "done", "failed", name="run_status")
LLM_MODE = Enum("shadow", "on", name="llm_mode")  # no calls are made when off


class Base(DeclarativeBase):
    # floats are stored as exact decimals with 3 places, and read back as Python floats
    type_annotation_map = {
        str: String(64),
        float: Numeric(12, 3, asdecimal=False),
        dict[str, Any]: JSON,
        list[str]: JSON,
    }


COST = Numeric(12, 6, asdecimal=False)  # LLM dollars: a call costs fractions of a cent


class CMUser(Base):
    __tablename__ = "cm_users"
    id: Mapped[int] = mapped_column(primary_key=True)
    name: Mapped[str]


class Campaign(Base):
    __tablename__ = "campaigns"
    id: Mapped[str] = mapped_column(primary_key=True)  # same id as in the lake, e.g. c042
    name: Mapped[str] = mapped_column(String(128))
    vertical: Mapped[str]
    topic: Mapped[str]
    country: Mapped[str] = mapped_column(String(2))
    traffic_source: Mapped[str]
    owner_id: Mapped[int] = mapped_column(ForeignKey("cm_users.id"))
    launch_date: Mapped[date]
    launch_budget: Mapped[float]
    status: Mapped[str] = mapped_column(Enum("active", "paused", name="campaign_status"))
    # set when a CM revives a paused campaign; the optimizer only uses data from this date on
    resumed_on: Mapped[date | None]

    owner: Mapped[CMUser] = relationship()


class BudgetHistory(Base):
    __tablename__ = "budget_history"
    # a campaign's history in date order, without a sort
    __table_args__ = (
        Index("ix_budget_history_campaign_date", "campaign_id", "effective_date", "id"),
    )
    id: Mapped[int] = mapped_column(primary_key=True)
    campaign_id: Mapped[str] = mapped_column(ForeignKey("campaigns.id"))
    effective_date: Mapped[date]  # first day the budget applies
    budget: Mapped[float]  # 0 = paused
    source: Mapped[str] = mapped_column(BUDGET_SOURCE)
    created_at: Mapped[datetime] = mapped_column(server_default=func.now())


class HardRule(Base):
    __tablename__ = "hard_rules"
    id: Mapped[int] = mapped_column(primary_key=True)
    cm_id: Mapped[int] = mapped_column(ForeignKey("cm_users.id"), index=True)
    name: Mapped[str]
    metric: Mapped[str] = mapped_column(Enum("roas", "revenue", name="rule_metric"))
    window_days: Mapped[int]  # 3 or 7
    op: Mapped[str] = mapped_column(String(2))
    threshold: Mapped[float]
    min_spend: Mapped[float]
    enabled: Mapped[bool] = mapped_column(default=True)


class Preset(Base):
    __tablename__ = "presets"
    name: Mapped[str] = mapped_column(primary_key=True)
    margin: Mapped[float]
    max_up: Mapped[float]
    max_down: Mapped[float]
    p_up: Mapped[float]
    p_down: Mapped[float]
    p_pause: Mapped[float]
    half_life: Mapped[float]
    cooldown: Mapped[int]
    min_spend: Mapped[float]


class StrategySetting(Base):
    __tablename__ = "strategy_settings"
    cm_id: Mapped[int] = mapped_column(ForeignKey("cm_users.id"), primary_key=True)
    preset_name: Mapped[str] = mapped_column(ForeignKey("presets.name"))
    target_roas: Mapped[float]
    # apply this CM's recommendations without a click; switched in the UI
    auto_apply: Mapped[bool] = mapped_column(default=True, server_default=true())


class Run(Base):
    __tablename__ = "runs"
    __table_args__ = (Index("ix_runs_status_id", "status", "id"),)  # the newest finished run
    id: Mapped[int] = mapped_column(primary_key=True)
    as_of: Mapped[date]  # load date the run used
    started_at: Mapped[datetime] = mapped_column(server_default=func.now())
    finished_at: Mapped[datetime | None]
    status: Mapped[str] = mapped_column(RUN_STATUS)
    campaigns: Mapped[int] = mapped_column(default=0)
    action_counts: Mapped[dict[str, Any]] = mapped_column(default=dict)  # action -> count
    llm_calls: Mapped[int] = mapped_column(default=0)
    llm_cost: Mapped[float] = mapped_column(COST, default=0.0)
    llm_stats: Mapped[dict[str, Any]] = mapped_column(default=dict)  # candidates, cache hits, ...


class Recommendation(Base):
    __tablename__ = "recommendations"
    # a campaign's estimates over time (run ids grow with time), without a sort
    __table_args__ = (Index("ix_recommendations_campaign_run", "campaign_id", "run_id"),)
    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int] = mapped_column(ForeignKey("runs.id"), index=True)
    campaign_id: Mapped[str] = mapped_column(ForeignKey("campaigns.id"))
    action: Mapped[str] = mapped_column(ACTION)
    budget: Mapped[float]
    new_budget: Mapped[float]
    roas: Mapped[float]
    q10: Mapped[float]
    q90: Mapped[float]
    p_above_target: Mapped[float]
    shifted: Mapped[bool]
    uncertain: Mapped[bool]
    hard_rule: Mapped[str]  # name of the rule that fired, or ""
    reason: Mapped[str] = mapped_column(String(255))
    llm_note: Mapped[str] = mapped_column(String(512), default="")
    decision: Mapped[str] = mapped_column(
        Enum("pending", "accepted", "rejected", "auto", name="cm_decision"), default="pending"
    )
    decided_at: Mapped[datetime | None]


class LLMAssessment(Base):
    __tablename__ = "llm_assessments"
    id: Mapped[int] = mapped_column(primary_key=True)
    run_id: Mapped[int | None] = mapped_column(ForeignKey("runs.id"), index=True)
    as_of: Mapped[date] = mapped_column(index=True)  # the LLM cache reads the last 7 days
    topic: Mapped[str]
    countries: Mapped[list[str]]
    context_hash: Mapped[str] = mapped_column(String(16))
    reply: Mapped[dict[str, Any]]
    tokens_in: Mapped[int]
    tokens_out: Mapped[int]
    cost: Mapped[float] = mapped_column(COST)
    mode: Mapped[str] = mapped_column(LLM_MODE)
