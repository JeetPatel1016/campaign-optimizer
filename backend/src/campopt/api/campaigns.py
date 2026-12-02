"""Campaign actions. A CM can revive a paused campaign; the optimizer never does."""

from fastapi import APIRouter, HTTPException

from campopt.api.deps import SessionDep, SettingsDep, current_day
from campopt.api.schemas import CampaignOut, ResumeIn
from campopt.db import models
from campopt.pipeline import apply_budget

router = APIRouter(prefix="/campaigns")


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
