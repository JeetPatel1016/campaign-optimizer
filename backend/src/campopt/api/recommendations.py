"""Recommendations from a run, and the CM's accept / reject."""

from datetime import datetime
from typing import Literal

from fastapi import APIRouter, HTTPException
from sqlalchemy import func, or_, select

from campopt.api.deps import SessionDep
from campopt.api.schemas import DecisionIn, RecommendationOut
from campopt.db import models
from campopt.pipeline import apply_budget

router = APIRouter(prefix="/recommendations")
Action = Literal["scale_up", "scale_down", "hold", "pause"]


def _out(rec: models.Recommendation, campaign: models.Campaign) -> RecommendationOut:
    return RecommendationOut.model_validate(
        {
            **{c.key: getattr(rec, c.key) for c in models.Recommendation.__table__.columns},
            "campaign_name": campaign.name,
            "topic": campaign.topic,
            "country": campaign.country,
            "owner_id": campaign.owner_id,
        }
    )


@router.get("")
def list_recommendations(
    session: SessionDep,
    run: str = "latest",
    action: Action | None = None,
    cm: int | None = None,
    attention: bool = False,
) -> list[RecommendationOut]:
    """`run`: "latest" (newest finished run) or a run id. `attention`: shifted or uncertain."""
    if run == "latest":
        run_id = session.scalar(select(func.max(models.Run.id)).where(models.Run.status == "done"))
    elif run.isdigit():
        run_id = int(run)
    else:
        raise HTTPException(422, "run must be 'latest' or a run id")
    query = (
        select(models.Recommendation, models.Campaign)
        .join(models.Campaign)
        .where(models.Recommendation.run_id == run_id)
        .order_by(models.Recommendation.id)
    )
    if action:
        query = query.where(models.Recommendation.action == action)
    if cm is not None:
        query = query.where(models.Campaign.owner_id == cm)
    if attention:
        query = query.where(or_(models.Recommendation.shifted, models.Recommendation.uncertain))
    return [_out(rec, campaign) for rec, campaign in session.execute(query)]


@router.post("/{rec_id}/decision")
def decide_recommendation(rec_id: int, body: DecisionIn, session: SessionDep) -> RecommendationOut:
    """Accepting writes the new budget to budget_history, so the sim uses it from the run's day."""
    rec = session.get(models.Recommendation, rec_id)
    if rec is None:
        raise HTTPException(404, f"no recommendation {rec_id}")
    if rec.decision != "pending":
        raise HTTPException(409, f"recommendation {rec_id} is already {rec.decision}")
    run, campaign = (
        session.get(models.Run, rec.run_id),
        session.get(models.Campaign, rec.campaign_id),
    )
    assert run is not None and campaign is not None
    if body.decision == "accepted" and rec.new_budget != rec.budget:
        source = "hard_rule" if rec.hard_rule else "optimizer"
        apply_budget(session, rec.campaign_id, rec.new_budget, run.as_of, source)
    rec.decision, rec.decided_at = body.decision, datetime.now()
    session.commit()
    return _out(rec, campaign)
