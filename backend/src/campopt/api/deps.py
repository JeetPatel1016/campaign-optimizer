"""Shared FastAPI dependencies: settings, DB session, current CM, the run queue."""

from collections.abc import Callable, Iterator
from datetime import date, timedelta
from functools import lru_cache
from typing import Annotated

from fastapi import Depends, Header, HTTPException
from redis import Redis
from rq import Queue
from sqlalchemy.orm import Session, sessionmaker

from campopt.config import Settings
from campopt.db import models
from campopt.db.session import make_engine, make_sessions
from campopt.lake import store
from campopt.worker.jobs import QUEUE, run_daily_job


@lru_cache
def get_settings() -> Settings:
    return Settings()


@lru_cache
def _sessions() -> sessionmaker[Session]:
    return make_sessions(make_engine(get_settings().sqlalchemy_url))


def get_session() -> Iterator[Session]:
    with _sessions()() as session:
        yield session


SessionDep = Annotated[Session, Depends(get_session)]
SettingsDep = Annotated[Settings, Depends(get_settings)]


def current_cm(session: SessionDep, x_cm_id: Annotated[int, Header()]) -> models.CMUser:
    """The CM picked in the UI, sent as the X-CM-Id header (a demo, so no real login)."""
    cm = session.get(models.CMUser, x_cm_id)
    if cm is None:
        raise HTTPException(404, f"no campaign manager {x_cm_id}")
    return cm


CMDep = Annotated[models.CMUser, Depends(current_cm)]


@lru_cache
def get_enqueue() -> Callable[[int], object]:
    """Puts a run on the worker's queue."""
    queue = Queue(QUEUE, connection=Redis.from_url(get_settings().redis_url))
    return lambda run_id: queue.enqueue(run_daily_job, run_id, job_timeout=900)


EnqueueDep = Annotated[Callable[[int], object], Depends(get_enqueue)]


def current_day(settings: Settings) -> date:
    """The day the optimizer acts on: the day after the newest data in the lake."""
    latest = store.latest_date(settings.lake_root)
    return latest + timedelta(days=1) if latest else date.today()
