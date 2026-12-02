"""One daily run: lake -> model -> policy -> LLM layer -> recommendations (and budgets).

Each CM's campaigns are decided with that CM's preset, target ROAS and hard rules. Paused
campaigns get no recommendation; a campaign a CM revived is judged only on data since its
resume date. For CMs with auto-apply on, budget changes and pauses are written straight away.
"""

from collections.abc import Callable
from datetime import date, datetime, timedelta
from typing import Any, cast

import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from campopt.config import Settings
from campopt.db import models
from campopt.lake import store
from campopt.llm.advisor import Advisor, OpenAIAdvisor, SimulatedAdvisor
from campopt.llm.layer import CACHE_DAYS, LLMLayer, match_country
from campopt.llm.schema import TopicAssessment
from campopt.llm.trends import HISTORY_DAYS, SyntheticTrends, TrendsProvider
from campopt.model.estimator import estimate
from campopt.model.maturity import Floats, fit_maturity
from campopt.model.noise import fit_drift, fit_noise_by_source
from campopt.policy.decide import decide
from campopt.policy.presets import Preset
from campopt.policy.rules import HardRule

WINDOW_DAYS = 90
REC_COLS = ["action", "budget", "new_budget", "roas", "q10", "q90", "p_above_target"]


def make_advisor(settings: Settings) -> Advisor:
    """OpenAI when a key is configured, otherwise the free simulated advisor."""
    if settings.openai_api_key is None:
        return SimulatedAdvisor()
    from openai import OpenAI

    return OpenAIAdvisor(
        settings.openai_model,
        settings.openai_price_in,
        settings.openai_price_out,
        settings.openai_web_search,
        client=OpenAI(api_key=settings.openai_api_key.get_secret_value()),
    )


class LazyTrends:
    """Loads the trends table only if the LLM layer actually asks for a series."""

    def __init__(self, load: Callable[[], TrendsProvider]) -> None:
        self.load = load
        self.provider: TrendsProvider | None = None

    def interest(self, topic: str, country: str, end: date, days: int) -> Floats:
        provider = self.provider = self.provider or self.load()
        return provider.interest(topic, country, end, days)


def _layer(session: Session, settings: Settings, advisor: Advisor, as_of: date) -> LLMLayer:
    """An LLM layer whose cache and daily call count include the last week's stored calls."""
    layer = LLMLayer(advisor, settings.llm_mode, settings.llm_max_calls_per_day)
    since = as_of - timedelta(days=CACHE_DAYS - 1)
    stored = session.scalars(
        select(models.LLMAssessment)
        .where(models.LLMAssessment.as_of.between(since, as_of))
        .order_by(models.LLMAssessment.id)
    )
    for row in stored:
        reply = TopicAssessment.model_validate(row.reply)
        for ca in reply.countries:
            country = match_country(ca.country, set(row.countries))
            if country is not None:
                layer.cache[row.topic, country] = (row.as_of, ca, reply.confidence)
        layer.calls.append({"as_of": row.as_of, "stored": True})
    return layer


def _strategies(session: Session) -> dict[int, tuple[Preset, float, list[HardRule]]]:
    """cm_id -> (preset, target ROAS, enabled hard rules)."""
    presets = {
        p.name: Preset(**{k: getattr(p, k) for k in Preset.__dataclass_fields__})
        for p in session.scalars(select(models.Preset))
    }
    out = {}
    for s in session.scalars(select(models.StrategySetting)):
        rules = [
            HardRule(
                r.name,
                cast(Any, r.metric),
                cast(Any, r.window_days),
                cast(Any, r.op),
                r.threshold,
                r.min_spend,
            )
            for r in session.scalars(
                select(models.HardRule).where(
                    models.HardRule.cm_id == s.cm_id, models.HardRule.enabled
                )
            )
        ]
        out[s.cm_id] = (presets[s.preset_name], s.target_roas, rules)
    return out


def _budgets(session: Session, as_of: date) -> dict[str, float]:
    """Each campaign's budget in force on `as_of` (the latest entry wins)."""
    rows = session.execute(
        select(models.BudgetHistory.campaign_id, models.BudgetHistory.budget)
        .where(models.BudgetHistory.effective_date <= as_of)
        .order_by(models.BudgetHistory.effective_date, models.BudgetHistory.id)
    )
    return {cid: budget for cid, budget in rows}


