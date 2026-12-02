from collections.abc import Iterator
from datetime import date, timedelta
from pathlib import Path

import pandas as pd
import pytest
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from campopt import datagen
from campopt.config import Settings
from campopt.db import models
from campopt.db.seed import upgrade
from campopt.db.session import make_engine
from campopt.lake import store
from campopt.pipeline import apply_budget
from campopt.policy.presets import PRESETS

HISTORY = 25
TODAY = date(2026, 6, 1)


@pytest.fixture
def setup(tmp_path: Path) -> Iterator[tuple[Session, Settings]]:
    url = f"sqlite:///{tmp_path / 'db.sqlite'}"
    upgrade(url)
    settings = Settings(lake_root=tmp_path / "lake", sim_history_days=HISTORY, sim_horizon_days=60)
    with Session(make_engine(url)) as session:
        yield session, settings


def init(session: Session, settings: Settings) -> bool:
    return datagen.init(session, settings, list(PRESETS.values()), today=TODAY)


def costrev(settings: Settings) -> pd.DataFrame:
    latest = store.latest_date(settings.lake_root)
    assert latest is not None
    return store.read_costrev(settings.lake_root, latest + timedelta(days=1), days=90)


def test_init_writes_history_once(setup: tuple[Session, Settings]) -> None:
    session, settings = setup
    assert init(session, settings)
    assert session.scalar(select(func.count()).select_from(models.Campaign)) == 250
    assert datagen.start_date(settings.lake_root) == TODAY - timedelta(days=HISTORY + 1)
    assert store.latest_date(settings.lake_root) == TODAY - timedelta(days=2)  # ticks: yesterday
    assert not init(session, settings)  # lake has data


def test_tick_plays_the_next_day_with_mysql_budgets(setup: tuple[Session, Settings]) -> None:
    session, settings = setup
    init(session, settings)
    before = costrev(settings)
    day = store.latest_date(settings.lake_root)
    assert day is not None
    new_day = day + timedelta(days=1)

    apply_budget(session, "c003", 0.0, new_day, "cm")  # paused from the day about to be played
    session.commit()
    load_date = datagen.tick(session, settings, today=new_day + timedelta(days=1))
    assert load_date == new_day + timedelta(days=1)
    assert store.latest_date(settings.lake_root) == new_day

    after = costrev(settings)
    played = after[pd.to_datetime(after["date"]) == pd.Timestamp(new_day)]
    assert "c003" not in set(played["campaign_id"]) and len(played) > 200

    # a replay reproduces the old days exactly; only revenue for recent days keeps arriving
    old = pd.Timestamp(day - timedelta(days=15))
    cols = ["campaign_id", "spend", "clicks", "revenue"]
    pd.testing.assert_frame_equal(
        before[pd.to_datetime(before["date"]) == old][cols].reset_index(drop=True),
        after[pd.to_datetime(after["date"]) == old][cols].reset_index(drop=True),
    )
    revisions = store.read(
        settings.lake_root, "revenue_revisions", load_date, load_date + timedelta(1)
    )
    assert len(revisions) > 0 and (revisions["age_days"] <= 10).all()


def test_tick_does_nothing_when_the_lake_has_yesterday(setup: tuple[Session, Settings]) -> None:
    session, settings = setup
    init(session, settings)
    assert datagen.tick(session, settings, today=TODAY) == TODAY
    assert datagen.tick(session, settings, today=TODAY) is None
    assert store.latest_date(settings.lake_root) == TODAY - timedelta(days=1)


def test_tick_catches_up_on_missed_days(setup: tuple[Session, Settings]) -> None:
    session, settings = setup
    init(session, settings)
    later = TODAY + timedelta(days=3)
    assert datagen.tick(session, settings, today=later) == later
    assert store.latest_date(settings.lake_root) == later - timedelta(days=1)

    new = costrev(settings)
    for missed in range(4):  # the four days from yesterday on
        day = pd.Timestamp(TODAY - timedelta(days=1) + timedelta(days=missed))
        assert (pd.to_datetime(new["date"]) == day).sum() > 200
    revisions = store.read(settings.lake_root, "revenue_revisions", TODAY, later + timedelta(1))
    assert set(pd.to_datetime(revisions["load_date"]).dt.date) == {
        TODAY + timedelta(days=d) for d in range(4)
    }


def test_tick_needs_an_initialised_lake(setup: tuple[Session, Settings]) -> None:
    session, settings = setup
    with pytest.raises(RuntimeError, match="init"):
        datagen.tick(session, settings)
