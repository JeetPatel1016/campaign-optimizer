"""Campaign detail and actions. A CM can revive a paused campaign; the optimizer never does."""

from datetime import timedelta
from pathlib import Path

import pandas as pd
from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from campopt.api.deps import SessionDep, SettingsDep, current_day
from campopt.api.schemas import (
    BudgetPoint,
    CampaignDetail,
    CampaignOut,
    DailyPoint,
    EstimatePoint,
    ResumeIn,
)
from campopt.db import models
from campopt.lake import store
from campopt.model.maturity import FULL_AGE
from campopt.pipeline import apply_budget

router = APIRouter(prefix="/campaigns")


@router.get("/{campaign_id}")
def campaign_detail(
    campaign_id: str, session: SessionDep, settings: SettingsDep, days: int = 90
) -> CampaignDetail:
    """Budget history, daily spend and revenue from the lake, and the ROAS estimate over time."""
    campaign = session.get(models.Campaign, campaign_id)
    if campaign is None:
        raise HTTPException(404, f"no campaign {campaign_id}")
    budgets = session.scalars(
        select(models.BudgetHistory)
        .where(models.BudgetHistory.campaign_id == campaign_id)
        .order_by(models.BudgetHistory.effective_date, models.BudgetHistory.id)
    )
    estimates = session.execute(
        select(models.Run.as_of, models.Recommendation)
        .join(models.Run)
        .where(models.Recommendation.campaign_id == campaign_id)
        .order_by(models.Recommendation.run_id)  # run ids grow with time; matches the index
    )
    return CampaignDetail(
        campaign=CampaignOut.model_validate(campaign),
        budgets=[BudgetPoint.model_validate(b) for b in budgets],
        daily=_daily(settings.lake_root, campaign_id, days),
        estimates=[
            EstimatePoint(
                as_of=as_of, roas=r.roas, q10=r.q10, q90=r.q90, action=r.action, shifted=r.shifted
            )
            for as_of, r in estimates
        ],
    )


def _daily(root: Path, campaign_id: str, days: int) -> list[DailyPoint]:
    latest = store.latest_date(root)
    if latest is None:
        return []
    cr = store.read(root, "costrev", latest - timedelta(days=days - 1), latest + timedelta(days=1))
    cr = cr[cr["campaign_id"] == campaign_id]
    age = (pd.to_datetime(cr["load_date"]) - pd.to_datetime(cr["date"])).dt.days - 1
    return [
        DailyPoint(
            date=pd.Timestamp(d).date(),
            spend=spend,
            revenue=revenue,
            roas=revenue / spend if spend else None,
            mature=a >= FULL_AGE,
        )
        for d, spend, revenue, a in zip(cr["date"], cr["spend"], cr["revenue"], age, strict=True)
    ]


@router.post("/{campaign_id}/resume")
def resume_campaign(
    campaign_id: str, session: SessionDep, settings: SettingsDep, body: ResumeIn | None = None
) -> CampaignOut:
    """Back to active from the current day, judged only on data from then on (a fresh start)."""
    campaign = session.get(models.Campaign, campaign_id)
    if campaign is None:
        raise HTTPException(404, f"no campaign {campaign_id}")
    if campaign.status != "paused":
        raise HTTPException(409, f"campaign {campaign_id} is not paused")
    day = current_day(settings)
    budget = body.budget if body and body.budget else campaign.launch_budget
    apply_budget(session, campaign_id, budget, day, "cm")
    campaign.status, campaign.resumed_on = "active", day
    session.commit()
    return CampaignOut.model_validate(campaign)