def run_daily(
    session: Session,
    as_of: date,
    settings: Settings | None = None,
    advisor: Advisor | None = None,
    run_id: int | None = None,
) -> int:
    """Run the optimizer for load date `as_of` and return the run id.

    `run_id` picks up a run the API already queued; otherwise a new run row is created.
    """
    settings = settings or Settings()
    run = session.get(models.Run, run_id) if run_id is not None else None
    if run is None:
        run = models.Run(as_of=as_of)
        session.add(run)
    run.as_of, run.status = as_of, "running"
    session.commit()
    try:
        _run(session, run, as_of, settings, advisor or make_advisor(settings))
    except Exception:
        session.rollback()
        run.status, run.finished_at = "failed", datetime.now()
        session.commit()
        raise
    return run.id


def _run(
    session: Session, run: models.Run, as_of: date, settings: Settings, advisor: Advisor
) -> None:
    root = settings.lake_root
    history = store.read_costrev(root, as_of, WINDOW_DAYS)
    revisions = store.read(
        root, "revenue_revisions", as_of - timedelta(WINDOW_DAYS), as_of + timedelta(1)
    )
    noise = fit_noise_by_source(history)
    maturity, drift = fit_maturity(revisions), fit_drift(history, noise)

    campaigns = pd.DataFrame(
        session.execute(
            select(
                models.Campaign.id.label("campaign_id"),
                models.Campaign.owner_id,
                models.Campaign.status,
                models.Campaign.resumed_on,
                models.Campaign.launch_budget,
            )
        ).all()
    )
    cr = history.merge(campaigns, on="campaign_id")
    resumed = pd.to_datetime(cr["resumed_on"])
    active = (cr["status"] == "active") & (resumed.isna() | (pd.to_datetime(cr["date"]) >= resumed))
    cr = cr[active]

    budgets = _budgets(session, as_of)
    layer = _layer(session, settings, advisor, as_of)
    stored_calls = len(layer.calls)
    trends = LazyTrends(
        lambda: SyntheticTrends.from_long(
            store.read(root, "trends", as_of - timedelta(HISTORY_DAYS), as_of)
        )
    )
    estimates: dict[float, pd.DataFrame] = {}
    decided = []
    for cm_id, (preset, target, rules) in _strategies(session).items():
        if preset.half_life not in estimates:
            estimates[preset.half_life] = estimate(cr, maturity, noise, preset.half_life, drift)
        est = estimates[preset.half_life].merge(
            campaigns[["campaign_id", "owner_id", "launch_budget"]]
        )
        est = est[est["owner_id"] == cm_id].copy()
        if est.empty:
            continue
        est["budget"] = est["campaign_id"].map(budgets)
        d = decide(est, preset, target, rules)
        decided.append(layer.run(as_of, est, d, trends, preset, target, rules))
    recs = pd.concat(decided, ignore_index=True)

    now = datetime.now()
    auto_cms = set(
        session.scalars(
            select(models.StrategySetting.cm_id).where(models.StrategySetting.auto_apply)
        )
    )
    owner = dict(zip(campaigns["campaign_id"], campaigns["owner_id"], strict=True))
    for r in recs.to_dict("records"):
        auto = owner[r["campaign_id"]] in auto_cms
        session.add(
            models.Recommendation(
                run_id=run.id,
                campaign_id=r["campaign_id"],
                **{k: float(r[k]) for k in REC_COLS if k != "action"},
                action=r["action"],
                shifted=bool(r["shifted"]),
                uncertain=bool(r["uncertain"]),
                hard_rule=r["hard_rule"],
                reason=str(r["reason"])[:255],
                llm_note=str(r["llm_note"])[:512],
                decision="auto" if auto else "pending",
                decided_at=now if auto else None,
            )
        )
        if auto and r["new_budget"] != r["budget"]:
            source = "hard_rule" if r["hard_rule"] else "optimizer"
            apply_budget(session, r["campaign_id"], float(r["new_budget"]), as_of, source)

    new_calls = layer.calls[stored_calls:]
    for call in new_calls:
        session.add(models.LLMAssessment(run_id=run.id, **call))
    stats: dict[str, Any] = {}
    for day in layer.daily:
        for k, v in day.items():
            if k != "as_of":
                stats[k] = stats.get(k, 0) + v
    run.campaigns = len(recs)
    run.action_counts = {str(k): int(v) for k, v in recs["action"].value_counts().items()}
    run.llm_calls = len(new_calls)
    run.llm_cost = float(sum(c["cost"] for c in new_calls))
    run.llm_stats = stats
    run.status, run.finished_at = "done", datetime.now()
    session.commit()


def apply_budget(
    session: Session, campaign_id: str, budget: float, as_of: date, source: str
) -> None:
    """Record a new budget in force from `as_of`; a zero budget pauses the campaign."""
    session.add(
        models.BudgetHistory(
            campaign_id=campaign_id, effective_date=as_of, budget=budget, source=source
        )
    )
    if budget == 0:
        campaign = session.get(models.Campaign, campaign_id)
        if campaign is not None:
            campaign.status = "paused"
