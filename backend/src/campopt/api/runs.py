"""Daily runs: queue one (the scheduler does this each tick) and read the run log."""

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from campopt.api.deps import EnqueueDep, SessionDep, SettingsDep, current_day
from campopt.api.schemas import RunIn, RunOut
from campopt.db import models

router = APIRouter(prefix="/runs")


@router.post("", status_code=202)
def queue_run(
    session: SessionDep, settings: SettingsDep, enqueue: EnqueueDep, body: RunIn | None = None
) -> RunOut:
    as_of = (body.as_of if body else None) or current_day(settings)
    run = models.Run(as_of=as_of, status="queued")
    session.add(run)
    session.commit()
    enqueue(run.id)
    return RunOut.model_validate(run)


@router.get("")
def list_runs(session: SessionDep, limit: int = 50) -> list[RunOut]:
    runs = session.scalars(select(models.Run).order_by(models.Run.id.desc()).limit(limit))
    return [RunOut.model_validate(r) for r in runs]


@router.get("/{run_id}")
def get_run(run_id: int, session: SessionDep) -> RunOut:
    run = session.get(models.Run, run_id)
    if run is None:
        raise HTTPException(404, f"no run {run_id}")
    return RunOut.model_validate(run)
