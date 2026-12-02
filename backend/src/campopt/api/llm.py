"""The LLM log: every assessment, and the gate's numbers per run."""

from fastapi import APIRouter
from sqlalchemy import select

from campopt.api.deps import SessionDep
from campopt.api.schemas import AssessmentOut, LLMRunStats
from campopt.db import models

router = APIRouter(prefix="/llm")


@router.get("/assessments")
def list_assessments(session: SessionDep, limit: int = 50) -> list[AssessmentOut]:
    rows = session.scalars(
        select(models.LLMAssessment).order_by(models.LLMAssessment.id.desc()).limit(limit)
    )
    return [AssessmentOut.model_validate(a) for a in rows]


@router.get("/stats")
def llm_stats(session: SessionDep, limit: int = 30) -> list[LLMRunStats]:
    """Candidates, cache hits, flat skips, calls, budget skips and cost for recent runs."""
    runs = session.scalars(
        select(models.Run)
        .where(models.Run.status == "done")
        .order_by(models.Run.id.desc())
        .limit(limit)
    )
    return [LLMRunStats(run_id=r.id, as_of=r.as_of, **r.llm_stats) for r in runs]
